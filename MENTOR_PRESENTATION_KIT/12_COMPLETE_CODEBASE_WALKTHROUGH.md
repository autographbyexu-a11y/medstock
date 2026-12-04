# 12. Complete Source Codebase Walkthrough (File-by-File)

Use this developer reference to trace any question from your mentor straight to the exact file, function signature, return object, and caller. Every path, symbol, and signature below is verified directly against the repository source.

---

## 1. Root Entry & Infrastructure Files

| File | Responsibility | Why It Exists | Key Symbols (Inputs -> Returns) | Callers | Priority |
| :--- | :--- | :--- | :--- | :--- | :---: |
| [app.py](../app.py) | Main Streamlit router & shell | Configures page title/icon, runs `ensure_initialized()`, draws brand card + non-clinical disclaimer, wires `st.navigation(pages)` for Pages 1–8 | `pages` list -> `pg = st.navigation(pages); pg.run()` | Executed by `streamlit run app.py` | **Must Know** |
| [config.py](../config.py) | Central environment config, paths, thresholds & metadata | Zero-dependency `.env` loader (`_load_dotenv`), ensures relative `sqlite:///...` DB paths anchor to `BASE_DIR`, creates folders, defines immutable threshold dataclasses | `_resolve_database_url(raw_url) -> str`<br>`ExpiryThresholds`, `ReplenishmentConfig`<br>`PROJECT_METADATA`, `TEAM_ROLE_DEFINITIONS` | Imported by almost all modules | **Must Know** |
| [database.py](../database.py) | SQLAlchemy Engine, FK pragmas, schema init & ACID session manager | Abstracts SQLite vs. MySQL (`pool_pre_ping=True`), attaches SQLite `PRAGMA foreign_keys=ON`, wraps atomic commits/rollbacks | `build_engine(database_url=None) -> Engine`<br>`_configure_sqlite_pragmas(...)`<br>`init_db(custom_engine=None) -> None`<br>`get_session(session_factory=None)` context manager | All pages (`with get_session() as session:`), `ui_helpers.py`, `tests/conftest.py` | **Must Know** |
| [models/database_models.py](../models/database_models.py) | Normalized 7-table SQLAlchemy 2.0 ORM schema | Defines entities, PKs, FKs (`RESTRICT`/`CASCADE`), `UniqueConstraint`, `CheckConstraint`, and UTC timestamp portability | `Base`, `Medicine`, `Supplier`, `Batch`, `Sale`, `SaleItem`, `Purchase`, `StockMovement`, `_utc_now()` | `database.py` & `services/*` | **Must Know** |
| [utils/ui_helpers.py](../utils/ui_helpers.py) | Shared Streamlit CSS theme, initialization, KPI cards & exports | Prevents duplicated banners, provides unified dark-teal medical CSS (`_CUSTOM_CSS`), avoids `st.plotly_chart` title collisions | `configure_page(title, icon)`<br>`ensure_initialized() -> bool`<br>`has_synthetic_demo_records() -> bool`<br>`render_page_header(...)`, `render_kpi_cards(...)`<br>`render_export_buttons(...)`, `apply_plotly_theme(fig, height)` | `app.py` and Pages `1`–`8` | **Good to Know** |

---

## 2. Business Logic Services (`services/`)

### A. `services/exceptions.py` ([services/exceptions.py](../services/exceptions.py))
- **Responsibility:** Defines custom exception hierarchy so business validation errors display nicely in UI `st.error()` / `st.warning()` instead of raw stack traces.
- **Classes:** `MedStockError(Exception)` -> `ValidationError`, `BusinessRuleError`, `NotFoundError`, `InsufficientStockError(BusinessRuleError)`.

