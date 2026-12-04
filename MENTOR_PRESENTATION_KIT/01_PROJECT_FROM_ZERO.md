# 01. Understanding the Project From Absolute Zero

If you understand basic Python (`if/else`, loops, functions, dictionaries) and want to explain every single concept behind **MedStock Analytics** confidently to your mentor, start here. Each concept below follows a structured 5-part learning method:
1. **Simple Definition**
2. **Why We Use It**
3. **Real-World Example**
4. **How It Is Implemented in MedStock Analytics**
5. **What to Say to Your Mentor**

---

## Concept 1: What Problem Are We Solving?
- **Simple Definition:** Small pharmacies and local clinics track medicines using paper registers, plain Excel sheets, or basic billing software that only prints customer receipts. They know what they sold today, but lack visibility into upcoming shortages, slow-moving capital, or batches nearing expiration.
- **Why We Solve It:** Manual tracking makes it nearly impossible to calculate multi-batch expiry risks, supplier lead-time buffer needs, or time-series demand trends across hundreds of SKUs.
- **Real-World Example:** Suppose a clinic has 200 bottles of cough syrup on the shelf, sees "200 in stock" on a spreadsheet, and forgets to reorder. Unknown to them, 180 bottles expired last week and only 20 are usable — or 190 bottles will expire before normal customer demand finishes them.
- **In MedStock Analytics:** The system combines a normalized batch database (`models/database_models.py`), FEFO dispensing (`services/sales_service.py`), time-series forecasting (`services/forecasting_service.py`), sequential expiry simulation (`services/expiry_service.py`), and alert rules (`services/reorder_service.py`) into one decision-support dashboard (`app.py`).
- **Say to Your Mentor:** *"Small pharmacies usually record billing without batch-level expiry tracking or lead-time forecasting. MedStock Analytics bridges that gap by turning historical sales, purchase logs, supplier lead times, and batch expiry dates into actionable stock and expiry insights."*

---

## Concept 2: Why Does Medicine Inventory Management Matter?
- **Simple Definition:** Medicine inventory management is the discipline of keeping the right quantity of safe, non-expired medicines available when patients arrive — without tying up excess money in slow-moving stock that expires on the shelf.
- **Why We Use It:** Unlike shoes or stationery, expired medicines are **unsafe and illegal to sell**, creating a 100% financial write-off. Conversely, running out of essential antibiotics or chronic medicines breaks continuity of care.
- **Real-World Example:** A pharmacy keeps 18 expired bottles of *Povidone Iodine* (`MED-013`) in the back cabinet alongside fresh stock. Counting expired items as usable stock causes false confidence and premature stockouts.
- **In MedStock Analytics:** Every stock summary (`get_medicine_stock_summary_df()` in `services/inventory_service.py`), sale (`preview_fefo_allocation()`), and reorder alert (`evaluate_replenishment_alerts()`) **strictly separates `usable_stock` from `expired_stock`**.
- **Say to Your Mentor:** *"Medicine inventory requires balancing two opposite risks: understocking causes shortages, while overstocking causes expiry wastage. MedStock solves both by enforcing non-expired batch accounting and predictive alerts."*

---

## Concept 3: What Is Data Analytics?
- **Simple Definition:** Data analytics is the process of collecting raw transaction records, cleaning them, aggregating patterns, and turning them into clear numbers, charts, and recommendations for human decisions.
- **Why We Use It:** Thousands of individual invoice lines cannot be understood by reading a raw table; aggregation reveals revenue trends, top movers, slow movers, and supplier dependency.
- **Real-World Example:** Instead of reading 2,135 individual sales lines, analytics answers in one second: *"Paracetamol 500mg averages 7.31 units/day while Hydrocortisone Cream averages 0.56 units/day."*
- **In MedStock Analytics:** Implemented inside `services/analytics_service.py` (computing 6 snapshot KPIs, monthly/daily trends, top-selling vs. slow-moving SKUs, category stock, inventory turnover, and supplier spend) and visualized via Plotly on `pages/1_Dashboard.py`.
- **Say to Your Mentor:** *"Data analytics in MedStock transforms raw historical invoices and batch purchases into descriptive KPIs, trend charts, and decision-support alerts without altering clinical practice."*

