# 05. Database Design, ORM & SQL Explained

MedStock Analytics uses a **normalized 7-table relational schema** defined in [models/database_models.py](../models/database_models.py) and managed via [database.py](../database.py). Normalized design prevents duplicated text, tracks individual physical medicine batches cleanly, preserves historical invoices even when batch quantities change later, and enforces strict safety rules right inside the database engine.

See the full schema diagram in [diagrams/database_er_diagram.md](./diagrams/database_er_diagram.md).

---

## 1. The 7 Database Tables (Exact Implemented Schema)

All tables inherit from `class Base(DeclarativeBase)` (`models/database_models.py`, line 28) using SQLAlchemy 2.0 typed `Mapped[...]` declarations. Verified row counts from the preloaded `SYNTHETIC DEMO DATA` SQLite database (`medstock_analytics.db`, seeded `2026-12-04`):

| # | ORM Class | Table Name | Role in MedStock | Verified Demo Rows |
| :---: | :--- | :--- | :--- | :---: |
| 1 | `Medicine` | `medicines` | Master drug catalog (SKUs, units, reorder thresholds) | `15` |
| 2 | `Supplier` | `suppliers` | Vendor directory with delivery lead times | `3` |
| 3 | `Batch` | `batches` | Physical lot/batch lots with `expiry_date` and `quantity_on_hand` | `52` |
| 4 | `Sale` | `sales` | Customer invoice headers (`invoice_number`, `sale_date`) | `176` |
| 5 | `SaleItem` | `sale_items` | Line-level sales & FEFO batch allocation links | `2,135` |
| 6 | `Purchase` | `purchases` | Historical supplier receipts linked 1:1 to received batches | `52` |
| 7 | `StockMovement` | `stock_movements` | Immutable batch-level stock audit ledger (`+` / `-` deltas) | `2,187` |

### Detailed Column-by-Column Specification

#### A. `Medicine` (`medicines`, lines 32–58)
| Column | Type | Key / Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `medicine_id` | `Integer` | **PK**, autoincrement | Internal immutable surrogate key |
| `medicine_code` | `String(50)` | **UNIQUE**, `NOT NULL`, indexed | Human SKU code (normalized uppercase, e.g., `MED-001`) |
| `medicine_name` | `String(150)` | `NOT NULL`, indexed | Display name (e.g., `Paracetamol 500mg`) |
| `category` | `String(100)` | `NOT NULL`, indexed | Therapeutic/operational category (`Analgesics`, etc.) |
| `unit` | `String(50)` | `NOT NULL` | Unit of measure (`Strips`, `Bottles`, `Sachets`, etc.) |
| `minimum_stock_level` | `Float` | `NOT NULL`, default `10.0`, `CHECK >= 0` | Floor safety threshold used in alerts |
| `default_lead_time_days` | `Integer` | `NOT NULL`, default `7`, `CHECK >= 0` | Expected supplier wait days |
| `created_at` | `DateTime` | `NOT NULL`, default `_utc_now()` | UTC naive creation timestamp |
| `is_demo` | `Boolean` | `NOT NULL`, default `False` | `True` only for synthetic seed records |

#### B. `Supplier` (`suppliers`, lines 60–79)
| Column | Type | Key / Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `supplier_id` | `Integer` | **PK**, autoincrement | Surrogate key |
| `supplier_name` | `String(150)` | **UNIQUE**, `NOT NULL`, indexed | Vendor company name |
| `contact_information` | `String(255)` | Nullable | Phone/email notes |
| `lead_time_days` | `Integer` | `NOT NULL`, default `7`, `CHECK >= 0` | Typical fulfillment days |
| `is_demo` | `Boolean` | `NOT NULL`, default `False` | Demo flag |

