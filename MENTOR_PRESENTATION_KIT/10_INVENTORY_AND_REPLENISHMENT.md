# 10. Inventory Control, Audit Ledger & Replenishment Engine

This guide connects [services/inventory_service.py](../services/inventory_service.py), [services/sales_service.py](../services/sales_service.py), and [services/reorder_service.py](../services/reorder_service.py) — explaining how stock enters, leaves, gets audited, and generates shortage alerts while strictly refusing clinical diagnosis or automatic purchasing.

---

## 1. Inventory & Transaction Operations (`inventory_service.py`, `sales_service.py`)

### Stock-In Operations (Always Positive Movements)
1. **Opening / Manual Batch Creation (`add_batch()`, `inventory_service.py` line 173):**
   - Validates `medicine_id` and `supplier_id` exist, `quantity_received > 0`, `0 <= quantity_on_hand <= quantity_received`, `unit_cost >= 0`, `expiry_date > purchase_date`, and unique `(medicine_id, batch_number)`.
   - Appends a `StockMovement` with `movement_type="OPENING_STOCK"` (or custom type) when `on_hand > 0`.
2. **Supplier Purchase Receiving (`record_purchase()`, `sales_service.py` line 188):**
   - Wraps `add_batch(..., movement_type="PURCHASE")` + inserts a `Purchase` row recording `cost = round(qty * unit_cost, 2)` inside one transaction.
3. **Positive Physical Audit Adjustments (`adjust_stock(..., "ADJUSTMENT_IN")`, `inventory_service.py` line 248):**
   - Adds stock found during reconciliation with a **mandatory non-empty `reason`**.

### Stock-Out Operations (FEFO Sales & Audited Deductions)
1. **Sales Recording (`record_sale()`, `sales_service.py` line 112):**
   - Checks invoice uniqueness -> calls `preview_fefo_allocation()` -> deducts earliest-expiring non-expired batches -> creates normalized `SaleItem` allocation lines -> logs negative `StockMovement` (`"SALE"`).
2. **Outward Adjustments & Expiry Write-Offs (`adjust_stock()`, `inventory_service.py` lines 258–297):**
   - Accepts `"ADJUSTMENT_OUT"` (damaged/broken) or `"EXPIRED_WRITE_OFF"` (disposal of spoiled vials).
   - **Negative Stock Guardrail (lines 278–282):**
     ```python
     if batch.quantity_on_hand - qty < -1e-9:
         raise BusinessRuleError(
             f"Negative stock prevented: batch '{batch.batch_number}' only has "
             f"{batch.quantity_on_hand:g} units on hand (cannot deduct {qty:g})."
         )
     ```

### Immutable Audit Trail (`StockMovement`)
Every movement writes an append-only row (`get_stock_movements_df()`, line 543) with exact `movement_type`, signed `quantity`, `movement_date`, `reference` (`INV-...`, `PO-...`, `ADJ-...`), and `notes`. Even after `delete_medicine()` checks integrity, medicines tied to historical batches, sales, purchases, or movements **cannot** be erased (`BusinessRuleError`, line 133).

---

## 2. Shortage Detection & Reorder Point Formulas (`services/reorder_service.py`)

`evaluate_replenishment_alerts()` (lines 16–163) combines **current non-expired stock** from `get_medicine_stock_summary_df()` with **forecast daily demand** (`avg_forecast_daily_demand`) from `forecast_all_medicines_summary()`:

### Exact Formulas Implemented (Lines 78–92)
1. **Effective Lead Time ($\text{LT}$):** Uses optional UI override (`lead_time_override`) if enabled; otherwise each medicine's `default_lead_time_days`.
2. **Lead Time Demand:** Expected consumption while waiting for a supplier delivery:
   $$\text{Lead Time Demand} = \hat{d}_{\text{daily}} \times \text{Lead Time Days}$$
3. **Safety Stock:** Cushion against demand surges above the mean forecast:
   $$\text{Safety Stock} = \begin{cases} \max\bigl(\text{Safety Stock Days} \times \hat{d}_{\text{daily}},\; \text{Minimum Stock Level}\bigr) & \text{if minimum floor enabled} \\ \text{Safety Stock Days} \times \hat{d}_{\text{daily}} & \text{otherwise} \end{cases}$$
   *(Default `default_safety_stock_days = 7` in `config.py`; `use_minimum_stock_floor = True`.)*
4. **Reorder Point ($\text{ROP}$):**
   $$\text{Reorder Point} = \text{Lead Time Demand} + \text{Safety Stock}$$
5. **Indicative Suggested Replenishment Quantity:**
   $$\text{Suggested Replenishment Qty} = \max\bigl(0,\; \text{Reorder Point} - \text{Usable Non-Expired Inventory}\bigr)$$