---

## Concept 4: What Is Data Engineering?
- **Simple Definition:** Data engineering builds the reliable plumbing (schemas, ingestion pipelines, validation checks, and storage separation) that collects raw data, enforces rules, and prepares clean datasets for analytics and machine learning.
- **Why We Use It:** Analytics and ML fail if dates are strings like `"bad-date"`, quantities are negative (`-5`), or duplicate invoice rows silently pollute averages ("garbage in, garbage out").
- **Real-World Example:** Think of a water filtration plant before drinking water reaches your tap — data engineering is that filtration stage ensuring clean, schema-verified data enters the database.
- **In MedStock Analytics:** Implemented via the 7-table SQLAlchemy schema (`models/database_models.py`) and the reusable validation pipeline (`services/etl_service.py`) which keeps `data/raw/`, `data/processed/`, and `reports/` strictly separated.
- **Say to Your Mentor:** *"Data engineering forms the foundation of MedStock through a normalized 7-table relational schema with SQL CHECK constraints and a non-destructive CSV/Excel ETL pipeline."*

---

## Concept 5: What Is ETL (Extract, Transform, Load)?
- **Simple Definition:** **Extract** reads data from external files (`.csv`, `.xlsx`), **Transform** cleans and validates headers, types, dates, duplicates, and foreign keys, and **Load** commits only valid records safely into the database.
- **Why We Use It:** Pharmacies export files from messy spreadsheets with inconsistent column names (`qty_sold`, `Quantity`, `Med Code`) or typos.
- **Real-World Example:** A pharmacist uploads `monthly_batches.xlsx` containing 10 valid rows and 1 bad row where `expiry_date` is earlier than `purchase_date`. Good ETL accepts the 10 valid rows and gives a clear error report on row 11 instead of crashing or silently dropping it.
- **In MedStock Analytics:** Implemented in `services/etl_service.py` via `read_tabular_file()` -> `standardize_dataframe_columns()` -> `validate_and_transform()` -> `commit_etl_result()`, showcased in `pages/7_Data_Management.py`.
- **Say to Your Mentor:** *"Our ETL pipeline reads raw CSV/Excel files as strings, archives the unmodified source in `data/raw/`, enforces schema, date, numeric, duplicate, and FK rules, logs rejected rows to `reports/`, and loads clean data transactionally."*

---

## Concept 6: What Is Exploratory Data Analysis (EDA)?
- **Simple Definition:** EDA is examining a dataset statistically and visually before building models — looking at distributions, totals, averages, trends over time, seasonality, and anomalies.
- **Why We Use It:** EDA helps us discover fast-moving vs. slow-moving items, peak months, category imbalances, and missing reporting days before trusting any forecast.
- **Real-World Example:** Plotting a medicine's daily sales reveals whether demand is flat, rising steadily, oscillating on weekdays, or nearly stagnant (`0.5/day`).
- **In MedStock Analytics:** Built into `services/analytics_service.py`, `notebooks/03_exploratory_data_analysis.ipynb`, `visualizations/eda_sales_overview.png`, and `pages/1_Dashboard.py` (monthly trend, daily trend, top-7 vs. slow-7, category stock, sales histogram, supplier spend).
- **Say to Your Mentor:** *"We perform EDA through both interactive Plotly charts on Page 1 and reproducible Pandas/Seaborn notebooks to inspect sales velocity, turnover ratios, category exposure, and supplier spend."*

---

