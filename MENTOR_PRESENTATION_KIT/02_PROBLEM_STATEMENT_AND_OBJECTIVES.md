# 02. Problem Statement, Objectives & System Guardrails

## 1. Real-World Problem Statement

Small retail pharmacies, rural health centers, and outpatient clinics often operate using handwritten stock registers, fragmented spreadsheets, or simple billing tools built purely to print receipts. Because those tools do not track batch-level expiry lifecycles or historical demand velocity together, clinics repeatedly suffer six operational failures:

1. **Late Expiry Discovery:** Batches expire silently on shelves because spreadsheets only report aggregate quantity (`e.g., 250 bottles`) rather than tracking which individual batch expires in 30 days.
2. **Hidden Slow-Moving Stock:** Capital remains locked in low-turnover creams, solutions, or specialty items without quantitative turnover metrics (`avg_daily_demand`, `inventory_turnover`).
3. **Reactive Ordering Without Forecasting:** Managers reorder only after noticing empty shelves, ignoring upcoming demand over the supplier's delivery `lead_time_days`.
4. **False Stock Confidence from Expired Inventory:** Basic registers fail to separate expired items from sellable stock (`MED-013` having 18 expired bottles alongside usable stock).
5. **No Systematic Allocation Discipline (FEFO):** Without batch-level dispensing order, newer long-expiry stock is sometimes sold ahead of earlier-expiring batches.
6. **Poor Data Quality & Traceability:** Manual spreadsheets suffer duplicate rows, missing fields, negative values, and zero audit trails for damaged or written-off stock.

---

## 2. Project Objectives (Mapped to Actual Modules)

| Objective | How MedStock Analytics Implements It | Exact Code Module(s) |
| :--- | :--- | :--- |
| **O1. Relational Data Integrity** | 7-table SQLAlchemy ORM schema enforcing FK links, `CHECK (quantity_on_hand >= 0)`, `CHECK (expiry_date > purchase_date)`, FEFO deduction, and immutable `StockMovement` logs | [models/database_models.py](../models/database_models.py), [services/inventory_service.py](../services/inventory_service.py), [services/sales_service.py](../services/sales_service.py) |
| **O2. Reusable ETL Ingestion** | Standardizes CSV/Excel columns, converts dates/numbers strictly, checks duplicates & FK references, preserves raw files in `data/raw/`, outputs data-quality reports | [services/etl_service.py](../services/etl_service.py), [data/templates/](../data/templates/) |
| **O3. Exploratory Data Analysis** | Computes snapshot KPIs, monthly & daily trends, fast/slow movers, category breakdowns, turnover ratios, and supplier spend via Plotly & notebooks | [services/analytics_service.py](../services/analytics_service.py), [pages/1_Dashboard.py](../pages/1_Dashboard.py), [notebooks/03_exploratory_data_analysis.ipynb](../notebooks/03_exploratory_data_analysis.ipynb) |
| **O4. Demand Forecasting** | Chronological train/test split evaluating Moving Average (7D), Statsmodels Exponential Smoothing, and Scikit-learn Ridge Regression (`MAE`, `RMSE`), with reporting-gap handling and insufficient-history fallback | [services/forecasting_service.py](../services/forecasting_service.py), [pages/4_Demand_Forecasting.py](../pages/4_Demand_Forecasting.py) |
| **O5. Batch Expiry-Risk Simulation** | Day-by-day FEFO demand consumption across competing batches without double-counting demand; classifies `Expired`, `High`, `Medium`, `Low` tiers | [services/expiry_service.py](../services/expiry_service.py), [pages/5_Expiry_Risk.py](../pages/5_Expiry_Risk.py) |
| **O6. Shortage Alerts & Replenishment** | Combines lead-time forecast demand, configurable safety stock, and non-expired inventory to flag `Critical Low Stock`, `Potential Stockout`, and `Excess Stock` | [services/reorder_service.py](../services/reorder_service.py), [pages/6_Stock_Alerts.py](../pages/6_Stock_Alerts.py) |
| **O7. Academic Transparency & Testing** | Automated Pytest suite, CSV/Excel exports with metadata Provenance sheet, fixed-seed (`42`) synthetic data labelling, and editable Group G411 roles | [tests/](../tests/), [services/export_service.py](../services/export_service.py), [pages/8_Project_Information.py](../pages/8_Project_Information.py) |

---

## 3. Strict Ethical, Legal & Operational Guardrails

To keep the software academically honest, safe, and clearly scoped:

1. **Strictly Non-Clinical Scope:**
   - MedStock Analytics **never** provides medical diagnosis, symptom checking, dosage instructions, patient treatment plans, or medicine-substitution recommendations.
   - This disclaimer is displayed persistently in both the sidebar (`app.py`), every page banner (`utils/ui_helpers.py`), and exported Excel `Metadata` sheets (`services/export_service.py`).
2. **Human-in-the-Loop Purchasing Only:**
   - The replenishment engine (`services/reorder_service.py`) produces **indicative reorder suggestions** (`suggested_replenishment_qty`), explicitly displayed under an amber guardrail banner on `pages/6_Stock_Alerts.py`. It **never** calls supplier APIs or automatically places orders.
3. **Transparent Synthetic Demo Data Policy:**
   - Pre-seeded database records are algorithmically generated (`DEMO_RANDOM_SEED = 42` in `config.py` and `services/demo_data_service.py`) and flagged via `is_demo = True`.
   - Every page header (Pages 1–8) and Excel workbook metadata clearly labels these records as **SYNTHETIC DEMO DATA** — never misrepresented as real pharmacy transactions.
4. **No Fabricated Geography or Unverified Metrics:**
   - Regional/rural analysis is **intentionally omitted** (`pages/1_Dashboard.py` line 521) because the schema has no location columns.
   - Forecast validation metrics (`mae`, `rmse`) remain `None` (`N/A` in UI) when an item has fewer than `14` observed days or fewer than `5` active sale days (`MED-015`).

---

## 4. What to Tell Your Mentor About Scope

> *"We purposefully designed MedStock Analytics as an operational decision-support system for pharmacy stock management, not a clinical assistant or autonomous buyer. Pharmacists stay in complete control of clinical dispensing and final purchase approvals."*
