# 03. Complete System Architecture

## 1. High-Level Architectural Design

MedStock Analytics follows a **clean 4-layer modular architecture** inside a single Python/Streamlit runtime:

1. **Presentation Layer (`app.py`, `pages/`, `utils/ui_helpers.py`)**
2. **Service / Domain Logic Layer (`services/`)**
3. **Persistence & ORM Layer (`database.py`, `models/database_models.py`, `config.py`)**
4. **Storage & Reporting Artifacts Layer (`medstock_analytics.db`, `data/`, `reports/`, `visualizations/`)**

Why didn't we split this into a separate React frontend + FastAPI backend?
- **Architectural justification:** A pharmacy desktop/clinic analytics platform with SQLAlchemy transactions and Streamlit's built-in multi-page router (`st.navigation` in `app.py`) runs with zero network serialization overhead, zero CORS/auth boilerplate, simpler deployment on Streamlit Community Cloud, and direct in-process NumPy/Pandas/Statsmodels integration.

See the full architecture diagram in [diagrams/system_architecture.md](./diagrams/system_architecture.md).

---

## 2. Layer-by-Layer Breakdown

### Layer 1: Presentation (`app.py`, `pages/1`–`8`, `utils/ui_helpers.py`)
- **`app.py`:** Minimal application entrypoint. Configures page metadata (`configure_page`), bootstraps DB & seed data via `ensure_initialized()`, renders the sidebar brand block (`GLA University, Mathura • Group G411`) and non-clinical disclaimer, and routes between the 8 pages via `st.navigation(pages)`.
- **`utils/ui_helpers.py`:** Shared UI engine containing custom CSS (`_CUSTOM_CSS`), `ensure_initialized()`, `has_synthetic_demo_records()`, `render_page_header()` (teal banner + single non-duplicated synthetic demo notice), `render_kpi_cards()` (responsive 3-column flexbox KPI grids), `apply_plotly_theme()`, and `render_export_buttons()`.
- **`pages/1_Dashboard.py` through `pages/8_Project_Information.py`:** Pure presentation scripts. Each page opens short-lived transactional sessions (`with get_session() as session:`), calls service functions, checks empty states, renders Plotly charts or DataFrames, and triggers `st.rerun()` after CRUD mutations.

### Layer 2: Business Logic Services (`services/`)
Each service owns one clear responsibility:
- **`exceptions.py`:** Defines typed domain exceptions (`MedStockError`, `ValidationError`, `BusinessRuleError`, `NotFoundError`, `InsufficientStockError`).
- **`inventory_service.py`:** Master CRUD (`add_medicine`, `update_medicine`, `delete_medicine`, `add_supplier`, `add_batch`), `adjust_stock()`, stock movement audit queries, and usable-vs-expired batch aggregations.
- **`sales_service.py`:** `preview_fefo_allocation()`, transactional `record_sale()` (FEFO batch deductions + `Sale` + `SaleItem` + `StockMovement`), `record_purchase()`, and flattened history queries.
- **`analytics_service.py`:** `compute_dashboard_snapshot()` (master orchestrator for Dashboard KPIs and multi-filter slicing), trend/velocity/turnover/category/supplier aggregations.
- **`forecasting_service.py`:** `build_daily_demand_series()`, chronological 3-model evaluation (Moving Average, Exponential Smoothing, Ridge Regression), `generate_medicine_forecast()`, `forecast_all_medicines_summary()`.
- **`expiry_service.py`:** `evaluate_batch_expiry_risk()` (day-by-day FEFO consumption simulator preventing demand double counting) + medicine/category summaries.
- **`reorder_service.py`:** `evaluate_replenishment_alerts()` (Lead Time Demand + Safety Stock vs. Usable Inventory).
- **`etl_service.py`:** Schema registry (`TEMPLATE_SCHEMAS`), `read_tabular_file()`, header standardization, strict date/numeric/duplicate/FK checks (`validate_and_transform()`), `commit_etl_result()`, and CSV/XLSX template generators.
- **`demo_data_service.py`:** Non-destructive deterministic `SYNTHETIC DEMO DATA` generator (`seed=42`) populating 15 medicines, 3 suppliers, 52 batches, and 176 active sale days across a 180-day window.
- **`export_service.py`:** Serializes DataFrames to UTF-8 `.csv` and multi-sheet `.xlsx` (data sheet + `Metadata` provenance sheet).

