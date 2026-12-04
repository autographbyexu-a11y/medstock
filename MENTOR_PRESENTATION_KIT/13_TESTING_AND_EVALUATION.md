# 13. Automated Testing & Model Evaluation

Reliability is non-negotiable in pharmacy software: one off-by-one bug in FEFO deduction or stock reconciliation could corrupt balances or accidentally sell expired batches. MedStock Analytics enforces quality through a **16-test Pytest automation suite** inside [tests/](../tests/).

---

## 1. Why Unit Testing Matters & What Pytest Does

Without automated tests, verifying whether editing `inventory_service.py` accidentally broke `Page 3` sales or `Page 6` alerts requires manually clicking through 8 web pages after every edit.
- **Pytest (`pytest>=8.3.0`)** discovers every `test_*.py` file, injects isolated per-test databases (`tests/conftest.py`), executes assertions (`assert`, `pytest.raises(...)`), and reports exact pass/fail diagnostics in seconds.
- Look at [tests/conftest.py](../tests/conftest.py) lines 20–36:
  ```python
  @pytest.fixture()
  def db_session(tmp_path: Path):
      db_file = tmp_path / "test_medstock.db"
      engine = build_engine(f"sqlite:///{db_file.as_posix()}")
      init_db(engine)
      ...
      finally:
          session.close()
          engine.dispose()
  ```
  Every single test gets its own blank throwaway SQLite file inside `tmp_path` so **tests never touch your live `medstock_analytics.db`!**

---

## 2. Four Verification Methodologies Compared

| Level | Definition | What It Proves in MedStock | Where Implemented |
| :--- | :--- | :--- | :--- |
| **1. Unit Testing** | Tests a single function or business rule in isolation (e.g., `add_medicine`, `adjust_stock`). | Duplicate code raises `ValidationError`; `adjust_stock` refuses negative balances; `delete_medicine` blocks referenced deletions. | [tests/test_inventory.py](../tests/test_inventory.py), [tests/test_expiry.py](../tests/test_expiry.py) |
| **2. Integration Testing** | Tests multiple services interacting across the real SQLAlchemy session/DB (ETL -> Service -> DB -> Analytics). | CSV/Excel parsing validates then commits into SQLite; `record_sale` updates `Batch`, `Sale`, `SaleItem`, & `StockMovement`; dashboard filters propagate to KPIs & charts. | `test_fefo_allocation_and_stock_update_after_sale`, `test_excel_import_and_historical_sales_etl`, `test_dashboard_kpis_and_filters_propagate_dynamically` |
| **3. Application Smoke Testing (`AppTest`)** | Headlessly renders real UI files via Streamlit's `streamlit.testing.v1.AppTest`. | Confirms `app.py` and all 8 pages render cleanly with zero exceptions, single non-duplicated synthetic demo banners, zero misleading `"real-time"/"live"` claims, and interactive filter execution. | `test_all_streamlit_pages_load_cleanly` in [tests/test_replenishment.py](../tests/test_replenishment.py#L265-L303) |
| **4. ML / Model Evaluation** | Measures out-of-sample generalization error (`MAE`, `RMSE`) across unseen chronological holdout days. | Compares `Moving Average`, `ExponentialSmoothing`, and `Ridge` chronologically without leakage and refuses `MAE/RMSE` fabrication when history < 14 days. | `generate_medicine_forecast()` (`services/forecasting_service.py`) & [tests/test_forecasting.py](../tests/test_forecasting.py) |

---

## 3. Complete Breakdown of All 16 Executed Tests

