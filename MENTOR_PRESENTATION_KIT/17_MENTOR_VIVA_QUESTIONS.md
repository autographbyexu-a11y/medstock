# 17. Complete Mentor & Technical Viva Question Bank (105 Q&As)

This bank contains **105 structured Q&As** organized across all **15 examination categories** (`7` questions per category), complete with viva-ready crisp answers, deep explanations, verified MedStock examples, and tough professor follow-ups.

---

## Category 1: Basic Project Understanding (`Q1–Q7`)

**Q1. What is MedStock Analytics in one sentence?**
- **Short Viva Answer:** MedStock Analytics is a Python and Streamlit decision-support platform that combines batch-level FEFO medicine inventory tracking, ETL data cleaning, demand forecasting, expiry-risk simulation, and shortage replenishment alerting for small pharmacies.
- **Deeper Explanation:** Unlike basic billing tools that only tally total SKU quantities, it models every batch's receipt, expiration lifecycle, demand curve, and supplier lead time inside a normalized SQLAlchemy database.
- **MedStock Example:** Implemented across [app.py](../app.py), [pages/1_Dashboard.py](../pages/1_Dashboard.py)–[pages/8_Project_Information.py](../pages/8_Project_Information.py), and [services/](../services/).

**Q2. What real pharmacy problems does this project solve?**
- **Short Viva Answer:** It solves late expiry discovery, hidden slow-moving stock, reactive ordering, false stock confidence from mixed expired lots, lack of FEFO discipline, and messy spreadsheet errors.
- **Deeper Explanation:** When clinics count total physical units without separating expired batches or simulating FEFO depletion rates against demand velocity, they lose capital to expired stock (`MED-012`) while simultaneously suffering sudden stockouts (`MED-010`).
- **MedStock Example:** `MED-013 Povidone Iodine` separates `82` usable bottles from `18` expired bottles (`DEMO-MED-013-EXP-OLD`) automatically.

**Q3. Why must MedStock NOT give dosage advice, diagnosis, or automated supplier ordering?**
- **Short Viva Answer:** Because clinical prescribing and legal drug purchasing require qualified human pharmacists and medical practitioners; our system is strictly operational stock decision-support.
- **Deeper Explanation:** Giving dosage or substitution advice carries patient-safety liability and falls outside pharmacy inventory analytics. Similarly, autonomous purchasing can trigger costly over-ordering if an unexpected prescription pattern changes.
- **MedStock Example:** Sidebar disclaimer in [app.py](../app.py), amber banner in [pages/6_Stock_Alerts.py](../pages/6_Stock_Alerts.py), and `Metadata` sheet in [services/export_service.py](../services/export_service.py).

**Q4. Who are the target end-users of MedStock Analytics?**
- **Short Viva Answer:** Small retail pharmacies, rural or local outpatient clinics, dispensary managers, and hospital storekeepers currently relying on registers or plain Excel sheets.
- **Deeper Explanation:** Such facilities lack enterprise ERP budgets or GPU servers, so running locally via `.venv` + SQLite with standard CSV/Excel templates matches their actual workflow.
- **MedStock Example:** Page 7 ([pages/7_Data_Management.py](../pages/7_Data_Management.py)) ships ready-to-fill `.csv` and `.xlsx` templates (`data/templates/`).

**Q5. How is synthetic demo data separated from real clinic records?**
- **Short Viva Answer:** Every pre-seeded record sets `is_demo = True`, uses fixed seed `42`, triggers an explicit `SYNTHETIC DEMO DATA` banner, and never overwrites user data.
- **Deeper Explanation:** `seed_synthetic_demo_data()` checks `database_is_empty(session)` first, becoming a safe no-op once any real medicine row exists. Page 7 Tab 4 displays demo vs. user-entered row counts side-by-side.
- **MedStock Example:** [services/demo_data_service.py](../services/demo_data_service.py) lines 330–379 and [utils/ui_helpers.py](../utils/ui_helpers.py) line 212.

**Q6. What is the core difference between MedStock and a standard Point-of-Sale billing tool?**
- **Short Viva Answer:** POS billing optimizes fast invoice printing; MedStock optimizes inventory analytics — batch expiry forecasting, demand trends, lead-time reorder alerts, and audit movements.
- **Deeper Explanation:** Standard POS often deducts aggregate SKU stock without batch expiry ranking (`FEFO`) or statistical forward demand projection.
- **MedStock Example:** Page 3 ([pages/3_Sales_and_Purchases.py](../pages/3_Sales_and_Purchases.py)) computes batch-level FEFO splits live before sale confirmation.

**Q7. Why did you choose a modular monolith over microservices?**
- **Short Viva Answer:** Small clinic analytics needs zero distributed network overhead, simple deployment, and unified ACID transactions; modular separation inside `services/` keeps maintenance clean without microservice bloat.
- **Deeper Explanation:** Every analytical computation is independent Python functions inside `services/*.py` returning clean DataFrames/dataclasses, making API extraction effortless later if ever needed.
- **MedStock Example:** [app.py](../app.py) -> `pages/` -> `services/` -> `models/` + `database.py`.

> **Professor Follow-Ups (Category 1):**
> - *If a pharmacy owner asks whether this replaces their GST billing counter, how do you answer?* -> Clarify MedStock acts as an analytical back-office decision-support companion ingesting CSV/Excel POS exports (`Page 7`, `sales_deduct_inventory=False` or `True`), not a GST tax-filing suite.

---

## Category 2: Python and Programming (`Q8–Q14`)

**Q8. Which Python version powers MedStock and what modern language features are used?**
- **Short Viva Answer:** Python 3.11+ (verified locally on **Python 3.12.1**), leveraging `from __future__ import annotations`, frozen `@dataclass` configs, context managers (`@contextmanager`), type hints, and `pathlib.Path`.
- **Deeper Explanation:** Using `pathlib.Path` avoids brittle string concatenation across Windows backslashes vs. Linux slashes when deploying to Streamlit Cloud.
- **MedStock Example:** `ExpiryThresholds` dataclass in [config.py](../config.py) line 73 and `Path(__file__).resolve().parent`.

**Q9. How does custom exception handling keep the UI user-friendly?**
- **Short Viva Answer:** Domain errors raise typed subclasses of `MedStockError` (`ValidationError`, `BusinessRuleError`, `NotFoundError`, `InsufficientStockError`) caught cleanly by UI pages as readable alerts instead of tracebacks.
- **Deeper Explanation:** Separating domain violations from unexpected OS/DB bugs lets pages show actionable yellow warnings or red validation messages while rolling back the failed SQL transaction safely.
- **MedStock Example:** [services/exceptions.py](../services/exceptions.py) caught in [pages/3_Sales_and_Purchases.py](../pages/3_Sales_and_Purchases.py) line 128 (`except MedStockError as exc: st.warning(str(exc))`).

**Q10. Why does `config.py` use frozen dataclasses (`@dataclass(frozen=True)`)?**
- **Short Viva Answer:** Freezing `ExpiryThresholds` and `ReplenishmentConfig` makes threshold configurations immutable against accidental runtime mutation.
- **Deeper Explanation:** Multiple services share `DEFAULT_EXPIRY_THRESHOLDS`; immutability ensures one UI slider or test never mutates the global defaults for other sessions.
- **MedStock Example:** [config.py](../config.py) lines 73–91.

**Q11. How does MedStock parse `.env` configuration without adding extra dependencies?**
- **Short Viva Answer:** A lightweight custom `_load_dotenv()` parser in `config.py` reads `KEY=VALUE` lines cleanly while respecting already-set OS environment variables.
- **Deeper Explanation:** Checking `if key and key not in os.environ:` ensures Cloud Secrets / OS overrides always win over local `.env` files, and `except OSError` guarantees boot resilience.
- **MedStock Example:** [config.py](../config.py) lines 13–30.

**Q12. What is a context manager and how does `get_session()` implement one?**
- **Short Viva Answer:** A `@contextmanager` generator wraps setup (`session = factory()`), body yield (`yield session`), commit/rollback error safety, and guaranteed cleanup (`finally: session.close()`).
- **Deeper Explanation:** Using `with get_session() as session:` inside every Streamlit action guarantees database connections never leak even when validation exceptions occur mid-transaction.
- **MedStock Example:** [database.py](../database.py) lines 79–93.

**Q13. Why do `batches` and comparisons in Python use tolerance like `1e-9` or `round(..., 4)`?**
- **Short Viva Answer:** IEEE-754 binary floating-point subtraction (e.g., `0.3 - 0.1 - 0.2`) can produce tiny artifacts like `-2.7e-17`; tolerance guards prevent false negative-stock errors.
- **Deeper Explanation:** `round(..., 4)` keeps fractional units clean while `max(0.0, ...)` and `-1e-9` checks maintain mathematical sanity alongside DB `CHECK >= 0`.
- **MedStock Example:** `adjust_stock()` in [services/inventory_service.py](../services/inventory_service.py) line 278.

**Q14. How is deterministic reproducibility achieved in Python code?**
- **Short Viva Answer:** Using `np.random.default_rng(DEMO_RANDOM_SEED)` with seed `42` instead of unseeded `random` calls or global mutable NumPy state.
- **Deeper Explanation:** `default_rng(42)` creates an isolated PRNG generator yielding identical Poisson demand sequences on Windows, Linux Cloud, and Pytest CI runs.
- **MedStock Example:** [services/demo_data_service.py](../services/demo_data_service.py) line 382.