6. **Days of Stock & Potential Stockout Date:**
   $$\text{Estimated Days of Stock} = \frac{\text{Usable Inventory}}{\hat{d}_{\text{daily}}}, \qquad \text{Potential Stockout Date} = \text{ref\_date} + \left\lfloor \frac{\text{Usable Inventory}}{\hat{d}_{\text{daily}}} \right\rfloor \text{ days}$$

---

## 3. Alert Priority Classification Logic (Lines 94–125)

| Priority | Alert Category | Exact Condition in `reorder_service.py` | Action Needed (Human Decision Only) |
| :---: | :--- | :--- | :--- |
| `0` | **Critical Low Stock** | `usable_stock <= 0` **OR** `usable_stock <= min_stock` **OR** `(safety_stock > 0 and usable_stock < safety_stock)` | Urgent manual reorder review; stock already inside safety buffer or minimum floor |
| `1` | **Potential Stockout** | `usable_stock <= reorder_point` **OR** `estimated_days_of_stock <= lead_time_days` | Stock covers < `LT + Safety` days; order soon to avoid shortage before arrival |
| `2` | **Excess Stock** | `days_of_stock > excess_stock_days_threshold` (default `90d`) **OR** `(demand == 0 and usable > max(3 * min_stock, 50))` | Hold further purchasing; monitor for expiry exposure (`MED-012`, `MED-008`) |
| `3` | **Normal Stock** | Above `reorder_point` and `<= 90d` cover | Healthy operational buffer |

---

## 4. Worked Numerical Examples (Test Proof + Live Demo Data)

### Example A: Why Expired Stock Must Be Excluded (`tests/test_replenishment.py`, `TST-001`)
Suppose `TST-001` has **`100` expired units** (`R-EXP`) + **`30` usable units** (`R-ACT`), `min_stock = 20`, `lead_time = 5 days`, `forecast_daily_demand = 4.0`, `safety_stock_days = 7`:
- **Total physical count looks like `130`**, which would falsely show plenty of stock!
- **MedStock computation (using `usable_inventory = 30.0`, `expired_inventory_excluded = 100.0`):**
  1. `Lead Time Demand` $= 4.0 \times 5 = \mathbf{20.0}$
  2. `Safety Stock` $= \max(7 \times 4.0,\; 20.0) = \max(28.0, 20.0) = \mathbf{28.0}$
  3. `Reorder Point` $= 20.0 + 28.0 = \mathbf{48.0}$
  4. `Suggested Qty` $= \max(0,\; 48.0 - 30.0) = \mathbf{18.0}$ units (`Potential Stockout`, covering only `7.5 days`).

### Example B: Live Demo Replenishment Alerts (`medstock_analytics.db`, `as_of_date = 2026-12-04`)

| Medicine | Usable | Expired Excluded | Lead Time | Forecast/d | Lead Demand | Safety Stock | Reorder Point | Suggested Qty | Cover Days | Est. Stockout | Alert Category |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `MED-010` ORS | `22` | `0` | `4d` | `5.96` | `23.84` | `45.0` *(min floor)* | **`68.84`** | **`46.84`** | `3.7d` | `2026-12-07` | **Critical Low Stock** |
| `MED-011` Salbutamol | `34` | `0` | `10d` | `2.29` | `22.90` | `18.0` *(min floor)* | **`40.90`** | **`6.90`** | `14.8d` | `2026-12-18` | **Potential Stockout** |
| `MED-008` Cough Syrup | `250` | `0` | `6d` | `2.71` | `16.26` | `20.0` *(min floor)* | `36.26` | `0.00` | `92.3d` | `2027-03-06` | **Excess Stock** |
| `MED-012` Hydrocortisone | `135` | `0` | `10d` | `0.44` | `4.40` | `10.0` *(min floor)* | `14.40` | `0.00` | `306.8d` | `2027-10-06` | **Excess Stock** |
| `MED-013` Povidone Iodine | `82` | **`18`** | `7d` | `0.67` | `4.69` | `12.0` *(min floor)* | `16.69` | `0.00` | `122.4d` | `2027-04-05` | **Excess Stock** |

> Notice **`MED-013`**! Its `alert_reason` automatically appends: `"(18 expired unit(s) excluded from usable stock.)"` so inventory managers know `18` expired bottles must be written off rather than counted as cover!

---

## 5. What to Say to Your Mentor
> *"Every inventory mutation writes to an immutable `stock_movements` audit ledger inside an ACID database session while forbidding negative stock. Our replenishment engine computes `Reorder Point = (Forecast Daily Demand * Lead Time) + max(Safety Days * Demand, Min Stock Floor)`, then subtracts strictly non-expired usable inventory (`expired_inventory_excluded` separated) to give managers transparent indicative reorder quantities without ever automating supplier orders."*
