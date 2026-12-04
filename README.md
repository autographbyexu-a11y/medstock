# MedStock Analytics

**An Intelligent Medicine Inventory Analytics and Predictive Stock Management System**

- **University:** GLA University, Mathura
- **Department:** Computer Science and Engineering
- **Course:** B.Tech CSE (Session 2026-27)
- **Group:** G411
- **Supervisor:** Mr. Tapan Kant
- **Team Members:** Ankit Sengar, Bharat Kumar, Om Babu, Parth Ranjan Gaur, Shwetank

---

## 1. Project Introduction

**MedStock Analytics** is an end-to-end, locally runnable Python and Streamlit decision-support platform built for small pharmacies and outpatient clinics. It integrates a normalized relational database, a reusable CSV/Excel ETL validation pipeline, exploratory data analysis, chronological demand forecasting, batch-level First-Expiry-First-Out (FEFO) expiry-risk simulation, and indicative stock replenishment alerts.

> **Important Scope Disclaimer:** MedStock Analytics is strictly an inventory analytics and stock-management decision-support tool. It does **not** provide medical diagnosis, dosage guidance, clinical treatment advice, or medicine substitution recommendations, and it does **not** execute supplier purchases automatically.

---

## 2. Problem Statement

Small pharmacies and local clinics frequently rely on handwritten registers, disconnected spreadsheets, or basic point-of-sale billing logs. As a result, staff face recurring operational blind spots:
- Difficulty identifying batches approaching expiry before financial waste occurs.
- Inability to isolate slow-moving stock tying up working capital.
- Reactive ordering without forecasting upcoming demand across supplier lead times.
- Unexpected stockouts caused by counting expired stock as usable inventory or failing to track batch-level depletion.
- Lack of structured historical sales and supplier purchase trend visibility.

---

## 3. Objectives

1. Design a normalized SQLAlchemy relational database enforcing stock integrity (no negative stock, expired stock exclusion, FEFO batch allocation, and immutable stock movement logs).
2. Implement a reusable ETL pipeline supporting CSV and Excel templates with strict schema, date, numeric, duplicate, and reference validation.
3. Build an interactive EDA dashboard with dynamic filters (date range, medicine, category, supplier) and Plotly visualizations.
4. Develop a medicine-wise demand forecasting module using chronological train/test splits and out-of-sample MAE/RMSE comparisons.
5. Engineer a batch-level FEFO expiry-risk simulator that estimates unsold stock without double-counting demand across batches.
6. Build an indicative replenishment and alert engine factoring in supplier lead times and configurable safety stock.
7. Provide full CSV/Excel reporting, automated Pytest verification, reproducible notebooks, and clear academic documentation.

---

## 4. Proposed Solution

MedStock Analytics separates business rules and analytical engines (`services/`) from persistence (`models/`, `database.py`) and presentation (`pages/`, `app.py`). Every sale consumes usable non-expired inventory strictly in **FEFO (First Expiry, First Out)** order inside an atomic database transaction, while historical sales remain decoupled from current stored batch quantities. Forecasting, expiry simulation, and replenishment alerts compute directly from stored database records.

---

## 5. Technology Stack

| Layer | Technology |
| :--- | :--- |
| Programming Language | Python 3.11+ (verified on Python 3.12) |
| Frontend & Dashboard | Streamlit |
| Data Processing | Pandas, NumPy |
| Machine Learning & Time Series | Scikit-learn (Ridge Regression), Statsmodels (Simple & Holt-Winters Exponential Smoothing) |
| Visualization | Plotly (interactive dashboard), Matplotlib & Seaborn (notebooks & static charts) |
| Database & ORM | SQLite (default), SQLAlchemy 2.0 (MySQL-compatible via `DATABASE_URL`) |
| Import / Export | OpenPyXL (`.xlsx`), CSV |
| Testing | Pytest |

---

## 6. System Architecture & Folder Structure

