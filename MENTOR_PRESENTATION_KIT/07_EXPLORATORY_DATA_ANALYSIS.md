# 07. Exploratory Data Analysis (EDA) & Verified Metrics

Exploratory Data Analysis in MedStock Analytics summarizes historical sales, stock levels, turnover efficiency, expiry exposure, and supplier spend. All dashboard computations live inside [services/analytics_service.py](../services/analytics_service.py) (397 lines) and power [pages/1_Dashboard.py](../pages/1_Dashboard.py), while [notebooks/03_exploratory_data_analysis.ipynb](../notebooks/03_exploratory_data_analysis.ipynb) reproduces static Matplotlib/Seaborn figures saved in `visualizations/eda_sales_overview.png`.

> **Academic Honesty Note:** All numbers in this guide come directly from querying the project's seeded `SYNTHETIC DEMO DATA` SQLite database (`medstock_analytics.db`, `as_of_date = 2026-12-04`, seed `42`). They demonstrate analytical behavior and must never be presented as real clinical pharmacy sales. Also note that [notebooks/03_exploratory_data_analysis.ipynb](../notebooks/03_exploratory_data_analysis.ipynb) contains unexecuted source cells (`outputs=[]`), whereas the rendered static chart [visualizations/eda_sales_overview.png](../visualizations/eda_sales_overview.png) is saved in the repo.

---

## 1. Snapshot Orchestration & Multi-Filter Logic (`compute_dashboard_snapshot`)

`compute_dashboard_snapshot()` (`services/analytics_service.py`, lines 25–221) takes optional filters (`start_date`, `end_date`, `medicine_ids`, `categories`, `supplier_ids`) and computes:
1. Filtered catalog (`f_meds`), batches (`f_batches`), stock summary (`f_stock`), historical sales (`f_sales`), purchases (`purchases_df`), forecasts, expiry risk, and alerts.
2. **Supplier-Aware Recalculation (lines 106–156):** If a user filters by specific supplier(s), `compute_dashboard_snapshot()` does *not* simply look at catalog medicine totals — it **rebuilds `f_stock` strictly from that supplier's batches** and filters `f_sales` using `allocated_batch_id` belonging to those batches. Every single KPI card, chart, and table reacts consistently!
3. **The 6 Core Snapshot KPIs (Verified Demo Totals as of `2026-12-04`):**

| KPI Card | Exact Definition (`analytics_service.py` lines 168–198) | Verified Demo Value |
| :--- | :--- | :---: |
| **Total Medicines** | `len(f_meds)` matching active filters | **`15`** |
| **Total Available Stock** | `SUM(usable_stock)` (`quantity_on_hand > 0` & `days_remaining > 0`), with expired excluded (`total_expired_stock`) | **`1,873`** usable (`32` expired excluded) |
| **Low-Stock Medicines** | Count of alerts with `alert_category == "Critical Low Stock"` | **`1`** (`MED-010`) |
| **Batches Nearing Expiry** | Count with `is_approaching_expiry == True` (`0 < days_remaining <= 90`) | **`3`** |
| **Expired Batches** | Count with `risk_classification == "Expired"` (`days_remaining <= 0`) | **`2`** |
| **Potential Stockout Alerts** | Count in `["Critical Low Stock", "Potential Stockout"]` | **`2`** (`MED-010`, `MED-011`) |

---

## 2. Daily & Monthly Sales Trend Analysis

### Daily Sales (`get_daily_sales_trend()`, lines 224–237)
Groups sales lines by `sale_date`:
$$\text{Daily Units} = \sum \text{quantity\_sold}, \quad \text{Daily Revenue} = \sum (\text{quantity\_sold} \times \text{selling\_price}), \quad \text{Invoices} = \text{COUNT DISTINCT}(\text{invoice\_number})$$