#### C. `Batch` (`batches`, lines 81–119)
| Column | Type | Key / Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `batch_id` | `Integer` | **PK**, autoincrement | Unique physical batch identifier |
| `medicine_id` | `Integer` | **FK** -> `medicines.medicine_id` (`ON DELETE RESTRICT`) | Owning catalog SKU |
| `supplier_id` | `Integer` | **FK** -> `suppliers.supplier_id` (`ON DELETE RESTRICT`) | Supplying vendor |
| `batch_number` | `String(80)` | `NOT NULL`, **Composite UNIQUE** `(medicine_id, batch_number)` | Manufacturer lot code |
| `purchase_date` | `Date` | `NOT NULL` | Receipt/purchase date |
| `expiry_date` | `Date` | `NOT NULL`, indexed, `CHECK (expiry_date > purchase_date)` | Physical expiration date |
| `quantity_received` | `Float` | `NOT NULL`, `CHECK (> 0)` | Initial quantity received |
| `quantity_on_hand` | `Float` | `NOT NULL`, `CHECK (>= 0)` | **Live remaining stock** (mutated via FEFO sales & adjustments) |
| `unit_cost` | `Float` | `NOT NULL`, `CHECK (>= 0)` | Cost per unit |
| `is_demo` | `Boolean` | `NOT NULL`, default `False` | Demo flag |

#### D. `Sale` (`sales`, lines 121–137)
| Column | Type | Key / Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `sale_id` | `Integer` | **PK**, autoincrement | Invoice surrogate key |
| `sale_date` | `Date` | `NOT NULL`, indexed | Calendar date of invoice |
| `invoice_number` | `String(80)` | **UNIQUE**, `NOT NULL`, indexed | e.g., `DEMO-INV-20261203-176` or `INV-YYYYMMDD-XXXXXX` |
| `is_demo` | `Boolean` | `NOT NULL`, default `False` | Demo flag |

#### E. `SaleItem` (`sale_items`, lines 139–172)
| Column | Type | Key / Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `sale_item_id` | `Integer` | **PK**, autoincrement | Line item key |
| `sale_id` | `Integer` | **FK** -> `sales.sale_id` (`ON DELETE CASCADE`) | Parent invoice header |
| `medicine_id` | `Integer` | **FK** -> `medicines.medicine_id` (`ON DELETE RESTRICT`) | Medicine sold |
| `quantity_sold` | `Float` | `NOT NULL`, `CHECK (> 0)` | Historical sold quantity (never mutated) |
| `selling_price` | `Float` | `NOT NULL`, `CHECK (>= 0)` | Unit price charged |
| `allocated_batch_id` | `Integer` | **FK** -> `batches.batch_id` (`ON DELETE RESTRICT`, **Nullable**) | Batch allocated by FEFO (`NULL` if imported as historical-only log without stock deduction) |
| `allocated_quantity` | `Float` | `NOT NULL`, `CHECK (>= 0)` | Quantity pulled from `allocated_batch_id` |

> **Why store one `SaleItem` per FEFO batch allocation?** Look at `services/sales_service.py` line 162: if a customer buys `25` strips across `BATCH-EARLIER (15)` and `BATCH-LATER (10)`, storing two `SaleItem` lines ensures `allocated_batch_id` is 100% normalized (atomic 1:1 batch traceability) while `SUM(quantity_sold) == 25`!

#### F. `Purchase` (`purchases`, lines 174–207)
| Column | Type | Key / Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `purchase_id` | `Integer` | **PK**, autoincrement | Receipt key |
| `supplier_id` | `Integer` | **FK** -> `suppliers.supplier_id` (`ON DELETE RESTRICT`) | Vendor |
| `purchase_date` | `Date` | `NOT NULL`, indexed | Order receipt date |
| `medicine_id` | `Integer` | **FK** -> `medicines.medicine_id` (`ON DELETE RESTRICT`) | Medicine ordered |
| `batch_id` | `Integer` | **FK** -> `batches.batch_id` (`ON DELETE RESTRICT`) | Newly created batch |
| `quantity_purchased` | `Float` | `NOT NULL`, `CHECK (> 0)` | Quantity received |
| `cost` | `Float` | `NOT NULL`, `CHECK (>= 0)` | Total line cost (`round(qty * unit_cost, 2)`) |
| `is_demo` | `Boolean` | `NOT NULL`, default `False` | Demo flag |