```text
MedStock_Analytics/
├── app.py                              # Main Streamlit navigation shell & bootstrap
├── config.py                           # Environment settings, thresholds, metadata
├── database.py                         # SQLAlchemy engine, session context, schema init
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── models/
│   └── database_models.py              # Normalized 7-table SQLAlchemy ORM schema
├── services/
│   ├── exceptions.py                   # Validation and business-rule exceptions
│   ├── inventory_service.py            # Medicines/suppliers/batches CRUD & stock adjustments
│   ├── sales_service.py                # FEFO sale allocation & supplier purchase recording
│   ├── etl_service.py                  # CSV/Excel ingestion, validation, templates
│   ├── demo_data_service.py            # Reproducible SYNTHETIC DEMO DATA seeder (seed=42)
│   ├── analytics_service.py            # Inventory snapshot KPIs, EDA trends, turnover, supplier summary
│   ├── forecasting_service.py          # Chronological demand forecasting & model selection
│   ├── expiry_service.py               # Sequential FEFO batch-level expiry-risk simulator
│   ├── reorder_service.py              # Lead-time shortage & indicative replenishment engine
│   └── export_service.py               # CSV/Excel report serializers
├── utils/
│   └── ui_helpers.py                   # Theme CSS, KPI cards, Plotly theming, exports
├── pages/
│   ├── 1_Dashboard.py                  # Executive KPIs & EDA visualizations
│   ├── 2_Inventory.py                  # Batch stock, CRUD, suppliers, stock adjustments
│   ├── 3_Sales_and_Purchases.py        # FEFO sale entry, purchase entry, histories
│   ├── 4_Demand_Forecasting.py         # Forecast curves, model comparison, MAE/RMSE
│   ├── 5_Expiry_Risk.py                # Batch expiry-risk register & exposure charts
│   ├── 6_Stock_Alerts.py               # Shortage alerts & indicative reorder table
│   ├── 7_Data_Management.py            # ETL uploader, templates, report exports
│   └── 8_Project_Information.py        # Academic details & editable team roles
├── data/
│   ├── raw/                            # Unmodified uploaded source files
│   ├── processed/                      # Cleaned validated ETL output CSVs
│   ├── templates/                      # Downloadable CSV & Excel templates
│   └── demo/                           # SYNTHETIC DEMO DATA CSV snapshots
├── notebooks/
│   ├── 01_data_generation_and_collection.ipynb
│   ├── 02_data_preprocessing_and_etl.ipynb
│   ├── 03_exploratory_data_analysis.ipynb
│   ├── 04_demand_forecasting.ipynb
│   └── 05_expiry_risk_analysis.ipynb
├── tests/
│   ├── conftest.py
│   ├── test_inventory.py
│   ├── test_forecasting.py
│   ├── test_expiry.py
│   └── test_replenishment.py
├── reports/                            # ETL data-quality logs & editable role JSON
└── visualizations/                     # Generated Matplotlib/Seaborn charts
```

---

## 7. Database Schema

The SQLAlchemy schema (`models/database_models.py`) enforces foreign keys, `CHECK` constraints (`quantity_on_hand >= 0`, `expiry_date > purchase_date`), and uniqueness constraints:

