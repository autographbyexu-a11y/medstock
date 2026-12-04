# 19. Team Contribution & Project Governance (Group G411)

This file accurately reflects the academic metadata stored in [config.py](../config.py) (`PROJECT_METADATA` & `TEAM_ROLE_DEFINITIONS`), the live role assignments committed in [reports/team_roles.json](../reports/team_roles.json) (`commit 5d54dcc`), and the interactive role management workflow built into [pages/8_Project_Information.py](../pages/8_Project_Information.py).

---

## 1. Official Academic Project Details (`config.py`, Lines 129–145)

| Field | Value |
| :--- | :--- |
| **Project Title** | MedStock Analytics — *An Intelligent Medicine Inventory Analytics and Predictive Stock Management System* |
| **University** | GLA University, Mathura |
| **Department** | Department of Computer Science and Engineering |
| **Course & Session** | B.Tech CSE, Session `2026–27` |
| **Group Number** | `G411` |
| **Supervisor** | **Mr. Tapan Kant** |
| **Project Group Members** *(Alphabetical Catalog Order)* | 1. Ankit Sengar<br>2. Bharat Kumar<br>3. Om Babu<br>4. Parth Ranjan Gaur<br>5. Shwetank |

---

## 2. Explanation of the Five Core Project Work Tracks (`TEAM_ROLE_DEFINITIONS`)

Our codebase separates cleanly into **five engineering work tracks** (`config.py`, lines 147–194):

### Track 1: Lead & Main Developer — Full-Stack Architecture & Backend
- **Repository Key:** `member_4_backend_developer`
- **Technical Scope:** Overall 4-layer application architecture (`app.py`, `config.py`, `database.py`), normalized 7-table SQLAlchemy schema & constraints (`models/database_models.py`), transactional FEFO batch deduction (`services/sales_service.py`), stock safety rules (`services/inventory_service.py`), sequential expiry simulation (`services/expiry_service.py`), replenishment logic (`services/reorder_service.py`), GitHub version control, and cloud deployment readiness.

### Track 2: Data Engineer
- **Repository Key:** `member_1_data_engineer`
- **Technical Scope:** Deterministic synthetic dataset generation (`services/demo_data_service.py`, seed `42`), standardized 5-schema template generation (`data/templates/`), raw string CSV/Excel ingestion (`services/etl_service.py`), strict date/numeric/duplicate/FK validation, `data/raw/` vs. `data/processed/` lineage separation, `reports/data_quality_*.csv` logging, and [notebooks/01](../notebooks/01_data_generation_and_collection.ipynb) & [notebooks/02](../notebooks/02_data_preprocessing_and_etl.ipynb).

### Track 3: ML & Forecasting Developer
- **Repository Key:** `member_3_ml_developer`
- **Technical Scope:** Continuous daily demand reconstruction (`build_daily_demand_series()`), reporting-gap vs. active-zero separation, sufficiency fallback (`>=14` obs / `>=5` active), chronological train/test evaluation without leakage, 3-model comparison (Moving Average 7D, Statsmodels Holt-Winters / SimpleExpSmoothing, Scikit-learn `Ridge(alpha=5.0)` lag+calendar), out-of-sample MAE/RMSE selection, 95% confidence bands (`services/forecasting_service.py`), and [notebooks/04](../notebooks/04_demand_forecasting.ipynb).

### Track 4: Data Analyst & Visualization Lead
- **Repository Key:** `member_2_data_analyst`
- **Technical Scope:** Snapshot KPI aggregation & multi-filter analytics (`services/analytics_service.py`), monthly/daily demand trends, top-7 vs. slow-7 medicine velocity, turnover ratio gating (`>=14` active days), category stock & expiry summaries, supplier purchase spend, interactive Plotly dashboard styling (`utils/ui_helpers.py`), static Matplotlib/Seaborn figures in [visualizations/](../visualizations/), and [notebooks/03](../notebooks/03_exploratory_data_analysis.ipynb) & [notebooks/05](../notebooks/05_expiry_risk_analysis.ipynb).

### Track 5: Frontend & QA Testing Developer
- **Repository Key:** `member_5_dashboard_developer`
- **Technical Scope:** Streamlit 8-page multi-tab layout (`pages/1_Dashboard.py`–`pages/8_Project_Information.py`), interactive form UX & session-state FEFO invoice cart, helpful empty states & error alerts, CSV/Excel report export controls (`services/export_service.py`), and automated Pytest verification (`tests/conftest.py` and `tests/test_*.py` including `AppTest` smoke validation).

---

## 3. Current Committed Role Assignments (`reports/team_roles.json`)

As recorded in commit `5d54dcc` inside [reports/team_roles.json](../reports/team_roles.json):

| Position / Role (`config.py`) | Assigned Team Member (`team_roles.json`) | Primary Modules Owned |
| :--- | :--- | :--- |
| **Lead & Main Developer — Full-Stack Architecture & Backend** | **Parth Ranjan Gaur** | `app.py`, `database.py`, `models/`, `services/inventory_service.py`, `sales_service.py`, `expiry_service.py`, `reorder_service.py` |
| **Data Engineer** | **Shwetank** | `services/etl_service.py`, `demo_data_service.py`, `data/templates/`, `notebooks/01`, `02` |
| **ML & Forecasting Developer** | **Ankit Sengar** | `services/forecasting_service.py`, `notebooks/04` |
| **Data Analyst & Visualization Lead** | **Bharat Kumar** | `services/analytics_service.py`, `visualizations/`, `notebooks/03`, `05` |
| **Frontend & QA Testing Developer** | **Om Babu** | `pages/1`–`8`, `utils/ui_helpers.py`, `services/export_service.py`, `tests/test_*.py` |

---

## 4. Editable Governance Inside Page 8 (`pages/8_Project_Information.py`)

If faculty or group members want to adjust track assignments during review without touching code:
1. `_load_role_assignments()` (`pages/8_Project_Information.py`, line 29) reads `reports/team_roles.json`.
2. Opening **"Edit / Reassign Team Roles"** renders a validated selectbox per track (`Unassigned` + all 5 `PROJECT_METADATA['members']`).
3. Clicking **"Save Team Role Assignments"** calls `_save_role_assignments()` (line 44) to persist updated JSON to `reports/team_roles.json` immediately (`!reports/team_roles.json` is explicitly whitelisted in `.gitignore` so updates can be version-controlled cleanly).

> **Viva Note on Individual Ownership:** Regardless of primary role track, every team member must understand the end-to-end flow — database schema, FEFO logic, ETL checks, forecasting validation, expiry simulation, and tests — which is why all guides `01`–`18` in this kit walk through every single layer!