## Concept 7: What Is Machine Learning (ML)?
- **Simple Definition:** Machine learning allows computer models to learn quantitative patterns directly from historical data (like weekly cycles or recent trends) so they can predict future values without someone writing hard-coded `if/else` guesses for every medicine.
- **Why We Use It:** A single fixed rule cannot accurately predict 15+ different medicines that behave differently (some grow steadily, some peak on weekends, some stay seasonal).
- **Real-World Example:** Instead of telling software *"Always expect 5 units/day"*, a regression model notices that Mondays average higher sales than Sundays and adjusts predictions automatically from past patterns.
- **In MedStock Analytics:** Implemented in `services/forecasting_service.py` using Scikit-learn `Ridge` regression (with cyclical weekday + lag features) alongside Statsmodels `ExponentialSmoothing` and a 7-day Moving Average baseline.
- **Say to Your Mentor:** *"In MedStock, machine learning is applied specifically to medicine-wise univariate demand forecasting — comparing a Ridge lag-feature model and Statsmodels Exponential Smoothing against a Moving Average baseline on chronological holdout splits."*

---

## Concept 8: What Is Time-Series Forecasting?
- **Simple Definition:** Time-series forecasting predicts future values (`t+1, t+2, ..., t+h`) using observations ordered strictly sequentially in time, where past order matters (`yesterday` affects `today`).
- **Why We Use It:** Medicine demand depends heavily on recency, momentum, and weekly clinic schedules — unlike random independent rows.
- **Real-World Example:** Weather forecasting or predicting daily outpatient medicine demand for the next 7, 14, or 30 days using the last 180 days of sales.
- **In MedStock Analytics:** `build_daily_demand_series()` builds a continuous daily series per medicine, carefully distinguishes true `0` sales from store-closed **reporting gaps**, evaluates models chronologically (no shuffling!), and forecasts `7`, `14`, or `30` days ahead (`pages/4_Demand_Forecasting.py`).
- **Say to Your Mentor:** *"Because sales data is sequential, we preserve chronological order across train/test splits to prevent data leakage and measure true forward prediction error over 7-, 14-, or 30-day horizons."*

---

## Concept 9: What Is Inventory Management?
- **Simple Definition:** Inventory management tracks every SKU's stock inflows (purchases, opening stock, positive adjustments) and outflows (sales, write-offs, negative adjustments) accurately in real ledger records.
- **Why We Use It:** Without double-entry accountability, stock counts drift from physical reality and losses go unexplained.
- **Real-World Example:** Just like a bank statement records every deposit and withdrawal with a timestamp and reason, inventory tracking logs every batch receipt, sale deduction, and damaged write-off.
- **In MedStock Analytics:** Implemented via `inventory_service.py` and `sales_service.py`: every change updates `Batch.quantity_on_hand` atomically inside a SQL transaction and appends an immutable `StockMovement` audit row.
- **Say to Your Mentor:** *"MedStock models inventory at batch granularity, decoupling historical sales tables from mutable batch quantities while recording every inflow and outflow in an immutable `stock_movements` audit log."*

---

## Concept 10: What Is Batch-Level Expiry Tracking?
- **Simple Definition:** Tracking stock not just by total quantity per medicine (`"Paracetamol = 320"`), but splitting that total into individual manufacturer batches, each with its own `batch_number`, `purchase_date`, `expiry_date`, `unit_cost`, and `quantity_on_hand`.
- **Why We Use It:** Two boxes of the same medicine on the same shelf can have totally different expiration dates (one expiring in 28 days, one in 10 months).
- **Real-World Example:** *Cough Relief Syrup* (`MED-008`) has 250 usable bottles total, but 190 of them belong to `DEMO-MED-008-NEAR-EXP` expiring in 45 days while 60 belong to `DEMO-MED-008-FRESH-A` expiring in 270 days.
- **In MedStock Analytics:** Modeled via the `batches` table (`models/database_models.py`), displayed on `pages/2_Inventory.py`, and simulated sequentially on `pages/5_Expiry_Risk.py`.
- **Say to Your Mentor:** *"Total SKU count hides impending expiry waste. MedStock tracks every purchase as a distinct `Batch` row with its own expiry date, unit cost, and remaining stock."*

---

