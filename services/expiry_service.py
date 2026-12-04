"""Batch-level expiry-risk analysis using transparent day-by-day FEFO simulation."""

from __future__ import annotations

from datetime import date
from typing import Dict, List, Optional

import pandas as pd
from sqlalchemy.orm import Session

from config import DEFAULT_EXPIRY_THRESHOLDS, ExpiryThresholds
from services.forecasting_service import ForecastResult, forecast_all_medicines_summary
from services.inventory_service import get_batch_inventory_df


_MAX_SIMULATION_DAYS = 1825  # 5 years cap for batch-depletion projection


def evaluate_batch_expiry_risk(
    session: Session,
    as_of_date: Optional[date] = None,
    thresholds: ExpiryThresholds = DEFAULT_EXPIRY_THRESHOLDS,
    forecast_cache: Optional[Dict[int, ForecastResult]] = None,
    forecast_horizon_days: int = 30,
) -> pd.DataFrame:
    """Compute batch-level expiry exposure via sequential FEFO demand consumption.

    Rules:
    - Batches with expiry_date <= as_of_date are already Expired (100% unusable/at risk).
    - Active batches for each medicine are sorted strictly by expiry_date ASC (FEFO).
    - Forecast daily demand for day t is consumed sequentially from the earliest-expiring
      active batch still within `expiry_date - policy_buffer_days`.
    - Demand is NEVER double-counted across multiple batches on the same day.
    """
    ref_date = as_of_date or date.today()
    batches_df = get_batch_inventory_df(
        session=session,
        as_of_date=ref_date,
        approaching_days=thresholds.approaching_expiry_days,
        include_zero_stock=False,
    )

    columns = [
        "batch_id",
        "medicine_id",
        "medicine_code",
        "medicine_name",
        "category",
        "unit",
        "supplier_name",
        "batch_number",
        "purchase_date",
        "expiry_date",
        "days_remaining",
        "quantity_available",
        "unit_cost",
        "estimated_daily_demand",
        "projected_consumed_before_expiry",
        "estimated_unsold_quantity",
        "estimated_value_at_risk",
        "expiry_risk_pct",
        "is_approaching_expiry",
        "risk_classification",
        "fefo_rank",
        "flag_reason",
    ]

    if batches_df.empty:
        return pd.DataFrame(columns=columns)

    if forecast_cache is None:
        _, forecast_cache = forecast_all_medicines_summary(
            session=session, horizon_days=forecast_horizon_days, as_of_date=ref_date
        )

    results: List[Dict] = []

    for med_id, med_batches in batches_df.groupby("medicine_id", sort=False):
        f_res = forecast_cache.get(int(med_id))
        avg_daily = float(f_res.avg_forecast_daily_demand) if f_res is not None else 0.0
        daily_curve: List[float] = (
            list(map(float, f_res.forecast_df["forecast_demand"].tolist()))
            if f_res is not None and not f_res.forecast_df.empty
            else []
        )

        # Separate already expired vs active FEFO batches
        expired_df = med_batches[med_batches["days_remaining"] <= 0].sort_values(
            by=["expiry_date", "batch_id"]
        )
        active_df = med_batches[med_batches["days_remaining"] > 0].sort_values(
            by=["expiry_date", "purchase_date", "batch_id"]
        )

        # Record already expired batches immediately
        for _, row in expired_df.iterrows():
            qty = float(row["quantity_on_hand"])
            unit_cost = float(row["unit_cost"])
            days_rem = int(row["days_remaining"])
            results.append(
                {
                    "batch_id": int(row["batch_id"]),
                    "medicine_id": int(row["medicine_id"]),
                    "medicine_code": row["medicine_code"],
                    "medicine_name": row["medicine_name"],
                    "category": row["category"],
                    "unit": row["unit"],
                    "supplier_name": row["supplier_name"],
                    "batch_number": row["batch_number"],
                    "purchase_date": row["purchase_date"],
                    "expiry_date": row["expiry_date"],
                    "days_remaining": days_rem,
                    "quantity_available": round(qty, 2),
                    "unit_cost": round(unit_cost, 2),
                    "estimated_daily_demand": round(avg_daily, 2),
                    "projected_consumed_before_expiry": 0.0,
                    "estimated_unsold_quantity": round(qty, 2),
                    "estimated_value_at_risk": round(qty * unit_cost, 2),
                    "expiry_risk_pct": 100.0,
                    "is_approaching_expiry": False,
                    "risk_classification": "Expired",
                    "fefo_rank": None,
                    "flag_reason": (
                        f"Expired {abs(days_rem)} day(s) ago on {row['expiry_date']}; "
                        f"{qty:g} unit(s) excluded from usable FEFO stock."
                    ),
                }
            )

        if active_df.empty:
            continue

        # Prepare active FEFO simulation queue
        sim_batches = []
        max_usable_days = 0
        for rank, (_, row) in enumerate(active_df.iterrows(), start=1):
            days_rem = int(row["days_remaining"])
            # Policy cutoff stops consumption `policy_buffer_days` prior to expiry_date
            usable_days = max(0, days_rem - int(thresholds.policy_buffer_days))
            max_usable_days = max(max_usable_days, usable_days)
            sim_batches.append(
                {
                    "row": row,
                    "fefo_rank": rank,
                    "usable_days": usable_days,
                    "initial_qty": float(row["quantity_on_hand"]),
                    "remaining_qty": float(row["quantity_on_hand"]),
                }
            )

        sim_horizon = min(max_usable_days, _MAX_SIMULATION_DAYS)

        if avg_daily > 0 or any(d > 0 for d in daily_curve):
            for day_idx in range(sim_horizon):
                day_demand = daily_curve[day_idx] if day_idx < len(daily_curve) else avg_daily
                if day_demand <= 0:
                    continue
                rem_demand = float(day_demand)
                for sb in sim_batches:
                    if sb["remaining_qty"] <= 1e-9:
                        continue
                    # Cannot consume after configured expiry policy cutoff
                    if day_idx >= sb["usable_days"]:
                        continue
                    take = min(sb["remaining_qty"], rem_demand)
                    sb["remaining_qty"] = max(0.0, sb["remaining_qty"] - take)
                    rem_demand -= take
                    if rem_demand <= 1e-9:
                        break
                if all(sb["remaining_qty"] <= 1e-9 for sb in sim_batches):
                    break

        for sb in sim_batches:
            row = sb["row"]
            qty = sb["initial_qty"]
            days_rem = int(row["days_remaining"])
            unit_cost = float(row["unit_cost"])

            # If batch expires beyond simulation cap and demand > 0, check linear depletion
            if sb["usable_days"] > _MAX_SIMULATION_DAYS and avg_daily > 0 and sb["remaining_qty"] > 0:
                extra_days = sb["usable_days"] - _MAX_SIMULATION_DAYS
                sb["remaining_qty"] = max(0.0, sb["remaining_qty"] - extra_days * avg_daily)

            unsold = round(sb["remaining_qty"], 2)
            consumed = round(max(0.0, qty - unsold), 2)
            risk_pct = round((unsold / qty) * 100.0, 1) if qty > 0 else 0.0
            approaching = 0 < days_rem <= thresholds.approaching_expiry_days

            if sb["usable_days"] == 0 and qty > 0:
                risk_class = "High"
                reason = (
                    f"FEFO Rank #{sb['fefo_rank']}: {days_rem} day(s) left, within configured "
                    f"{thresholds.policy_buffer_days}-day expiry cutoff buffer; 100% ({unsold:g}) at risk."
                )
            elif risk_pct >= thresholds.high_risk_pct or (
                days_rem <= thresholds.high_risk_days and risk_pct >= 10.0
            ):
                risk_class = "High"
                reason = (
                    f"FEFO Rank #{sb['fefo_rank']}: Only {consumed:g} of {qty:g} unit(s) projected "
                    f"to sell before expiry ({days_rem}d left @ ~{avg_daily:g}/day); "
                    f"{unsold:g} unit(s) ({risk_pct:.1f}%) projected unsold."
                )
            elif risk_pct >= thresholds.medium_risk_pct or (
                days_rem <= thresholds.medium_risk_days and unsold > 0
            ):
                risk_class = "Medium"
                reason = (
                    f"FEFO Rank #{sb['fefo_rank']}: {days_rem}d remaining; {unsold:g} of {qty:g} "
                    f"unit(s) ({risk_pct:.1f}%) projected unsold after earlier FEFO batches."
                )
            else:
                risk_class = "Low"
                if approaching:
                    reason = (
                        f"FEFO Rank #{sb['fefo_rank']}: Approaching expiry ({days_rem}d left) but "
                        f"expected to clear {consumed:g}/{qty:g} unit(s) under ~{avg_daily:g}/day demand."
                    )
                else:
                    reason = (
                        f"FEFO Rank #{sb['fefo_rank']}: Healthy shelf life ({days_rem}d left); "
                        f"{risk_pct:.1f}% projected unsold."
                    )

            results.append(
                {
                    "batch_id": int(row["batch_id"]),
                    "medicine_id": int(row["medicine_id"]),
                    "medicine_code": row["medicine_code"],
                    "medicine_name": row["medicine_name"],
                    "category": row["category"],
                    "unit": row["unit"],
                    "supplier_name": row["supplier_name"],
                    "batch_number": row["batch_number"],
                    "purchase_date": row["purchase_date"],
                    "expiry_date": row["expiry_date"],
                    "days_remaining": days_rem,
                    "quantity_available": round(qty, 2),
                    "unit_cost": round(unit_cost, 2),
                    "estimated_daily_demand": round(avg_daily, 2),
                    "projected_consumed_before_expiry": consumed,
                    "estimated_unsold_quantity": unsold,
                    "estimated_value_at_risk": round(unsold * unit_cost, 2),
                    "expiry_risk_pct": risk_pct,
                    "is_approaching_expiry": approaching,
                    "risk_classification": risk_class,
                    "fefo_rank": sb["fefo_rank"],
                    "flag_reason": reason,
                }
            )

    df = pd.DataFrame(results, columns=columns)
    risk_order = {"Expired": 0, "High": 1, "Medium": 2, "Low": 3}
    df["_sort_order"] = df["risk_classification"].map(risk_order).fillna(9)
    df = df.sort_values(
        by=["_sort_order", "expiry_risk_pct", "days_remaining"],
        ascending=[True, False, True],
    ).drop(columns=["_sort_order"])
    return df.reset_index(drop=True)


