# 16. Ready-to-Speak Presentation Script (Tomorrow's Mentor Defense)

Read sections A–F out loud once before tomorrow's session. Use the bracketed **[Transition]** lines to move naturally between talking points and live screen clicks.

---

## A. 30-Second Project Introduction

> "Good morning Sir. Our B.Tech CSE Major Project, Group G411 under your supervision, is **MedStock Analytics** — an Intelligent Medicine Inventory Analytics and Predictive Stock Management System built for small pharmacies and clinics.
>
> Rather than leaving clinics dependent on manual registers or simple billing tools that overlook batch expiry and lead-time demand, MedStock unifies a normalized SQLAlchemy batch database, **First-Expiry-First-Out (FEFO)** stock deduction, multi-model chronological demand forecasting, sequential expiry-risk simulation, and indicative reorder alerts inside a single Streamlit platform — strictly as a non-clinical operational decision-support system."

**[Transition -> Problem Statement]** *"Let me briefly explain why small pharmacies need this exact workflow."*

---

## B. 1-Minute Problem Statement & Objectives

> "In real small pharmacies and outpatient health centers, stock is commonly maintained at an aggregate SKU level — like knowing '200 cough syrup bottles exist' — without connecting three critical pieces together: individual **batch expiry dates**, **velocity of demand**, and **supplier delivery lead times**.
>
> That disconnect creates four costly failures: medicines silently expire on shelves because slow-moving batches weren't prioritized; expired units accidentally stay mixed into stock counts and cause sudden shortages; clinics reorder reactively only after running empty; and messy spreadsheets corrupt analytics with duplicate or invalid entries.
>
> To solve this cleanly without over-engineering infrastructure, our objectives were to: enforce relational batch and audit integrity at the database level, sanitize incoming CSV/Excel sheets through an ETL validation pipeline, monitor sales and turnover visually, predict upcoming demand per medicine using chronological time-series comparison, simulate batch expiry losses accurately without double-counting demand, and calculate safe lead-time replenishment suggestions while keeping humans strictly in charge of clinical dispensing and final buying."

**[Transition -> Technical Explanation]** *"Here is how our technology stack translates those objectives into code."*

---

## C. 2-Minute Technical Explanation

> "We engineered MedStock in **Python 3.12** using a clean four-layer architecture.
>
> At the bottom persistence layer, **SQLAlchemy 2.0 ORM** defines seven normalized tables — `medicines`, `suppliers`, `batches`, `sales`, `sale_items`, `purchases`, and `stock_movements`. Local execution runs seamlessly out-of-the-box on **SQLite** with `PRAGMA foreign_keys=ON` and database-level `CHECK` constraints blocking negative stock or inverted dates, while staying configurable for **MySQL** through `DATABASE_URL` in `.env`.
>
> Next, our **ETL pipeline** in `services/etl_service.py` uses **Pandas** (`dtype=str`) and **OpenPyXL** to ingest CSV/Excel templates cleanly — archiving original bytes into `data/raw/`, saving validated outputs into `data/processed/`, and exporting row-level error logs into `reports/` instead of silently dropping corrupted rows.
>
> Above that sit our domain engines: transactional **FEFO** billing, **Exploratory Data Analysis**, **Scikit-learn Ridge Regression** and **Statsmodels Exponential Smoothing** for forecasting, sequential batch **Expiry-Risk Simulation**, and **Replenishment Alerting**.
>
> Finally, all analytics render interactively through an eight-page **Streamlit** and **Plotly** dashboard (`app.py`), backed by a **16-test Pytest suite** covering inventory constraints, FEFO deductions, ETL rejection rules, forecasting fallbacks, expiry simulations, replenishment math, and automated Streamlit `AppTest` rendering across every page."

**[Transition -> Architecture & ML]** *"Now let me explain the internal system flow and how our Machine Learning module avoids classic time-series pitfalls."*

---

## D. 3-Minute Architecture & Machine Learning Deep Dive

> "Architecture-wise, UI pages in `pages/` never run raw SQL. They open an ACID transaction via `get_session()`, invoke modular functions inside `services/`, and return clean DataFrames or dataclasses back to Plotly. Notably, `compute_dashboard_snapshot()` computes catalog forecasts once and injects that `forecast_cache` directly into both the expiry simulator and the replenishment engine so dashboard filtering remains fast and consistent.
>
> Moving to **Machine Learning and Time-Series Forecasting** inside `services/forecasting_service.py`, we addressed four classic academic and engineering risks:
>
> First, **reporting gaps vs. zero sales**: if our pharmacy closed for a holiday — zero sales across the entire store — treating that missing date as `0` demand falsely drags averages down. So `build_daily_demand_series()` distinguishes genuine active-store zero sales from store-wide reporting gaps, keeping gaps `NaN` in observed charts and interpolating linearly only before feeding models.
>
> Second, **data sufficiency honesty**: medicines with fewer than 14 observed days or 5 non-zero sales days — like our newly launched *Calcium + D3 Tablets (`MED-015`)* — trigger an `'Insufficient historical data'` status, fall back to a simple historical mean, and show `MAE/RMSE` as `N/A` rather than manufacturing misleading metrics.
>
> Third, **chronological splits and zero data leakage**: we never shuffle sales randomly. We train on earlier dates and evaluate on the last chronological holdout window — comparing three models per medicine: a **7-Day Moving Average baseline**, **Statsmodels Holt-Winters / Simple Exponential Smoothing**, and **Scikit-learn Ridge Regression (`alpha=5.0`)** built on cyclical sine/cosine weekday encodings plus `lag_1`, `lag_7`, and 7/14-day rolling features predicted recursively step-by-step.
>
> Fourth, **out-of-sample selection & uncertainty**: we pick the best eligible model per medicine strictly by lowest holdout **RMSE** (tie-broken by **MAE**), refit it on the full series to project `7`, `14`, or `30` days forward, and widen 95% confidence bands using holdout RMSE clipped cleanly at zero.
>
> That forecast then feeds two downstream engines: our **Expiry Simulator**, which advances day-by-day draining FEFO rank #1 before rank #2 so demand is never counted twice across overlapping batches, and our **Replenishment Engine**, which computes `(Lead Time Demand + Safety Stock) - Usable Non-Expired Inventory`."

