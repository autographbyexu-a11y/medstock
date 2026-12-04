"""Page 6: Low-Stock Alerts & Indicative Replenishment Engine."""

from __future__ import annotations

from datetime import date

import plotly.graph_objects as go
import streamlit as st

from config import DEFAULT_REPLENISHMENT_CONFIG
from database import get_session
from services.reorder_service import evaluate_replenishment_alerts
from utils.ui_helpers import (
    apply_plotly_theme,
    configure_page,
    ensure_initialized,
    render_export_buttons,
    render_kpi_cards,
    render_page_header,
)


configure_page("Stock Alerts and Replenishment", "🔔")
if not ensure_initialized():
    st.stop()

render_page_header(
    "Stock Alerts & Indicative Replenishment",
    "Detects critical low stock, potential stockouts during supplier lead time, and excess stock using non-expired inventory only.",
)

st.markdown(
    """
    <div class="guardrail-note">
        <strong>Advisory Replenishment Only:</strong> Formula =
        <code>Forecast Demand during Lead Time + Safety Stock - Usable Non-Expired Inventory</code>.
        MedStock Analytics provides indicative quantities only and never executes purchases automatically.
    </div>
    """,
    unsafe_allow_html=True,
)

with st.expander("Configure Lead Time & Safety Stock Assumptions", expanded=True):
    c1, c2, c3, c4 = st.columns(4)
    safety_days = c1.number_input(
        "Safety Stock Buffer (Days of Demand)",
        min_value=0,
        max_value=60,
        value=DEFAULT_REPLENISHMENT_CONFIG.default_safety_stock_days,
        step=1,
    )
    use_floor = c2.checkbox(
        "Enforce Medicine Min Stock Floor",
        value=DEFAULT_REPLENISHMENT_CONFIG.use_minimum_stock_floor,
        help="Uses max(Safety Stock Days × Daily Demand, Minimum Stock Level).",
    )
    override_lt_on = c3.checkbox("Override Supplier Lead Time", value=False)
    lt_override = c3.number_input(
        "Global Lead Time (Days)",
        min_value=1,
        max_value=60,
        value=7,
        step=1,
        disabled=not override_lt_on,
    )
    excess_days = c4.number_input(
        "Excess Stock Threshold (Days Cover)",
        min_value=30,
        max_value=365,
        value=DEFAULT_REPLENISHMENT_CONFIG.excess_stock_days_threshold,
        step=10,
    )

with get_session() as session:
    alerts_df = evaluate_replenishment_alerts(
        session=session,
        as_of_date=date.today(),
        safety_stock_days=int(safety_days),
        lead_time_override=int(lt_override) if override_lt_on else None,
        use_minimum_stock_floor=bool(use_floor),
        excess_stock_days_threshold=int(excess_days),
    )

if alerts_df.empty:
    st.info("No medicines available for replenishment evaluation.")
    st.stop()

crit_cnt = int((alerts_df["alert_category"] == "Critical Low Stock").sum())
pot_cnt = int((alerts_df["alert_category"] == "Potential Stockout").sum())
exc_cnt = int((alerts_df["alert_category"] == "Excess Stock").sum())
norm_cnt = int((alerts_df["alert_category"] == "Normal Stock").sum())

render_kpi_cards(
    [
        {
            "label": "Critical Low Stock",
            "value": f"{crit_cnt:,}",
            "sub": "At or below minimum / safety stock",
            "variant": "danger" if crit_cnt > 0 else "ok",
        },
        {
            "label": "Potential Stockout",
            "value": f"{pot_cnt:,}",
            "sub": "Below reorder point (lead time + safety)",
            "variant": "warn" if pot_cnt > 0 else "ok",
        },
        {
            "label": "Excess Stock",
            "value": f"{exc_cnt:,}",
            "sub": f"> {int(excess_days)} days of forecasted cover",
            "variant": "warn" if exc_cnt > 0 else "ok",
        },
        {
            "label": "Normal Stock",
            "value": f"{norm_cnt:,}",
            "sub": "Healthy buffer above reorder point",
            "variant": "ok",
        },
    ]
)

st.markdown("---")

# Visual Comparison: Usable Stock vs Reorder Point
focus_actionable = st.checkbox(
    "Focus Chart on Actionable / Excess Medicines Only",
    value=False,
    key="alerts_focus_chart",
)
chart_df = (
    alerts_df[alerts_df["alert_category"] != "Normal Stock"]
    if focus_actionable
    else alerts_df
)

if chart_df.empty:
    st.success("No Critical Low Stock, Potential Stockout, or Excess Stock alerts under current assumptions.")
else:
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=chart_df["medicine_name"],
            y=chart_df["usable_inventory"],
            name="Usable Non-Expired Stock (Units)",
            marker_color="#0F766E",
        )
    )
    fig.add_trace(
        go.Bar(
            x=chart_df["medicine_name"],
            y=chart_df["reorder_point"],
            name="Reorder Point (Units)",
            marker_color="#D97706",
        )
    )
    fig.update_layout(
        barmode="group",
        title="Current Usable Inventory vs Computed Reorder Point by Medicine",
        xaxis_title="Medicine",
        yaxis_title="Quantity (Units)",
        legend_title_text="Inventory Metric",
        hovermode="x unified",
        xaxis_tickangle=-25,
    )
    apply_plotly_theme(fig, height=420)
    fig.update_yaxes(rangemode="tozero")
    st.plotly_chart(fig, width="stretch")

st.subheader("Replenishment & Alert Details")
cat_filter = st.multiselect(
    "Filter Alert Category",
    options=["Critical Low Stock", "Potential Stockout", "Excess Stock", "Normal Stock"],
    default=["Critical Low Stock", "Potential Stockout", "Excess Stock", "Normal Stock"],
)
view_df = alerts_df[alerts_df["alert_category"].isin(cat_filter)]

display_cols = [
    "medicine_code",
    "medicine_name",
    "category",
    "unit",
    "usable_inventory",
    "expired_inventory_excluded",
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
if view_df.empty:
    st.info("No medicines match the selected alert category filters. Select one or more categories above.")
else:
    st.dataframe(view_df[display_cols], width="stretch", hide_index=True)

    render_export_buttons(
        view_df[display_cols],
        filename_prefix="medstock_low_stock_replenishment_report",
        sheet_name="Replenishment Alerts",
        report_title="Low-Stock Alerts & Indicative Replenishment Report",
        key_prefix="reorder_exp",
    )