### B. `services/inventory_service.py` ([services/inventory_service.py](../services/inventory_service.py), 598 lines)
- **Responsibility:** Master catalog CRUD, supplier creation, batch onboarding, stock adjustments, and batch/medicine stock summaries.
- **Must-Know Functions:**
  - `add_medicine(session, medicine_code, medicine_name, category, unit, minimum_stock_level=10.0, default_lead_time_days=7, is_demo=False) -> Medicine`: Uppercases code, validates `>= 0` rules, rejects duplicate codes.
  - `update_medicine(...) -> Medicine` & `delete_medicine(session, medicine_id) -> None`: Enforces referential integrity (`BusinessRuleError` if linked to batches, sale lines, purchases, or movements).
  - `add_supplier(...) -> Supplier` & `add_batch(...) -> Batch`: Enforces `expiry_date > purchase_date`, `quantity_on_hand <= quantity_received`, and writes opening `StockMovement`.
  - `adjust_stock(session, batch_id, adjustment_quantity, adjustment_type, reason, ...) -> Batch`: Handles `"ADJUSTMENT_IN"`, `"ADJUSTMENT_OUT"`, `"EXPIRED_WRITE_OFF"`; blocks negative stock (`BusinessRuleError`); appends signed `StockMovement`.
  - `get_batch_inventory_df(session, as_of_date=None, approaching_days=90, ...) -> pd.DataFrame`: Enriches batches with `days_remaining`, `is_usable`, `stock_value`, `batch_status` (`Active`, `Approaching Expiry`, `Expired`, `Depleted`).
  - `get_medicine_stock_summary_df(session, as_of_date=None) -> pd.DataFrame`: Aggregates strictly `usable_stock` vs. `expired_stock` per SKU.
- **Callers:** `pages/1_Dashboard.py`, `pages/2_Inventory.py`, `pages/3_Sales_and_Purchases.py`, `analytics_service.py`, `expiry_service.py`, `reorder_service.py`, `etl_service.py`, `demo_data_service.py`.

### C. `services/sales_service.py` ([services/sales_service.py](../services/sales_service.py), 378 lines)
- **Responsibility:** FEFO batch allocation calculation, atomic invoice creation, purchase receiving, and transaction history queries.
- **Must-Know Functions:**
  - `preview_fefo_allocation(session, medicine_id, quantity_needed, as_of_date=None, pending_deductions=None) -> List[Dict]`: Read-only FEFO planner; filters `Batch.expiry_date > ref_date` sorted by `(expiry_date ASC, purchase_date ASC, batch_id ASC)`. Raises `InsufficientStockError` citing excluded expired units if usable stock falls short.
  - `record_sale(session, sale_date, items, invoice_number=None, is_demo=False) -> Sale`: Atomic transaction creating `Sale`, batch-split `SaleItem`s, decrementing `Batch.quantity_on_hand`, and writing `"SALE"` `StockMovement`s.
  - `record_purchase(...) -> Purchase`: Calls `add_batch(..., movement_type="PURCHASE")` and inserts `Purchase` cost record.
  - `get_sales_history_df(...) -> pd.DataFrame` & `get_purchases_history_df(...) -> pd.DataFrame`.
- **Callers:** `pages/3_Sales_and_Purchases.py`, `analytics_service.py`, `etl_service.py`, `demo_data_service.py`.

### D. `services/analytics_service.py` ([services/analytics_service.py](../services/analytics_service.py), 397 lines)
- **Responsibility:** Multi-filter executive dashboard snapshot calculation and descriptive EDA aggregations.
- **Must-Know Functions:**
  - `compute_dashboard_snapshot(session, as_of_date=None, start_date=None, end_date=None, medicine_ids=None, categories=None, supplier_ids=None) -> Dict[str, Any]`: Runs `forecast_all_medicines_summary()` once and passes `forecast_cache` to expiry & reorder engines; dynamically filters batches/sales/stock by supplier; calculates all 6 KPIs.
  - `get_daily_sales_trend(sales_df)`, `get_monthly_sales_trend(sales_df)`, `get_medicine_sales_summary(sales_df, stock_summary_df, ...)`, `get_top_and_slow_moving(med_sales_df, top_n=7)`, `get_stock_by_category(stock_summary_df)`, `get_supplier_purchases_summary(purchases_df)`.
