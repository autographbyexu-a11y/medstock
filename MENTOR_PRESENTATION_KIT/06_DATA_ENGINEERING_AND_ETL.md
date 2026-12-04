# 06. Data Engineering & ETL Pipeline

Real pharmacy spreadsheets rarely match clean database column types cleanly. MedStock's Extract-Transform-Load (ETL) engine in [services/etl_service.py](../services/etl_service.py) (842 lines) provides schema standardization, strict row-level validation, non-destructive artifact archiving, data-quality reporting, and transactional loading.

See the complete ETL and operational flow in [diagrams/data_flow.md](./diagrams/data_flow.md).

---

## 1. Supported Datasets & Header Standardization (`TEMPLATE_SCHEMAS`)

`TEMPLATE_SCHEMAS` (`services/etl_service.py`, lines 29–198) registers 5 datasets:

| `dataset_type` | Display Name | Required Columns | Recognized Aliases (Sample) |
| :--- | :--- | :--- | :--- |
| `"medicines"` | Medicine Master | `medicine_code`, `medicine_name`, `category`, `unit`, `minimum_stock_level`, `default_lead_time_days` | `med_code`, `code`, `min_stock`, `lead_time` |
| `"suppliers"` | Supplier Master | `supplier_name`, `contact_information`, `lead_time_days` | `supplier`, `name`, `contact`, `lead_time` |
| `"batches"` | Batch Inventory | `medicine_code`, `supplier_name`, `batch_number`, `purchase_date`, `expiry_date`, `quantity_received`, `quantity_on_hand`, `unit_cost` | `batch_no`, `qty_received`, `qty_on_hand`, `cost_per_unit` |
| `"sales"` | Historical Sales | `sale_date`, `invoice_number`, `medicine_code`, `quantity_sold`, `selling_price` *(optional: `batch_number`)* | `date`, `invoice`, `qty_sold`, `qty`, `unit_price`, `batch_no` |
| `"purchases"` | Purchases | `purchase_date`, `supplier_name`, `medicine_code`, `batch_number`, `expiry_date`, `quantity_purchased`, `unit_cost` | `qty_purchased`, `cost_per_unit`, `date`, `batch` |

`standardize_column_name()` (line 217) converts headers like `"Medicine Code "` or `"Qty-Sold"` into snake_case (`"medicine_code"`, `"qty_sold"`), and `standardize_dataframe_columns()` (line 227) maps aliases like `"qty_sold"` -> `"quantity_sold"` without touching cell data.

---

## 2. Step-by-Step Internals When a User Uploads a CSV or Excel File

When a user drops a file on **Page 7: Data Import and Export** ([pages/7_Data_Management.py](../pages/7_Data_Management.py)), 5 distinct stages execute:

### Step 1: Safe Raw Extraction (`read_tabular_file()`, lines 241–277)
```python
if ext == ".csv":
    df = pd.read_csv(buffer, dtype=str, keep_default_na=True)
elif ext in {".xlsx", ".xls"}:
    df = pd.read_excel(buffer, dtype=str, keep_default_na=True, engine="openpyxl")
```
- **Crucial design choice (`dtype=str`):** By forcing Pandas to read every cell as raw text instead of guessing integers/dates upfront, MedStock prevents silent corruption (such as Excel turning batch numbers into floats `202601.0`, stripping leading zeroes, or silently turning bad text into `NaN` without context).
- Raw file bytes (`raw_bytes`) are captured simultaneously for untouched archival.

### Step 2: Header Normalization & Schema Gate (`validate_and_transform()`, lines 349–355)
- Normalizes column headers and verifies all `required_columns` exist. If required columns are missing entirely, raises `ValidationError` immediately.

### Step 3: Row-by-Row Validation Rules (lines 385–646)
No bad row is silently fixed or dropped! For every row (`row_num = idx + 2` matching Excel row numbers), MedStock checks:
1. **Missing-Value Detection (`_is_missing()`, line 280):** Rejects `None`, `NaN`, `pd.isna()`, or whitespace-only `""`.
2. **Strict Date Parsing (`_parse_strict_date()`, line 292):** Accepts `"%Y-%m-%d"`, `"%Y/%m/%d"`, `"%d-%m-%Y"`, `"%d/%m/%Y"`, and `"%Y-%m-%d %H:%M:%S"`. Rejects strings like `"bad-date"`.
3. **Numeric & Integrity Checks (`_parse_numeric()`, line 310):** Strips commas, checks `np.isfinite()`, blocks negatives (`< 0`), enforces `> 0` when `allow_zero=False` (e.g., `quantity_received`, `quantity_sold`), and verifies `integer_only=True` for `lead_time_days`.
4. **Domain / Relational Rules:**
   - **Batches & Purchases:** `expiry_date` must be **strictly after** `purchase_date` (`e_date <= p_date` is rejected).
   - **Batches:** `quantity_on_hand <= quantity_received`.
   - **Foreign Keys against DB:** `medicine_code` must exist in `medicines`, `supplier_name` (case-insensitive) must exist in `suppliers`, and optional `batch_number` on sales must exist for that medicine.
5. **Duplicate Detection (Dual Scope):** Tracks `seen_keys` within the uploaded file **and** queries existing database keys (`medicine_code`, `supplier_name`, `(medicine_code, batch_number)`, `invoice_number`).