### A. [tests/test_inventory.py](../tests/test_inventory.py) — 8 Tests
1. **`test_medicine_creation_and_duplicate_rejection`:** Verifies uppercase normalization (`"med-901"` -> `"MED-901"`) and duplicate `ValidationError`.
2. **`test_safe_delete_medicine_blocked_when_referenced`:** Confirms unused SKU deletes cleanly, whereas an SKU with a linked batch raises `BusinessRuleError("Cannot delete")`.
3. **`test_fefo_allocation_and_stock_update_after_sale`:** Creates `BATCH-LATER (+180d)` **before** `BATCH-EARLIER (+30d)`, sells `25` strips, and asserts `BATCH-EARLIER` drains completely (`0.0`) before taking `10` from `BATCH-LATER` (`30.0`), verifying `2` `SaleItem` allocations and `-25.0` net `StockMovement`.
4. **`test_expired_stock_excluded_and_negative_stock_prevented`:** Seeds `50` expired units + `10` usable units; proves `get_medicine_stock_summary_df()` separates `10` usable vs. `50` expired, `record_sale(..., 15)` raises `InsufficientStockError`, and `adjust_stock(..., 12)` raises `BusinessRuleError("Negative stock prevented")`.
5. **`test_csv_etl_validation_duplicates_and_invalid_quantities`:** Reads messy CSV (`dtype=str`), rejects in-file duplicate (`MED-A`), negative `minimum_stock_level` (`-5`), and missing `medicine_name` (`3` rejected / `1` accepted), commits the valid row, then verifies a re-upload catches DB duplicates (`already exists in database`).
6. **`test_batch_etl_rejects_invalid_expiry_and_unknown_medicine`:** Rejects `expiry_date <= purchase_date`, unknown FK `UNKNOWN-999`, and `quantity_on_hand > quantity_received` (`3` rejected).
7. **`test_template_generation_csv_and_excel`:** Verifies non-empty CSV headers (`b"medicine_code"`) and OpenPyXL `.xlsx` template byte generation.
8. **`test_excel_import_and_historical_sales_etl`:** Writes a real `.xlsx` buffer containing 1 valid historical row (`2026-10-15`) and 1 bad date (`"bad-date"`), checks `1` accepted / `1` rejected, commits with **`sales_deduct_inventory=False`**, and confirms usable batch stock stays untouched (`100.0`).

### B. [tests/test_forecasting.py](../tests/test_forecasting.py) — 2 Tests
9. **`test_forecasting_fallback_for_insufficient_history`:** Simulates 4 sales days (`< 14`), verifies `data_sufficiency == "Insufficient historical data"`, `mae is None`, `rmse is None`, `14`-row forecast length, and fallback average `3.0`.
10. **`test_chronological_evaluation_and_reporting_gap_handling`:** Builds 70 days where offset `30` has zero pharmacy-wide activity (**reporting gap**) and offset `40` has sales for another SKU (**true active-day zero**). Asserts gap row has `observed_quantity == NaN` (`is_reporting_gap=True`), offset `40` stays `0.0`, chronological separation holds (`test_dates.max() < forecast_dates.min()`), and all 3 candidate models run.

### C. [tests/test_expiry.py](../tests/test_expiry.py) — 2 Tests
11. **`test_fefo_expiry_simulation_prevents_double_counting`:** Tests `FEFO-1` (`40u/10d`), `FEFO-2` (`80u/20d`), `FEFO-3` (`160u/45d`) @ `5/day`, verifying exact sequential depletion (`0`, `20`, `35` unsold -> `Low`, `High`, `Medium`).
12. **`test_expired_batch_and_policy_buffer_handling`:** Proves expired batches score `100.0% Expired` (`25` unsold) and a batch expiring in `5` days under `policy_buffer_days=7` drops to `0 usable_days` -> `High` Risk (`30` unsold).

