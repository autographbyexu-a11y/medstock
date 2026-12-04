# MedStock Analytics — Zero-to-Hero Mentor Presentation & Viva Knowledge Kit

> **Project:** MedStock Analytics (*An Intelligent Medicine Inventory Analytics and Predictive Stock Management System*)  
> **Institution:** GLA University, Mathura — Department of Computer Science and Engineering (B.Tech CSE, Session 2026–27)  
> **Group:** G411 | **Supervisor:** Mr. Tapan Kant  
> **Team Members:** Ankit Sengar, Bharat Kumar, Om Babu, Parth Ranjan Gaur, Shwetank  
> **Notice on Data:** Preloaded database records are **SYNTHETIC DEMO DATA** generated deterministically with random seed `42` for academic demonstration and validation only. They are not real clinic or pharmacy records.

---

## How to Use This Kit Tomorrow

Whether you have **20 minutes right before your presentation** or **2–3 hours tonight** for complete mastery, follow one of the two study tracks below.

### Fast Track (30–45 Minutes Before Mentor Meeting)
1. Read [18_QUICK_REVISION_NOTES.md](./18_QUICK_REVISION_NOTES.md) — high-yield cheat sheet (formulas, tables, key function names, launch commands).
2. Read [16_PROJECT_PRESENTATION_SCRIPT.md](./16_PROJECT_PRESENTATION_SCRIPT.md) out loud twice — exact 30s, 1m, 2m, 3m, 5m live demo, and conclusion script.
3. Skim Top 30 Q&A in [17_MENTOR_VIVA_QUESTIONS.md](./17_MENTOR_VIVA_QUESTIONS.md) + [diagrams/system_architecture.md](./diagrams/system_architecture.md).

### Full Mastery Track (Zero-to-Hero Tonight)
Work through the documents sequentially from foundation concepts (`01`–`04`), core data & backend engineering (`05`–`07`), predictive intelligence (`08`–`10`), UI & source code (`11`–`12`), verification & deployment (`13`–`15`), and viva defense (`16`–`19`).

---

## Complete Document Index

### Foundation & Concepts
| File | Topic | Key Focus |
| :--- | :--- | :--- |
| [01_PROJECT_FROM_ZERO.md](./01_PROJECT_FROM_ZERO.md) | Absolute-Zero Guide | 14 core domain & tech concepts with definitions, analogies, MedStock usage & viva answers |
| [02_PROBLEM_STATEMENT_AND_OBJECTIVES.md](./02_PROBLEM_STATEMENT_AND_OBJECTIVES.md) | Problem & Objectives | Small-pharmacy pain points, 7 core project objectives, strict non-clinical & non-automated guardrails |
| [03_COMPLETE_SYSTEM_ARCHITECTURE.md](./03_COMPLETE_SYSTEM_ARCHITECTURE.md) | System Architecture | Layered modular design, UI-to-service-to-DB data lifecycle, package boundaries |
| [04_TECHNOLOGY_STACK_EXPLAINED.md](./04_TECHNOLOGY_STACK_EXPLAINED.md) | Technology Stack | Every library in `requirements.txt` (`Streamlit`, `Pandas`, `Statsmodels`, `Scikit-learn`, `SQLAlchemy`, `Plotly`, `Pytest`) |

### Database, ETL & Exploratory Analytics
| File | Topic | Key Focus |
| :--- | :--- | :--- |
| [05_DATABASE_AND_SQL_EXPLAINED.md](./05_DATABASE_AND_SQL_EXPLAINED.md) | Relational Schema & SQL | All 7 tables in `models/database_models.py`, PK/FKs, constraints, transactions, SQL queries, MySQL portability |
| [06_DATA_ENGINEERING_AND_ETL.md](./06_DATA_ENGINEERING_AND_ETL.md) | ETL Pipeline | CSV/Excel parsing, header standardization, date/numeric checks, rejection logs, `data/raw/` vs `data/processed/` |
| [07_EXPLORATORY_DATA_ANALYSIS.md](./07_EXPLORATORY_DATA_ANALYSIS.md) | EDA & KPIs | Monthly/daily sales, fast vs slow movers, inventory turnover rule, category stock, supplier spend, real DB numbers |

### Predictive ML, FEFO & Replenishment Engines
| File | Topic | Key Focus |
| :--- | :--- | :--- |
| [08_MACHINE_LEARNING_AND_FORECASTING.md](./08_MACHINE_LEARNING_AND_FORECASTING.md) | Demand Forecasting | Gap policy, chronological split (no leakage), Moving Avg, Exponential Smoothing, Ridge Regression, MAE/RMSE, CI bands |
| [09_FEFO_AND_EXPIRY_RISK.md](./09_FEFO_AND_EXPIRY_RISK.md) | FEFO & Expiry Risk | FIFO vs FEFO, sequential batch consumption (no double counting), numeric walkthrough, threshold rules |
| [10_INVENTORY_AND_REPLENISHMENT.md](./10_INVENTORY_AND_REPLENISHMENT.md) | Stock & Replenishment | Stock-in/out CRUD, immutable `StockMovement` log, safety stock & reorder-point math, expired-exclusion rules |

