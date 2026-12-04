# 11. Complete Streamlit Dashboard Walkthrough (All 8 Pages)

MedStock Analytics serves all 8 operational modules from [app.py](../app.py) via `st.navigation(pages)`. Every page initializes via `configure_page()` + `ensure_initialized()` and renders a unified dark-teal header plus a single `SYNTHETIC DEMO DATA` + non-clinical guardrail notice via `render_page_header()` ([utils/ui_helpers.py](../utils/ui_helpers.py)).

---

## Page 1: Dashboard ([pages/1_Dashboard.py](../pages/1_Dashboard.py))
- **Purpose:** Executive overview combining current usable/expired inventory snapshot, historical sales/purchase trends, medicine velocity, batch expiry distribution, quick forecast preview, and actionable alerts.
- **Inputs & Filters (`Dashboard Filters` expander):**
  - `Transaction Date Range` (`st.date_input`, key `dash_date_range`) — slices historical sales/purchases without altering live physical stock snapshot.
  - `Category` (`dash_cats`), `Medicine` (`dash_meds`), `Supplier` (`dash_sups` multiselects).
  - Chart local selectors: `Expiry-Risk Chart Metric` (`dash_exp_metric`: `"Number of Batches"` vs. `"Estimated Unsold Units"`) and `Quick Demand Forecast Snapshot` (`dash_forecast_med`).
- **Database & Service Calls:** `list_medicines_df()`, `list_suppliers_df()`, `get_sales_history_df()`, `compute_dashboard_snapshot()`, `get_monthly_sales_trend()`, `get_daily_sales_trend()`, `get_medicine_sales_summary()`, `get_top_and_slow_moving()`, `get_stock_by_category()`, `get_supplier_purchases_summary()`, `generate_medicine_forecast()`.
- **Displayed Outputs:** 6 dynamic KPI cards in two balanced 3-card rows (`15` Medicines, `1,873` Available / `32` Expired Excluded, `1` Low-Stock, `3` Nearing Expiry, `2` Expired Batches, `2` Potential Stockout Alerts as of `2026-12-04`), 6 interactive Plotly figures, actionable alerts table, and expandable daily aggregate + supplier spend charts (with transparent omission note for geography).
- **Live Mentor Demo Tip:** Point at the 6 KPIs first, then filter `Category = Respiratory` or pick a specific `Supplier` to prove *every* KPI card, chart, and table updates dynamically!

---

## Page 2: Inventory Management ([pages/2_Inventory.py](../pages/2_Inventory.py))
- **Purpose:** Full catalog CRUD (medicines & suppliers), batch-level inventory browsing, manual opening batch creation, audited stock adjustments, and movement audit log export.
- **Important UI Components (4 Tabs):**
  1. **`Batch-Level Stock`:** Search input (`inv_search`), Category (`inv_cat`), Supplier (`inv_sup`), Batch Status (`All`, `Active`, `Approaching Expiry`, `Expired`, `Depleted`), `Include Depleted` checkbox (`inv_zero`), 4 summary metrics, DataFrame, CSV/Excel export.
  2. **`Medicines Catalog (Add / Edit / Delete)`:** `add_medicine_form` (`clear_on_submit=True`), `edit_medicine_form`, safe deletion checkbox (`confirm_del_med`) + button (`delete_medicine()`).
  3. **`Suppliers & Add Batch`:** `add_supplier_form` + supplier directory + `add_batch_form` enforcing `expiry_date > purchase_date` and `quantity_on_hand <= quantity_received`.
  4. **`Stock Adjustments & Audit Log`:** `adjust_stock_form` (`ADJUSTMENT_OUT`, `ADJUSTMENT_IN`, `EXPIRED_WRITE_OFF`, mandatory `reason` field) + recent 250 `stock_movements` exportable ledger.
- **Database & Service Calls:** `add_medicine()`, `update_medicine()`, `delete_medicine()`, `add_supplier()`, `add_batch()`, `adjust_stock()`, `get_batch_inventory_df()`, `get_stock_movements_df()`.
- **Expected Result & Mentor Demo:** Try deleting a referenced medicine to prove `BusinessRuleError` blocks orphan deletions cleanly; open Tab 4 and demonstrate attempting `ADJUSTMENT_OUT` exceeding batch stock to show `"Negative stock prevented"`, or write off `MED-013-EXP-OLD` *(resetting or keeping test minimal)*.

---