1. **`medicines`**: `medicine_id` (PK), `medicine_code` (Unique), `medicine_name`, `category`, `unit`, `minimum_stock_level`, `default_lead_time_days`, `created_at`, `is_demo`.
2. **`suppliers`**: `supplier_id` (PK), `supplier_name` (Unique), `contact_information`, `lead_time_days`, `is_demo`.
3. **`batches`**: `batch_id` (PK), `medicine_id` (FK), `supplier_id` (FK), `batch_number`, `purchase_date`, `expiry_date`, `quantity_received`, `quantity_on_hand`, `unit_cost`, `is_demo`. Unique `(medicine_id, batch_number)`.
4. **`sales`**: `sale_id` (PK), `sale_date`, `invoice_number` (Unique), `is_demo`.
5. **`sale_items`**: `sale_item_id` (PK), `sale_id` (FK), `medicine_id` (FK), `quantity_sold`, `selling_price`, `allocated_batch_id` (FK -> `batches`), `allocated_quantity`.
6. **`purchases`**: `purchase_id` (PK), `supplier_id` (FK), `purchase_date`, `medicine_id` (FK), `batch_id` (FK), `quantity_purchased`, `cost`, `is_demo`.
7. **`stock_movements`**: `movement_id` (PK), `medicine_id` (FK), `batch_id` (FK), `movement_type` (`PURCHASE`, `SALE`, `OPENING_STOCK`, `ADJUSTMENT_IN`, `ADJUSTMENT_OUT`, `EXPIRED_WRITE_OFF`), `quantity` (signed delta), `movement_date`, `reference`, `notes`.

**Core Integrity Rules:**
- Negative stock is blocked by both application logic and SQL `CHECK` constraints.
- Expired inventory (`expiry_date <= reference_date`) is excluded from usable stock and FEFO sale allocation.
- Multi-batch sales split line allocations sequentially by earliest `expiry_date` first inside a single atomic transaction.

---

## 8. ETL Workflow

`services/etl_service.py` implements a strict, non-destructive validation pipeline:
1. Reads `.csv` and `.xlsx` files as raw text (`dtype=str`) so formatting issues are never masked silently.
2. Archives raw uploaded files unaltered in `data/raw/`.
3. Standardizes header names and known column aliases (`med_code` -> `medicine_code`, `qty_sold` -> `quantity_sold`, etc.).
4. Validates required fields, date parsing (`YYYY-MM-DD`, `DD-MM-YYYY`, `DD/MM/YYYY`), numeric parsing, positive/non-negative quantity constraints, `expiry_date > purchase_date`, `quantity_on_hand <= quantity_received`, intra-file duplicates, existing database duplicates, and valid foreign-key references (`medicine_code`, `supplier_name`).
5. Splits output into `accepted_df` (saved to `data/processed/`) and `rejected_df` with row-level `validation_errors` (saved to `reports/data_quality_*.csv`).
6. Commits accepted records transactionally only upon user confirmation.

---

## 9. Exploratory Data Analysis

`services/analytics_service.py` and `notebooks/03_exploratory_data_analysis.ipynb` compute:
- Daily and monthly sales volume and revenue trends.
- Medicine-wise total sales, active selling days, and average daily demand.
- Top-selling vs. slow-moving SKU identification.
- Sales line-quantity distributions.
- Usable vs. expired stock breakdown by category.
- Inventory turnover (`Total Units Sold / Current Usable Stock`, computed only when at least 14 active sale days and positive usable stock exist).
- Supplier-wise purchase volume, spend, and lead time comparison.
- *Geographic / Rural Analysis Note:* Intentionally omitted because no location attributes exist in the schema; location data is never fabricated.

---

## 10. Forecasting Methodology

`services/forecasting_service.py` constructs medicine-wise daily demand series:
- **Gap Handling Policy:** Store-wide sale dates identify active clinic/pharmacy days. Days where a medicine had zero sales while other medicines sold are recorded as `0.0`. Calendar days where **no** sales occurred store-wide are flagged as **Reporting Gaps** (`NaN` in observed data) rather than blindly zeroed, and interpolated conservatively for continuous time-series models.
- **Data Sufficiency Gate:** Requires at least `14` observed days and `5` non-zero sale days. Below this threshold, the engine flags `"Insufficient historical data"`, applies a simple historical mean baseline, and reports `MAE = N/A, RMSE = N/A` without fabricating accuracy.
- **Chronological Evaluation (No Data Leakage):** Data is split strictly chronologically (`train` followed by `test`). Candidate models evaluated:
  1. **Moving Average Baseline (7-Day)**
  2. **Exponential Smoothing (Statsmodels):** Holt-Winters damped additive seasonal (`period=7`) when `len(train) >= 35` and variance > 0, otherwise `SimpleExpSmoothing`.
  3. **Ridge Regression with Calendar & Lag Features (Scikit-learn):** Eligible only when `len(train) >= 30` and variance > 0; uses recursive multi-step forecasting (`lag_1`, `lag_7`, rolling means, cyclical weekday features).