- **Callers:** `pages/1_Dashboard.py`, `pages/3_Sales_and_Purchases.py`, `pages/7_Data_Management.py`, `notebooks/03_exploratory_data_analysis.ipynb`.

### E. `services/forecasting_service.py` ([services/forecasting_service.py](../services/forecasting_service.py), 569 lines)
- **Responsibility:** Daily demand series reconstruction, reporting-gap interpolation, chronological backtesting of 3 statistical/ML models, and prediction intervals.
- **Must-Know Classes & Functions:**
  - Dataclasses: `ModelEvaluation`, `ForecastResult`.
  - `build_daily_demand_series(session, medicine_id, as_of_date=None) -> Tuple[pd.DataFrame, Dict]`: Separates store-active zero sales from store-closed reporting gaps (`NaN` -> linear interpolation).
  - `_forecast_moving_average(train, steps, window=7)`, `_forecast_exponential_smoothing(train, steps)` (`ExponentialSmoothing` Holt-Winters damped additive / `SimpleExpSmoothing`), `_build_lag_features_row(...)`, `_forecast_ridge_lag_model(...)` (`Ridge(alpha=5.0)` recursive predictor).
  - `generate_medicine_forecast(session, medicine_id, horizon_days=14, as_of_date=None) -> ForecastResult`: Sufficiency gate (`>=14` obs & `>=5` nonzero), chronological holdout (`RMSE`/`MAE`), winning-model refit, `95%` interval margins.
  - `forecast_all_medicines_summary(...) -> Tuple[pd.DataFrame, Dict[int, ForecastResult]]`.
- **Callers:** `pages/4_Demand_Forecasting.py`, `pages/1_Dashboard.py`, `analytics_service.py`, `expiry_service.py`, `reorder_service.py`.

### F. `services/expiry_service.py` ([services/expiry_service.py](../services/expiry_service.py), 327 lines)
- **Responsibility:** Sequential day-by-day FEFO depletion projection across active batches & risk classification.
- **Must-Know Functions:** `evaluate_batch_expiry_risk(session, as_of_date=None, thresholds=DEFAULT_EXPIRY_THRESHOLDS, forecast_cache=None, forecast_horizon_days=30) -> pd.DataFrame`, `summarize_expiry_by_medicine(risk_df)`, `summarize_expiry_by_category(risk_df)`.
- **Callers:** `pages/5_Expiry_Risk.py`, `analytics_service.py`, `pages/7_Data_Management.py`, `notebooks/05_expiry_risk_analysis.ipynb`.

### G. `services/reorder_service.py` ([services/reorder_service.py](../services/reorder_service.py), 163 lines)
- **Responsibility:** Lead-time demand, safety stock, Reorder Point, stockout date prediction, and advisory alert classification.
- **Must-Know Function:** `evaluate_replenishment_alerts(session, as_of_date=None, safety_stock_days=7, lead_time_override=None, use_minimum_stock_floor=True, excess_stock_days_threshold=90, forecast_cache=None) -> pd.DataFrame`.
- **Callers:** `pages/6_Stock_Alerts.py`, `analytics_service.py`, `pages/7_Data_Management.py`.

### H. `services/etl_service.py` ([services/etl_service.py](../services/etl_service.py), 842 lines)
- **Responsibility:** Multi-schema CSV/Excel parsing, normalization, validation, error reporting, and DB loading.
- **Key Symbols:** `TEMPLATE_SCHEMAS`, `ETLResult`, `standardize_dataframe_columns()`, `read_tabular_file()`, `_parse_strict_date()`, `_parse_numeric()`, `validate_and_transform()`, `commit_etl_result()`, `get_template_bytes()`, `generate_all_template_files()`.
- **Callers:** `pages/7_Data_Management.py`, `utils/ui_helpers.py`, `notebooks/02_data_preprocessing_and_etl.ipynb`.