## Page 3: Sales and Purchases ([pages/3_Sales_and_Purchases.py](../pages/3_Sales_and_Purchases.py))
- **Purpose:** POS-style multi-line sales billing using real-time-previewed FEFO batch allocation, supplier purchase receipt creation, and filterable sales/purchase history.
- **Important UI Components (4 Tabs):**
  1. **`Record Sale (FEFO)`:** Sale Date picker, optional Invoice #, Medicine selector showing live usable stock, Qty & Selling Price inputs, **live FEFO Batch Allocation Preview table**, **`Add Item to Invoice`** / **`Clear Invoice Cart`** buttons (`st.session_state["sale_cart"]`), Invoice Total metric, and **`Confirm & Record Sale (Deduct FEFO Stock)`**.
  2. **`Record Purchase`:** `record_purchase_form` (Supplier, Medicine, Purchase Date, Expiry Date, Batch #, Qty, Unit Cost, Reference).
  3. **`Sales History`:** Date range + Medicine filters, KPI metrics (Unique Invoices, Units Sold, Revenue), Plotly histogram (`Sales Line Quantity Distribution`), table + CSV/Excel export.
  4. **`Purchase History`:** Supplier multiselect, 3 metrics, Plotly bar chart (`Supplier-Wise Total Units Purchased & Spend`), table + export.
- **Database & Service Calls:** `preview_fefo_allocation()`, `record_sale()`, `record_purchase()`, `get_sales_history_df()`, `get_purchases_history_df()`, `get_supplier_purchases_summary()`.
- **Mentor Demo Tip:** Select **`Paracetamol 500mg (MED-001)`** (`320` usable across `CURRENT-A: 140` + `CURRENT-B: 180`), type `Quantity Sold = 160` — **without clicking confirm**, show your mentor the live preview automatically splitting **`140` from `CURRENT-A` (earlier expiry) + `20` from `CURRENT-B` (later expiry)**! Then select `Povidone Iodine` (`82` usable, `18` expired) and request `90` to show `InsufficientStockError` explicitly stating `"18 expired unit(s) were excluded by safety policy."`

---

## Page 4: Demand Forecasting ([pages/4_Demand_Forecasting.py](../pages/4_Demand_Forecasting.py))
- **Purpose:** Medicine-wise chronological backtesting comparing 3 candidate models, forward horizon visualization with 95% confidence bands, and catalog-wide forecast summary.
- **Inputs & Controls:** Medicine dropdown, Forecast Horizon (`7`, `14`, `30` days).
- **Database & Service Calls:** `generate_medicine_forecast()`, `forecast_all_medicines_summary()`.
- **Displayed Outputs:**
  - 5 KPI cards: `Data Sufficiency`, `Selected Model`, `Holdout MAE`, `Holdout RMSE`, `Forecast Daily Avg`.
  - Limitation & uncertainty callouts (`st.warning` for insufficient history, `st.info` otherwise).
  - Unified Plotly chart displaying observed sales (`connectgaps=False`), open amber diamonds at `Reporting Gap (Interpolated for Model)`, dotted backtest lines, forward forecast curve, and shaded `95% Prediction Interval`.
  - Side-by-side **Chronological Model Comparison** table (`Model`, `Eligible`, `Holdout MAE`, `Holdout RMSE`, `Notes`) & **Next N-Day Forecast Values** table + exports.
  - Bottom **Catalog-Wide Forecast Summary (All Medicines)** table + exports.
- **Mentor Demo Tip:** First open **`Paracetamol 500mg (MED-001)`** to show gap markers, 3 competing model scores (`Exponential Smoothing` wins at `RMSE=1.684`), and widening 95% band. Then switch immediately to **`Calcium + D3 Tablets (MED-015)`** to prove honest engineering: it displays `"Insufficient historical data"`, `MAE/RMSE = N/A`, and falls back safely instead of faking accuracy!

---

## Page 5: Expiry Risk Analysis ([pages/5_Expiry_Risk.py](../pages/5_Expiry_Risk.py))
- **Purpose:** Simulate sequential FEFO consumption across physical batches and identify expired, high-risk, and medium-risk wastage exposure in units and Rupees (`₹`).
- **Inputs & Thresholds (`Configure Expiry Policy & Risk Thresholds`):** `Approaching Expiry Window` (`90d`), `Dispensing Cutoff Buffer Before Expiry` (`0d`), `High Risk Unsold %` (`50%`) & `Days` (`30d`), `Medium Risk Unsold %` (`15%`) & `Days` (`60d`). Bottom filters: `Risk Classification` multiselect, `Only Batches Approaching Expiry`, `Category`.
- **Database & Service Calls:** `evaluate_batch_expiry_risk()`, `summarize_expiry_by_medicine()`, `summarize_expiry_by_category()`.
- **Displayed Outputs:** 5 KPI cards (`Expired Batches`, `High Risk Batches`, `Medium Risk Batches`, `Approaching Expiry`, `Est. Quantity at Risk` + value at risk), `Expiry Exposure by Medicine` bar chart, stacked `Expiry Exposure by Therapeutic Category` chart, detailed **Batch-Level Expiry-Risk Register** with `flag_reason`, and CSV/Excel exports.
- **Mentor Demo Tip:** Highlight **`Hydrocortisone Cream 1% (MED-012)`** (`95` tubes expiring in 28d @ `0.44/day` -> `82.69` projected unsold = `87% High Risk`, `₹2,976.84` at risk) and increase **`Dispensing Cutoff Buffer`** from `0` to `30` days to show batches dynamically shift into higher risk live!

---

## Page 6: Stock Alerts and Replenishment ([pages/6_Stock_Alerts.py](../pages/6_Stock_Alerts.py))
- **Purpose:** Surface Critical Low Stock, Potential Stockout, and Excess Stock medicines alongside indicative reorder quantities under explicit human-approval guardrails.
- **Inputs & Parameters:** Amber advisory guardrail banner -> `Configure Lead Time & Safety Stock Assumptions`: `Safety Stock Buffer` (`7d`), `Enforce Medicine Min Stock Floor` (`True`), optional `Override Supplier Lead Time`, `Excess Stock Threshold` (`90d`), chart focus toggle (`Focus Chart on Actionable / Excess Medicines Only`), `Filter Alert Category` multiselect.
- **Database & Service Calls:** `evaluate_replenishment_alerts()`.
- **Displayed Outputs:** 4 KPI cards (`Critical Low Stock`, `Potential Stockout`, `Excess Stock`, `Normal Stock`), grouped Plotly bar chart comparing `Usable Non-Expired Stock` vs. `Reorder Point`, full **Replenishment & Alert Details** table (`potential_stockout_date`, `expired_inventory_excluded`, `suggested_replenishment_qty`, `alert_reason`), and CSV/Excel exports.
- **Mentor Demo Tip:** Point directly to **`MED-010 (Oral Rehydration Salts)`** (`Critical Low Stock`: `22` usable vs `ROP=68.84`, suggested `46.84`), **`MED-011 (Salbutamol Inhaler)`** (`Potential Stockout`: `34` vs `ROP=40.90`), and **`MED-013`** showing `18` expired units excluded!

---

## Page 7: Data Import and Export ([pages/7_Data_Management.py](../pages/7_Data_Management.py))
- **Purpose:** Self-service CSV/Excel ETL validation & commit, standardized downloadable templates, centralized export hub for 7 system reports, and non-destructive demo provenance inspection.
- **Important UI Components (4 Tabs):**
  1. **`Import CSV / Excel`:** Dataset selector (`Medicine Master`, `Supplier Master`, `Batch Inventory`, `Historical Sales`, `Purchases`), `sales_deduct_inventory` checkbox (for sales), `st.file_uploader`, Total/Accepted/Rejected counters, rejection table + downloadable Data-Quality report, accepted preview + **`Commit Accepted Rows`** button.
  2. **`Download Templates`:** Interactive previews and CSV/Excel template downloads for all 5 datasets (`templates/*.csv|xlsx`).
  3. **`Export Application Reports`:** Expandable previews + CSV/Excel buttons (multi-sheet `.xlsx` with `Metadata` provenance tab) for 7 core reports (Inventory, Sales Summary, Purchases, Forecasts, Expiry Risk, Low Stock, Latest Data-Quality log).
  4. **`Demo Dataset Status`:** Live row provenance table separating `SYNTHETIC DEMO DATA` counts vs. `User-Entered / Imported` rows + snapshot export to `data/demo/`.
- **Mentor Demo Tip:** Download or point out the 5 templates, explain the non-destructive preservation (`data/raw/`, `data/processed/`, `reports/`), and inspect the provenance table in Tab 4 (`15 / 3 / 52 / 176 / 52` demo rows).

---

## Page 8: About the Project ([pages/8_Project_Information.py](../pages/8_Project_Information.py))
- **Purpose:** Displays GLA University G411 academic credentials, team roster with live role assignments stored in `reports/team_roles.json`, interactive role editor, and documented formulas/limitations/ethics.
- **Inputs & Components:** Academic Details & Group Members cards, `Team Contributions & Role Allocation` table, expandable **`Edit / Reassign Team Roles`** form (`_load_role_assignments()`, `_save_role_assignments()`), `Core Analytical Methodologies`, and `System Guardrails & Limitations`.
- **Mentor Demo Tip:** Open Page 8 to introduce Supervisor **Mr. Tapan Kant**, Team **Group G411**, each member's assigned role (`Parth Ranjan Gaur — Lead & Main Developer`), and conclude with system ethics & guardrails!
