# 15. Limitations & Future Scope (Honest Academic Scope)

A strong B.Tech major-project defense shows complete self-awareness of system boundaries alongside realistic engineering upgrades. Below is the verified separation between **currently implemented limitations** and **planned future enhancements**.

---

## 1. Current Verified System Limitations

| Area | Honest Limitation in Current Implementation | Where Visible in Repo |
| :--- | :--- | :--- |
| **Synthetic vs. Real Clinic Data** | The preloaded 180-day sales history (`15` SKUs, `3` suppliers) is algorithmically generated via `np.random.default_rng(42)` Poisson sampling, **not** empirical sales from a real retail pharmacy. Accuracy scores on real noisy receipts have not been benchmarked. | [services/demo_data_service.py](../services/demo_data_service.py) |
| **Univariate Forecasting Only** | Candidate models (`Moving Average`, `ExponentialSmoothing`, `Ridge` lag/calendar) use past daily demand only. They cannot anticipate exogenous shocks such as disease outbreaks (dengue/flu waves), doctor prescribing changes, promotional campaigns, or holidays beyond past seasonal averages. | [services/forecasting_service.py](../services/forecasting_service.py) (`ForecastResult.model_limitations`) |
| **Uncensored Stockout Assumption** | Historical zero-sale days when store had activity are recorded as `0` demand rather than adjusting for days when an item actually hit zero shelf stock (constrained demand censorship). | [services/forecasting_service.py](../services/forecasting_service.py) lines 121–125 |
| **Single-Location Scope & No Auth** | Schema tracks one single pharmacy/clinic inventory without branch IDs, user login accounts, or Role-Based Access Control (RBAC). Consequently, geographic/regional analytics are intentionally omitted. | [models/database_models.py](../models/database_models.py), [pages/1_Dashboard.py](../pages/1_Dashboard.py) line 545 |
| **Cloud SQLite Persistence & Driver Note** | Local SQLite resets between container restarts on Streamlit Community Cloud; `pymysql` for MySQL is optional and not prelisted in `requirements.txt`. | [database.py](../database.py), [requirements.txt](../requirements.txt) |
| **Unexecuted Notebook Outputs** | `notebooks/01`–`05` hold valid runnable Python code cells, but saved notebook cell outputs are cleared (`with_outputs=0`), though rendered figures exist inside [visualizations/](../visualizations/). | [notebooks/](../notebooks/) |
| **Intentional Operational Guardrails** | System intentionally withholds clinical advice, medicine substitutions, and autonomous supplier API ordering. Human pharmacy staff approve all orders. | [app.py](../app.py), [pages/6_Stock_Alerts.py](../pages/6_Stock_Alerts.py), [pages/8_Project_Information.py](../pages/8_Project_Information.py) |

---

## 2. Planned Future Scope (*Planned — Not Yet Implemented*)

> **Important Viva Rule:** Always explicitly preface every item below with *"Future enhancement / planned"* so no examiner thinks an unbuilt module already exists.

1. **Real-World POS Pilot & Validation *(Planned)*:** Ingest anonymized multi-year point-of-sale data via the existing ETL pipeline to benchmark MAE/RMSE on real intermittent pharmacy demand.
2. **External Managed PostgreSQL / MySQL Cloud Persistence *(Planned)*:** Pair hosted Supabase/RDS PostgreSQL (`psycopg2-binary`) or cloud MySQL with scheduled automated backups for permanent multi-session SaaS persistence.
3. **Authentication & Role-Based Access Control *(Planned)*:** Add pharmacist vs. storekeeper vs. administrator login roles (`RBAC`) tracking which user authorized stock adjustments or write-offs in `stock_movements`.
4. **Exogenous & Probabilistic Demand Modeling *(Planned)*:** Incorporate external features (public holidays, local clinic patient load, seasonal weather/morbidity spikes) and intermittent demand methods (Croston's / TSB) for ultra-slow medicines.
5. **Barcode / QR Scanner POS Integration *(Planned)*:** Scan GS1 batch barcodes directly on Page 2 & Page 3 to auto-populate `batch_number` and `expiry_date` and speed up FEFO checkouts.
6. **Multi-Branch Inventory Transfers & Supplier Reliability Scoring *(Planned)*:** Suggest inter-branch stock rebalancing (moving nearing-expiry slow stock from low-demand clinics to high-demand clinics) and measure actual vs. quoted supplier delivery lead times.
7. **Automated Digest Notifications *(Planned)*:** Send scheduled email/WhatsApp summaries of Critical Low Stock and 30-day High-Risk expiry batches *(still strictly requiring human purchase confirmation)*.

---

## 3. What to Say to Your Mentor
> *"Right now, MedStock Analytics is validated end-to-end on clean relational logic and deterministic synthetic data (`seed=42`). Its intentional limitations are single-clinic scope, univariate demand forecasting without exogenous epidemic variables, ephemeral cloud SQLite storage unless pointed at MySQL/PostgreSQL, and human-only ordering approval. Our clear Phase 2 roadmap covers real POS validation, RBAC login control, managed PostgreSQL hosting, and barcode-assisted batch scanning."*