**[Transition -> Live Dashboard Demonstration]** *"Let me demonstrate these engines live across the running dashboard."*

---

## E. 5-Minute Live Dashboard Demonstration Walkthrough

*(Run locally via `streamlit run app.py` or open the deployed app — follow this exact click sequence:)*

1. **Page 1 — Dashboard (~1 min):**
   - *"Starting on the Executive Dashboard: notice the single clear `SYNTHETIC DEMO DATA` banner explaining our seed-42 dataset, plus the Snapshot Date wording instead of misleading 'real-time' labels."*
   - *"These 6 KPI cards come live from `medstock_analytics.db`: `15` medicines, `1,873` usable units (`32` expired excluded), `1` critical low-stock SKU, `3` approaching-expiry batches, `2` expired batches, and `2` stockout alerts."*
   - **Action:** Click **Category -> Respiratory** (or **Supplier -> MedLine Pharma Distributors**). *"Notice every KPI card, monthly sales chart, category stock breakdown, top/slow mover bar chart, and alert table recalculates instantaneously."* (Clear filters afterwards.)

2. **Page 3 — Sales and Purchases (~45 sec):**
   - **Action:** Open **Record Sale (FEFO)** tab, pick **Paracetamol 500mg (`MED-001`)**, type **`Quantity = 160`**.
   - *"Before clicking Confirm, look at the interactive FEFO preview: MedStock splits 160 strips cleanly into `140` from `CURRENT-A` (earlier expiry) plus `20` from `CURRENT-B` (later expiry)."*
   - **Action:** Switch to **Povidone Iodine Solution (`MED-013`)** (`82` usable, `18` expired), type **`90`**. *"It immediately blocks the sale (`InsufficientStockError`) and warns that `18` expired units were excluded safely."*

3. **Page 2 — Inventory Management (~30 sec):**
   - **Action:** Open **Medicines Catalog -> Safe Delete** or **Stock Adjustments & Audit Log**.
   - *"Every stock movement is logged with signed deltas and mandatory notes, and negative deductions or deleting referenced medicines are strictly blocked."*

4. **Page 4 — Demand Forecasting (~1 min):**
   - **Action:** Select **Paracetamol 500mg (`MED-001`)** (14-day horizon). *"You can inspect the 4 open-diamond reporting gaps, dotted backtest predictions on the chronological test slice, the Holt-Winters forecast line with widening 95% confidence shading, and the model comparison table showing `Holt-Winters` beating Moving Average and Ridge at `RMSE = 1.68`."*
   - **Action:** Switch dropdown to **Calcium + D3 Tablets (`MED-015`)**. *"With only 6 observed days, the system honestly declares Insufficient Historical Data and displays `N/A` errors."*

5. **Page 5 — Expiry Risk Analysis (~45 sec):**
   - *"On Expiry Risk Analysis, sequential FEFO simulation spots **`Hydrocortisone Cream (`MED-012`)`** with `95` tubes expiring in under a month — predicting `82.7` tubes unsold (`87% High Risk`), alongside **`Cough Relief Syrup (`MED-008`)`** at Medium Risk and `2` already-expired lots."*

6. **Page 6 — Stock Alerts & Replenishment (~30 sec):**
   - *"Here our amber advisory banner reminds staff that ordering stays human-approved. It flags **`Oral Rehydration Salts (`MED-010`)`** as Critical Low Stock (`22` usable vs. `68.8` reorder point -> suggest `~47` sachets) and **`Salbutamol Inhaler (`MED-011`)`** as Potential Stockout across its 10-day lead time."*

7. **Page 7 & Page 8 (~30 sec):**
   - **Page 7:** *"Data Import validates CSV/Excel uploads row-by-row, exports all 7 CSV/Excel reports with Provenance metadata sheets, and tracks demo vs. user rows separately."*
   - **Page 8:** *"Finally, Page 8 documents Group G411 details, editable member contributions, formulas, and non-clinical guardrails."*

---

## F. Final Conclusion (20 Seconds)

> "In summary, **MedStock Analytics** proves that practical healthcare inventory intelligence doesn't require black-box complexity or heavy infrastructure. By combining a clean relational schema, honest chronological ML validation, sequential FEFO simulation, and full Pytest automation, we deliver a transparent decision-support tool that helps pharmacies cut avoidable expiry wastage and prevent critical stockouts while keeping pharmacists in full control.
>
> Thank you Sir — we are ready for your technical questions."
