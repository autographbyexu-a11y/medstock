# 09. FEFO Allocation & Batch Expiry-Risk Simulation

Unlike consumer electronics or books, medicines carry strict legal expiration dates. Dispensing an expired product is unsafe, and storing newer batches ahead of older-expiring batches guarantees preventable expiry losses. MedStock implements **FEFO (First Expiry, First Out)** across both live sales billing ([services/sales_service.py](../services/sales_service.py)) and predictive expiry-risk simulation ([services/expiry_service.py](../services/expiry_service.py)).

See the full simulation workflow in [diagrams/expiry_risk_workflow.md](./diagrams/expiry_risk_workflow.md).

---

## 1. FIFO vs. FEFO (Why Receipt Date Isn't Enough)

| Strategy | Full Name | Batch Sort Key | Pharmacy Flaw / Strength |
| :--- | :--- | :--- | :--- |
| **FIFO** | First In, First Out | `purchase_date ASC` | Assumes earlier deliveries always expire earlier — **false** if Supplier A delivered a batch expiring in 18 months yesterday while Supplier B delivered short-expiry relief stock (`+30 days`) today! |
| **FEFO** *(MedStock)* | First Expiry, First Out | `expiry_date ASC, purchase_date ASC, batch_id ASC` | Always sells the **earliest-expiring usable batch first** (`tests/test_inventory.py` line 88 explicitly tests creating `BATCH-LATER (+180d)` first and `BATCH-EARLIER (+30d)` second — FEFO drains `BATCH-EARLIER` first!). |

---

## 2. Live FEFO Allocation During Sales (`services/sales_service.py`)

Both read-only billing preview (`preview_fefo_allocation()`, lines 32–109) and transactional checkout (`record_sale()`, lines 112–185) execute identical FEFO guarantees:

1. **Expired Batch Exclusion:**
   ```python
   usable_batches = session.scalars(
       select(Batch)
       .where(
           Batch.medicine_id == medicine_id,
           Batch.quantity_on_hand > 0,
           Batch.expiry_date > ref_date,   # strictly after sale/reference date!
       )
       .order_by(Batch.expiry_date.asc(), Batch.purchase_date.asc(), Batch.batch_id.asc())
   ).all()
   ```
   Batches with `expiry_date <= ref_date` are **never** picked — even if a shelf holds `50` expired units (`MED-013 DEMO-MED-013-EXP-OLD`), MedStock raises `InsufficientStockError` if `usable_stock` is too low rather than slipping expired medicines onto an invoice.
2. **Invoice Cart Isolation (`pending_deductions`):** When building a multi-line invoice on Page 3, `pending_deductions` subtracts quantities already allocated by earlier lines in `st.session_state["sale_cart"]` so the UI never double-promises the same batch twice!
3. **Splitting Across Multiple Batches & Zero Negative Inventory:**
   - Takes `take = min(effective_avail, remaining)` per batch until `remaining == 0`.
   - Deducts atomically inside `get_session()` (`max(0.0, round(batch.quantity_on_hand - alloc_qty, 4))`), inserts one `SaleItem` per allocated batch for 1:1 batch traceability, and writes a negative `StockMovement` (`movement_type="SALE"`).
   - Enforced again at SQLite/MySQL engine level by `CHECK (quantity_on_hand >= 0)`.

---

## 3. Sequential Day-by-Day Expiry-Risk Engine (`services/expiry_service.py`)

How do you know *today* whether 190 bottles of Cough Syrup expiring in 45 days (`MED-008`) will actually sell before spoiling?

### The Double-Counting Trap in Naive Spreadsheets
Suppose a medicine sells `5 units/day` and has two active batches:
- `Batch A`: `40 units`, expires in `10 days`
- `Batch B`: `80 units`, expires in `20 days`

A naive spreadsheet checks each row independently: *"Batch B has `20 days * 5/day = 100` demand, which covers `80 units` -> 0% risk!"*  
**Why is that dangerously wrong?** Because during Days `0..7`, customers buy **`40` units from `Batch A` first**, not from `Batch B`! By Day `8`, `Batch B` only gets Days `8..19` (`12` days) of sales (`60 units`), leaving **`20 units (25%)` spoiling on expiry day**!

### Exact Sequential Simulation Algorithm (`evaluate_batch_expiry_risk()`, lines 19–259)
1. **Separate Already Expired Batches (`days_remaining <= 0`):** Immediately mark `expiry_risk_pct = 100.0`, `projected_consumed = 0.0`, `estimated_unsold_quantity = quantity_on_hand`, `risk_classification = "Expired"`, `fefo_rank = None`.
2. **Queue Active Batches in FEFO Order:** Assign `fefo_rank = 1, 2, ...` sorted by `(expiry_date, purchase_date, batch_id)`.
3. **Compute Policy Cutoff Window:**
   $$\text{usable\_days}_b = \max\bigl(0,\; \text{days\_remaining}_b - \text{policy\_buffer\_days}\bigr)$$
   *(If a clinic refuses to dispense within 7 days of expiry, setting `policy_buffer_days=7` stops simulated sales 7 days early.)*
