"""Low-stock detection, shortage prediction, and indicative replenishment engine."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Dict, Optional

import pandas as pd
from sqlalchemy.orm import Session

from config import DEFAULT_REPLENISHMENT_CONFIG, ReplenishmentConfig
from services.forecasting_service import ForecastResult, forecast_all_medicines_summary
from services.inventory_service import get_medicine_stock_summary_df


def evaluate_replenishment_alerts(
    session: Session,
    as_of_date: Optional[date] = None,
    safety_stock_days: int = DEFAULT_REPLENISHMENT_CONFIG.default_safety_stock_days,
    lead_time_override: Optional[int] = None,
    use_minimum_stock_floor: bool = DEFAULT_REPLENISHMENT_CONFIG.use_minimum_stock_floor,
    excess_stock_days_threshold: int = DEFAULT_REPLENISHMENT_CONFIG.excess_stock_days_threshold,
    forecast_cache: Optional[Dict[int, ForecastResult]] = None,
) -> pd.DataFrame:
    """Compute reorder point, indicative replenishment quantities, and shortage alerts.

    Formula:
        Lead Time Demand = Forecast Daily Demand * Lead Time (days)
        Safety Stock     = max(Safety Stock Days * Forecast Daily Demand, Min Stock Level) if floor enabled
                           else Safety Stock Days * Forecast Daily Demand
        Reorder Point    = Lead Time Demand + Safety Stock
        Suggested Qty    = max(0, Reorder Point - Usable Non-Expired Inventory)

    Note: Suggests indicative quantities only; never automatically places orders.
    """
    ref_date = as_of_date or date.today()
    stock_df = get_medicine_stock_summary_df(session=session, as_of_date=ref_date)

    columns = [
        "medicine_id",
        "medicine_code",
        "medicine_name",
        "category",
        "unit",
        "usable_inventory",
        "expired_inventory_excluded",
        "minimum_stock_level",
        "lead_time_days",
        "forecast_daily_demand",
        "lead_time_demand",
        "safety_stock",
        "reorder_point",
        "suggested_replenishment_qty",
        "estimated_days_of_stock",
        "potential_stockout_date",
        "alert_category",
        "alert_reason",
    ]
    if stock_df.empty:
        return pd.DataFrame(columns=columns)

    if forecast_cache is None:
        _, forecast_cache = forecast_all_medicines_summary(
            session=session, horizon_days=30, as_of_date=ref_date
        )

    rows = []
    for _, med in stock_df.iterrows():
        med_id = int(med["medicine_id"])
        usable_stock = float(med["usable_stock"])
        expired_stock = float(med["expired_stock"])
        min_stock = float(med["minimum_stock_level"])
        lead_days = int(
            lead_time_override if lead_time_override is not None else med["default_lead_time_days"]
        )

        f_res = forecast_cache.get(med_id)
        daily_demand = float(f_res.avg_forecast_daily_demand) if f_res is not None else 0.0

        lead_time_demand = round(daily_demand * lead_days, 2)
        demand_safety = round(daily_demand * max(0, int(safety_stock_days)), 2)
        safety_stock = round(max(demand_safety, min_stock), 2) if use_minimum_stock_floor else demand_safety

        reorder_point = round(lead_time_demand + safety_stock, 2)
        suggested_qty = round(max(0.0, reorder_point - usable_stock), 2)

        if daily_demand > 0:
            days_of_stock: Optional[float] = round(usable_stock / daily_demand, 1)
            stockout_date: Optional[date] = ref_date + timedelta(days=int(usable_stock // daily_demand))
        else:
            days_of_stock = None
            stockout_date = None

        # Classify alert priority
        if usable_stock <= 0 or usable_stock <= min_stock or (safety_stock > 0 and usable_stock < safety_stock):
            alert_cat = "Critical Low Stock"
            reason = (
                f"Usable stock ({usable_stock:g} {med['unit']}) is at/below safety threshold "
                f"(Min={min_stock:g}, Safety Stock={safety_stock:g}). "
                f"Indicative reorder: {suggested_qty:g} {med['unit']}."
            )
        elif usable_stock <= reorder_point or (days_of_stock is not None and days_of_stock <= lead_days):
            alert_cat = "Potential Stockout"
            reason = (
                f"Usable stock ({usable_stock:g}) is below Reorder Point ({reorder_point:g} = "
                f"{lead_days}d lead demand {lead_time_demand:g} + safety {safety_stock:g}); "
                f"est. cover {days_of_stock}d vs {lead_days}d lead time."
            )
        elif (
            days_of_stock is not None and days_of_stock > excess_stock_days_threshold
        ) or (daily_demand == 0 and usable_stock > max(min_stock * 3.0, 50.0)):
            alert_cat = "Excess Stock"
            cover_txt = f"{days_of_stock:.1f} days of demand" if days_of_stock is not None else "zero active demand"
            reason = (
                f"Usable stock ({usable_stock:g}) covers {cover_txt}, exceeding "
                f"{excess_stock_days_threshold}-day excess threshold."
            )
        else:
            alert_cat = "Normal Stock"
            cover_txt = f"~{days_of_stock:.1f} days cover" if days_of_stock is not None else "no active demand"
            reason = (
                f"Usable stock ({usable_stock:g}) exceeds Reorder Point ({reorder_point:g}); "
                f"{cover_txt}."
            )

        if expired_stock > 0:
            reason += f" ({expired_stock:g} expired unit(s) excluded from usable stock.)"

        rows.append(
            {
                "medicine_id": med_id,
                "medicine_code": med["medicine_code"],
                "medicine_name": med["medicine_name"],
                "category": med["category"],
                "unit": med["unit"],
                "usable_inventory": round(usable_stock, 2),
                "expired_inventory_excluded": round(expired_stock, 2),
                "minimum_stock_level": round(min_stock, 2),
                "lead_time_days": lead_days,
                "forecast_daily_demand": round(daily_demand, 2),
                "lead_time_demand": lead_time_demand,
                "safety_stock": safety_stock,
                "reorder_point": reorder_point,
                "suggested_replenishment_qty": suggested_qty,
                "estimated_days_of_stock": days_of_stock,
                "potential_stockout_date": stockout_date,
                "alert_category": alert_cat,
                "alert_reason": reason,
            }
        )

    df = pd.DataFrame(rows, columns=columns)
    priority = {
        "Critical Low Stock": 0,
        "Potential Stockout": 1,
        "Excess Stock": 2,
        "Normal Stock": 3,
    }
    df["_prio"] = df["alert_category"].map(priority).fillna(9)
    df = df.sort_values(by=["_prio", "suggested_replenishment_qty"], ascending=[True, False]).drop(
        columns=["_prio"]
    )
    return df.reset_index(drop=True)