> **Professor Follow-Ups (Category 2):**
> - *What happens if two concurrent users hit a `@dataclass(frozen=True)` inside Streamlit?* Because it is frozen, neither can mutate shared state; custom overrides instantiate fresh local instances per request (`pages/5_Expiry_Risk.py` line 85).

---

## Category 3: Pandas and Data Processing (`Q15–Q21`)

**Q15. Why do services return Pandas DataFrames instead of raw SQLAlchemy model lists to the UI?**
- **Short Viva Answer:** DataFrames integrate natively with `st.dataframe()`, Plotly (`px.bar`, `go.Figure`), vectorized filtering, `groupby()` aggregations, and CSV/Excel exports.
- **Deeper Explanation:** Returning detached DataFrames also closes the SQLAlchemy session cleanly before UI rendering, preventing SQLAlchemy `DetachedInstanceError` crashes across Streamlit re-runs.
- **MedStock Example:** `get_batch_inventory_df()` ([services/inventory_service.py](../services/inventory_service.py) line 368).

**Q16. Why does ETL read CSV and Excel uploads using `dtype=str`?**
- **Short Viva Answer:** Reading as raw text stops Pandas from guessing column types prematurely, preserving leading zeros, catching malformed dates, and preventing silent `NaN` corruption.
- **Deeper Explanation:** Without `dtype=str`, Pandas might turn batch code `00123` into `123`, corrupt mixed date strings, or silently parse numbers with commas inconsistently before row-by-row checks inspect them.
- **MedStock Example:** [services/etl_service.py](../services/etl_service.py) lines 265–267 (`pd.read_csv(..., dtype=str)` and `pd.read_excel(..., dtype=str, engine="openpyxl")`).

**Q17. How do `groupby().agg()` and `merge(..., how="left")` compute EDA metrics?**
- **Short Viva Answer:** `groupby()` aggregates transaction lines into daily/monthly/category totals, while `left merge` attaches sales totals onto the full medicine catalog so zero-sales SKUs still appear.
- **Deeper Explanation:** Using an inner join would drop unsold medicines (`0` units sold) from slow-mover analysis; `how="left"` followed by `.fillna(0.0)` preserves the complete catalog cleanly.
- **MedStock Example:** `get_medicine_sales_summary()` in [services/analytics_service.py](../services/analytics_service.py) lines 293–305.

**Q18. How does Pandas handle empty query results cleanly without crashing UI charts?**
- **Short Viva Answer:** Every analytics function explicitly returns an empty `pd.DataFrame(columns=[...])` preserving exact column names, checked via `if df.empty:` in Streamlit.
- **Deeper Explanation:** Returning bare empty DataFrames (`pd.DataFrame()`) without schema columns causes `KeyError` when UI filters slice `df["category"]` on an empty database!
- **MedStock Example:** [services/inventory_service.py](../services/inventory_service.py) lines 428–451.

**Q19. How are Excel workbooks parsed and generated in memory without temp files?**
- **Short Viva Answer:** Using `io.BytesIO` buffers paired with `engine="openpyxl"` in `pd.read_excel()` and `pd.ExcelWriter()`.
- **Deeper Explanation:** Keeping template and export serialization in memory bytes makes `st.download_button()` fast, multi-user safe, and zero-clutter on disk.
- **MedStock Example:** `dataframe_to_excel_bytes()` ([services/export_service.py](../services/export_service.py) lines 19–48).

**Q20. How does MedStock sort expiry risk priorities (`Expired`, `High`, `Medium`, `Low`) logically instead of alphabetically?**
- **Short Viva Answer:** By mapping a temporary sort-order integer (`{"Expired": 0, "High": 1, "Medium": 2, "Low": 3}`) or `pd.Categorical(..., ordered=True)` before sorting and plotting.
- **Deeper Explanation:** Alphabetical sorting would put `"Expired"` -> `"High"` -> `"Low"` -> `"Medium"`, confusing clinic staff reviewing urgency tiers.
- **MedStock Example:** [services/expiry_service.py](../services/expiry_service.py) lines 253–258 and [pages/1_Dashboard.py](../pages/1_Dashboard.py) lines 361–364.

**Q21. Why does `med_sales_df` preserve `NaN` (`None`) on short-history turnover instead of filling `0`?**
- **Short Viva Answer:** Setting turnover to `0` implies stagnant stock when a medicine actually just launched (`<14` active days); `None` (`N/A`) marks it honestly as insufficient span.
- **Deeper Explanation:** Similarly, dividing by `usable_stock = 0` would raise infinity/division errors, handled cleanly with an explicit `"Zero current usable stock"` status string.
- **MedStock Example:** [services/analytics_service.py](../services/analytics_service.py) lines 313–322 (`MED-015` shows `NaN`).

> **Professor Follow-Ups (Category 3):**
> - *Isn't iterating `df.iterrows()` slow on 10 million rows?* Yes — `iterrows()` is used cleanly on small summary tables (`15` catalog SKUs or `50–1,000` ETL rows where per-row multi-rule error strings are required), whereas large aggregations use vectorized `groupby().agg()`.

---

## Category 4: SQL and Database (`Q22–Q28`)

**Q22. Why are `batches` and `medicines` separate tables instead of storing stock quantity inside `medicines`?**
- **Short Viva Answer:** One medicine exists simultaneously in multiple physical lots with different `expiry_date`, `unit_cost`, and `supplier_id`; putting stock on `medicines` makes FEFO and batch expiry impossible.
- **Deeper Explanation:** That 1-to-many normalization (`1 Medicine -> N Batches`) eliminates update anomalies and enables true FEFO deductions and per-batch write-offs.
- **MedStock Example:** `MED-008 Cough Relief Syrup` holds `NEAR-EXP (190u, 45d)` alongside `FRESH-A (60u, 270d)` in `batches`.

**Q23. Explain the difference between `sales`, `sale_items`, and `stock_movements`.**
- **Short Viva Answer:** `sales` holds the invoice header (`sale_date`, `invoice_number`), `sale_items` records each billed line linked to its allocated FEFO batch, and `stock_movements` is the unified `+`/`-` ledger across purchases, sales, and adjustments.
- **Deeper Explanation:** `sale_items` keeps commercial price (`selling_price`), whereas `stock_movements` records physical warehouse inflows/outflows (`PURCHASE`, `SALE`, `OPENING_STOCK`, `ADJUSTMENT_IN`, `ADJUSTMENT_OUT`, `EXPIRED_WRITE_OFF`).
- **MedStock Example:** [models/database_models.py](../models/database_models.py) lines 121–172 & 209–237 (`176` sales, `2,135` sale_items, `2,187` movements).

**Q24. Why is `allocated_batch_id` nullable on `sale_items` while non-null for live sales?**
- **Short Viva Answer:** Live POS sales always link `allocated_batch_id` via FEFO, whereas historical CSV/Excel sales logs can be imported without matching expired legacy batch numbers (`sales_deduct_inventory=False`).
- **Deeper Explanation:** Real clinics importing 2 years of backlogged invoice summaries often don't know which legacy box each old strip came from; allowing `NULL` supports demand forecasting without corrupting active stock counts.
- **MedStock Example:** [models/database_models.py](../models/database_models.py) line 158 and [services/etl_service.py](../services/etl_service.py) line 799.

**Q25. How does the database prevent negative stock and invalid dates even if someone bypasses UI forms?**
- **Short Viva Answer:** SQL `CheckConstraint`s enforced by SQLite/MySQL directly reject `quantity_on_hand < 0` or `expiry_date <= purchase_date` at commit time.
- **Deeper Explanation:** Two-tier defense (Python `ValidationError`/`BusinessRuleError` + SQL DDL `CHECK` constraints) ensures invariants hold across scripts, notebooks, and future APIs.
- **MedStock Example:** `ck_batch_qty_on_hand_nonneg` and `ck_batch_expiry_after_purchase` in [models/database_models.py](../models/database_models.py) lines 88–90.

**Q26. Why is `PRAGMA foreign_keys=ON` critical when running on SQLite?**
- **Short Viva Answer:** SQLite disables foreign key constraint checking by default per connection; registering `_configure_sqlite_pragmas` turns referential integrity (`ON DELETE RESTRICT`) on automatically.
- **Deeper Explanation:** Without that SQLAlchemy `@event.listen(engine, "connect")` listener, deleting a referenced `Medicine` or inserting an orphan `Batch` with invalid `medicine_id` could silently pass SQLite checks!
- **MedStock Example:** [database.py](../database.py) lines 21–25 and line 42.

**Q27. Explain `ON DELETE RESTRICT` vs. `ON DELETE CASCADE` in your schema.**
- **Short Viva Answer:** `Sale -> SaleItem` uses `CASCADE` so deleting a test invoice cleans its lines cleanly, while `Medicine/Batch/Supplier` foreign keys use `RESTRICT` so historical financial & audit rows can never be wiped accidentally.
- **Deeper Explanation:** Protecting accounting and audit lineage is standard healthcare DB practice — historical medicine receipts and ledger logs must persist.
- **MedStock Example:** `delete_medicine()` ([services/inventory_service.py](../services/inventory_service.py) lines 114–141) plus FK definitions in [models/database_models.py](../models/database_models.py).