- The lowest holdout-RMSE model is refit on full history to generate `7`, `14`, or `30`-day forecasts with 95% prediction bands clipped at `>= 0`.

---

## 11. Expiry-Risk Methodology

`services/expiry_service.py` performs a transparent day-by-day FEFO simulation per medicine:
- Expired batches (`days_remaining <= 0`) receive `100%` risk (`Expired`).
- Active batches are sorted strictly by `expiry_date ASC`, `purchase_date ASC`, `batch_id ASC`.
- Each simulated day's forecasted demand is deducted sequentially from the earliest-expiring batch still within `expiry_date - policy_buffer_days`. **The same day's demand is never counted against multiple batches.**
- Remaining unconsumed quantity when a batch reaches its effective expiry cutoff becomes `estimated_unsold_quantity`, and `expiry_risk_pct = (estimated_unsold_quantity / quantity_available) * 100`.
- **Default Configurable Thresholds:**
  - `Approaching Expiry`: `0 < days_remaining <= 90`
  - `High Risk`: `expiry_risk_pct >= 50%` OR (`days_remaining <= 30` and `expiry_risk_pct >= 10%`)
  - `Medium Risk`: `expiry_risk_pct >= 15%` OR (`days_remaining <= 60` and `estimated_unsold_quantity > 0`)
  - `Low Risk`: All remaining active batches.

---

## 12. Replenishment Methodology

`services/reorder_service.py` computes shortage alerts and indicative reorder quantities using **usable non-expired inventory only**:

$$\text{Lead Time Demand} = \text{Forecast Daily Demand} \times \text{Lead Time (Days)}$$
$$\text{Safety Stock} = \max(\text{Safety Stock Days} \times \text{Forecast Daily Demand},\; \text{Minimum Stock Level})$$
$$\text{Reorder Point} = \text{Lead Time Demand} + \text{Safety Stock}$$
$$\text{Suggested Replenishment Quantity} = \max(0,\; \text{Reorder Point} - \text{Usable Inventory})$$

**Alert Tiers:**
- **Critical Low Stock:** `usable_inventory <= 0` or `usable_inventory <= minimum_stock_level` or `usable_inventory < safety_stock`.
- **Potential Stockout:** `usable_inventory <= reorder_point` or `estimated_days_of_stock <= lead_time_days`.
- **Excess Stock:** `estimated_days_of_stock > excess_stock_days_threshold` (default `90` days).
- **Normal Stock:** Healthy operating range.

---

## 13. Application Features

- **Dashboard:** Dynamic inventory snapshot KPIs from database, global filters, monthly trends, top/slow movers, category stock, expiry distribution, forecast snapshot, low-stock alerts.
- **Inventory Management:** Batch search/filtering, Medicine CRUD with safe deletion protection, Supplier creation, Batch creation, audited stock adjustments.
- **Sales & Purchases:** Multi-line invoice builder with interactive FEFO batch preview, supplier purchase recording, sales/purchase history & distributions.
- **Demand Forecasting:** Interactive forecast curves, 95% confidence bands, model backtest comparison, sufficiency warnings.
- **Expiry Risk Analysis:** Configurable policy buffer & risk thresholds, FEFO exposure charts, batch register with human-readable flag explanations.
- **Stock Alerts & Replenishment:** Configurable safety-stock & lead-time assumptions, stock vs. reorder-point charts, indicative order quantities.
- **Data Import & Export:** Downloadable CSV/Excel templates, row-level ETL validation, raw/processed archiving, 7 downloadable system reports.
- **About the Project:** Academic details, methodology summary, and editable team-member role assignments saved to `reports/team_roles.json`.