4. **Daily Demand Allocation Loop (lines 154–171):**
   For each simulated future day $t \in [0, \text{sim\_horizon})$ (capped at `1,825` days / 5 years, with linear tail depletion beyond cap if needed):
   - Pull `day_demand` from `forecast_df["forecast_demand"]` if within forecast horizon, else `avg_daily`.
   - Iterate `sb` in `sim_batches` (FEFO rank 1 -> rank 2 -> ...):
     - Skip if `sb["remaining_qty"] <= 0` OR **`t >= sb["usable_days"]`** (past batch expiry cutoff!).
     - Allocate `take = min(sb["remaining_qty"], rem_demand)`, subtract from both `sb["remaining_qty"]` and `rem_demand`.
     - Stop once `rem_demand == 0` -> **so `day_demand` is NEVER counted twice across competing batches!**

---

## 4. Complete Worked Numerical Example (Verified Against `tests/test_expiry.py`)

Reproducing exact numbers from `test_fefo_expiry_simulation_prevents_double_counting()` (`tests/test_expiry.py`, lines 13–116) with constant forecast demand `= 5.0 units/day` and `policy_buffer_days = 0`:

| Batch | Qty Available | Expires In | Usable Days | Simulated Consumption Window | Consumed Before Expiry | Est. Unsold | Risk % | Tier |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :--- |
| `FEFO-1` *(Rank #1)* | `40` | `10d` | `10` | Days `0..7` (`8 days * 5 = 40`) | `40.0` | `0.0` | `0.0%` | **Low** |
| `FEFO-2` *(Rank #2)* | `80` | `20d` | `20` | Days `8..19` (`12 days * 5 = 60`) | `60.0` | **`20.0`** | **`25.0%`** | **High** *(25% unsold w/ 20d <= 30d)* |
| `FEFO-3` *(Rank #3)* | `160` | `45d` | `45` | Days `20..44` (`25 days * 5 = 125`) | `125.0` | **`35.0`** | **`21.9%`** | **Medium** *(>= 15%)* |

Notice: Days `0..44` (`45` total days * `5` = `225` total units consumed = `40 + 60 + 125`), matching total system demand with **zero double-counting**!

### Real Verified Demo Outputs (`medstock_analytics.db`, `as_of_date = 2026-12-04`)
| Medicine | Batch | Qty Available | Days Remaining | Daily Demand | Projected Sold | Est. Unsold | Risk % | Value at Risk (`₹`) | Risk Class |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `MED-013` | `DEMO-MED-013-EXP-OLD` | `18.0` | `-12` | `0.67` | `0.00` | **`18.00`** | `100.0%` | `₹576.00` | **Expired** |
| `MED-014` | `DEMO-MED-014-EXP-DROP` | `14.0` | `-5` | `0.79` | `0.00` | **`14.00`** | `100.0%` | `₹616.00` | **Expired** |
| `MED-012` | `DEMO-MED-012-SLOW-EXP` | `95.0` | `28` | `0.44` | `12.31` | **`82.69`** | `87.0%` | `₹2,976.84` | **High** |
| `MED-008` | `DEMO-MED-008-NEAR-EXP` | `190.0` | `45` | `2.71` | `121.90` | **`68.10`** | `35.8%` | `₹3,268.80` | **Medium** |
| `MED-013` | `DEMO-MED-013-MED-EXP` | `52.0` | `50` | `0.67` | `33.45` | **`18.55`** | `35.7%` | `₹593.60` | **Medium** |

---

## 5. Expiry Classification Rules & Configurable Thresholds (`config.py`)

Configured via frozen dataclass `ExpiryThresholds` (`config.py`, lines 73–82) and adjustable interactively in Page 5 (`Configure Expiry Policy & Risk Thresholds`):

| Config Parameter | `.env` Key | Default | Role in `evaluate_batch_expiry_risk()` (lines 189–223) |
| :--- | :--- | :---: | :--- |
| `approaching_expiry_days` | `APPROACHING_EXPIRY_DAYS` | **`90`** | Sets `is_approaching_expiry = True` when `0 < days_remaining <= 90` |
| `policy_buffer_days` | `EXPIRY_POLICY_BUFFER_DAYS` | **`0`** | Stops simulated sales `N` days early; if `usable_days == 0` -> **High Risk (`100%`)** |
| `high_risk_pct` | `HIGH_RISK_PCT_THRESHOLD` | **`50.0%`** | Unsold `>= 50%` triggers **High** |
| `high_risk_days` | `HIGH_RISK_DAYS_THRESHOLD` | **`30`** | `days_remaining <= 30` AND `unsold >= 10%` triggers **High** (`MED-012`, `FEFO-2`) |
| `medium_risk_pct` | `MEDIUM_RISK_PCT_THRESHOLD` | **`15.0%`** | Unsold `>= 15%` triggers **Medium** (`MED-008`, `MED-013 MED-EXP`) |
| `medium_risk_days` | `MEDIUM_RISK_DAYS_THRESHOLD` | **`60`** | `days_remaining <= 60` AND `unsold > 0` triggers **Medium** |

Batches below all risk criteria qualify as **`Low`**, keeping a clear human-readable `flag_reason` string explaining exact FEFO rank and projected numbers.

---

## 6. What to Say to Your Mentor
> *"MedStock enforces FEFO across both live checkout and expiry analytics. During sales, expired batches (`expiry_date <= sale_date`) are blocked and usable batches are consumed earliest-expiry-first. During risk prediction, a sequential daily FEFO loop consumes forecasted demand batch by batch so demand is never double-counted across overlapping batches."*