### Layer 3: Persistence & Configuration (`config.py`, `database.py`, `models/`)
- **`config.py`:** Loads `.env` overrides safely without extra external packages (`_load_dotenv`), resolves relative `sqlite:///...` paths against `BASE_DIR`, creates required directories (`data/`, `reports/`, `visualizations/`), and stores immutable dataclasses `ExpiryThresholds` and `ReplenishmentConfig` plus academic metadata.
- **`database.py`:** Builds SQLAlchemy 2.0 `Engine` (`build_engine()`), attaches `PRAGMA foreign_keys=ON` for SQLite connections (`_configure_sqlite_pragmas`), runs `Base.metadata.create_all` in `init_db()`, and provides transactional `get_session()` context manager with automatic `commit()` / `rollback()` / `close()`.
- **`models/database_models.py`:** Defines the 7 normalized ORM tables (`Medicine`, `Supplier`, `Batch`, `Sale`, `SaleItem`, `Purchase`, `StockMovement`) with SQL constraints and ORM relationships.

### Layer 4: Storage Artifacts (`data/`, `reports/`, `medstock_analytics.db`)
- **`medstock_analytics.db`:** Default local SQLite database file (`.gitignore`d so user data stays private and Streamlit Cloud seeds cleanly on boot).
- **`data/raw/` & `data/processed/`:** Strict lineage separation between unaltered uploaded user files and validated cleaned DataFrames.
- **`data/templates/` & `data/demo/`:** Pre-generated import templates (10 files) and synthetic CSV snapshots + `README_DEMO.md`.
- **`reports/`:** Stores timestamped `data_quality_*.csv` logs and tracked `team_roles.json`.
- **`visualizations/`:** Holds static Matplotlib/Seaborn PNGs generated by EDA/ML/Expiry notebooks.

---

## 3. End-to-End Request Lifecycle (UI -> Service -> DB -> UI)

Let's trace two real workflows in the codebase so you can walk your mentor through exact execution paths:

### Trace A: Dashboard Load & Filter Update (`pages/1_Dashboard.py`)
1. User opens app -> `app.py` runs `ensure_initialized()` -> `init_db()` ensures tables exist -> `seed_synthetic_demo_data()` sees `medicines` count > 0 and leaves DB untouched.
2. `pages/1_Dashboard.py` loads `all_meds`, `all_sups`, `all_sales` via `get_session()` to populate filter dropdowns.
3. User picks e.g. `Supplier = MedLine Pharma Distributors`.
4. `compute_dashboard_snapshot()` runs:
   - Fetches catalog, suppliers, batches (`include_zero_stock=True`), sales, purchases.
   - Generates `forecast_cache` once via `forecast_all_medicines_summary()`, then passes `forecast_cache` directly into `evaluate_batch_expiry_risk()` and `evaluate_replenishment_alerts()`.
   - Intersects `filtered_med_ids` across selected medicines, categories, and suppliers.
   - Rebuilds `stock_summary_df` strictly from supplier-filtered batches (`f_batches`) and filters `sales_df` via `allocated_batch_id` so supplier selection updates every KPI card, chart, and table simultaneously.
5. `1_Dashboard.py` renders the 6 KPIs via `render_kpi_cards(..., columns_per_row=3)` and renders Plotly charts styled by `apply_plotly_theme()`.

### Trace B: Recording a Multi-Batch FEFO Sale (`pages/3_Sales_and_Purchases.py`)
1. User selects a medicine and quantity (e.g., `160` units where Batch 1 holds `140` and Batch 2 holds `180`).
2. Streamlit immediately calls `preview_fefo_allocation()` (read-only), returning the exact split `[Batch 1: 140, Batch 2: 20]` while subtracting any items already waiting in `st.session_state["sale_cart"]`.
3. User adds item to invoice and clicks **`Confirm & Record Sale (Deduct FEFO Stock)`**.
4. Inside a single `with get_session() as session:` block, `record_sale()` executes:
   - Creates `Sale` header (`invoice_number`).
   - Re-validates FEFO availability -> deducts `140` from Batch 1 (`on_hand -> 0`) and `20` from Batch 2 (`on_hand -> 160`).
   - Inserts two `SaleItem` allocation records (`allocated_batch_id` linked to respective batches).
   - Appends two `StockMovement` (`SALE`, negative quantity) audit entries.
5. Exiting the `with get_session()` block triggers `session.commit()` (or automatic `session.rollback()` if any line fails midway — zero partial stock corruption).

---

## 4. Internal Design Strengths Worth Highlighting to Your Mentor
- **Single-Forecast Caching Inside Snapshots:** `compute_dashboard_snapshot()` computes forecasts once and injects `forecast_cache` into expiry & reorder engines instead of fitting 15 medicines 3 separate times per render (~3x faster UI loads).
- **Atomic All-or-Nothing Transactions:** Multi-line invoices never half-deduct stock if item #3 has insufficient usable quantity (`get_session()` rolls back items #1 and #2 automatically).
- **Non-Destructive ETL Archive:** Uploaded files are archived unaltered in `data/raw/` before touching validation rules.