#### G. `StockMovement` (`stock_movements`, lines 209–237)
| Column | Type | Key / Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `movement_id` | `Integer` | **PK**, autoincrement | Audit log sequence ID |
| `medicine_id` | `Integer` | **FK** -> `medicines.medicine_id` (`ON DELETE RESTRICT`) | Medicine |
| `batch_id` | `Integer` | **FK** -> `batches.batch_id` (`ON DELETE RESTRICT`) | Affected batch |
| `movement_type` | `String(40)` | `NOT NULL`, indexed | `"PURCHASE"`, `"SALE"`, `"OPENING_STOCK"`, `"ADJUSTMENT_IN"`, `"ADJUSTMENT_OUT"`, `"EXPIRED_WRITE_OFF"` |
| `quantity` | `Float` | `NOT NULL`, `CHECK (quantity != 0)` | Signed change (`+` inflow, `-` outflow) |
| `movement_date` | `DateTime` | `NOT NULL`, indexed | Event timestamp |
| `reference` | `String(120)` | Nullable | Invoice number / PO reference / `ADJ-...` |
| `notes` | `Text` | Nullable | Mandatory explanation / audit note |

---

## 2. Core Relational Concepts Explained

### Primary Keys (PK) vs. Foreign Keys (FK)
- **Primary Key:** Uniquely identifies every row inside a table (e.g., `medicine_id`, `batch_id`). Cannot be `NULL` or duplicated.
- **Foreign Key:** A column in a child table referencing the Primary Key of a parent table (e.g., `batches.medicine_id` -> `medicines.medicine_id`). It guarantees you can never create a batch for a nonexistent medicine (`99999`).

### One-to-Many (1:N) Relationships in MedStock
- One `Medicine` -> Many `Batches`, Many `SaleItems`, Many `Purchases`, Many `StockMovements`.
- One `Supplier` -> Many `Batches`, Many `Purchases`.
- One `Sale` -> Many `SaleItems` (equipped with SQLAlchemy `cascade="all, delete-orphan"` so deleting an entire test invoice cleans up orphaned lines, while `SaleItem` -> `Batch`/`Medicine` uses `ON DELETE RESTRICT`).

### Database Constraints & Referential Integrity
MedStock enforces rules at **two** levels:
1. **ORM / Python Service Level:** `inventory_service.py` checks inputs and raises descriptive `ValidationError` / `BusinessRuleError` (e.g., `delete_medicine()` refuses deletion when `batch_count`, `sale_count`, `purchase_count`, or `movement_count` > 0).
2. **Database Engine Level (`CHECK`, `UNIQUE`, `FK`, `PRAGMA`):**
   - Look at `database.py` lines 21–25:
     ```python
     def _configure_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
         """Ensure SQLite enforces foreign key constraints on every connection."""
         cursor = dbapi_connection.cursor()
         cursor.execute("PRAGMA foreign_keys=ON")
         cursor.close()
     ```
   - Why is this critical for viva? **SQLite disables foreign key enforcement by default!** Without attaching `_configure_sqlite_pragmas` to SQLAlchemy's `"connect"` event, `ON DELETE RESTRICT` wouldn't trigger in SQLite!

### ACID Transactions (`get_session()` in `database.py`)
Look at lines 79–93 of `database.py`:
```python
@contextmanager
def get_session(session_factory=None):
    factory = session_factory or SessionLocal
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
```
- **Why it matters:** Suppose an invoice sells 3 medicines. Item 1 and Item 2 deduct batches, and Item 3 runs out of stock (`InsufficientStockError`). Because everything shares one `session`, the `except:` block calls **`session.rollback()`**, undoing Items 1 and 2 automatically. You never get half-recorded invoices!

---

## 3. Why SQLAlchemy, Why SQLite, and How MySQL Works