**Q28. How do you switch MedStock from SQLite to MySQL without changing code?**
- **Short Viva Answer:** Set `DATABASE_URL=mysql+pymysql://user:pass@host:3306/medstock_analytics` in `.env` (and ensure `pymysql` is installed).
- **Deeper Explanation:** `_resolve_database_url()` preserves remote URLs untouched while `build_engine()` skips SQLite pragmas and turns on `pool_pre_ping=True` for MySQL resilience.
- **MedStock Example:** [.env.example](../.env.example) line 9 & [database.py](../database.py) line 38.

> **Professor Follow-Ups (Category 4):**
> - *What SQL composite constraint prevents two identical lot numbers under the same drug while letting two different drugs share lot `"LOT-1"`?* `UniqueConstraint("medicine_id", "batch_number", name="uq_medicine_batch_number")` on `batches` (`models/database_models.py` line 86).

---

## Category 5: ETL and Data Engineering (`Q29–Q35`)

**Q29. Explain the Extract, Transform, and Load stages in `services/etl_service.py`.**
- **Short Viva Answer:** **Extract** parses uploaded CSV/Excel as text strings (`read_tabular_file`), **Transform** standardizes column aliases and validates every row against schema/date/numeric/FK rules (`validate_and_transform`), and **Load** inserts valid rows cleanly (`commit_etl_result`).
- **Deeper Explanation:** Splitting validation from DB commit lets the user inspect exact row counts (`Accepted` vs `Rejected`) and download error CSVs before mutating database tables.
- **MedStock Example:** [pages/7_Data_Management.py](../pages/7_Data_Management.py) Tab 1.

**Q30. How does MedStock accept messy spreadsheet column headers like `"Qty Sold"` or `"med_code"`?**
- **Short Viva Answer:** `standardize_column_name()` converts text to lowercase snake_case and `standardize_dataframe_columns()` resolves template-specific `aliases` dictionaries.
- **Deeper Explanation:** Users can upload `"Med Code"`, `"QTY"`, `"price"`, or `"batch-no"` without retyping headers manually as long as columns map unambiguously to `TEMPLATE_SCHEMAS`.
- **MedStock Example:** [services/etl_service.py](../services/etl_service.py) lines 141–152 & 217–238.

**Q31. Why shouldn't an ETL pipeline delete or auto-correct bad rows silently?**
- **Short Viva Answer:** Silently dropping row 14 because of an invalid date loses business transactions; auto-guessing `-50` -> `50` alters financial truth. Explicit rejection with row numbers preserves accountability.
- **Deeper Explanation:** Every rejected row receives a concatenated diagnostic (`validation_errors`) alongside its original spreadsheet row number (`idx + 2`) exported to `reports/data_quality_*.csv`.
- **MedStock Example:** Checked by `test_excel_import_and_historical_sales_etl` (`"not a valid date"` captured accurately).

**Q32. Why do we archive raw uploads in `data/raw/` separately from `data/processed/`?**
- **Short Viva Answer:** Preserving the unmodified byte-for-byte original file guarantees full auditability and lets us re-process data if business rules evolve later.
- **Deeper Explanation:** Data-engineering best practice treats raw zones as immutable source artifacts, separated strictly from cleaned analytical outputs (`data/processed/`) and quality error logs (`reports/`).
- **MedStock Example:** [services/etl_service.py](../services/etl_service.py) lines 654–673 writes `raw_path`, `processed_path`, and `quality_report_path`.

**Q33. How does ETL detect duplicate records both inside a file and against existing database records?**
- **Short Viva Answer:** It maintains an in-memory `seen_keys` set across file rows while cross-checking pre-fetched database keys (`existing_med_codes`, `existing_suppliers_lower`, `existing_batches`, `existing_invoices`).
- **Deeper Explanation:** Case normalization (`medicine_code.upper()` and `supplier_name.lower()`) catches duplicates like `"med-a"` vs `"MED-A"` before DB constraints throw integrity errors.
- **MedStock Example:** [services/etl_service.py](../services/etl_service.py) lines 357–384 & 415–420 (`test_csv_etl_validation_duplicates_and_invalid_quantities`).

**Q34. What happens during `sales` ETL import if `sales_deduct_inventory` is unchecked vs. checked?**
- **Short Viva Answer:** Unchecked (`False`, default) imports historical sales logs purely for analytics/forecasting without changing current shelf stock; checked (`True`) routes through `record_sale()`, deducting current batches via FEFO.
- **Deeper Explanation:** This solves the exact onboarding scenario where a clinic imports 6 months of old receipts **plus** today's opening shelf stock (`batches`): deducting historical sales from opening shelf stock would wipe out current inventory!
- **MedStock Example:** [services/etl_service.py](../services/etl_service.py) lines 769–804 & [pages/7_Data_Management.py](../pages/7_Data_Management.py) lines 80–88.

**Q35. Which date formats does `_parse_strict_date()` accept?**
- **Short Viva Answer:** Five explicit formats: `YYYY-MM-DD`, `YYYY/MM/DD`, `DD-MM-YYYY`, `DD/MM/YYYY`, and ISO datetime with time `YYYY-MM-DD HH:MM:SS` (common from Excel exports).
- **Deeper Explanation:** Explicit `strptime()` loops prevent locale-ambiguous silent failures while giving crisp instructions (`use YYYY-MM-DD`) when non-date text fails.
- **MedStock Example:** [services/etl_service.py](../services/etl_service.py) lines 292–307.

> **Professor Follow-Ups (Category 5):**
> - *Why load `existing_invoices` / `existing_med_codes` once before the loop instead of querying SQL inside every iteration?* Eliminates the $N+1$ query bottleneck (`validate_and_transform()` runs just 4 bulk queries before looping across all rows).

---

## Category 6: Exploratory Data Analysis (`Q36–Q42`)

**Q36. What is EDA and which service/notebook implements it in MedStock?**
- **Short Viva Answer:** Exploratory Data Analysis inspects historical distributions, sales trajectories, category exposure, velocity rankings, and supplier spend, implemented in `services/analytics_service.py`, `pages/1_Dashboard.py`, and `notebooks/03_exploratory_data_analysis.ipynb`.
- **Deeper Explanation:** Both interactive Plotly exploration and reproducible Seaborn visualization scripts (`visualizations/eda_sales_overview.png`) draw directly from SQLite records.
- **MedStock Example:** Across our demo snapshot, total volume equals `9,335` units / `₹448,629` across `176` sales days.

**Q37. How are Fast-Moving and Slow-Moving medicines identified in `analytics_service.py`?**
- **Short Viva Answer:** `get_top_and_slow_moving()` ranks top movers descending by `total_units_sold` and slow movers ascending by `avg_daily_demand` (tie-broken by highest `usable_stock`).
- **Deeper Explanation:** Breaking ties with highest `usable_stock` surfaces medicines that both sell slowly *and* lock up significant capital on shelves.
- **MedStock Example:** Fastest: `MED-001 Paracetamol (1,315 sold, 7.31/d)`; Slowest risk: `MED-012 Hydrocortisone Cream (100 sold, 0.56/d, 135 usable)`.

**Q38. How is `Inventory Turnover` computed and why is it gated at 14 active days?**
- **Short Viva Answer:** `Inventory Turnover = Total Units Sold / Current Usable Stock`, computed **only** when `active_sale_days >= 14` and `usable_stock > 0`.
- **Deeper Explanation:** Without the 14-day gate, a brand-new item sold for 3 days or an item with zero current stock would show meaningless `NaN`/`Infinity` or tiny biased ratios (`MED-015` has only 6 active days).
- **MedStock Example:** `MED-010 ORS` shows `50.50` turnover (fast sales vs. critically low `22` stock), while `MED-012` shows `0.74` (sluggish turnover vs. large stock).

**Q39. Why does `avg_daily_demand` divide by `span_days` instead of `active_sale_days`?**
- **Short Viva Answer:** Dividing by calendar span (`(max_date - min_date).days + 1 = 180d`) measures true calendar consumption rate rather than overstating intermittent demand!
- **Deeper Explanation:** If *Hydrocortisone Cream* only sold 1 tube on `76` out of `180` days, dividing `100 / 76 = 1.32/d` would falsely claim it sells every day; dividing `100 / 180 = 0.56/d` gives true shelf depletion speed!
- **MedStock Example:** `MED-012`: `100 / 180 = 0.56 units/day` (`services/analytics_service.py` line 305).

**Q40. What happens internally on Page 1 when the user filters by a specific `Supplier`?**
- **Short Viva Answer:** `compute_dashboard_snapshot()` slices batches to that supplier, rebuilds `stock_summary_df` solely from that supplier's batches, and filters `sales_df` via `allocated_batch_id` so every KPI and chart reflects only that supplier.
- **Deeper Explanation:** Because a single SKU (like `MED-001`) can arrive from multiple suppliers over time, naive medicine-level filtering would accidentally mix competitor stock into one supplier's KPI!
- **MedStock Example:** Tested cleanly in `test_dashboard_kpis_and_filters_propagate_dynamically` (`tests/test_replenishment.py` line 245).