def summarize_expiry_by_medicine(risk_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate batch expiry exposure at medicine level."""
    if risk_df.empty:
        return pd.DataFrame(
            columns=[
                "medicine_name",
                "category",
                "total_available_qty",
                "estimated_unsold_quantity",
                "estimated_value_at_risk",
                "at_risk_batch_count",
            ]
        )
    grouped = (
        risk_df.groupby(["medicine_name", "category"], as_index=False)
        .agg(
            total_available_qty=("quantity_available", "sum"),
            estimated_unsold_quantity=("estimated_unsold_quantity", "sum"),
            estimated_value_at_risk=("estimated_value_at_risk", "sum"),
            at_risk_batch_count=(
                "risk_classification",
                lambda s: int(s.isin(["Expired", "High", "Medium"]).sum()),
            ),
        )
        .sort_values(by="estimated_unsold_quantity", ascending=False)
    )
    return grouped.reset_index(drop=True)


def summarize_expiry_by_category(risk_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate batch expiry exposure at therapeutic category level."""
    if risk_df.empty:
        return pd.DataFrame(
            columns=[
                "category",
                "total_available_qty",
                "estimated_unsold_quantity",
                "estimated_value_at_risk",
                "expired_qty",
                "high_risk_qty",
                "medium_risk_qty",
            ]
        )
    work = risk_df.copy()
    work["expired_qty"] = work["estimated_unsold_quantity"].where(
        work["risk_classification"] == "Expired", 0.0
    )
    work["high_risk_qty"] = work["estimated_unsold_quantity"].where(
        work["risk_classification"] == "High", 0.0
    )
    work["medium_risk_qty"] = work["estimated_unsold_quantity"].where(
        work["risk_classification"] == "Medium", 0.0
    )
    grouped = (
        work.groupby("category", as_index=False)
        .agg(
            total_available_qty=("quantity_available", "sum"),
            estimated_unsold_quantity=("estimated_unsold_quantity", "sum"),
            estimated_value_at_risk=("estimated_value_at_risk", "sum"),
            expired_qty=("expired_qty", "sum"),
            high_risk_qty=("high_risk_qty", "sum"),
            medium_risk_qty=("medium_risk_qty", "sum"),
        )
        .sort_values(by="estimated_unsold_quantity", ascending=False)
    )
    return grouped.reset_index(drop=True)