### D. [tests/test_replenishment.py](../tests/test_replenishment.py) — 4 Tests
13. **`test_replenishment_calculation_excludes_expired_stock`:** Verifies `100` expired units are ignored (`expired_inventory_excluded=100`), computing `ROP = 20 + max(28, 20) = 48` and `suggested_replenishment_qty = 18` for `TST-001`, plus `Excess Stock` flagging for `EXC-001`.
14. **`test_synthetic_demo_seed_and_export_formats`:** Tests idempotent seeding (`15` meds, `3` suppliers -> second seed returns `0` no-op) and OpenPyXL workbook parsing (`Metadata` sheet contains `"SYNTHETIC DEMO DATA"`).
15. **`test_dashboard_kpis_and_filters_propagate_dynamically`:** Populates 2 suppliers and 3 medicines, checks all 6 unfiltered KPIs, and asserts category filter (`Antibiotics`), supplier filter (`Supplier A` usable `35.0`), and narrow date filter update snapshot slices cleanly.
16. **`test_all_streamlit_pages_load_cleanly`:** Renders `app.py` + all 8 `pages/*.py` in `AppTest`, checks zero exceptions, verifies zero `"real-time"`/`"live"` words, verifies exact 1 `"SYNTHETIC DEMO DATA"` banner per page, and tests interactive `dash_cats` category filter selection on `1_Dashboard.py`.

---

## 4. Actual Recorded `pytest -v` Execution Results

Executed cleanly in `.venv` (`Python 3.12.1`, `pytest-9.2.0`):

```text
============================= test session starts =============================
platform win32 -- Python 3.12.1, pytest-9.2.0, pluggy-1.7.0
collected 16 items

MedStock_Analytics/tests/test_expiry.py::test_fefo_expiry_simulation_prevents_double_counting PASSED [  6%]
MedStock_Analytics/tests/test_expiry.py::test_expired_batch_and_policy_buffer_handling PASSED [ 12%]
MedStock_Analytics/tests/test_forecasting.py::test_forecasting_fallback_for_insufficient_history PASSED [ 18%]
MedStock_Analytics/tests/test_forecasting.py::test_chronological_evaluation_and_reporting_gap_handling PASSED [ 25%]
MedStock_Analytics/tests/test_inventory.py::test_medicine_creation_and_duplicate_rejection PASSED [ 31%]
MedStock_Analytics/tests/test_inventory.py::test_safe_delete_medicine_blocked_when_referenced PASSED [ 37%]
MedStock_Analytics/tests/test_inventory.py::test_fefo_allocation_and_stock_update_after_sale PASSED [ 43%]
MedStock_Analytics/tests/test_inventory.py::test_expired_stock_excluded_and_negative_stock_prevented PASSED [ 50%]
MedStock_Analytics/tests/test_inventory.py::test_csv_etl_validation_duplicates_and_invalid_quantities PASSED [ 56%]
MedStock_Analytics/tests/test_inventory.py::test_batch_etl_rejects_invalid_expiry_and_unknown_medicine PASSED [ 62%]
MedStock_Analytics/tests/test_inventory.py::test_template_generation_csv_and_excel PASSED [ 68%]
MedStock_Analytics/tests/test_inventory.py::test_excel_import_and_historical_sales_etl PASSED [ 75%]
MedStock_Analytics/tests/test_replenishment.py::test_replenishment_calculation_excludes_expired_stock PASSED [ 81%]
MedStock_Analytics/tests/test_replenishment.py::test_synthetic_demo_seed_and_export_formats PASSED [ 87%]
MedStock_Analytics/tests/test_replenishment.py::test_dashboard_kpis_and_filters_propagate_dynamically PASSED [ 93%]
MedStock_Analytics/tests/test_replenishment.py::test_all_streamlit_pages_load_cleanly PASSED [100%]

============================= 16 passed in 31.22s =============================
```

---

## 5. What to Say to Your Mentor
> *"All 16 tests in our Pytest suite pass cleanly on isolated throwaway SQLite databases (`tests/conftest.py`). They verify FEFO deduction ordering, expired-stock blocking, negative-inventory prevention, malformed CSV/Excel ETL rejections, insufficient-history ML fallbacks, double-counting-free expiry simulations, dynamic dashboard filters, and headless Streamlit `AppTest` rendering across all eight pages."*