- **Verified Demo Daily Stats (`2026-06-07` to `2026-12-03`):**
  - `176` active sales days (4 deliberate reporting-gap days omitted over the 180-day span).
  - Total volume: **`9,335.0` units** sold across all SKUs; Total revenue: **`₹448,629.00`**.
  - Daily aggregate mean: **`53.04` units/day** (min `29.0`, max `81.0`).

### Monthly Sales Trend (`get_monthly_sales_trend()`, lines 240–255)
Converts `sale_date` to `YYYY-MM` periods (`dt.to_period("M")`) plotted as a dual-axis bar + line chart on Page 1:

| Month | Units Sold | Revenue (`₹`) | Unique Invoices | Notes |
| :---: | :---: | :---: | :---: | :--- |
| `2026-06` | `1,211.0` | `₹55,014.00` | `24` | Starts Jun 7 (partial month) |
| `2026-07` | `1,682.0` | `₹81,027.00` | `30` | 1 closed/gap day |
| `2026-08` | `1,548.0` | `₹72,061.00` | `30` | 1 closed/gap day |
| `2026-09` | `1,495.0` | `₹74,375.00` | `29` | 1 closed/gap day |
| `2026-10` | `1,596.0` | `₹80,064.00` | `30` | 1 closed/gap day |
| `2026-11` | `1,646.0` | `₹77,728.00` | `30` | Full operational month |
| `2026-12` | `157.0` | `₹8,360.00` | `3` | Partial month (Dec 1–3 only) |

---

## 3. Medicine Velocity, Fast vs. Slow Movers & Inventory Turnover

Implemented in `get_medicine_sales_summary()` (lines 258–325) and `get_top_and_slow_moving()` (lines 328–341):
- **Span & Average Daily Demand:**
  $$\text{span\_days} = \max\bigl(1,\; (\text{end\_date} - \text{start\_date}).\text{days} + 1\bigr), \qquad \text{Avg Daily Demand} = \frac{\text{Total Units Sold}}{\text{span\_days}}$$
- **Inventory Turnover Guardrail (lines 309–322):**
  - **Computed** only when **`active_sale_days >= 14`** and **`usable_stock > 0`**:
    $$\text{Inventory Turnover} = \frac{\text{Total Units Sold}}{\text{Current Usable Stock}}$$
  - Otherwise returns `None` (`NaN`) with an explicit status (`"Insufficient sales span (<14 active days)"` or `"Zero current usable stock"`) instead of misleading division-by-zero or noisy short-span ratios!

### Complete Verified Medicine Summary (`as_of_date = 2026-12-04`)

| Code | Medicine | Units Sold | Revenue (`₹`) | Active Days | Avg/Day | Usable Stock | Expired Stock | Turnover |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `MED-001` | Paracetamol 500mg *(Fastest)* | `1,315` | `28,930` | `176` | `7.31` | `320` | `0` | `4.11` |
| `MED-010` | Oral Rehydration Salts | `1,111` | `19,998` | `175` | `6.17` | `22` | `0` | `50.50` *(high turnover -> stockout risk!)* |
| `MED-003` | Metformin 500mg | `1,083` | `30,324` | `173` | `6.02` | `260` | `0` | `4.17` |
| `MED-007` | Omeprazole 20mg | `792` | `26,928` | `170` | `4.40` | `110` | `0` | `7.20` |
| `MED-004` | Amlodipine 5mg | `788` | `19,700` | `174` | `4.38` | `95` | `0` | `8.29` |
| `MED-005` | Azithromycin 500mg | `758` | `62,156` | `173` | `4.21` | `90` | `0` | `8.42` |
| `MED-002` | Amoxicillin 500mg | `727` | `47,255` | `174` | `4.04` | `180` | `0` | `4.04` |
| `MED-008` | Cough Relief Syrup 100ml | `689` | `52,364` | `166` | `3.83` | `250` | `0` | `2.76` |
| `MED-006` | Cetirizine 10mg | `686` | `13,034` | `168` | `3.81` | `90` | `0` | `7.62` |
| `MED-011` | Salbutamol Inhaler | `615` | `86,100` | `171` | `3.42` | `34` | `0` | `18.09` |
| `MED-009` | Vitamin C Chewable | `420` | `41,160` | `151` | `2.33` | `85` | `0` | `4.94` |
| `MED-014` | Multivitamin Drops 30ml *(Slow)* | `139` | `9,452` | `99` | `0.77` | `45` | `14` | `3.09` |
| `MED-012` | Hydrocortisone Cream 1% *(Slow)* | `100` | `5,500` | `76` | `0.56` | `135` | `0` | `0.74` *(excess & high expiry risk)* |
| `MED-013` | Povidone Iodine Solution *(Slow)* | `96` | `4,800` | `73` | `0.53` | `82` | `18` | `1.17` |
| `MED-015` | Calcium + D3 Tablets *(New SKU)* | `16` | `928` | `6` | `0.09` | `75` | `0` | `N/A` (`<14 active days`) |

