# 18. Quick Revision Notes (20-Minute Pre-Viva Cheat Sheet)

Review this compact sheet right before presenting to lock in every definition, formula, table name, function signature, metric, and launch command.

---

## 1. 30-Second Elevator Pitch
> **MedStock Analytics** is an end-to-end Python/Streamlit decision-support platform built for small pharmacies (`GLA University, B.Tech CSE, Group G411, Supervisor: Mr. Tapan Kant`). It pairs a normalized 7-table SQLAlchemy database (`SQLite` default, `MySQL` portable via `DATABASE_URL`) and strict CSV/Excel ETL validation with **FEFO stock control**, **chronological multi-model demand forecasting**, **sequential expiry-risk simulation**, and **indicative lead-time replenishment alerts** — strictly non-clinical and human-approved.

---

## 2. Key Technical Definitions (1-Line Memory Hooks)
- **ETL:** **Extract** raw CSV/Excel (`dtype=str`), **Transform** headers/types/duplicates/FKs row-by-row, **Load** clean rows while archiving raw + rejection logs.
- **FEFO vs. FIFO:** **FIFO** dispenses oldest purchase date; **FEFO** dispenses **earliest usable `expiry_date` (`> ref_date`) first** (`order_by(expiry_date, purchase_date, batch_id)`).
- **Reporting Gap vs. Zero Sale:** Zero store-wide sales on day $t$ = **Reporting Gap (`NaN` -> interpolated)**; other meds sold = **True `0.0` demand**.
- **Data Leakage:** Accidentally letting future dates influence training/features; prevented via strict **chronological slicing** & **recursive multi-step Ridge inference**.
- **Stockout:** Usable non-expired inventory hits `0` while patient demand continues.
- **Safety Stock & Reorder Point:** Buffer stock protecting against supplier wait-time variability; **ROP** is the stock level triggering purchase review.

---

## 3. Essential Formulas (`MedStock Exact Implementations`)

| Metric | Formula | File |
| :--- | :--- | :--- |
| **Inventory Turnover** | $\frac{\text{Total Units Sold}}{\text{Current Usable Stock}}$ *(computed ONLY if `active_days >= 14` & `usable > 0`)* | `analytics_service.py` |
| **Daily Forecast Models** | MA(7): mean of last 7d; HW/SES: Holt-Winters damped additive (`m=7`); Ridge(`alpha=5`): `[idx, sin_dow, cos_dow, lag_1, lag_7, roll_7, roll_14]` | `forecasting_service.py` |
| **MAE & RMSE** | $\text{MAE}=\frac{1}{k}\sum\|y-\hat{y}\|,\quad \text{RMSE}=\sqrt{\frac{1}{k}\sum(y-\hat{y})^2}$ | `forecasting_service.py` |
| **95% Prediction Band** | $\sigma_{\text{int}}=\max(\sigma, 0.85\cdot\text{RMSE}, 0.1),\; \text{scale}=1+0.18(\sqrt{h}-1),\; \hat{y}\pm 1.96\,\sigma_{\text{int}}\,\text{scale}$ *(clipped $\ge 0$)* | `forecasting_service.py` |
| **Expiry Unsold %** | $\frac{\text{Estimated Unsold Qty}}{\text{Quantity Available}}\times 100$ *(via daily FEFO loop stopping at `days_rem - buffer`)* | `expiry_service.py` |
| **Lead Time Demand** | $\text{Forecast Daily Demand} \times \text{Lead Time Days}$ | `reorder_service.py` |
| **Safety Stock** | $\max(\text{Safety Stock Days} \times \text{Forecast Daily Demand},\; \text{Min Stock Level})$ *(default `7` days + floor)* | `reorder_service.py` |
| **Reorder Point (ROP)** | $\text{Lead Time Demand} + \text{Safety Stock}$ | `reorder_service.py` |
| **Suggested Reorder Qty** | $\max(0,\; \text{Reorder Point} - \text{Usable Non-Expired Inventory})$ | `reorder_service.py` |

---

## 4. Python Stack (`requirements.txt` — 11 Packages)
`streamlit`, `pandas`, `numpy`, `scikit-learn` (`Ridge`, `mean_absolute_error`, `root_mean_squared_error`), `statsmodels` (`ExponentialSmoothing`, `SimpleExpSmoothing`), `plotly`, `matplotlib`, `seaborn`, `sqlalchemy`, `openpyxl`, `pytest`. *(Zero GPU, zero paid APIs.)*

---

## 5. All 7 Database Tables (`models/database_models.py`)
1. `medicines` (`medicine_code` UK, `minimum_stock_level >= 0`, `default_lead_time_days >= 0`)
2. `suppliers` (`supplier_name` UK, `lead_time_days >= 0`)
3. `batches` (`UNIQUE(medicine_id, batch_number)`, `quantity_received > 0`, `quantity_on_hand >= 0`, `expiry_date > purchase_date`)
4. `sales` (`invoice_number` UK, `sale_date`)
5. `sale_items` (`CASCADE` from `sales`; `RESTRICT` from `medicines`/`batches`; `allocated_batch_id` nullable for historical-only ETL)
6. `purchases` (links `supplier_id`, `medicine_id`, `batch_id`, `cost >= 0`)
7. `stock_movements` (`CHECK (quantity != 0)`, immutable signed ledger: `PURCHASE`, `SALE`, `OPENING_STOCK`, `ADJUSTMENT_IN`, `ADJUSTMENT_OUT`, `EXPIRED_WRITE_OFF`)
- **SQLite FK safeguard:** `PRAGMA foreign_keys=ON` via `@event.listen` in `database.py`.

