"""Exploratory data analysis (EDA) and current inventory snapshot KPI computations."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from sqlalchemy.orm import Session

from config import DEFAULT_EXPIRY_THRESHOLDS, DEFAULT_REPLENISHMENT_CONFIG
from services.expiry_service import evaluate_batch_expiry_risk
from services.forecasting_service import ForecastResult, forecast_all_medicines_summary
from services.inventory_service import (
    get_batch_inventory_df,
    get_medicine_stock_summary_df,
    get_stock_movements_df,
    list_medicines_df,
    list_suppliers_df,
)
from services.reorder_service import evaluate_replenishment_alerts
from services.sales_service import get_purchases_history_df, get_sales_history_df


def compute_dashboard_snapshot(
    session: Session,
    as_of_date: Optional[date] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    medicine_ids: Optional[List[int]] = None,
    categories: Optional[List[str]] = None,
    supplier_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """Compute inventory snapshot KPIs and filtered analytics frames strictly from database state."""
    ref_date = as_of_date or date.today()

    meds_df = list_medicines_df(session)
    suppliers_df = list_suppliers_df(session)
    batches_df = get_batch_inventory_df(
        session,
        as_of_date=ref_date,
        approaching_days=DEFAULT_EXPIRY_THRESHOLDS.approaching_expiry_days,
        include_zero_stock=True,
    )
    stock_summary_df = get_medicine_stock_summary_df(session, as_of_date=ref_date)
    sales_df = get_sales_history_df(
        session,
        start_date=start_date,
        end_date=end_date,
        medicine_ids=medicine_ids,
        categories=categories,
    )
    purchases_df = get_purchases_history_df(
        session,
        start_date=start_date,
        end_date=end_date,
        supplier_ids=supplier_ids,
        medicine_ids=medicine_ids,
        categories=categories,
    )

    # Forecast once and share across expiry & replenishment engines
    forecast_summary_df, forecast_cache = forecast_all_medicines_summary(
        session=session, horizon_days=14, as_of_date=ref_date
    )
    expiry_df = evaluate_batch_expiry_risk(
        session=session,
        as_of_date=ref_date,
        thresholds=DEFAULT_EXPIRY_THRESHOLDS,
        forecast_cache=forecast_cache,
    )
    alerts_df = evaluate_replenishment_alerts(
        session=session,
        as_of_date=ref_date,
        safety_stock_days=DEFAULT_REPLENISHMENT_CONFIG.default_safety_stock_days,
        forecast_cache=forecast_cache,
    )

    # Apply optional dashboard filters cleanly across all tables
    filtered_med_ids = set(meds_df["medicine_id"].tolist()) if not meds_df.empty else set()
    if medicine_ids:
        filtered_med_ids &= set(medicine_ids)
    if categories and not meds_df.empty:
        cat_meds = set(meds_df[meds_df["category"].isin(categories)]["medicine_id"].tolist())
        filtered_med_ids &= cat_meds
    if supplier_ids:
        sup_meds = (
            set(batches_df[batches_df["supplier_id"].isin(supplier_ids)]["medicine_id"].tolist())
            if not batches_df.empty
            else set()
        )
        filtered_med_ids &= sup_meds

    def _filter_med(df: pd.DataFrame) -> pd.DataFrame:
        if df.empty or "medicine_id" not in df.columns:
            return df
        return df[df["medicine_id"].isin(filtered_med_ids)].reset_index(drop=True)

    f_meds = _filter_med(meds_df)
    f_batches = _filter_med(batches_df)
    if supplier_ids and not f_batches.empty:
        f_batches = f_batches[f_batches["supplier_id"].isin(supplier_ids)].reset_index(drop=True)

    # When supplier filter is active, recompute stock summary strictly from the supplier's batches
    # so Total Available Stock KPI and Category Stock charts reflect only that supplier's stock.
    if supplier_ids:
        if f_meds.empty:
            f_stock = stock_summary_df.iloc[0:0].copy()
        else:
            rebuilt_rows = []
            for _, med in f_meds.iterrows():
                mid = int(med["medicine_id"])
                mb = f_batches[f_batches["medicine_id"] == mid] if not f_batches.empty else pd.DataFrame()
                if mb.empty:
                    u_qty, e_qty, u_val, u_cnt, e_cnt, earliest = 0.0, 0.0, 0.0, 0, 0, None
                else:
                    u_df = mb[(mb["quantity_on_hand"] > 0) & (mb["days_remaining"] > 0)]
                    e_df = mb[(mb["quantity_on_hand"] > 0) & (mb["days_remaining"] <= 0)]
                    u_qty = float(u_df["quantity_on_hand"].sum())
                    e_qty = float(e_df["quantity_on_hand"].sum())
                    u_val = float(u_df["stock_value"].sum())
                    u_cnt = int(len(u_df))
                    e_cnt = int(len(e_df))
                    earliest = u_df["expiry_date"].min() if not u_df.empty else None
                rebuilt_rows.append(
                    {
                        "medicine_id": mid,
                        "medicine_code": med["medicine_code"],
                        "medicine_name": med["medicine_name"],
                        "category": med["category"],
                        "unit": med["unit"],
                        "minimum_stock_level": float(med["minimum_stock_level"]),
                        "default_lead_time_days": int(med["default_lead_time_days"]),
                        "usable_stock": round(u_qty, 2),
                        "expired_stock": round(e_qty, 2),
                        "total_on_hand": round(u_qty + e_qty, 2),
                        "usable_batch_count": u_cnt,
                        "expired_batch_count": e_cnt,
                        "earliest_usable_expiry": earliest,
                        "usable_stock_value": round(u_val, 2),
                        "is_demo": bool(med["is_demo"]),
                    }
                )
            f_stock = pd.DataFrame(rebuilt_rows, columns=stock_summary_df.columns)
    else:
        f_stock = _filter_med(stock_summary_df)

    # Filter sales_df by supplier-allocated batches when supplier filter is active
    f_sales = sales_df
    if supplier_ids and not f_sales.empty:
        sup_batch_ids = set(f_batches["batch_id"].tolist()) if not f_batches.empty else set()
        batch_match = f_sales["allocated_batch_id"].isin(sup_batch_ids)
        # For historical-log-only rows (allocated_batch_id is NaN), match via filtered_med_ids
        hist_match = f_sales["allocated_batch_id"].isna() & f_sales["medicine_id"].isin(filtered_med_ids)
        f_sales = f_sales[batch_match | hist_match].reset_index(drop=True)

    f_expiry = _filter_med(expiry_df)
    if supplier_ids and not f_expiry.empty and "supplier_name" in f_expiry.columns:
        valid_sups = set(
            suppliers_df[suppliers_df["supplier_id"].isin(supplier_ids)]["supplier_name"].tolist()
        )
        f_expiry = f_expiry[f_expiry["supplier_name"].isin(valid_sups)].reset_index(drop=True)

    f_alerts = _filter_med(alerts_df)
    f_forecast = _filter_med(forecast_summary_df)

    # 6 Core KPI Cards dynamically computed from filtered database metrics
    total_medicines = int(len(f_meds))
    total_usable_stock = float(f_stock["usable_stock"].sum()) if not f_stock.empty else 0.0
    total_expired_stock = float(f_stock["expired_stock"].sum()) if not f_stock.empty else 0.0
    low_stock_count = (
        int((f_alerts["alert_category"] == "Critical Low Stock").sum())
        if not f_alerts.empty
        else 0
    )
    batches_nearing_expiry = (
        int(f_expiry["is_approaching_expiry"].sum()) if not f_expiry.empty else 0
    )
    expired_batches_count = (
        int((f_expiry["risk_classification"] == "Expired").sum())
        if not f_expiry.empty
        else 0
    )
    potential_stockout_alerts = (
        int(f_alerts["alert_category"].isin(["Critical Low Stock", "Potential Stockout"]).sum())
        if not f_alerts.empty
        else 0
    )

    kpis = {
        "total_medicines": total_medicines,
        "total_usable_stock": round(total_usable_stock, 2),
        "total_expired_stock": round(total_expired_stock, 2),
        "low_stock_medicines": low_stock_count,
        "batches_nearing_expiry": batches_nearing_expiry,
        "expired_batches": expired_batches_count,
        "potential_stockout_alerts": potential_stockout_alerts,
    }

    has_demo_data = bool(
        (not meds_df.empty and meds_df["is_demo"].any())
        or (not batches_df.empty and batches_df["is_demo"].any())
        or (not sales_df.empty and sales_df["is_demo"].any())
        or (not suppliers_df.empty and suppliers_df["is_demo"].any())
        or (not purchases_df.empty and purchases_df["is_demo"].any())
    )

    return {
        "kpis": kpis,
        "has_demo_data": has_demo_data,
        "medicines_df": f_meds,
        "suppliers_df": suppliers_df,
        "batches_df": f_batches,
        "stock_summary_df": f_stock,
        "sales_df": f_sales,
        "purchases_df": purchases_df,
        "expiry_df": f_expiry,
        "alerts_df": f_alerts,
        "forecast_summary_df": f_forecast,
        "forecast_cache": forecast_cache,
    }


def get_daily_sales_trend(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate sales into daily units sold and revenue."""
    if sales_df.empty:
        return pd.DataFrame(columns=["sale_date", "units_sold", "revenue", "invoice_count"])
    daily = (
        sales_df.groupby("sale_date", as_index=False)
        .agg(
            units_sold=("quantity_sold", "sum"),
            revenue=("line_revenue", "sum"),
            invoice_count=("invoice_number", "nunique"),
        )
        .sort_values("sale_date")
    )
    return daily.reset_index(drop=True)


