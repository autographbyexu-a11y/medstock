# Batch-Level FEFO Expiry-Risk Simulation Workflow

Exact logic implemented inside `services/expiry_service.py` (`evaluate_batch_expiry_risk()`). Crucially, forecast daily demand is consumed **sequentially across active batches** so demand is never double-counted.

```mermaid
flowchart TD
    START(["Load Non-Zero Stock Batches via get_batch_inventory_df(include_zero_stock=False)"]) --> FC["Fetch Forecast Curve / Avg Daily Demand per Medicine"]
    FC --> GROUP["Group Batches by medicine_id"]
    GROUP --> SEP{"Batch days_remaining <= 0?"}

    SEP -->|"Yes"| EXP["Classify Expired | expiry_risk_pct = 100.0% | unsold = quantity_available"]
    SEP -->|"No (Active)"| SORT["Sort Active Batches Strictly by expiry_date ASC, purchase_date ASC, batch_id ASC (FEFO Rank 1..N)"]

    SORT --> BUF["Set usable_days = max(0, days_remaining - policy_buffer_days)"]
    BUF --> DAYLOOP["For Simulated Day t = 0 to min(max_usable_days, 1825) - 1"]
    DAYLOOP --> DEMAND["day_demand = forecast_curve[t] if within horizon else avg_forecast_daily_demand"]
    DEMAND --> BATCHLOOP["Iterate FEFO Queue: Find Earliest Batch with remaining_qty > 0 AND t < usable_days"]
    BATCHLOOP --> DEDUCT["take = min(remaining_qty, rem_demand); Deduct from Batch & rem_demand"]
    DEDUCT --> NEXT{"rem_demand > 0 and More Usable Batches?"}
    NEXT -->|"Yes"| BATCHLOOP
    NEXT -->|"No"| NEXTDAY{"More Simulation Days & Remaining Stock?"}
    NEXTDAY -->|"Yes"| DAYLOOP
    NEXTDAY -->|"No"| RISKCALC["Compute unsold = remaining_qty, consumed = initial - unsold, expiry_risk_pct = (unsold / initial) * 100"]

    RISKCALC --> CLASSIFY{"Classify Risk Tier"}
    CLASSIFY -->|"usable_days == 0 and qty > 0"| HIGH["High Risk (Policy Cutoff Reached)"]
    CLASSIFY -->|"risk_pct >= high_pct OR (days_rem <= high_days and risk_pct >= 10%)"| HIGH
    CLASSIFY -->|"Else risk_pct >= med_pct OR (days_rem <= med_days and unsold > 0)"| MED["Medium Risk"]
    CLASSIFY -->|"Else"| LOW["Low Risk"]
```