### Step 4: Archiving Raw, Processed & Data-Quality Reports (`save_artifacts=True`, lines 654–673)
If validation completes, `validate_and_transform()` writes **three separate timestamped artifacts** (`YYYYMMDD_HHMMSS`):
- `data/raw/<dataset_type>_<ts>.csv|xlsx`: Byte-for-byte copy of the original uploaded file (`raw_bytes.write_bytes(...)`).
- `data/processed/<dataset_type>_cleaned_<ts>.csv`: Only the clean validated rows (`accepted_df`).
- `reports/data_quality_<dataset_type>_<ts>.csv`: Every rejected row preserved alongside `row_number` and `validation_errors` (or a confirmation row if 0 rows failed).

### Step 5: Database Commit (`commit_etl_result()`, lines 688–806)
Validation alone does **not** alter the database (`dry-run` preview first!). Only when the user reviews the metrics and clicks **"Commit N Accepted Row(s) to Database"**:
- `medicines` / `suppliers` -> calls `add_medicine()` / `add_supplier()`.
- `batches` -> calls `add_batch(..., movement_type="OPENING_STOCK")`.
- `purchases` -> calls `record_purchase(...)` (creating batch + `Purchase` + `PURCHASE` movement).
- `sales` -> checks the **`sales_deduct_inventory`** flag:
  - **`False` (default for historical logs):** Creates `Sale` and `SaleItem` directly without touching current `Batch.quantity_on_hand` (verified in `test_excel_import_and_historical_sales_etl`!).
  - **`True` (POS sales against live stock):** Groups invoice lines and routes them through `record_sale()`, performing live FEFO batch deductions!

---

## 3. Why Original Raw Data Must Always Be Preserved

1. **Auditability & Dispute Resolution:** If a batch count looks wrong weeks later, you can inspect `data/raw/` to verify whether the error was in the source spreadsheet or during import.
2. **Reproducibility & Rule Updates:** If validation tolerances change later, having the unmodified `data/raw/` file lets engineers re-run ETL cleanly without asking clinics to re-export old files.
3. **Never Overwrite Source Truth:** Writing into `data/processed/` and `reports/` keeps lineage transparent (`raw -> processed + rejection report -> database`).

---

## 4. Valid vs. Invalid Record Examples (Exact Validation Outcomes)

### Example Set A: Medicine Master (`medicines`) — Based on `tests/test_inventory.py`

| Excel Row | `medicine_code` | `medicine_name` | `category` | `unit` | `minimum_stock_level` | `default_lead_time_days` | ETL Verdict | Exact Error Logged |
| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :--- | :--- |
| 2 | `MED-A` | `Med Alpha` | `Analgesics` | `Strips` | `10` | `5` | **ACCEPTED** | — |
| 3 | `MED-A` | `Med Alpha Duplicate` | `Analgesics` | `Strips` | `10` | `5` | **REJECTED** | `Duplicate medicine_code 'MED-A' inside uploaded file.` |
| 4 | `MED-B` | `Negative Stock Med` | `Analgesics` | `Strips` | `-5` | `5` | **REJECTED** | `minimum_stock_level cannot be negative (-5).` |
| 5 | `MED-C` | `""` *(empty)* | `Antibiotics` | `Capsules` | `15` | `7` | **REJECTED** | `medicine_name is missing.` |

### Example Set B: Batch Inventory (`batches`) — Based on `tests/test_inventory.py` & `notebooks/02`

| Excel Row | `medicine_code` | `supplier_name` | `batch_number` | `purchase_date` | `expiry_date` | `qty_received` | `qty_on_hand` | `unit_cost` | ETL Verdict | Exact Error Logged |
| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| 2 | `MED-001` | `MedLine Pharma Distributors` | `BATCH-IMP-001` | `2026-10-15` | `2027-10-15` | `120` | `95` | `18.5` | **ACCEPTED** | — |
| 3 | `MED-X` | `Beta Supply` | `B-BAD-EXP` | `2026-10-10` | `2026-10-01` | `50` | `50` | `15.0` | **REJECTED** | `Invalid expiry_date (2026-10-01): must be strictly after purchase_date (2026-10-10).` |
| 4 | `UNKNOWN-999` | `Beta Supply` | `B-UNK` | `2026-10-10` | `2027-10-10` | `50` | `50` | `15.0` | **REJECTED** | `Unknown medicine_code 'UNKNOWN-999' (not found in Medicines master).` |
| 5 | `MED-X` | `Beta Supply` | `B-OVER-HAND` | `2026-10-10` | `2027-10-10` | `20` | `30` | `15.0` | **REJECTED** | `quantity_on_hand (30) cannot exceed quantity_received (20).` |

---

## 5. Pre-Generated Templates (`data/templates/`) & Companion Notebook

- **10 ready-to-download files** (`*_template.csv` + `*_template.xlsx` for all 5 datasets) are auto-generated on first boot by `generate_all_template_files()` (`utils/ui_helpers.py`, line 165).
- Companion demonstration notebook: [notebooks/02_data_preprocessing_and_etl.ipynb](../notebooks/02_data_preprocessing_and_etl.ipynb). *(Note: notebook code cells have empty cached cell outputs in the repo until run manually in Jupyter.)*

---

## 6. What to Say to Your Mentor
> *"Our ETL pipeline in `services/etl_service.py` enforces strict schema-first ingestion. We read uploaded CSV and Excel files with `dtype=str` so Pandas never corrupts formats silently, normalize header aliases, validate dates, non-negative numbers, duplicate keys, and FK references row by row, preserve the original upload in `data/raw/`, write accepted rows to `data/processed/`, export explicit rejection reasons to `reports/`, and let historical sales imports bypass stock deduction via `sales_deduct_inventory=False`."*