## Concept 11: What Is FEFO (First Expiry, First Out)?
- **Simple Definition:** **FEFO** means whenever a product is sold or simulated for consumption, stock is taken from the **earliest-expiring valid (non-expired) batch first**, regardless of which batch was purchased earlier.
- **Why We Use It:** In pharmacies, selling an older purchase that has a longer shelf life ahead of a newer arrival with a shorter expiry causes avoidable expiry losses.
- **Real-World Example:** You have Batch A (expires Jan 2027) and Batch B (expires Aug 2027). When a customer buys 25 strips, FEFO drains Batch A completely before touching Batch B.
- **In MedStock Analytics:** Implemented in `preview_fefo_allocation()` and `record_sale()` (`services/sales_service.py`) by querying `Batch.expiry_date > ref_date` ordered by `Batch.expiry_date.asc(), Batch.purchase_date.asc(), Batch.batch_id.asc()`, and also used in `evaluate_batch_expiry_risk()` (`services/expiry_service.py`).
- **Say to Your Mentor:** *"Unlike FIFO which sorts by arrival date, healthcare inventory requires FEFO — sorting usable non-expired batches strictly by earliest `expiry_date` first inside atomic sales transactions."*

---

## Concept 12: What Is a Stockout?
- **Simple Definition:** A **stockout** occurs when usable non-expired inventory hits zero before the next supplier delivery arrives, leaving patient demand unfulfilled.
- **Why We Use Early Detection:** Detecting a potential stockout *before* shelf stock hits zero gives staff enough lead time to place a purchase order manually.
- **Real-World Example:** *Oral Rehydration Salts* (`MED-010`) sells ~6 units/day, has a 4-day supplier delivery lead time, and currently only has 22 usable sachets left — risking a shortage within days.
- **In MedStock Analytics:** `evaluate_replenishment_alerts()` (`services/reorder_service.py`) flags **Critical Low Stock** (`usable <= min_stock` or `< safety_stock`) and **Potential Stockout** (`usable <= reorder_point` or `days_of_stock <= lead_time_days`), estimating `potential_stockout_date`.
- **Say to Your Mentor:** *"A stockout means zero usable stock when demand continues. MedStock predicts both current critical low stock and upcoming potential stockouts during supplier lead time using forecast demand."*

---

## Concept 13: What Is Safety Stock?
- **Simple Definition:** **Safety stock** is an extra buffer quantity held above expected normal sales during delivery wait time to absorb unexpected demand spikes or slight supplier delays.
- **Why We Use It:** If average demand is 5/day and delivery takes 5 days, ordering at exact `25` leaves zero cushion if sales jump to `7/day`.
- **Real-World Example:** Keeping a spare emergency battery pack on top of the exact charge needed for a trip.
- **In MedStock Analytics:** Computed in `services/reorder_service.py` as:  
  $$\text{Safety Stock} = \max(\text{Safety Stock Days} \times \text{Forecast Daily Demand},\; \text{Minimum Stock Level})$$  
  when the minimum floor toggle is active (default `safety_stock_days = 7`).
- **Say to Your Mentor:** *"Safety stock is our demand-variability buffer, computed dynamically from configurable safety days multiplied by forecasted daily demand, floored by the catalog's minimum stock threshold."*

---

## Concept 14: What Is a Reorder Point (ROP)?
- **Simple Definition:** The **Reorder Point** is the usable stock level at which a pharmacy manager should start ordering new stock so the shipment arrives before hitting safety stock or running dry.
- **Why We Use It:** It converts vague guesswork (*"Should I order today?"*) into an objective quantitative trigger.
- **Real-World Example:** If demand is `3.42` inhalers/day, supplier lead time is `10` days (`34.2` lead demand), and safety stock is `24`, then as soon as stock drops to `58`, it's time to review/order.
- **In MedStock Analytics:** Implemented in `evaluate_replenishment_alerts()` (`services/reorder_service.py`):  
  $$\text{Reorder Point} = \text{Lead Time Demand} + \text{Safety Stock}$$  
  $$\text{Suggested Replenishment Qty} = \max(0,\; \text{Reorder Point} - \text{Usable Non-Expired Inventory})$$
- **Say to Your Mentor:** *"Our Reorder Point sums forecasted demand during supplier lead time plus safety stock, and suggests an indicative purchase quantity only for human review whenever usable inventory falls below that point."*
