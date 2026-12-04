"""Page 5: Batch-Level Expiry-Risk Analysis using sequential FEFO simulation."""

from __future__ import annotations

from datetime import date

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config import CURRENCY_SYMBOL, DEFAULT_EXPIRY_THRESHOLDS, ExpiryThresholds
from database import get_session
from services.expiry_service import (
    evaluate_batch_expiry_risk,
    summarize_expiry_by_category,
    summarize_expiry_by_medicine,
)
from utils.ui_helpers import (
    apply_plotly_theme,
    configure_page,
    ensure_initialized,
    format_currency,
    render_export_buttons,
    render_kpi_cards,
    render_page_header,
)


configure_page("Expiry Risk Analysis", "⏳")
if not ensure_initialized():
    st.stop()

render_page_header(
    "Batch-Level Expiry Risk Analysis (FEFO Simulation)",
    "Simulates sequential daily demand consumption across batches in First-Expiry-First-Out order without double-counting demand.",
)

# Configurable Risk Policy & Thresholds
with st.expander("Configure Expiry Policy & Risk Thresholds", expanded=False):
    t1, t2, t3 = st.columns(3)
    approaching_days = t1.number_input(
        "Approaching Expiry Window (Days)",
        min_value=7,
        max_value=365,
        value=DEFAULT_EXPIRY_THRESHOLDS.approaching_expiry_days,
        step=5,
    )
    policy_buffer = t1.number_input(
        "Dispensing Cutoff Buffer Before Expiry (Days)",
        min_value=0,
        max_value=60,
        value=DEFAULT_EXPIRY_THRESHOLDS.policy_buffer_days,
        step=1,
        help="Stops simulated FEFO consumption N days before expiry date.",
    )
    high_pct = t2.number_input(
        "High Risk Unsold % Threshold",
        min_value=1.0,
        max_value=100.0,
        value=float(DEFAULT_EXPIRY_THRESHOLDS.high_risk_pct),
        step=5.0,
    )
    high_days = t2.number_input(
        "High Risk Days Remaining Threshold",
        min_value=1,
        max_value=180,
        value=DEFAULT_EXPIRY_THRESHOLDS.high_risk_days,
        step=5,
    )
    med_pct = t3.number_input(
        "Medium Risk Unsold % Threshold",
        min_value=1.0,
        max_value=100.0,
        value=float(DEFAULT_EXPIRY_THRESHOLDS.medium_risk_pct),
        step=5.0,
    )
    med_days = t3.number_input(
        "Medium Risk Days Remaining Threshold",
        min_value=1,
        max_value=365,
        value=DEFAULT_EXPIRY_THRESHOLDS.medium_risk_days,
        step=5,
    )

thresholds = ExpiryThresholds(
    approaching_expiry_days=int(approaching_days),
    high_risk_pct=float(high_pct),
    high_risk_days=int(high_days),
    medium_risk_pct=float(med_pct),
    medium_risk_days=int(med_days),
    policy_buffer_days=int(policy_buffer),
)
if high_pct < med_pct or high_days > med_days:
    st.warning(
        "Threshold configuration notice: Typically, High Risk Unsold % should be >= Medium Risk %, "
        "and High Risk Days Remaining <= Medium Risk Days Remaining."
    )

with get_session() as session:
    risk_df = evaluate_batch_expiry_risk(
        session=session,
        as_of_date=date.today(),
        thresholds=thresholds,
    )

if risk_df.empty:
    st.info("No batches with stock on hand found in inventory.")
    st.stop()

expired_cnt = int((risk_df["risk_classification"] == "Expired").sum())
high_cnt = int((risk_df["risk_classification"] == "High").sum())
med_cnt = int((risk_df["risk_classification"] == "Medium").sum())
approaching_cnt = int(risk_df["is_approaching_expiry"].sum())
total_qty_risk = float(risk_df["estimated_unsold_quantity"].sum())
total_val_risk = float(risk_df["estimated_value_at_risk"].sum())

render_kpi_cards(
    [
        {
            "label": "Expired Batches",
            "value": f"{expired_cnt:,}",
            "sub": "100% excluded from usable stock",
            "variant": "danger" if expired_cnt > 0 else "ok",
        },
        {
            "label": "High Risk Batches",
            "value": f"{high_cnt:,}",
            "sub": f">={thresholds.high_risk_pct:.0f}% unsold or <= {thresholds.high_risk_days}d w/ risk",
            "variant": "danger" if high_cnt > 0 else "ok",
        },
        {
            "label": "Medium Risk Batches",
            "value": f"{med_cnt:,}",
            "sub": f">={thresholds.medium_risk_pct:.0f}% unsold or <= {thresholds.medium_risk_days}d",
            "variant": "warn" if med_cnt > 0 else "ok",
        },
        {
            "label": "Approaching Expiry",
            "value": f"{approaching_cnt:,}",
            "sub": f"Active batches within {thresholds.approaching_expiry_days} days",
            "variant": "warn" if approaching_cnt > 0 else "ok",
        },
        {
            "label": "Est. Quantity at Risk",
            "value": f"{total_qty_risk:,.1f}",
            "sub": f"Est. value at risk: {format_currency(total_val_risk)}",
            "variant": "danger" if total_qty_risk > 0 else "ok",
        },
    ]
)