### Codebase, Dashboard, Testing & Operations
| File | Topic | Key Focus |
| :--- | :--- | :--- |
| [11_STREAMLIT_DASHBOARD_WALKTHROUGH.md](./11_STREAMLIT_DASHBOARD_WALKTHROUGH.md) | All 8 Streamlit Pages | UI inputs, filters, service calls, outputs & live mentor demo checklist for Pages 1–8 |
| [12_COMPLETE_CODEBASE_WALKTHROUGH.md](./12_COMPLETE_CODEBASE_WALKTHROUGH.md) | File-by-File Source Map | Actual modules, signatures, return types & call graph across `app.py`, `config.py`, `database.py`, `models/`, `services/`, `utils/` |
| [13_TESTING_AND_EVALUATION.md](./13_TESTING_AND_EVALUATION.md) | Testing & Pytest | Unit vs integration vs AppTest smoke testing, real `16 passed` test breakdown (`tests/*.py`), model evaluation |
| [14_DEPLOYMENT_AND_GITHUB.md](./14_DEPLOYMENT_AND_GITHUB.md) | Git, GitHub & Cloud | `.venv`, Windows commands, `.env` variables, Streamlit Cloud deployment, SQLite ephemeral caveat vs MySQL/PostgreSQL |
| [15_LIMITATIONS_AND_FUTURE_SCOPE.md](./15_LIMITATIONS_AND_FUTURE_SCOPE.md) | Limitations & Scope | Honest limitations (synthetic seed data, univariate ML, single-branch, ethical guardrails) & future enhancements |

### Presentation, Defense & Team Ownership
| File | Topic | Key Focus |
| :--- | :--- | :--- |
| [16_PROJECT_PRESENTATION_SCRIPT.md](./16_PROJECT_PRESENTATION_SCRIPT.md) | Speaking Script | Ready-to-deliver 30s intro, 1m problem, 2m tech, 3m architecture/ML, 5m live demo, and closing remarks |
| [17_MENTOR_VIVA_QUESTIONS.md](./17_MENTOR_VIVA_QUESTIONS.md) | 100+ Viva Questions | 105 categorized mentor & examiner questions with short viva answers, deep explanations, MedStock examples & hard follow-ups |
| [18_QUICK_REVISION_NOTES.md](./18_QUICK_REVISION_NOTES.md) | 20-Min Cheat Sheet | Compact summary of definitions, formulas, 7 tables, key functions, test scenarios & commands |
| [19_TEAM_CONTRIBUTION.md](./19_TEAM_CONTRIBUTION.md) | Team Contributions | GLA Group G411 metadata, 5 functional tracks, repository role allocation & editable Page 8 workflow |

---

## Architecture & Workflow Diagrams (`diagrams/`)
| Diagram File | Visualizes |
| :--- | :--- |
| [diagrams/system_architecture.md](./diagrams/system_architecture.md) | Complete 4-tier architecture connecting Streamlit pages, services, ORM, database & storage directories |
| [diagrams/database_er_diagram.md](./diagrams/database_er_diagram.md) | Normalized 7-table ER diagram matching `models/database_models.py` columns, keys & cardinalities |
| [diagrams/application_workflow.md](./diagrams/application_workflow.md) | Runtime bootstrap (`init_db`, template generation, demo seeding) and 8-page user navigation flow |
| [diagrams/forecasting_workflow.md](./diagrams/forecasting_workflow.md) | Time-series gap detection, sufficiency gate, chronological split, 3-model race & RMSE selection |
| [diagrams/expiry_risk_workflow.md](./diagrams/expiry_risk_workflow.md) | Sequential FEFO day-by-day consumption loop preventing demand double-counting across batches |
| [diagrams/data_flow.md](./diagrams/data_flow.md) | ETL ingestion pipeline (`data/raw/` -> `data/processed/` -> DB) & transactional sale/dashboard flow |

---

## Quick Launch Commands (Windows PowerShell)

```powershell
# 1. Enter repository root
cd "c:\Users\parthranjan\OneDrive\Desktop\major project\MedStock_Analytics"

# 2. Activate virtual environment
.\.venv\Scripts\activate

# 3. Verify all automated tests before viva
pytest -v

# 4. Run Streamlit web application
streamlit run app.py
```
