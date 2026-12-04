# End-to-End Data Flow Diagram (ETL & Live Transactions)

Illustrates both data ingestion paths (CSV/Excel ETL uploads & UI transactions) and how stored database rows flow back through analytical services to Plotly charts and downloadable CSV/Excel reports.

```mermaid
flowchart LR
    subgraph EXT["External Inputs"]
        CSV["Uploaded .csv / .xlsx Files"]
        UIFORM["Streamlit Forms (Medicines, Suppliers, Sales, Purchases, Adjustments)"]
    end

    subgraph INGEST["Ingestion & Integrity Validation"]
        READ["etl_service.read_tabular_file(dtype=str)"]
        ARCHRAW[("data/raw/*.csv|.xlsx (Original Preserved)")]
        VAL["etl_service.validate_and_transform() — Aliases, Dates, Numerics, Dups, FK Check"]
        ARCHPROC[("data/processed/*_cleaned.csv")]
        ARCHREP[("reports/data_quality_*.csv")]
        FEFO["sales_service.preview_fefo_allocation() & record_sale()"]
        TX["Transactional DB Mutations (get_session Context)"]
    end

    subgraph DB["Relational Store"]
        SQLDB[("7 SQLAlchemy Tables: medicines, suppliers, batches, sales, sale_items, purchases, stock_movements")]
    end

    subgraph ANALYTICS["Analytical Compute Layer"]
        SNAP["analytics_service.compute_dashboard_snapshot()"]
        MLENG["forecasting_service.forecast_all_medicines_summary()"]
        EXPENG["expiry_service.evaluate_batch_expiry_risk()"]
        REOENG["reorder_service.evaluate_replenishment_alerts()"]
    end

    subgraph OUT["Outputs & Reporting"]
        DASH["Plotly Charts, 6 KPIs & Filterable Tables"]
        DL["export_service — CSV & Multi-Sheet Excel (.xlsx with Metadata Sheet)"]
    end

    CSV --> READ
    READ --> ARCHRAW
    READ --> VAL
    VAL --> ARCHPROC
    VAL --> ARCHREP
    VAL -->|"User clicks Commit Accepted Rows"| TX

    UIFORM --> FEFO
    UIFORM --> TX
    FEFO --> TX
    TX -->|"Atomic Commit or Auto-Rollback"| SQLDB

    SQLDB --> SNAP
    SNAP --> MLENG
    MLENG --> EXPENG
    MLENG --> REOENG
    SNAP --> DASH
    DASH --> DL
```
