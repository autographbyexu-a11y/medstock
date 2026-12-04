# System Architecture Diagram

This diagram illustrates the actual modular four-layer architecture implemented in `MedStock_Analytics/`: Presentation (`app.py`, `pages/`, `utils/`), Business Logic Services (`services/`), Relational Persistence (`database.py`, `models/`), and Local Storage Artifacts (`data/`, `reports/`, SQLite DB / MySQL).

```mermaid
flowchart TB
    subgraph UI["Presentation Layer (Streamlit Multi-Page App)"]
        APP["app.py — Navigation Shell & Bootstrap"]
        P1["pages/1_Dashboard.py — Snapshot KPIs & Plotly EDA"]
        P2["pages/2_Inventory.py — CRUD, Batches & Adjustments"]
        P3["pages/3_Sales_and_Purchases.py — FEFO Billing & POs"]
        P4["pages/4_Demand_Forecasting.py — Forecast Curves & MAE/RMSE"]
        P5["pages/5_Expiry_Risk.py — Batch FEFO Risk Simulator"]
        P6["pages/6_Stock_Alerts.py — Alerts & Reorder Quantities"]
        P7["pages/7_Data_Management.py — ETL Upload, Templates & Exports"]
        P8["pages/8_Project_Information.py — Group G411 & Team Roles"]
        UIH["utils/ui_helpers.py — CSS Theme, KPI Cards, Plotly Theme, Bootstrap"]
    end

    subgraph SVC["Service / Domain Logic Layer (services/)"]
        INV["inventory_service.py — Medicines/Suppliers/Batches & Stock Adjustments"]
        SLS["sales_service.py — FEFO Allocation Preview & Transactional Sales/Purchases"]
        ANL["analytics_service.py — Snapshot KPIs, Trends, Turnover & Supplier Spend"]
        ML["forecasting_service.py — Gap Policy, Chronological Split, MA/ES/Ridge"]
        EXP["expiry_service.py — Sequential Daily FEFO Expiry Simulation"]
        REO["reorder_service.py — Safety Stock, Reorder Point & Alert Classification"]
        ETL["etl_service.py — CSV/XLSX Standardization & Row-Level Validation"]
        EXPT["export_service.py — CSV/Excel Workbook Serialization"]
        DEMO["demo_data_service.py — Deterministic Synthetic Seeder (Seed 42)"]
        EXC["exceptions.py — ValidationError, BusinessRuleError, InsufficientStockError"]
    end

    subgraph DATA["Persistence & Configuration Layer"]
        CFG["config.py — .env Loader, Paths, Thresholds, Metadata"]
        DBM["database.py — SQLAlchemy Engine, Session Context, PRAGMA Foreign Keys"]
        ORM["models/database_models.py — 7 Normalized ORM Tables & CheckConstraints"]
    end

    subgraph STORE["Storage Layer"]
        DB[("SQLite medstock_analytics.db / MySQL via DATABASE_URL")]
        RAW["data/raw/ — Archived Original Uploads"]
        PROC["data/processed/ — Cleaned Validated CSVs"]
        TPL["data/templates/ — 10 CSV/XLSX Templates"]
        REP["reports/ — ETL Rejection CSVs & team_roles.json"]
    end

    APP --> UIH
    P1 --> ANL
    P1 --> ML
    P2 --> INV
    P3 --> SLS
    P3 --> INV
    P4 --> ML
    P5 --> EXP
    P6 --> REO
    P7 --> ETL
    P7 --> EXPT
    P7 --> DEMO
    P8 --> CFG

    ANL --> ML
    ANL --> EXP
    ANL --> REO
    ANL --> INV
    ANL --> SLS
    EXP --> ML
    EXP --> INV
    REO --> ML
    REO --> INV
    SLS --> INV
    ETL --> INV
    ETL --> SLS
    DEMO --> INV
    DEMO --> SLS

    INV --> EXC
    SLS --> EXC
    ETL --> EXC
    ML --> EXC

    INV --> ORM
    SLS --> ORM
    ML --> ORM
    ETL --> ORM
    DEMO --> ORM
    UIH --> DBM
    DBM --> CFG
    DBM --> ORM
    ORM --> DB

    ETL --> RAW
    ETL --> PROC
    ETL --> REP
    ETL --> TPL
    P8 --> REP
```

## Key Architectural Takeaways
1. **Strict Separation of Concerns:** Streamlit pages (`pages/*.py`) never construct raw SQL queries; they call domain functions inside `services/*.py` within `with get_session() as session:`.
2. **Single-Pass Forecast Sharing:** `compute_dashboard_snapshot()` computes `forecast_cache` once per snapshot and passes it into both `evaluate_batch_expiry_risk()` and `evaluate_replenishment_alerts()` to avoid redundant model retraining.
3. **Database Portability:** `database.py` abstracts SQLite and MySQL behind SQLAlchemy 2.0 ORM models (`models/database_models.py`) and `DATABASE_URL`.
