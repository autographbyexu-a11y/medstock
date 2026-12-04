# Application Execution & User Navigation Workflow

Shows how MedStock Analytics boots up cleanly from `app.py` and routes requests across all 8 interactive pages.

```mermaid
flowchart TD
    START(["User runs streamlit run app.py"]) --> CFG["configure_page — Inject Healthcare CSS"]
    CFG --> INIT{"ensure_initialized()"}
    INIT -->|"init_db() OK"| TPL{"Templates exist in data/templates/?"}
    INIT -->|"DatabaseConnectionError"| ERR["Show DB Error & .env Help and Stop"]
    TPL -->|"No"| GENTPL["generate_all_template_files()"]
    TPL -->|"Yes"| SEED{"AUTO_SEED_DEMO_DATA & DB Empty?"}
    GENTPL --> SEED
    SEED -->|"Yes (first run)"| RUNSEED["seed_synthetic_demo_data(seed=42) -> 15 Meds, 3 Suppliers, 52 Batches, ~180d Sales"]
    SEED -->|"No (preserve existing records)"| NAV["Render Sidebar Brand & 8-Page st.navigation"]
    RUNSEED --> NAV

    NAV --> P1["Page 1: Dashboard (Snapshot KPIs, Filters, EDA, Alerts)"]
    NAV --> P2["Page 2: Inventory (Batches, Medicine/Supplier CRUD, Adjustments)"]
    NAV --> P3["Page 3: Sales & Purchases (FEFO Invoice Builder, POs, History)"]
    NAV --> P4["Page 4: Demand Forecasting (7/14/30d Curves, MA/ES/Ridge Backtest)"]
    NAV --> P5["Page 5: Expiry Risk (Thresholds & Sequential FEFO Simulation)"]
    NAV --> P6["Page 6: Stock Alerts (Safety Stock, Reorder Point, Flagged SKUs)"]
    NAV --> P7["Page 7: Data Import & Export (ETL Validation, Templates, 7 Reports)"]
    NAV --> P8["Page 8: About Project (Academic Info & team_roles.json)"]
```

## Non-Destructive Startup Design
Notice that `seed_synthetic_demo_data()` runs `database_is_empty(session)` first (`SELECT COUNT(medicine_id) FROM medicines`). If **any** medicine record already exists in `medstock_analytics.db`, seeding returns `{"seeded": 0, ...}` immediately — guaranteeing existing user edits and historical transactions are never overwritten.