def get_monthly_sales_trend(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate sales into monthly units sold and revenue."""
    if sales_df.empty:
        return pd.DataFrame(columns=["month", "units_sold", "revenue", "invoice_count"])
    work = sales_df.copy()
    work["month"] = pd.to_datetime(work["sale_date"]).dt.to_period("M").astype(str)
    monthly = (
        work.groupby("month", as_index=False)
        .agg(
            units_sold=("quantity_sold", "sum"),
            revenue=("line_revenue", "sum"),
            invoice_count=("invoice_number", "nunique"),
        )
        .sort_values("month")
    )
    return monthly.reset_index(drop=True)


def get_medicine_sales_summary(
    sales_df: pd.DataFrame,
    stock_summary_df: pd.DataFrame,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> pd.DataFrame:
    """Compute medicine-wise sales totals, average daily demand, and inventory turnover."""
    if stock_summary_df.empty:
        return pd.DataFrame(
            columns=[
                "medicine_id",
                "medicine_code",
                "medicine_name",
                "category",
                "unit",
                "total_units_sold",
                "total_revenue",
                "active_sale_days",
                "avg_daily_demand",
                "usable_stock",
                "inventory_turnover",
                "turnover_status",
            ]
        )

    if sales_df.empty:
        span_days = 1
        grouped = pd.DataFrame(
            columns=["medicine_id", "total_units_sold", "total_revenue", "active_sale_days"]
        )
    else:
        min_d = start_date or sales_df["sale_date"].min()
        max_d = end_date or sales_df["sale_date"].max()
        span_days = max(1, (max_d - min_d).days + 1)
        grouped = (
            sales_df.groupby("medicine_id", as_index=False)
            .agg(
                total_units_sold=("quantity_sold", "sum"),
                total_revenue=("line_revenue", "sum"),
                active_sale_days=("sale_date", "nunique"),
            )
        )

    merged = stock_summary_df.merge(grouped, on="medicine_id", how="left")
    merged["total_units_sold"] = merged["total_units_sold"].fillna(0.0).round(2)
    merged["total_revenue"] = merged["total_revenue"].fillna(0.0).round(2)
    merged["active_sale_days"] = merged["active_sale_days"].fillna(0).astype(int)
    merged["avg_daily_demand"] = (merged["total_units_sold"] / float(span_days)).round(2)

    turnover_vals = []
    turnover_notes = []
    for _, r in merged.iterrows():
        usable = float(r["usable_stock"])
        sold = float(r["total_units_sold"])
        active_days = int(r["active_sale_days"])
        if active_days >= 14 and usable > 0:
            turnover_vals.append(round(sold / usable, 2))
            turnover_notes.append("Computed (Sold / Current Usable Stock)")
        elif usable == 0 and sold > 0:
            turnover_vals.append(None)
            turnover_notes.append("Zero current usable stock")
        else:
            turnover_vals.append(None)
            turnover_notes.append("Insufficient sales span (<14 active days)")

    merged["inventory_turnover"] = turnover_vals
    merged["turnover_status"] = turnover_notes
    return merged.sort_values("total_units_sold", ascending=False).reset_index(drop=True)


def get_top_and_slow_moving(
    med_sales_df: pd.DataFrame, top_n: int = 7
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Split medicine sales summary into top-selling and slow-moving tables."""
    if med_sales_df.empty:
        return med_sales_df, med_sales_df
    top_df = med_sales_df.sort_values("total_units_sold", ascending=False).head(top_n).reset_index(drop=True)
    # Slow moving: positive stock or low sales velocity ranked ascending by avg_daily_demand
    slow_df = (
        med_sales_df.sort_values(["avg_daily_demand", "usable_stock"], ascending=[True, False])
        .head(top_n)
        .reset_index(drop=True)
    )
    return top_df, slow_df


def get_stock_by_category(stock_summary_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate usable and expired stock quantities and values by category."""
    if stock_summary_df.empty:
        return pd.DataFrame(
            columns=["category", "usable_stock", "expired_stock", "usable_stock_value", "medicine_count"]
        )
    grouped = (
        stock_summary_df.groupby("category", as_index=False)
        .agg(
            usable_stock=("usable_stock", "sum"),
            expired_stock=("expired_stock", "sum"),
            usable_stock_value=("usable_stock_value", "sum"),
            medicine_count=("medicine_id", "nunique"),
        )
        .sort_values("usable_stock", ascending=False)
    )
    return grouped.reset_index(drop=True)


def get_supplier_purchases_summary(purchases_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate purchase quantities, batch counts, and spend per supplier."""
    if purchases_df.empty:
        return pd.DataFrame(
            columns=[
                "supplier_name",
                "lead_time_days",
                "purchase_count",
                "total_quantity_purchased",
                "total_spend",
            ]
        )
    grouped = (
        purchases_df.groupby(["supplier_name", "lead_time_days"], as_index=False)
        .agg(
            purchase_count=("purchase_id", "nunique"),
            total_quantity_purchased=("quantity_purchased", "sum"),
            total_spend=("total_cost", "sum"),
        )
        .sort_values("total_spend", ascending=False)
    )
    return grouped.reset_index(drop=True)


def get_movement_summary(session: Session, start_date: Optional[date] = None, end_date: Optional[date] = None) -> pd.DataFrame:
    """Summarize stock movements by movement type."""
    mv_df = get_stock_movements_df(session, start_date=start_date, end_date=end_date, limit=5000)
    if mv_df.empty:
        return pd.DataFrame(columns=["movement_type", "event_count", "net_quantity"])
    return (
        mv_df.groupby("movement_type", as_index=False)
        .agg(event_count=("movement_id", "count"), net_quantity=("quantity", "sum"))
        .sort_values("event_count", ascending=False)
        .reset_index(drop=True)
    )