---

## 14. Dataset Formats

Standardized CSV and Excel templates are included in `data/templates/` and downloadable in Page 7:
1. `medicines_template`: `medicine_code, medicine_name, category, unit, minimum_stock_level, default_lead_time_days`
2. `suppliers_template`: `supplier_name, contact_information, lead_time_days`
3. `batches_template`: `medicine_code, supplier_name, batch_number, purchase_date, expiry_date, quantity_received, quantity_on_hand, unit_cost`
4. `sales_template`: `sale_date, invoice_number, medicine_code, quantity_sold, selling_price, [batch_number]`
5. `purchases_template`: `purchase_date, supplier_name, medicine_code, batch_number, expiry_date, quantity_purchased, unit_cost`

All preloaded demo data in `data/demo/` is algorithmically generated with fixed seed `42` and labelled **SYNTHETIC DEMO DATA**.

---

## 15. Installation Instructions (Windows)

```powershell
cd MedStock_Analytics
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

*(Optional)* Copy `.env.example` to `.env` to customize `DATABASE_URL` (e.g., for MySQL `mysql+pymysql://user:pass@localhost:3306/medstock_analytics` after installing `pymysql`), thresholds, or currency symbol.

---

## 16. How to Run the Project

```powershell
.venv\Scripts\activate
streamlit run app.py
```

On first launch, MedStock Analytics automatically initializes `medstock_analytics.db`, generates templates in `data/templates/`, and seeds clearly labelled **SYNTHETIC DEMO DATA** if the database is empty.

---

## 17. Testing Instructions

Run the complete automated Pytest suite (inventory CRUD, FEFO, ETL validation, forecasting chronological splits/fallback, expiry simulation, replenishment, exports, and Streamlit page smoke tests):

```powershell
.venv\Scripts\activate
pytest -v
```

---

## 18. Limitations

- Preloaded demonstration data is synthetic (`seed=42`) and not derived from actual clinic transactions; evaluation on real pharmacy POS logs is required before operational deployment.
- Demand forecasting models rely solely on univariate historical daily sales and weekday patterns; sudden epidemic spikes, physician prescribing shifts, or promotional pricing are not captured.
- Single-location local architecture assumes one store/pharmacy warehouse without multi-branch transfer optimization.
- Does not claim guaranteed reductions in medicine expiry or stockouts without real-world field validation.

---

## 19. Future Enhancements

- Multi-store warehouse & inter-branch transfer balancing.
- Role-based authentication and multi-user approval workflows for replenishment orders.
- Automated scheduled PDF/email daily digest alerts for expiring batches.
- External seasonal morbidity/weather covariates for richer demand forecasting.
- Barcode / QR batch scanning integration for faster POS billing and receiving.

---

## 20. Team Contributions

Role assignments for Group **G411** (editable via **Page 8: About the Project**, stored in `reports/team_roles.json`):
- **Lead & Main Developer — Full-Stack Architecture & Backend (`Parth Ranjan Gaur`):** Overall system architecture, core service integration, FEFO database & inventory logic, expiry and shortage engines, deployment.
- **Data Engineer (`Shwetank`):** Dataset generation, Pandas preprocessing, CSV/Excel ETL validation, data quality reporting.
- **ML & Forecasting Developer (`Ankit Sengar`):** Daily demand time-series modeling, model comparison, MAE/RMSE evaluation, forecast integration.
- **Data Analyst & Visualization Lead (`Bharat Kumar`):** Exploratory data analysis (EDA), sales & expiry trends, Plotly/Matplotlib visualizations.
- **Frontend & QA Testing Developer (`Om Babu`):** Streamlit multi-page UI, filters, CSV/Excel reports, Pytest verification.
#   m e d s t o c k  
 