**Q41. Why does Page 1 explicitly say Regional / Rural analysis is omitted?**
- **Short Viva Answer:** Because the relational schema contains no pharmacy branch, pin-code, or rural/urban columns — refusing to invent fake geographic attributes keeps academic integrity strict.
- **Deeper Explanation:** Making up fake state/city splits without database fields violates data engineering honesty.
- **MedStock Example:** Explicit UI caption at [pages/1_Dashboard.py](../pages/1_Dashboard.py) lines 544–546.

**Q42. How do static visualizations in `visualizations/*.png` differ from interactive Plotly charts on the dashboard?**
- **Short Viva Answer:** Dashboard charts use **Plotly** (`go.Figure`/`px`) for interactive hover/filtering; notebooks generate `150 DPI` **Matplotlib/Seaborn** PNGs saved inside `visualizations/` for static thesis reports/slides.
- **Deeper Explanation:** Having both satisfies interactive software users and offline academic documentation simultaneously.
- **MedStock Example:** `eda_sales_overview.png`, `demand_forecast_med001.png`, and `expiry_exposure_by_category.png`.

> **Professor Follow-Ups (Category 6):**
> - *Notice June 2026 sold 1,211 units while December 2026 shows only 157 units — did business crash in December?* No! Always explain partial periods honestly: June starts on `2026-06-07` (`24` days) and December only runs through `2026-12-03` (`3` days) when seeded on `2026-12-04`.

---

## Category 7: Machine Learning (`Q43–Q49`)

**Q43. Where is Machine Learning actually used inside MedStock Analytics?**
- **Short Viva Answer:** Exclusively for univariate **medicine-wise demand forecasting** inside `services/forecasting_service.py` — predicting future daily sales per SKU using historical patterns.
- **Deeper Explanation:** We do *not* apply ML to clinical diagnosis or batch expiry rules (where deterministic FEFO accounting belongs). Applying ML specifically where historical sequences exhibit trends and weekly seasonality solves the right problem.
- **MedStock Example:** `MED-005 Azithromycin` (upward growth) and `MED-006 Cetirizine` (weekly cycle) use Scikit-learn `Ridge` regression.

**Q44. Why didn't you use Deep Learning (LSTM / Transformers / Prophet)?**
- **Short Viva Answer:** Individual SKU histories span `6–180` daily points; deep neural networks overfit tiny univariate series severely, require complex dependencies/GPUs, and fail transparently on `14`-day horizons.
- **Deeper Explanation:** Classical statistical smoothing (`ExponentialSmoothing`) and regularized linear regression (`Ridge`) are data-efficient, fast (`<50ms` per SKU), explainable to faculty, and require zero GPU hardware.
- **MedStock Example:** All 15 SKU comparisons finish cleanly inside `<1` second during dashboard snapshot computation.

**Q45. Explain `Ridge Regression` and why `alpha = 5.0` regularization is used.**
- **Short Viva Answer:** Ridge regression adds an $L_2$ squared weight penalty ($\lambda \sum w_j^2$, $\lambda=5.0$) to OLS linear regression, shrinking noisy coefficients so lag models don't overfit `~150` training days.
- **Deeper Explanation:** Because `lag_1`, `lag_7`, `roll_7`, and `roll_14` are naturally correlated (multicollinearity), ordinary least squares can produce wild unstable weights; Ridge stabilizes variance cleanly.
- **MedStock Example:** `model = Ridge(alpha=5.0)` in [services/forecasting_service.py](../services/forecasting_service.py) line 237.

**Q46. What are the 7 exact engineered features passed into the Ridge model?**
- **Short Viva Answer:** Day time index (`idx`), cyclical weekday sine (`sin_dow`), cyclical weekday cosine (`cos_dow`), `lag_1`, `lag_7`, 7-day rolling mean (`roll_7`), and 14-day rolling mean (`roll_14`).
- **Deeper Explanation:** Using `min_lookback = 14`, every row constructs a non-leaking feature vector solely from past observations (`hist_list[:i]`) predicting `train[i]`.
- **MedStock Example:** `_build_lag_features_row()` in [services/forecasting_service.py](../services/forecasting_service.py) lines 207–216.

**Q47. Why use `sin` and `cos` for day-of-week instead of raw numbers `0` to `6`?**
- **Short Viva Answer:** Raw integers `0..6` tell a linear model that Sunday (`6`) is maximally distant from Monday (`0`), whereas `sin/cos` on a circle places Sunday smoothly next to Monday!
- **Deeper Explanation:** Encodings $\sin(2\pi d/7)$ and $\cos(2\pi d/7)$ give linear models like Ridge smooth periodic representation without needing 6 separate one-hot dummy columns (`dof` savings!).
- **MedStock Example:** Captures `MED-006 Cetirizine` (`weekly_cyclic`) & weekday spikes cleanly.

**Q48. Why does Ridge require `len(train_vals) >= 30` and positive demand variance to run?**
- **Short Viva Answer:** With `min_lookback = 14`, `<30` training days yields `<16` feature rows for 7 parameters — high overfitting risk; and constant zero-variance series don't benefit from regression.
- **Deeper Explanation:** Instead of forcing Ridge onto sparse data, `evaluate` marks Ridge `eligible=False` with a clear explanation note (`Requires at least 30 chronological training days...`).
- **MedStock Example:** [services/forecasting_service.py](../services/forecasting_service.py) lines 404–439.

**Q49. Explain recursive multi-step prediction and why it prevents data leakage.**
- **Short Viva Answer:** When predicting Day $T+2$, the model cannot peek at actual Day $T+1$ sales (unknown at forecast time); instead, it appends its own prediction $\hat{y}_{T+1}$ into rolling history to generate `lag_1` for Day $T+2$.
- **Deeper Explanation:** Executing the identical recursive loop on the chronological holdout test split guarantees honest out-of-sample error measurement matching real deployment conditions.
- **MedStock Example:** `roll_hist.append(pred)` loop at [services/forecasting_service.py](../services/forecasting_service.py) lines 244–253.

> **Professor Follow-Ups (Category 7):**
> - *Notice on `MED-001`, why did Holt-Winters (`RMSE 1.684`) beat Ridge (`1.832`), while on `MED-005`, Ridge (`2.180`) beat Holt-Winters (`2.245`)?* `MED-001` is stationary weekday-cyclic around `7.5/d` (state-space damped seasonal smoothing excels); `MED-005` has an active upward drift `+3.2` over 180 days which Ridge's explicit `idx` trend feature + lags tracked best!

---

## Category 8: Time-Series Forecasting (`Q50–Q56`)

**Q50. Why is random shuffling (`train_test_split(shuffle=True)`) completely invalid for time series?**
- **Short Viva Answer:** Shuffling breaks chronological dependency and leaks future observations into training (`Data Leakage`), producing unrealistically optimistic accuracy scores that fail in production.
- **Deeper Explanation:** Predicting Wednesday using Thursday and Tuesday in training violates causality. MedStock slices strictly sequentially: earliest rows train, final slice tests.
- **MedStock Example:** Verified in `test_chronological_evaluation_and_reporting_gap_handling` (`fc.test_comparison_df["date"].max() < fc.forecast_df["date"].min()`).

**Q51. How does MedStock distinguish store-closed gaps from genuine zero-sale days?**
- **Short Viva Answer:** It queries store-wide `Sale.sale_date` across ALL medicines first; days where *any* medicine sold make missing SKU sales `0.0`, while zero store-wide activity days become `NaN` reporting gaps (`is_reporting_gap=True`).
- **Deeper Explanation:** Internal gaps are linearly interpolated only on `imputed_quantity` before algorithm fitting, leaving charts visually broken (`connectgaps=False`) with amber diamond markers for full transparency.
- **MedStock Example:** Synthetic generator leaves 4 closed gap offsets (`{35, 78, 121, 156}`), verified in [services/forecasting_service.py](../services/forecasting_service.py) lines 76–148.

**Q52. Compare Moving Average (7-Day), Simple Exponential Smoothing, and Holt-Winters Damped Additive.**
- **Short Viva Answer:** Moving Average weights the last 7 days equally (`flat` projection); SES weights all history decaying exponentially (`flat` level); Holt-Winters models **level + damped trend + 7-day weekly seasonality**.
- **Deeper Explanation:** Damped trend ($\phi$) slows trend extrapolation over longer 14–30 day horizons so demand doesn't blow up linearly forever.
- **MedStock Example:** `MED-001, MED-002, MED-007, MED-008` win under Holt-Winters; `MED-003, MED-004, MED-009, MED-011` win under MA(7).

**Q53. What happens when a medicine has too little historical sales (`MED-015`)?**
- **Short Viva Answer:** If `<14` observed days OR `<5` non-zero sales days, MedStock flags `"Insufficient historical data"`, falls back to `Historical Mean Baseline`, and sets `MAE/RMSE = None` (`N/A`).
- **Deeper Explanation:** Reporting an `RMSE` computed on a tiny 2-day holdout split would manufacture fake confidence; suppressing `MAE/RMSE` shows honest engineering restraint.
- **MedStock Example:** `MED-015 Calcium + D3 Tablets` (`6` active days -> `2.67/d`, `MAE=N/A, RMSE=N/A`).

