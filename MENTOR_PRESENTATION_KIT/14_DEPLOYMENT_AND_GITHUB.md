# 14. Deployment, GitHub Workflow & Environment Guide

This document explains version control (`Git` & `GitHub`), dependency packaging, Windows PowerShell startup commands, environment variables, and Streamlit Community Cloud deployment for **MedStock Analytics**.

---

## 1. Repository, Git & GitHub Setup

- **Remote Repository:** `https://github.com/autographbyexu-a11y/medstock.git`
- **Primary Branch:** `main`
- **Prior Baseline Commits:**
  - `d2dcbb4`: Initial complete project baseline
  - `5d54dcc`: Presentation readiness polish & Group G411 role assignments

### What Is Tracked vs. Ignored (`.gitignore`)
Look at [.gitignore](../.gitignore) so local secrets and temporary artifacts never leak into GitHub:
- **Ignored (`NOT pushed`):** `.venv/`, `.env` *(secrets & DB credentials)*, `*.db` / `*.sqlite` *(local SQLite file `medstock_analytics.db`)*, uploaded user files inside `data/raw/*.csv|xlsx`, cleaned exports in `data/processed/*.csv|xlsx`, generated `reports/*.csv`, `.pytest_cache/`, `__pycache__/`.
- **Tracked (`pushed to GitHub`):** All Python code (`app.py`, `config.py`, `database.py`, `models/`, `services/`, `utils/`, `pages/`), `tests/`, `notebooks/`, pre-built `visualizations/*.png`, `data/templates/`, `data/demo/`, `.env.example`, `requirements.txt`, `README.md`, and explicitly **`!reports/team_roles.json`** plus folder `.gitkeep` markers.

---

## 2. Exact Working Launch Commands (Windows PowerShell)

```powershell
# 1. Open the MedStock_Analytics project folder
cd "c:\Users\parthranjan\OneDrive\Desktop\major project\MedStock_Analytics"

# 2. First-time setup (if .venv does not exist yet): create & install packages
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Run the automated Pytest verification suite
pytest -v

# 4. Launch the Streamlit application (main entrypoint MUST be app.py)
streamlit run app.py
```

---

## 3. Dependencies (`requirements.txt`) & Environment Variables (`.env.example`)

### Core `requirements.txt` Packages (11 Dependencies)
`streamlit>=1.50.0`, `pandas>=2.2.0`, `numpy>=1.26.0`, `scikit-learn>=1.5.0`, `statsmodels>=0.14.2`, `plotly>=5.22.0`, `matplotlib>=3.9.0`, `seaborn>=0.13.2`, `sqlalchemy>=2.0.30`, `openpyxl>=3.1.5`, `pytest>=8.3.0`.
*(Note: No external paid API keys or GPU libraries are required.)*

### Environment Variables ([.env.example](../.env.example), loaded by `config.py`)
Copy `.env.example` to `.env` to override defaults without editing Python source code:
- `DATABASE_URL=sqlite:///medstock_analytics.db` *(default)* or `mysql+pymysql://username:password@localhost:3306/medstock_analytics` *(requires manual `pip install pymysql`)*.
- `AUTO_SEED_DEMO_DATA=true` and `DEMO_RANDOM_SEED=42`.
- `CURRENCY_SYMBOL=₹`.
- Expiry thresholds: `APPROACHING_EXPIRY_DAYS=90`, `HIGH_RISK_PCT_THRESHOLD=50.0`, `HIGH_RISK_DAYS_THRESHOLD=30`, `MEDIUM_RISK_PCT_THRESHOLD=15.0`, `MEDIUM_RISK_DAYS_THRESHOLD=60`, `EXPIRY_POLICY_BUFFER_DAYS=0`.
- Replenishment defaults: `DEFAULT_SAFETY_STOCK_DAYS=7`, `EXCESS_STOCK_DAYS_THRESHOLD=90`.

---

## 4. Streamlit Community Cloud Deployment

MedStock Analytics is deployed on Streamlit Community Cloud using GitHub integration:
- **Repository:** `autographbyexu-a11y/medstock`
- **Branch:** `main`
- **Main file path:** **`app.py`**
  > *Important Setup Note:* Streamlit Cloud's deployment form defaults the Main file path textbox to `streamlit_app.py` (which shows *"This file does not exist"*). Changing the path to **`app.py`** resolves the error immediately because [app.py](../app.py) is our multi-page router (`st.navigation`).
- **Live Cloud URL:** `https://medstock-gd7dbwfcf7zlc3m2tjf2g3.streamlit.app` *(demonstrated running online on the `main` branch)*.

---

## 5. SQLite Cloud Persistence Limitation vs. PostgreSQL / MySQL

| Storage Backend | Best Use Case | Behavior on Streamlit Cloud | Configuration / Status |
| :--- | :--- | :--- | :--- |
| **SQLite** *(Default)* | Local demos, single-PC clinics, academic viva evaluation | **Ephemeral disk:** When a Streamlit Cloud container restarts or sleeps, newly added sales/uploads are lost and `AUTO_SEED_DEMO_DATA=true` re-seeds fresh demo records cleanly on next boot. Also uses single-writer file locking. | Zero setup (`sqlite:///medstock_analytics.db`) |
| **MySQL** | Persistent multi-user pharmacy database | Persistent across app redeploys; handles concurrent connections safely (`pool_pre_ping=True` built into `database.py` line 38). | Supported via `DATABASE_URL=mysql+pymysql://...` *(requires adding/installing `pymysql`)* |
| **PostgreSQL** *(Planned)* | Production cloud hosting (e.g., Neon, Supabase, RDS) | Industry-standard persistent ACID RDBMS for cloud deployments with concurrent row-level locking and automated backups. | **Planned / Future Enhancement** (SQLAlchemy ORM models are compatible; requires `psycopg2-binary` and live integration testing) |

---

## 6. Standard Git Push Workflow (Non-Destructive)
```powershell
git status
git add <specific-files-or-folder>
git commit -m "meaningful message"
git push origin main
```
Never force-push (`git push --force`) shared branches.