- **Top-7 (`top_df`) vs. Slow-7 (`slow_df`):** Page 1 plots horizontal bars sorted descending by `total_units_sold` for Fast Movers and ascending by `avg_daily_demand` (tie-broken by highest `usable_stock`) for Slow Movers (`Hydrocortisone Cream`, `Povidone Iodine`, `Calcium + D3`, `Multivitamin Drops`, etc.).

---

## 4. Stock by Category & Expiry Exposure Snapshot

`get_stock_by_category()` (`analytics_service.py`, lines 344–360) separates usable stock from expired stock inside stacked bar charts on Page 1 (`barmode="stack"`):

| Category | Usable Stock | Expired Stock | Usable Value (`₹`) | SKUs |
| :--- | :---: | :---: | :---: | :---: |
| Analgesics | `320` | `0` | `4,480` | `1` |
| Respiratory | `284` | `0` | `15,230` | `2` |
| Antibiotics | `270` | `0` | `12,510` | `2` |
| Antidiabetics | `260` | `0` | `4,680` | `1` |
| Vitamins & Supplements | `205` | **`14`** | `10,355` | `3` |
| Dermatology | `135` | `0` | `4,860` | `1` |
| Gastrointestinal | `132` | `0` | `2,662` | `2` |
| Antihypertensives | `95` | `0` | `1,520` | `1` |
| Antihistamines | `90` | `0` | `1,080` | `1` |
| Antiseptics | `82` | **`18`** | `2,624` | `1` |

- Across Page 1 Chart E (`Batch Expiry-Risk Distribution`), the 23 batches with stock on hand as of `2026-12-04` break down into **`2` Expired**, **`1` High Risk**, **`2` Medium Risk**, and **`18` Low Risk** (totalling **`201.34` projected unsold units** worth **`₹8,031.24`**).

---

## 5. Supplier Analysis (`get_supplier_purchases_summary`, lines 363–384)

Groups historical `purchases` by `(supplier_name, lead_time_days)`:

| Supplier | Lead Time | Purchases | Units Purchased | Total Spend (`₹`) |
| :--- | :---: | :---: | :---: | :---: |
| Apex Healthcare Supply | `7 days` | `21` | `4,300` | `₹139,744.00` |
| Surya Generic Wholesalers | `10 days` | `14` | `1,587` | `₹111,652.00` |
| MedLine Pharma Distributors | `4 days` | `17` | `5,353` | `₹102,603.00` |

> **Why Geography / Rural Charts Are Excluded:** Notice line 545 of `pages/1_Dashboard.py`: the schema contains zero clinic region or branch fields, so MedStock explicitly omits geographical claims instead of fabricating regional charts.

---

## 6. What to Say to Your Mentor
> *"Our EDA module in `services/analytics_service.py` derives all six snapshot KPIs directly from database queries — clearly isolating usable vs. expired stock, monthly/daily demand trajectories, fast vs. slow velocity, gated inventory turnover (requiring >=14 active sales days), category stock exposure, and supplier procurement spend, all interactive across date, category, medicine, and supplier filters."*