### I. `services/demo_data_service.py` ([services/demo_data_service.py](../services/demo_data_service.py), 544 lines) & `services/export_service.py` ([services/export_service.py](../services/export_service.py), 68 lines)
- **`demo_data_service.py`:** `seed_synthetic_demo_data(session, reference_date=None, seed=42, export_csvs=True)` seeds 15 diverse SKUs (high steady, growing, weekly cyclic, seasonal, slow moving, near-expiry, already expired, insufficient 6-day history) only when DB is empty (`database_is_empty()`), using Poisson simulation (`_simulate_daily_quantity()`), and writes snapshots via `export_demo_csv_snapshot()`.
- **`export_service.py`:** `dataframe_to_csv_bytes()`, `dataframe_to_excel_bytes()` (appending a `Metadata` sheet declaring provenance + medical/auto-order disclaimer), `get_latest_data_quality_report()`.

---

## 3. Notebooks (`notebooks/`) & Test Modules (`tests/`)

| Location | Contents | Purpose | Execution State (Honest Status) |
| :--- | :--- | :--- | :--- |
| [notebooks/01_data_generation_and_collection.ipynb](../notebooks/01_data_generation_and_collection.ipynb) | 3 code cells | Runs `init_db()`, template generation, demo inspect | Unexecuted cached outputs (`with_outputs=0`) |
| [notebooks/02_data_preprocessing_and_etl.ipynb](../notebooks/02_data_preprocessing_and_etl.ipynb) | 2 code cells | Runs messy batch CSV sample through `validate_and_transform()` | Unexecuted (`with_outputs=0`) |
| [notebooks/03_exploratory_data_analysis.ipynb](../notebooks/03_exploratory_data_analysis.ipynb) | 3 code cells | Computes EDA summaries & renders Seaborn plots | Source in repo (`with_outputs=0`); `eda_sales_overview.png` saved |
| [notebooks/04_demand_forecasting.ipynb](../notebooks/04_demand_forecasting.ipynb) | 2 code cells | Benchmarks `MED-001` vs `MED-015` & plots Matplotlib chart | Source in repo (`with_outputs=0`); `demand_forecast_med001.png` saved |
| [notebooks/05_expiry_risk_analysis.ipynb](../notebooks/05_expiry_risk_analysis.ipynb) | 2 code cells | Summarizes category risk & plots exposure chart | Source in repo (`with_outputs=0`); `expiry_exposure_by_category.png` saved |
| [tests/conftest.py](../tests/conftest.py) | Fixtures (`db_session`, `sample_catalog`) | Per-test isolated SQLite DBs inside Pytest `tmp_path` | Executed cleanly by `pytest` |
| [tests/test_*.py](../tests/) | 16 automated tests across 4 files | Verifies CRUD, FEFO, ETL, forecasting, expiry, replenishment, and UI AppTest | Covered in [13_TESTING_AND_EVALUATION.md](./13_TESTING_AND_EVALUATION.md) |

---

## 4. Top 10 Priority Functions to Memorize Before Viva
1. `compute_dashboard_snapshot()` (`analytics_service.py`)
2. `preview_fefo_allocation()` & `record_sale()` (`sales_service.py`)
3. `build_daily_demand_series()` & `generate_medicine_forecast()` (`forecasting_service.py`)
4. `_forecast_ridge_lag_model()` & `_forecast_exponential_smoothing()` (`forecasting_service.py`)
5. `evaluate_batch_expiry_risk()` (`expiry_service.py`)
6. `evaluate_replenishment_alerts()` (`reorder_service.py`)
7. `validate_and_transform()` & `commit_etl_result()` (`etl_service.py`)
8. `adjust_stock()` & `delete_medicine()` (`inventory_service.py`)
9. `get_session()` (`database.py`)
10. `seed_synthetic_demo_data()` (`demo_data_service.py`)
