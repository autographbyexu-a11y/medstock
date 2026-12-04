# 04. Technology Stack Explained

Every dependency in [requirements.txt](../requirements.txt) was selected to maximize local reliability, transparency, academic rigor, and ease of deployment without paid cloud APIs or GPU hardware.

---

## Complete Stack Inventory (Verified from `requirements.txt` & `.venv`)

| Layer | Technology | Declared Minimum | Verified Local Version | Why Chosen Over Alternatives | Where Used in Repo |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Language** | Python | `3.11+` | `3.12.1` | Rich data-science ecosystem, clean dataclasses & type annotations | Entire codebase |
| **Web UI** | **Streamlit** | `>=1.50.0` | `1.68.0` | Rapid multi-page Python data dashboards with zero JS boilerplate; eliminates separate FastAPI+React overhead | `app.py`, `pages/1`–`8`, `utils/ui_helpers.py` |
| **Data Wrangling** | **Pandas** | `>=2.2.0` | `3.1.2` | Vectorized groupby aggregations, date/numeric coercion, CSV/Excel I/O | All `services/*.py` & `notebooks/` |
| **Numerical Math** | **NumPy** | `>=1.26.0` | Installed | Poisson synthetic simulation (`default_rng`), array clipping, lag math, residual `std` | `forecasting_service.py`, `demo_data_service.py`, `etl_service.py` |
| **Classical ML & Metrics** | **Scikit-learn** | `>=1.5.0` | `1.9.1` | `Ridge` linear regression + regularized lag/calendar features + `mean_absolute_error` & `root_mean_squared_error` | `services/forecasting_service.py` |
| **Time-Series Stats** | **Statsmodels** | `>=0.14.2` | `0.15.0` | Industry-standard state-space `ExponentialSmoothing` (Holt-Winters) & `SimpleExpSmoothing` | `services/forecasting_service.py` |
| **Interactive Charts** | **Plotly** | `>=5.22.0` | `7.2.0` | Native zoomable/hoverable interactive charts inside Streamlit (`go.Figure`, `px.bar`, `px.line`, `px.histogram`) | `pages/1, 3, 4, 5, 6`, `utils/ui_helpers.py` |
| **Static Charts** | **Matplotlib & Seaborn** | `>=3.9.0` / `>=0.13.2` | Installed | High-DPI publication-ready PNG figures generated from exploratory & ML notebooks | `notebooks/03, 04, 05`, `visualizations/*.png` |
| **Database & ORM** | **SQLite + SQLAlchemy** | `>=2.0.30` | `2.1.9` | Zero-config local file DB (`medstock_analytics.db`) with ORM portability to MySQL via `DATABASE_URL` | `database.py`, `models/database_models.py`, services |
| **Excel Engine** | **OpenPyXL** | `>=3.1.5` | Installed | Reads `.xlsx` uploads as text and writes multi-sheet formatted Excel reports (`Report` + `Metadata`) | `etl_service.py`, `export_service.py` |
| **Automated QA** | **Pytest** | `>=8.3.0` | `9.2.0` | Clean fixture isolation (`tmp_path`), exception assertions (`pytest.raises`), and Streamlit `AppTest` automation | `tests/conftest.py`, `tests/test_*.py` |

---

## Detailed Explanation of Key Stack Choices (Viva Ready)

### 1. Why Streamlit Direct Architecture Instead of FastAPI + React?
- **Question Mentors Ask:** *"Why didn't you build a separate REST API backend and React frontend?"*
- **Strong Answer:** *"The project goal specifically targets an internal data analytics, forecasting, and inventory decision-support tool for small clinics without unnecessary infrastructure complexity. Streamlit natively compiles Python services, DataFrames, and Plotly charts into an interactive web UI (`st.navigation` across 8 pages), while keeping business rules strictly decoupled inside modular `services/*.py` functions. Because `services/` returns pure Python objects and DataFrames without depending on Streamlit, exposing REST endpoints via FastAPI later would require only thin wrapper routes."*

### 2. Why SQLAlchemy 2.0 + SQLite Default (with `DATABASE_URL`)?
- **Simple Reason:** An evaluator running the project on any laptop shouldn't have to install or configure a MySQL server just to see the dashboard work. SQLite stores the entire relational database in `medstock_analytics.db` with `PRAGMA foreign_keys=ON` enabled cleanly on every connection (`database.py` lines 21–25).
- **Enterprise Readiness:** Because all queries go through SQLAlchemy 2.0 `select()` ORM statements and `_resolve_database_url()` accepts `DATABASE_URL` from `.env`, switching to MySQL (`mysql+pymysql://...` with `pool_pre_ping=True`) requires **zero** Python code changes.

### 3. Why Statsmodels & Scikit-learn Instead of Deep Learning (LSTM / Prophet)?
- **Practical ML Engineering Reason:** Small pharmacies typically have `30–180` daily data points per SKU (like our 180-day synthetic dataset, or `6` days for a new launch like `MED-015`). Deep neural networks (LSTM/Transformers) severely overfit tiny univariate series and require heavy dependencies or GPUs.
- **Right-Sized Models:**
  - `Moving Average (7-Day)` provides an interpretable baseline.
  - `Statsmodels ExponentialSmoothing` (Holt-Winters damped additive / SimpleExpSmoothing) captures level, damped trend, and 7-day weekly seasonality cleanly on short series.
  - `Scikit-learn Ridge(alpha=5.0)` captures autoregressive lags (`lag_1`, `lag_7`, rolling means) and cyclical weekday features (`sin/cos`) with L2 regularization to prevent overfitting when `>= 30` training days exist.

### 4. Why Plotly for Dashboard & Matplotlib/Seaborn for Notebooks?
- **Dashboard (`Plotly`):** Pharmacists interact directly with dashboards — hovering unified tooltips (`hovermode="x unified"`), inspecting 95% confidence bands, and filtering SKUs cleanly inside Streamlit (`st.plotly_chart(..., width="stretch")`).
- **Notebooks (`Matplotlib` / `Seaborn`):** Generate crisp static `150 DPI` PNG figures stored in `visualizations/` (`eda_sales_overview.png`, `demand_forecast_med001.png`, `expiry_exposure_by_category.png`) suitable for B.Tech thesis documents and PowerPoint slides.

### 5. Why OpenPyXL + Pandas (`dtype=str` on Ingestion)?
- Pandas normally auto-infers column types (`read_csv`), which can silently corrupt numeric IDs, drop leading zeroes, or convert invalid dates into `NaT` silently.
- Passing `dtype=str` (`etl_service.py` line 265–267) paired with `openpyxl` forces raw text inspection row-by-row so `validate_and_transform()` produces crystal-clear per-row errors instead of cryptic parser crashes.