- **Why SQLAlchemy 2.0 ORM?**
  1. Prevents SQL injection automatically through parameterized `select()` / bound parameters.
  2. Expresses table structures and `CheckConstraint`s as clean Python classes.
  3. Provides database dialect portability: the exact same Python code runs on SQLite locally and MySQL remotely.
- **Why SQLite by default?**
  - Zero server installation needed: evaluators just clone the repo and run `streamlit run app.py`. Everything persists in one portable file: `medstock_analytics.db`.
  - `_resolve_database_url()` in `config.py` converts relative `sqlite:///medstock_analytics.db` into an absolute path anchored at `BASE_DIR`, ensuring `app.py`, `pytest`, and Jupyter notebooks all talk to the **same** DB regardless of current working directory!
- **How MySQL Compatibility is Configured (`.env.example` & `database.py`):**
  1. Set `DATABASE_URL=mysql+pymysql://username:password@localhost:3306/medstock_analytics` inside `.env`.
  2. `database.py` line 38 automatically enables `pool_pre_ping=True` for non-SQLite URLs (testing idle MySQL connections before reuse so "MySQL server has gone away" errors don't crash Streamlit).
  3. `models/database_models.py` line 23 (`_utc_now()`) strips `tzinfo` specifically for SQLite/MySQL portability.
  4. **Honest caveat:** `pymysql` is optional and not listed in `requirements.txt` — deploying with MySQL requires `pip install pymysql` (explicitly hinted in `database.py` line 47 error message).

---

## 4. Actual SQL Examples Matching MedStock Schema

Below are real SQL statements equivalent to what SQLAlchemy emits on our schema:

```sql
-- 1. Core table DDL excerpt (batches) showing constraints
CREATE TABLE batches (
    batch_id INTEGER PRIMARY KEY AUTOINCREMENT,
    medicine_id INTEGER NOT NULL REFERENCES medicines(medicine_id) ON DELETE RESTRICT,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(supplier_id) ON DELETE RESTRICT,
    batch_number VARCHAR(80) NOT NULL,
    purchase_date DATE NOT NULL,
    expiry_date DATE NOT NULL,
    quantity_received FLOAT NOT NULL CHECK (quantity_received > 0),
    quantity_on_hand FLOAT NOT NULL CHECK (quantity_on_hand >= 0),
    unit_cost FLOAT NOT NULL CHECK (unit_cost >= 0),
    is_demo BOOLEAN NOT NULL,
    CONSTRAINT uq_medicine_batch_number UNIQUE (medicine_id, batch_number),
    CONSTRAINT ck_batch_expiry_after_purchase CHECK (expiry_date > purchase_date)
);

-- 2. FEFO Query (matching sales_service.py preview_fefo_allocation)
SELECT batch_id, batch_number, expiry_date, quantity_on_hand
FROM batches
WHERE medicine_id = :med_id
  AND quantity_on_hand > 0
  AND expiry_date > :as_of_date
ORDER BY expiry_date ASC, purchase_date ASC, batch_id ASC;

-- 3. Daily Medicine Sales Aggregation (matching forecasting_service.py build_daily_demand_series)
SELECT s.sale_date, SUM(si.quantity_sold) AS daily_qty
FROM sales s
JOIN sale_items si ON s.sale_id = si.sale_id
WHERE si.medicine_id = :med_id
  AND s.sale_date <= :ref_date
GROUP BY s.sale_date
ORDER BY s.sale_date ASC;
```

---

## 5. What to Say to Your Mentor
> *"We designed a normalized 7-table relational database using SQLAlchemy 2.0 ORM. Physical batches (`batches`) are separated from the catalog (`medicines`) and sales receipts (`sales`, `sale_items`), enabling batch-level expiry tracking and FEFO dispensing while keeping historical invoices immutable. Engine-level `CHECK` constraints forbid negative stock or expired batch purchase dates, SQLite enforces `PRAGMA foreign_keys=ON` on every connection, and switching from SQLite to MySQL only changes the `DATABASE_URL` environment variable."*