st.markdown("---")

med_summary = summarize_expiry_by_medicine(risk_df)
cat_summary = summarize_expiry_by_category(risk_df)

c1, c2 = st.columns(2)
with c1:
    med_at_risk = med_summary[med_summary["estimated_unsold_quantity"] > 0]
    if not med_at_risk.empty:
        plot_m = med_at_risk.head(12).sort_values("estimated_unsold_quantity", ascending=True)
        fig_m = px.bar(
            plot_m,
            x="estimated_unsold_quantity",
            y="medicine_name",
            orientation="h",
            color="category",
            text="estimated_unsold_quantity",
            title="Expiry Exposure by Medicine (Projected Unsold Units)",
            labels={
                "estimated_unsold_quantity": "Estimated Unsold Quantity (Units)",
                "medicine_name": "Medicine",
                "category": "Category",
            },
        )
        fig_m.update_traces(texttemplate="%{text:,.1f}", textposition="outside")
        apply_plotly_theme(fig_m, height=420)
        fig_m.update_layout(legend_title_text="Category")
        max_mx = max(float(plot_m["estimated_unsold_quantity"].max()), 1.0)
        fig_m.update_xaxes(range=[0, max_mx * 1.2])
        st.plotly_chart(fig_m, width="stretch")
    else:
        st.success("Zero medicine units currently projected unsold before expiry.")

with c2:
    cat_at_risk = cat_summary[cat_summary["estimated_unsold_quantity"] > 0]
    if not cat_at_risk.empty:
        fig_c = go.Figure()
        fig_c.add_trace(
            go.Bar(
                x=cat_at_risk["category"],
                y=cat_at_risk["expired_qty"],
                name="Expired",
                marker_color="#DC2626",
            )
        )
        fig_c.add_trace(
            go.Bar(
                x=cat_at_risk["category"],
                y=cat_at_risk["high_risk_qty"],
                name="High Risk",
                marker_color="#EA580C",
            )
        )
        fig_c.add_trace(
            go.Bar(
                x=cat_at_risk["category"],
                y=cat_at_risk["medium_risk_qty"],
                name="Medium Risk",
                marker_color="#D97706",
            )
        )
        fig_c.update_layout(
            barmode="stack",
            title="Expiry Exposure by Therapeutic Category",
            xaxis_title="Medicine Category",
            yaxis_title="Quantity at Risk (Units)",
            legend_title_text="Expiry Risk Tier",
            hovermode="x unified",
        )
        apply_plotly_theme(fig_c, height=420)
        fig_c.update_xaxes(tickangle=-20)
        fig_c.update_yaxes(rangemode="tozero")
        st.plotly_chart(fig_c, width="stretch")
    else:
        st.success("No category-level expiry risk exposure detected.")

st.subheader("Batch-Level Expiry-Risk Register")
f1, f2, f3 = st.columns([1.3, 1.0, 1.0])
risk_filter = f1.multiselect(
    "Filter Risk Classification",
    options=["Expired", "High", "Medium", "Low"],
    default=["Expired", "High", "Medium", "Low"],
)
only_approaching = f2.checkbox("Only Batches Approaching Expiry", value=False)
cat_opts = ["All"] + sorted(risk_df["category"].unique().tolist())
cat_sel = f3.selectbox("Filter Category", options=cat_opts)

view_df = risk_df[risk_df["risk_classification"].isin(risk_filter)]
if only_approaching:
    view_df = view_df[view_df["is_approaching_expiry"]]
if cat_sel != "All":
    view_df = view_df[view_df["category"] == cat_sel]

display_cols = [
    "medicine_name",
    "medicine_code",
    "category",
    "batch_number",
    "quantity_available",
    "expiry_date",
    "days_remaining",
    "estimated_daily_demand",
    "projected_consumed_before_expiry",
    "estimated_unsold_quantity",
    "expiry_risk_pct",
    "estimated_value_at_risk",
    "risk_classification",
    "is_approaching_expiry",
    "flag_reason",
]
if view_df.empty:
    st.info("No batches match the selected expiry risk and category filters.")
else:
    st.dataframe(view_df[display_cols], width="stretch", hide_index=True)

    render_export_buttons(
        view_df[display_cols],
        filename_prefix="medstock_batch_expiry_risk_report",
        sheet_name="Expiry Risk",
        report_title="Batch-Level Expiry Risk Report (FEFO Simulation)",
        key_prefix="exp_risk_dl",
    )