---

## 6. Key Files, Function Names & Model Thresholds

- **Entry & UI:** `app.py` (`st.navigation`), `utils/ui_helpers.py` (`ensure_initialized`, `render_page_header`, `render_kpi_cards`, `apply_plotly_theme`), `config.py` (`ExpiryThresholds`, `ReplenishmentConfig`, `_resolve_database_url`).
- **Top Service Functions:**
  - `compute_dashboard_snapshot()` (`analytics_service.py` — caches forecast once!)
  - `preview_fefo_allocation()` / `record_sale()` / `record_purchase()` (`sales_service.py`)
  - `add_medicine()` / `delete_medicine()` / `add_batch()` / `adjust_stock()` (`inventory_service.py`)
  - `build_daily_demand_series()` / `generate_medicine_forecast()` (`forecasting_service.py`)
  - `evaluate_batch_expiry_risk()` (`expiry_service.py`)
  - `evaluate_replenishment_alerts()` (`reorder_service.py`)
  - `read_tabular_file()` / `validate_and_transform()` / `commit_etl_result()` (`etl_service.py`)
  - `seed_synthetic_demo_data()` (`demo_data_service.py` — `seed=42`, 15 meds, 3 suppliers, 52 batches, 176 active sales days)
- **Forecast Gates:** Sufficient history requires `observed_days >= 14` & `nonzero_sale_days >= 5` (else `MED-015` fallback `MAE/RMSE=None`); Ridge needs `len(train) >= 30` & positive variance; Holt-Winters needs `len(train) >= 35` & positive variance. Winner chosen by `min(rmse, mae)`.

---

## 7. Real Demo Snapshots to Cite (`as_of_date = 2026-12-04`)
- **KPIs:** `15` Medicines | `1,873` Usable (`32` Expired excluded) | `1` Critical Low Stock | `3` Nearing Expiry (`<=90d`) | `2` Expired Batches | `2` Potential Stockout Alerts.
- **Fast vs. Slow:** Fast: `Paracetamol 500mg (1,315 sold, 7.31/d)`, `ORS (1,111 sold)`. Slow: `Hydrocortisone Cream (100 sold, 0.56/d, turnover 0.74)`.
- **Forecast Models:** `Holt-Winters` wins `MED-001 (RMSE 1.684)`; `Ridge` wins `MED-005, MED-012 (RMSE 0.615)`; `MA(7)` wins `MED-011`; `Insufficient` on `MED-015`.
- **Top Alerts:** `MED-010 ORS` **Critical Low Stock** (`22` usable vs `ROP=68.84`, reorder `46.84`), `MED-011 Salbutamol` **Potential Stockout** (`34` vs `ROP=40.90`, reorder `6.90`), `MED-012 SLOW-EXP` **High Expiry Risk** (`95` tubes, `28d` left -> `82.69` unsold = `87%`).

---

## 8. Test Suite Summary (`pytest -v` -> `16 passed in 31.22s`)
1. `test_inventory.py` (`8`): Duplicate rejection, referenced safe-delete block, FEFO batch split (`BATCH-EARLIER` before `BATCH-LATER`), expired-stock sales block, negative-stock adjustment guard, CSV duplicate/negative rejection, batch expiry/FK validation, Excel historical-only import (`sales_deduct_inventory=False`).
2. `test_forecasting.py` (`2`): `<14d` fallback (`mae/rmse=None`), gap vs active-zero differentiation & chronological separation.
3. `test_expiry.py` (`2`): Sequential 3-batch FEFO simulation without double-counting (`0, 20, 35` unsold), expired & `policy_buffer_days` cutoffs.
4. `test_replenishment.py` (`4`): ROP calculation excluding expired stock (`TST-001`), idempotent demo seed & `.xlsx Metadata` sheet check, dynamic supplier/category KPI filter propagation, headless `AppTest` verification of `app.py` + all 8 pages.

---

## 9. Top 5 Common Mentor Questions (Instant Answers)
1. **Why FEFO instead of FIFO?** Pharmacy receipt date can differ from manufacturing expiry date; selling earliest expiry first directly reduces drug wastage.
2. **Why exclude `18` expired units from `MED-013` alerts & sales?** Counting unsafe expired units creates false stock confidence and fails legal/safety compliance.
3. **Why not LSTM or Prophet?** With `~180` daily points (or `6` on `MED-015`), lightweight statistical + regularized lag models train in milliseconds without overfitting or GPU overhead.
4. **How do you prevent double-counting in expiry simulation?** A single nested daily loop allocates `day_demand` chronologically to FEFO Rank #1 before touching Rank #2.
5. **Can we deploy on MySQL or PostgreSQL?** Yes — SQLAlchemy ORM supports changing `DATABASE_URL` in `.env` (`pool_pre_ping=True` included for MySQL; `pymysql`/`psycopg2-binary` driver needed).

---

## 10. Exact Windows PowerShell Launch Commands
```powershell
cd "c:\Users\parthranjan\OneDrive\Desktop\major project\MedStock_Analytics"
.\.venv\Scripts\Activate.ps1
pytest -v
streamlit run app.py
```