**Q54. How is the chronological holdout test window sized dynamically?**
- **Short Viva Answer:** For series `>=21` days: `test_size = min(horizon_days, max(7, round(0.2 * n)))`, capped at `n - 14` so at least 14 training days remain (`14` test days for `180`-day series).
- **Deeper Explanation:** Shorter series (`14–20` days) fall back to `max(3, n - 12)`, guaranteeing both training and test checks remain valid cleanly.
- **MedStock Example:** [services/forecasting_service.py](../services/forecasting_service.py) lines 345–354.

**Q55. After picking the best model on the holdout window, why do you refit it on the full series before predicting ahead?**
- **Short Viva Answer:** Dropping the most recent 14 days during live deployment throws away the freshest demand signals (`yesterday` & `last week`) right before tomorrow's forecast!
- **Deeper Explanation:** Holdout testing evaluates *which model class wins*; refitting the winning class on 100% of history produces the sharpest future `1..horizon_days` predictions.
- **MedStock Example:** [services/forecasting_service.py](../services/forecasting_service.py) lines 446–463.

**Q56. How should a user interpret the shaded 95% Prediction Interval band on Page 4?**
- **Short Viva Answer:** It shows plausible upper/lower daily demand spread widened progressively over future horizon steps (`sqrt(h)`) using holdout RMSE & residual error, clipped cleanly at zero.
- **Deeper Explanation:** Wider bands remind pharmacy buyers not to treat point forecasts as exact guarantees — especially on high-variance items like ORS or Inhalers.
- **MedStock Example:** `lower_95 = max(0, pred - 1.96 * interval_sigma * scale)` (`services/forecasting_service.py` lines 466–480).

> **Professor Follow-Ups (Category 8):**
> - *Could linear interpolation of reporting gaps leak subtle information across a holiday?* Over 1-day internal closed gaps between consecutive store days, interpolation variance is tiny compared to treating clinic-closed days as zero sales, and holdout test days are typically well clear or evaluated identically; multi-week clinic shutdowns should ideally use forward-looking seasonal baselines in future work.

---

## Category 9: MAE and RMSE (`Q57–Q63`)

**Q57. Define Mean Absolute Error (MAE) mathematically and intuitively.**
- **Short Viva Answer:** $\text{MAE} = \frac{1}{k}\sum |y_i - \hat{y}_i|$ — the average magnitude of daily unit prediction errors without considering direction (`+` vs `-`).
- **Deeper Explanation:** MAE stays in the exact same units as demand (`Strips/day`, `Bottles/day`), making it immediately intuitive to non-technical clinic staff.
- **MedStock Example:** `MED-001` Holt-Winters achieves `MAE = 1.304` (~`1.3` strips/day average error on the 14-day test slice).

**Q58. Define Root Mean Squared Error (RMSE) and explain why it differs from MAE.**
- **Short Viva Answer:** $\text{RMSE} = \sqrt{\frac{1}{k}\sum (y_i - \hat{y}_i)^2}$; squaring errors penalizes occasional large forecast misses much harder than small everyday fluctuations.
- **Deeper Explanation:** Because stockouts happen on sudden unexpected spike days (`error = 6` hurts disproportionately worse than six small `error = 1` days), RMSE is always `>= MAE` and highlights tail misses cleanly.
- **MedStock Example:** On `MED-001`, Holt-Winters `MAE = 1.304` vs. `RMSE = 1.684`; the spread between them tracks day-to-day error volatility.

**Q59. Why did MedStock choose lowest `RMSE` (tie-broken by `MAE`) to pick the winning model?**
- **Short Viva Answer:** Selecting on `RMSE` protects the pharmacy against large unexpected demand spikes that cause sudden stockouts, using `MAE` to break ties cleanly.
- **Deeper Explanation:** Look at `min(eligible_evals, key=lambda e: (e.rmse, e.mae))` (`forecasting_service.py`, line 443) — note on **`MED-005 Azithromycin`**, Holt-Winters had slightly lower MAE (`1.739` vs `1.775`), yet Ridge won because its RMSE (`2.180` vs `2.245`) avoided big holdout spikes!
- **MedStock Example:** [services/forecasting_service.py](../services/forecasting_service.py) lines 441–443.

**Q60. Can you compare `RMSE = 1.68` for Paracetamol against `RMSE = 0.61` for Hydrocortisone Cream directly?**
- **Short Viva Answer:** No! MAE and RMSE are **scale-dependent metrics**: Paracetamol sells `~7.5 units/day` (`~22%` relative error), while Hydrocortisone sells `~0.44 units/day` (`>100%` relative error).
- **Deeper Explanation:** Always compare MAE/RMSE across **models for the SAME medicine**, never blindly across high-volume vs. slow-moving items!
- **MedStock Example:** On Page 4, all 3 models compete *per medicine* inside **Chronological Model Comparison**.

**Q61. Why didn't MedStock use `MAPE` (Mean Absolute Percentage Error) as its selection metric?**
- **Short Viva Answer:** Because `MAPE` divides by actual daily demand $y_i$, crashing (`ZeroDivisionError` / infinite %) on slow-moving medicines (`MED-012`, `MED-013`, `MED-014`) whenever active-store days record `0` sales!
- **Deeper Explanation:** Intermittent demand (`0, 1, 0, 0, 2`) makes `MAPE` mathematically undefined or wildly distorted on zero days; `MAE` and `RMSE` never divide by zero.
- **MedStock Example:** `MED-012 Hydrocortisone` sold on only `76` of `175` days -> `99` active zero days would break MAPE.

**Q62. Why is Scikit-learn `root_mean_squared_error` imported instead of `mean_squared_error(..., squared=False)`?**
- **Short Viva Answer:** Modern Scikit-learn (`>=1.4`, repo runs `1.9.1`) deprecated `squared=False` and introduced the dedicated `root_mean_squared_error` function cleanly.
- **Deeper Explanation:** Keeping up with Scikit-learn 1.5+ API guarantees zero deprecation warnings or future breaking errors on Streamlit Cloud.
- **MedStock Example:** [services/forecasting_service.py](../services/forecasting_service.py) line 13.

**Q63. How are residuals (`σ`) and holdout `RMSE` combined to scale uncertainty bounds?**
- **Short Viva Answer:** `interval_sigma = max(resid_std, 0.85 * best_eval.rmse, 0.1)`, preventing overly tight fake intervals if an in-sample model overfit residuals.
- **Deeper Explanation:** Anchoring uncertainty onto chronological out-of-sample `RMSE` keeps the 95% confidence shading realistic even if a regression model fit training points closely.
- **MedStock Example:** [services/forecasting_service.py](../services/forecasting_service.py) line 466.

> **Professor Follow-Ups (Category 9):**
> - *When would `MAE == RMSE` mathematically?* Only when every single absolute error $|y_i - \hat{y}_i|$ on the test set is identical (variance of error magnitudes equals zero).

---

## Category 10: FEFO and Expiry Risk (`Q64–Q70`)

**Q64. Explain FEFO vs. FIFO using a concrete pharmacy scenario.**
- **Short Viva Answer:** FIFO sells the oldest *purchase date*; FEFO sells the earliest *expiry date* (`> ref_date`). If Batch B was bought later today with 30 days shelf life while Batch A bought last month expires in 180 days, FEFO dispenses Batch B first!
- **Deeper Explanation:** Manufacturers and distributors ship stock from varying production runs; purchase sequence is not guaranteed to match expiry order.
- **MedStock Example:** `test_fefo_allocation_and_stock_update_after_sale` (`tests/test_inventory.py` lines 88–124) explicitly creates `BATCH-LATER (+180d)` first and `BATCH-EARLIER (+30d)` second, confirming FEFO sells `BATCH-EARLIER` completely first.

**Q65. What happens if a batch expires *today* (`expiry_date == sale_date`)?**
- **Short Viva Answer:** MedStock strictly excludes it! The SQL filter is `Batch.expiry_date > ref_date` (`days_remaining > 0`), so batches on or past expiry (`days_remaining <= 0`) are classified **Expired** and blocked from sales.
- **Deeper Explanation:** Conservative healthcare safety treats day-of-expiry stock as non-dispensable so patients never receive borderline-expired units.
- **MedStock Example:** `MED-013` (`DEMO-MED-013-EXP-OLD`, `-12d`) and `MED-014` (`DEMO-MED-014-EXP-DROP`, `-5d`).

**Q66. How does Page 3's invoice cart stop you from double-allocating the same batch across two cart lines?**
- **Short Viva Answer:** Page 3 accumulates `pending_deductions` from `st.session_state["sale_cart"]` and subtracts them from `batch.quantity_on_hand` inside `preview_fefo_allocation()`.
- **Deeper Explanation:** Even before `Confirm & Record Sale` commits to SQLite, `record_sale()` runs its own transactional `pending_deductions` accumulator across all invoice lines.
- **MedStock Example:** [pages/3_Sales_and_Purchases.py](../pages/3_Sales_and_Purchases.py) lines 108–124 & [services/sales_service.py](../services/sales_service.py) line 69.

**Q67. Explain why naive batch expiry calculations "double-count demand" across competing batches.**
- **Short Viva Answer:** If you test Batch 1 (10d left) and Batch 2 (20d left) separately against `5 units/day`, both claim the same `5/day` customer demand during Days 0–9!
- **Deeper Explanation:** In reality, FEFO forces Days 0–7 customer purchases out of Batch 1 alone; Batch 2 sits untouched until Batch 1 hits zero on Day 8.
- **MedStock Example:** Proven in `test_fefo_expiry_simulation_prevents_double_counting` (`tests/test_expiry.py` lines 13–116: `FEFO-2` has `20` unsold High Risk despite `20d * 5/d = 100 > 80`).

**Q68. How does MedStock's sequential simulation (`evaluate_batch_expiry_risk`) avoid double-counting?**
- **Short Viva Answer:** A nested daily simulation loop generates `day_demand` once per day $t$ and distributes it strictly sequentially through FEFO Rank 1, then Rank 2, stopping as soon as `rem_demand == 0`.
- **Deeper Explanation:** Total consumed units across all batches of a medicine on day $t$ can never exceed day $t$'s forecasted demand (`services/expiry_service.py`, lines 154–171).
- **MedStock Example:** In live demo (`2026-12-04`), `MED-008 NEAR-EXP` (Rank #1, `45d`) gets 100% of first 45d demand (`121.90` consumed, `68.10` unsold Medium Risk) while Rank #2 `FRESH-A` waits until Days 46+.

**Q69. What is `policy_buffer_days` (`Dispensing Cutoff Buffer`) and how does it affect risk?**
- **Short Viva Answer:** It subtracts $N$ days from `days_remaining` (`usable_days = max(0, days_rem - buffer)`), modeling clinic policies that stop selling stock $N$ days prior to printed expiry.
- **Deeper Explanation:** If `days_rem = 5` and `policy_buffer_days = 7`, `usable_days = 0`, immediately classifying 100% of that batch as **High Risk**.
- **MedStock Example:** `test_expired_batch_and_policy_buffer_handling` ([tests/test_expiry.py](../tests/test_expiry.py) line 171) and Page 5 config expander.

**Q70. What exact rules define `High`, `Medium`, `Low`, and `Expired` risk tiers?**
- **Short Viva Answer:** `Expired` (`days_rem <= 0` -> 100%), `High` (`usable_days == 0` OR `unsold >= 50%` OR `days_rem <= 30 & unsold >= 10%`), `Medium` (`unsold >= 15%` OR `days_rem <= 60 & unsold > 0`), else `Low`.
- **Deeper Explanation:** All numerical bounds live cleanly in `ExpiryThresholds` (`config.py`) and can be modified via `.env` or live inside Page 5 sliders.
- **MedStock Example:** `MED-012 SLOW-EXP` (`87.0%` unsold, `28d`) -> **High**; `MED-008 NEAR-EXP` (`35.8%`, `45d`) -> **Medium**.

> **Professor Follow-Ups (Category 10):**
> - *Wait — `horizon_days` for forecasts defaults to `14–30`, so how do you simulate a batch expiring in `270` days?* Line 155 uses exact daily curves for `0..len(daily_curve)-1`, extends with `avg_daily` up to `_MAX_SIMULATION_DAYS = 1825` (5 years), and linearly depletes beyond 5 years!

---

## Category 11: Inventory and Replenishment (`Q71–Q77`)

**Q71. State the exact Replenishment & Reorder Point formula implemented in MedStock.**
- **Short Viva Answer:** `Lead Time Demand = Forecast Daily Demand * Lead Time`; `Safety Stock = max(Safety Stock Days * Demand, Min Stock Level)`; `Reorder Point = Lead Time Demand + Safety Stock`; `Suggested Qty = max(0, Reorder Point - Usable Inventory)`.
- **Deeper Explanation:** All math runs inside `evaluate_replenishment_alerts()` (`services/reorder_service.py`, lines 78–86) using non-expired `usable_stock` only!
- **MedStock Example:** `MED-010 ORS`: `LTD = 5.96*4 = 23.84`, `Safety = max(7*5.96, 45.0) = 45.0`, `ROP = 68.84`, `Usable = 22` -> `Suggested = 46.84`.

**Q72. What happens when a medicine holds plenty of *physical* bottles (`MED-013`), some of which are expired?**
- **Short Viva Answer:** Expired stock is stripped out into `expired_inventory_excluded` (`18.0` for `MED-013`), excluded from `usable_inventory`, and explicitly called out inside `alert_reason`.
- **Deeper Explanation:** On `TST-001` in `test_replenishment_calculation_excludes_expired_stock`, `100` expired units sit alongside `30` usable units — ignoring the 100 expired triggers a `18`-unit `Potential Stockout` alert cleanly!
- **MedStock Example:** [tests/test_replenishment.py](../tests/test_replenishment.py) lines 115–132 & Page 6 table column `expired_inventory_excluded`.

**Q73. What distinguishes `"Critical Low Stock"` from `"Potential Stockout"`?**
- **Short Viva Answer:** **Critical Low Stock** means usable stock is already `<= 0`, `<= minimum_stock_level`, or `< safety_stock` (emergency buffer breached!); **Potential Stockout** means usable stock exceeds safety buffer yet sits `<= reorder_point` or `days_of_stock <= lead_time_days`.
- **Deeper Explanation:** Priority sorting puts Critical (`0`) above Potential (`1`), Excess (`2`), and Normal (`3`).
- **MedStock Example:** `MED-010 ORS` (`22 < 45` -> Critical Low Stock); `MED-011 Salbutamol` (`34 > 18`, `< 40.90 ROP` -> Potential Stockout).

**Q74. How does MedStock detect `"Excess Stock"` (`MED-012`)?**
- **Short Viva Answer:** When `estimated_days_of_stock > excess_stock_days_threshold` (default `90` days) OR `daily_demand == 0` with `usable_stock > max(3 * min_stock, 50)`.
- **Deeper Explanation:** Excess alerts stop buyers from placing unnecessary orders on slow items (`suggested_replenishment_qty = 0.0`) and flag working capital bloat.
- **MedStock Example:** `MED-012 Hydrocortisone Cream` holds `135` tubes covering **`306.8 days`** (`0.44/d`) -> **Excess Stock** (`0` suggested order!).

**Q75. How is `potential_stockout_date` calculated?**
- **Short Viva Answer:** When `daily_demand > 0`, `ref_date + timedelta(days=int(usable_stock // daily_demand))`; when demand is zero, `None`.
- **Deeper Explanation:** Uses integer floor division so stockout projection stays conservative (warning slightly *earlier* rather than rounding fractions up).
- **MedStock Example:** On `2026-12-04`, `MED-010 ORS` (`22 / 5.96 -> 3` full days) predicts `2026-12-07` (`Critical Low Stock`).

**Q76. Why does MedStock enforce an immutable `StockMovement` log for every adjustment?**
- **Short Viva Answer:** So no pharmacist can secretly edit batch numbers without leaving a timestamped trail (`ADJUSTMENT_IN`, `ADJUSTMENT_OUT`, `EXPIRED_WRITE_OFF`) explaining *why* stock changed.
- **Deeper Explanation:** Mirrors accounting double-entry journals: `batches.quantity_on_hand` stores current balance while `stock_movements` stores every signed change (`!= 0`).
- **MedStock Example:** Page 2 Tab 4 displays & exports recent 250 `stock_movements`.

**Q77. Can an operator adjust stock down to `-5` by mistake during write-offs?**
- **Short Viva Answer:** No! Both Python `adjust_stock()` (`BusinessRuleError: "Negative stock prevented..."`) and SQLite `CHECK (quantity_on_hand >= 0)` block any outward adjustment exceeding current batch balance.
- **Deeper Explanation:** Explicitly proven by assertion in `test_expired_stock_excluded_and_negative_stock_prevented`.
- **MedStock Example:** [services/inventory_service.py](../services/inventory_service.py) lines 278–282.

> **Professor Follow-Ups (Category 11):**
> - *Wait — `MED-012` has both `High Expiry Risk` (Page 5) AND `Excess Stock` (Page 6) — why?* Because over-buying slow-moving goods simultaneously causes prolonged idle stock (>90 days cover on Page 6) AND short-expiry spoilage (87% unsold within 28d on Page 5)! Both engines corroborate each other naturally.

---

## Category 12: Streamlit and Dashboard (`Q78–Q84`)

**Q78. How does Streamlit execute multi-page routing in MedStock?**
- **Short Viva Answer:** [app.py](../app.py) acts as the single entrypoint calling `st.navigation(pages)` with 8 `st.Page(...)` descriptors, sidebar brand HTML, and global non-clinical disclaimer before calling `pg.run()`.
- **Deeper Explanation:** Modern Streamlit `st.navigation` replaces legacy `Home.py + pages/` auto-discovery limitations, letting all 8 pages share consistent sidebar branding, clean titles, and initialization cleanly.
- **MedStock Example:** [app.py](../app.py) lines 30–49.

**Q79. Why do we call `render_page_header()` on pages instead of writing banners manually per file?**
- **Short Viva Answer:** Centralizing headers & `has_synthetic_demo_records()` in `utils/ui_helpers.py` guarantees unified CSS branding and prevents duplicated `SYNTHETIC DEMO DATA` banners!
- **Deeper Explanation:** `test_all_streamlit_pages_load_cleanly()` even runs an automated regex/HTML assertion confirming exact `banner_count == 1` on every single page.
- **MedStock Example:** [utils/ui_helpers.py](../utils/ui_helpers.py) lines 197–222.

**Q80. Explain Streamlit's rerun model and why forms (`st.form`) and `st.rerun()` matter.**
- **Short Viva Answer:** Streamlit reruns the Python script top-to-bottom on every widget interaction. `st.form` batches inputs (Name, Code, Category, Qty) so the DB only mutates on button click, followed by `st.rerun()` so fresh tables appear immediately.
- **Deeper Explanation:** Without `st.rerun()` after `add_medicine()`, the updated catalog row wouldn't refresh on screen until the user clicked elsewhere.
- **MedStock Example:** `add_medicine_form` & `record_purchase_form` ([pages/2_Inventory.py](../pages/2_Inventory.py), [pages/3_Sales_and_Purchases.py](../pages/3_Sales_and_Purchases.py)).

**Q81. How does Page 3 preserve a multi-item billing cart across Streamlit reruns?**
- **Short Viva Answer:** Storing invoice line dictionaries inside `st.session_state["sale_cart"]` keeps user selections alive between `"Add Item to Invoice"` clicks and resets cleanly after checkout.
- **Deeper Explanation:** Streamlit local variables reset every rerun; `st.session_state` persists per browser session cleanly.
- **MedStock Example:** [pages/3_Sales_and_Purchases.py](../pages/3_Sales_and_Purchases.py) lines 46–47 & 133–191.

**Q82. Why did we build `apply_plotly_theme()` inside `utils/ui_helpers.py`?**
- **Short Viva Answer:** Standardizing margins (`t=82`, `b=52`), left-aligned titles (`pad=18`), horizontal top legends (`y=1.02`), and `automargin=True` stops axis labels and chart titles from overlapping or clipping on laptops/projectors!
- **Deeper Explanation:** Also paired with explicit axis labels (`xaxis_title`, `yaxis_title`), `hovermode="x unified"`, and `rangemode="tozero"` across every chart.
- **MedStock Example:** [utils/ui_helpers.py](../utils/ui_helpers.py) lines 293–318.

**Q83. How did you ensure exported `.xlsx` reports keep data governance integrity?**
- **Short Viva Answer:** Every `.xlsx` workbook downloaded from `render_export_buttons()` includes a second sheet named **`Metadata`** explicitly stating Row Count, Synthetic vs. User Data Provenance, and the non-clinical disclaimer!
- **Deeper Explanation:** Even after a manager emails an Excel file externally, the provenance & ethical boundary stay embedded right inside the workbook.
- **MedStock Example:** `dataframe_to_excel_bytes()` ([services/export_service.py](../services/export_service.py) lines 19–48) verified in `test_synthetic_demo_seed_and_export_formats`.

**Q84. Why did we deliberately avoid words like `"real-time"` or `"live streaming"` in Dashboard captions?**
- **Short Viva Answer:** Because small clinic analytics evaluates static committed database snapshots on page load (`as_of_date = date.today()`), not live IoT streaming telemetry!
- **Deeper Explanation:** Honest naming (`"Current inventory snapshot"`) matches reality and is actively enforced by `AppTest` regex checks (`assert not re.search(r"\breal[- ]?time\b|\blive\b", ...)`).
- **MedStock Example:** [pages/1_Dashboard.py](../pages/1_Dashboard.py) line 43 & [tests/test_replenishment.py](../tests/test_replenishment.py) line 286.

> **Professor Follow-Ups (Category 12):**
> - *Won't `forecast_all_medicines_summary()` slow down Page 1 if called separately for Forecast, Expiry, and Alerts?* We eliminated that exact bottleneck inside `compute_dashboard_snapshot()` lines 63–77 by fitting forecasts **once** and passing `forecast_cache` directly into both `evaluate_batch_expiry_risk()` and `evaluate_replenishment_alerts()`!

---

## Category 13: Testing (`Q85–Q91`)

**Q85. How many tests exist in MedStock and what was the last actual run result?**
- **Short Viva Answer:** **16 automated tests** across 4 modules (`test_inventory.py`, `test_forecasting.py`, `test_expiry.py`, `test_replenishment.py`); freshly executed via `pytest -v` with **`16 passed in 31.22s`** (`Python 3.12.1`, `pytest-9.2.0`).
- **Deeper Explanation:** Every assertion verified real SQLite constraints, Python business logic, ML fallback gates, FEFO allocations, and UI rendering without skipping any tests.
- **MedStock Example:** Full results logged in [13_TESTING_AND_EVALUATION.md](./13_TESTING_AND_EVALUATION.md).

**Q86. How does `tests/conftest.py` stop unit tests from overwriting `medstock_analytics.db`?**
- **Short Viva Answer:** The `db_session` fixture uses Pytest's `tmp_path` directory to build an isolated temporary SQLite file per test (`test_medstock.db`), running `init_db(engine)` and calling `engine.dispose()` cleanly in `finally:`.
- **Deeper Explanation:** Zero cross-test leakage and zero risk of wiping or polluting demonstration records!
- **MedStock Example:** [tests/conftest.py](../tests/conftest.py) lines 20–36.

**Q87. How is FEFO specifically verified inside automated tests?**
- **Short Viva Answer:** `test_fefo_allocation_and_stock_update_after_sale()` inserts a later-expiring batch first (`+180d`, `40u`), an earlier batch second (`+30d`, `15u`), sells `25` units, and asserts `BATCH-EARLIER` drops to `0.0`, `BATCH-LATER` to `30.0`, and `StockMovement` sums to `-25.0`.
- **Deeper Explanation:** Creating the later batch *first* proves sorting obeys `expiry_date`, not insertion `batch_id` or `purchase_date`!
- **MedStock Example:** [tests/test_inventory.py](../tests/test_inventory.py) lines 81–129.

**Q88. How do tests prove negative stock and expired-stock sales are impossible?**
- **Short Viva Answer:** `test_expired_stock_excluded_and_negative_stock_prevented()` checks `with pytest.raises(InsufficientStockError)` when trying to sell `15` units across `50 expired + 10 usable`, and `pytest.raises(BusinessRuleError)` when deducting `12` from `10`.
- **Deeper Explanation:** Asserting raised domain exceptions directly prevents silent bug regressions.
- **MedStock Example:** [tests/test_inventory.py](../tests/test_inventory.py) lines 131–183.

**Q89. Explain how Streamlit's UI is tested automatically without opening Chrome manually.**
- **Short Viva Answer:** Using `streamlit.testing.v1.AppTest.from_file(...)`, Pytest executes `app.py` and Pages 1–8 headlessly, checks `not at.exception`, verifies HTML banner integrity, and simulates clicking interactive category multiselect filters!
- **Deeper Explanation:** Catches runtime NameErrors, broken imports, bad Plotly props, or duplicated notices across all pages on every CI run.
- **MedStock Example:** `test_all_streamlit_pages_load_cleanly` ([tests/test_replenishment.py](../tests/test_replenishment.py) lines 265–303).

**Q90. How do tests guarantee expiry simulation never double-counts demand?**
- **Short Viva Answer:** By constructing 3 overlapping batches (`FEFO-1`, `FEFO-2`, `FEFO-3`) with mocked exact `5.0/day` demand and asserting exact numeric outputs (`0`, `20` unsold High, `35` unsold Medium).
- **Deeper Explanation:** Notice the mock forecast explicitly reveals that naive calculation on `FEFO-2` (`20d * 5 = 100 >= 80`) would claim `0` risk — our sequential loop proves `20` unsold (`25%` High Risk)!
- **MedStock Example:** [tests/test_expiry.py](../tests/test_expiry.py) lines 13–116.

**Q91. What difference exists between unit testing a service vs. ML holdout evaluation?**
- **Short Viva Answer:** Unit tests check *deterministic code invariants* (pass/fail assertions like `"duplicate raises ValidationError"`); ML evaluation measures *continuous empirical accuracy* (`MAE`, `RMSE`) on chronological test windows without hard-coding accuracy targets.
- **Deeper Explanation:** Unit tests test whether `generate_medicine_forecast()` behaves cleanly (triggers `<14d` fallback, keeps test dates strictly chronological, avoids negative predictions) regardless of specific noisy demand numbers.
- **MedStock Example:** [tests/test_forecasting.py](../tests/test_forecasting.py).

> **Professor Follow-Ups (Category 13):**
> - *Why did you mock `ForecastResult` (`mock_fc`) in `test_expiry.py` and `test_replenishment.py`?* Dependency injection via `forecast_cache` cleanly decouples unit tests: expiry & reorder math can be verified with exact integers (`5.0/day`, `4.0/day`) without needing 180 dummy SQL sales rows per test!

---

## Category 14: Deployment (`Q92–Q98`)

**Q92. Why should virtual environments (`.venv`) always be used on Windows/Linux?**
- **Short Viva Answer:** `.venv` isolates MedStock's exact tested Python packages (`Pandas 3.1.2`, `Statsmodels 0.15`, `Streamlit 1.68`) away from global system Python projects, preventing version clashes.
- **Deeper Explanation:** `.venv/` is excluded in `.gitignore`; evaluators recreate it identically in one command (`pip install -r requirements.txt`).
- **MedStock Example:** Exact activation commands documented in [14_DEPLOYMENT_AND_GITHUB.md](./14_DEPLOYMENT_AND_GITHUB.md).

**Q93. Why did Streamlit Cloud reject `streamlit_app.py` initially and how was it fixed?**
- **Short Viva Answer:** Streamlit Community Cloud assumes `streamlit_app.py` by default, whereas MedStock uses `app.py` as its router (`st.navigation`); pointing Main file path to **`app.py`** fixes it cleanly.
- **Deeper Explanation:** Once pointed to `app.py`, Cloud reads root `requirements.txt`, executes `ensure_initialized()`, seeds SQLite deterministically with seed `42`, and serves all 8 pages online (`medstock-gd7dbwfcf7zlc3m2tjf2g3.streamlit.app`).
- **MedStock Example:** [app.py](../app.py).

**Q94. Which sensitive files are explicitly excluded from GitHub by `.gitignore`?**
- **Short Viva Answer:** `.venv/`, `.env` (database credentials), `*.db`/`*.sqlite`, raw user uploads (`data/raw/*.csv|xlsx`), cleaned ETL data (`data/processed/*.csv|xlsx`), and `reports/*.csv` (except `team_roles.json`).
- **Deeper Explanation:** Protecting `.db` and `.env` stops user records or database passwords from leaking into public Git commits and ensures fresh demo bootstrapping on Cloud.
- **MedStock Example:** [.gitignore](../.gitignore) lines 1–28.

**Q95. Why does SQLite lose manual user uploads after Streamlit Community Cloud restarts?**
- **Short Viva Answer:** Cloud container filesystems are ephemeral — sleeping or rebooting the container resets local disk files (`medstock_analytics.db`), causing `AUTO_SEED_DEMO_DATA=true` to re-initialize fresh demo records cleanly.
- **Deeper Explanation:** SQLite shines for single-machine local installations, offline viva demos, and academic testing, whereas cloud persistence across restarts needs an external managed RDBMS.
- **MedStock Example:** Explained in [14_DEPLOYMENT_AND_GITHUB.md](./14_DEPLOYMENT_AND_GITHUB.md) Section 5.

**Q96. How does MySQL / PostgreSQL solve persistent multi-user cloud hosting?**
- **Short Viva Answer:** Running an external cloud DB (`MySQL` or planned `PostgreSQL`) stores tables outside the app container, persists user edits across container restarts, and handles concurrent multi-user transactions cleanly via server locking.
- **Deeper Explanation:** MedStock already abstracts queries through SQLAlchemy ORM and configures `pool_pre_ping=True` (`database.py` line 38); pointing `DATABASE_URL` in Streamlit Secrets switches storage smoothly (requiring `pymysql` or `psycopg2-binary` driver).
- **MedStock Example:** [database.py](../database.py) lines 28–53 & [.env.example](../.env.example).

**Q97. What exact `.env` keys can a pharmacy tune without editing source code?**
- **Short Viva Answer:** `DATABASE_URL`, `AUTO_SEED_DEMO_DATA`, `DEMO_RANDOM_SEED`, `CURRENCY_SYMBOL`, all 6 `ExpiryThresholds` keys (`APPROACHING_EXPIRY_DAYS`, `HIGH_RISK_*`, `MEDIUM_RISK_*`, `EXPIRY_POLICY_BUFFER_DAYS`), and `DEFAULT_SAFETY_STOCK_DAYS` / `EXCESS_STOCK_DAYS_THRESHOLD`.
- **Deeper Explanation:** Makes deployment customizable across clinics with different currency signs, safety rules, or regulatory buffer days.
- **MedStock Example:** [.env.example](../.env.example) lines 1–28.

**Q98. What happens if `DATABASE_URL` contains a missing driver or unreachable MySQL host?**
- **Short Viva Answer:** `build_engine()` and `init_db()` wrap errors cleanly inside `DatabaseConnectionError` (`RuntimeError`), displaying clear diagnostic instructions (`st.error` + `st.info`) via `ensure_initialized()` instead of crashing blindly.
- **Deeper Explanation:** Explicitly catches `ModuleNotFoundError` to remind users: `"If using MySQL, install PyMySQL (e.g. 'pip install pymysql')."`
- **MedStock Example:** [database.py](../database.py) lines 44–52 & [utils/ui_helpers.py](../utils/ui_helpers.py) lines 172–178.

> **Professor Follow-Ups (Category 14):**
> - *If multiple pharmacy clerks hit "Confirm Sale" simultaneously on SQLite on a shared server, what could happen?* SQLite serializes writes via file locks (`OperationalError: database is locked` under heavy concurrency), whereas MySQL/PostgreSQL provides row-level concurrency and `SELECT FOR UPDATE` locking.

---

## Category 15: Project Limitations and Future Scope (`Q99–Q105`)

**Q99. What is the single biggest empirical limitation of MedStock's current evaluation metrics?**
- **Short Viva Answer:** The preloaded database evaluates **synthetic Poisson data** (`seed=42`, 180 days), not longitudinal POS records from a real operating pharmacy — so real-world forecast error rates remain to be measured in field trials.
- **Deeper Explanation:** Highlighting synthetic provenance (`is_demo=True`) openly demonstrates scientific honesty and distinguishes simulation validation from production clinical proof.
- **MedStock Example:** [services/demo_data_service.py](../services/demo_data_service.py) lines 34–37 (`SYNTHETIC_NOTICE`).

**Q100. Why might forecast models underpredict true demand after an unrecorded past stockout?**
- **Short Viva Answer:** Sales logs measure *units sold*, not *unmet patient requests* (`demand censorship`): if Paracetamol ran out for 4 days, POS recorded `0` sales even though true demand wasn't `0`.
- **Deeper Explanation:** Future versions can track stockout dates in `stock_movements` to flag zero-stock periods identically to reporting gaps during daily series preprocessing!
- **MedStock Example:** Noted cleanly in [15_LIMITATIONS_AND_FUTURE_SCOPE.md](./15_LIMITATIONS_AND_FUTURE_SCOPE.md).

**Q101. What external signals are missing from our univariate forecasting models?**
- **Short Viva Answer:** Univariate models ignore seasonal disease surges (dengue/flu waves), public holidays, doctor prescription shifts, clinic opening schedules, and price discounts.
- **Deeper Explanation:** Adding external covariates via **SARIMAX** or gradient-boosted lag models with holiday/seasonal indicators is a planned Phase 2 upgrade.
- **MedStock Example:** Explicitly documented in `ForecastResult.model_limitations` ([services/forecasting_service.py](../services/forecasting_service.py) line 455).

**Q102. Does MedStock support user authentication or Role-Based Access Control (RBAC) today?**
- **Short Viva Answer:** Not yet — currently there is no login screen or clerk/admin distinction; **RBAC login control is a planned future enhancement**.
- **Deeper Explanation:** Adding RBAC would also attach `performed_by_user` onto `stock_movements` for stronger audit governance in multi-staff clinics.
- **MedStock Example:** Covered under Section 2 of [15_LIMITATIONS_AND_FUTURE_SCOPE.md](./15_LIMITATIONS_AND_FUTURE_SCOPE.md).

**Q103. Why does MedStock support single-clinic analytics instead of multi-branch pharmacy chains?**
- **Short Viva Answer:** The `batches` table has no `branch_id` or warehouse column, keeping our schema lean for independent small clinics; multi-branch transfers remain planned Phase 2 scope.
- **Deeper Explanation:** That is also why regional/rural charts are intentionally omitted on Page 1.
- **MedStock Example:** [pages/1_Dashboard.py](../pages/1_Dashboard.py) line 545.

**Q104. Explain the current execution status of your Jupyter notebooks (`notebooks/01`–`05`).**
- **Short Viva Answer:** All 5 modular notebooks hold complete working source cells (`2–3` code cells each), saved clean without inline output JSON (`with_outputs=0`), while publication PNG plots exist inside `visualizations/*.png`.
- **Deeper Explanation:** Keeping notebooks clean avoids bloated Git diffs while allowing interactive live cell execution during defense demos if requested.
- **MedStock Example:** [notebooks/](../notebooks/) & [visualizations/](../visualizations/).

**Q105. If your team receives 3 more months to take MedStock to market, what are your top 3 engineering priorities?**
- **Short Viva Answer:** **1.** Pilot ETL onboarding + benchmark against real anonymized clinic POS histories, **2.** Migrate cloud hosting to managed PostgreSQL + user RBAC logins, and **3.** Integrate GS1 barcode batch scanning + multi-branch stock transfer balancing *(all planned future scope)*.
- **Deeper Explanation:** These directly resolve data realism, cloud persistence, multi-user accountability, and faster physical shelf scanning while preserving human pharmacist control.
- **MedStock Example:** Full roadmap documented in [15_LIMITATIONS_AND_FUTURE_SCOPE.md](./15_LIMITATIONS_AND_FUTURE_SCOPE.md).

> **Professor Follow-Ups (Category 15):**
> - *Could Croston's or SBA (Syntetos-Boylan Approximation) beat Ridge on intermittent medicines selling on <40% of days (`MED-012` sold 76/175 days)?* Yes — Croston's/TSB specifically separate inter-demand intervals from demand size for intermittent SKUs, making it an ideal planned ML improvement!
