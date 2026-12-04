"""Page 4: Medicine-wise Demand Forecasting with chronological evaluation."""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database import get_session
from services.forecasting_service import (
    forecast_all_medicines_summary,
    generate_medicine_forecast,
)
from services.inventory_service import list_medicines_df
from utils.ui_helpers import (
    apply_plotly_theme,
    configure_page,
    ensure_initialized,
    has_synthetic_demo_records,
    render_export_buttons,
    render_kpi_cards,
    render_page_header,
)


configure_page("Demand Forecasting", "📈")
if not ensure_initialized():
    st.stop()

render_page_header(
    "Demand Forecasting Engine",
    "Chronological time-series evaluation comparing Moving Average, Statsmodels Exponential Smoothing, and lag-feature regression.",
)

with get_session() as session:
    meds_df = list_medicines_df(session)

if meds_df.empty:
    st.warning("No medicines found in the database. Add medicines or import historical sales first.")
    st.stop()

c1, c2 = st.columns([2.0, 1.0])
with c1:
    med_map = {
        f"{r['medicine_name']} ({r['medicine_code']} — {r['category']})": int(r["medicine_id"])
        for _, r in meds_df.iterrows()
    }
    selected_label = st.selectbox("Select Medicine to Forecast", options=list(med_map.keys()))
    selected_med_id = med_map[selected_label]
with c2:
    horizon_days = st.selectbox("Forecast Horizon (Days)", options=[7, 14, 30], index=1)

with get_session() as session:
    res = generate_medicine_forecast(
        session=session,
        medicine_id=selected_med_id,
        horizon_days=int(horizon_days),
        as_of_date=date.today(),
    )

# Status & Evaluation Summary Cards
mae_display = f"{res.mae:.2f}" if res.mae is not None else "N/A"
rmse_display = f"{res.rmse:.2f}" if res.rmse is not None else "N/A"
suff_variant = "ok" if res.data_sufficiency == "Sufficient Data" else "warn"

render_kpi_cards(
    [
        {
            "label": "Data Sufficiency",
            "value": res.data_sufficiency,
            "sub": f"{res.data_summary.get('observed_days', 0)} observed days | {res.data_summary.get('reporting_gap_days', 0)} gap days",
            "variant": suff_variant,
        },
        {
            "label": "Selected Model",
            "value": res.selected_model.split("(")[0].strip(),
            "sub": f"Horizon: {res.horizon_days} days ({res.unit})",
            "variant": "",
        },
        {
            "label": "Holdout MAE",
            "value": mae_display,
            "sub": "Chronological test error (units/day)",
            "variant": "",
        },
        {
            "label": "Holdout RMSE",
            "value": rmse_display,
            "sub": "Root mean squared error (units/day)",
            "variant": "",
        },
        {
            "label": "Forecast Daily Avg",
            "value": f"{res.avg_forecast_daily_demand:.2f}",
            "sub": f"Total {res.horizon_days}d demand: {res.total_forecast_demand:.1f} {res.unit}",
            "variant": "ok",
        },
    ]
)

if res.data_sufficiency != "Sufficient Data":
    st.warning(
        f"**Insufficient historical data for '{res.medicine_name}':** {res.model_limitations}"
    )
else:
    st.info(
        f"**Selected Model:** {res.selected_model}  \n"
        f"**Limitations:** {res.model_limitations}  \n"
        f"**Confidence / Uncertainty:** {res.uncertainty_explanation}"
    )

# Interactive Historical + Test + Forecast Chart
if res.historical_df.empty and res.forecast_df.empty:
    st.info(
        f"No historical sales have been recorded for '{res.medicine_name}' yet. "
        "Record or import historical sales to visualize demand and forecasts."
    )
else:
    fig = go.Figure()
    if not res.historical_df.empty:
        hist = res.historical_df
        fig.add_trace(
            go.Scatter(
                x=hist["date"],
                y=hist["observed_quantity"],
                name="Historical Observed Demand",
                mode="lines+markers",
                line=dict(color="#334155", width=2),
                marker=dict(size=4),
                connectgaps=False,
            )
        )
        gaps = hist[hist["is_reporting_gap"]]
        if not gaps.empty:
            fig.add_trace(
                go.Scatter(
                    x=gaps["date"],
                    y=gaps["imputed_quantity"],
                    name="Reporting Gap (Interpolated for Model)",
                    mode="markers",
                    marker=dict(color="#F59E0B", size=7, symbol="diamond-open"),
                )
            )

    if not res.test_comparison_df.empty:
        test_df = res.test_comparison_df
        for col in test_df.columns:
            if col in {"date", "actual"}:
                continue
            fig.add_trace(
                go.Scatter(
                    x=test_df["date"],
                    y=test_df[col],
                    name=f"Backtest: {col}",
                    mode="lines",
                    line=dict(width=1.6, dash="dot"),
                )
            )

    if not res.forecast_df.empty:
        fdf = res.forecast_df
        fig.add_trace(
            go.Scatter(
                x=fdf["date"],
                y=fdf["forecast_demand"],
                name=f"Forecast ({res.horizon_days} Days)",
                mode="lines+markers",
                line=dict(color="#0F766E", width=3),
                marker=dict(size=5),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=list(fdf["date"]) + list(fdf["date"])[::-1],
                y=list(fdf["upper_95"]) + list(fdf["lower_95"])[::-1],
                fill="toself",
                fillcolor="rgba(15, 118, 110, 0.16)",
                line=dict(color="rgba(255,255,255,0)"),
                name="95% Prediction Interval",
                hoverinfo="skip",
            )
        )

    fig.update_layout(
        title=f"Historical Demand & {res.horizon_days}-Day Forecast — {res.medicine_name} ({res.medicine_code})",
        xaxis_title="Date",
        yaxis_title=f"Daily Demand ({res.unit}/Day)",
        legend_title_text="Series",
        hovermode="x unified",
    )
    apply_plotly_theme(fig, height=440)
    fig.update_yaxes(rangemode="tozero")
    st.plotly_chart(fig, width="stretch")

# Model Comparison & Forecast Table
col_left, col_right = st.columns([1.15, 1.0])
with col_left:
    st.subheader("Chronological Model Comparison")
    comp_rows = [
        {
            "Model": m.model_name,
            "Eligible": "Yes" if m.eligible else "No",
            "Holdout MAE": f"{m.mae:.3f}" if m.mae is not None else "N/A",
            "Holdout RMSE": f"{m.rmse:.3f}" if m.rmse is not None else "N/A",
            "Notes": m.notes,
        }
        for m in res.model_comparisons
    ]
    st.dataframe(pd.DataFrame(comp_rows), width="stretch", hide_index=True)
    st.caption(
        "Missing store-activity days (when zero invoices occurred across the entire pharmacy) are "
        "treated as reporting gaps rather than zero sales to avoid underestimating true demand."
    )

with col_right:
    st.subheader(f"Next {res.horizon_days}-Day Forecast Values")
    if res.forecast_df.empty:
        st.info("Forecast table is unavailable without historical observations.")
    else:
        st.dataframe(res.forecast_df, width="stretch", hide_index=True)
        render_export_buttons(
            res.forecast_df.assign(
                medicine_code=res.medicine_code,
                medicine_name=res.medicine_name,
                selected_model=res.selected_model,
            ),
            filename_prefix=f"forecast_{res.medicine_code}_{res.horizon_days}d",
            sheet_name="Medicine Forecast",
            report_title=f"Demand Forecast — {res.medicine_name}",
            key_prefix="single_fc_exp",
        )

st.markdown("---")
st.subheader("Catalog-Wide Forecast Summary (All Medicines)")
if has_synthetic_demo_records():
    st.caption("Evaluation metrics reflect database records (including SYNTHETIC DEMO DATA).")
with get_session() as session:
    all_fc_df, _ = forecast_all_medicines_summary(session, horizon_days=int(horizon_days), as_of_date=date.today())

if all_fc_df.empty:
    st.info("No medicines available for catalog-wide forecast summary.")
else:
    st.dataframe(all_fc_df, width="stretch", hide_index=True)
    render_export_buttons(
        all_fc_df,
        filename_prefix=f"medstock_all_forecasts_{horizon_days}d",
        sheet_name="All Forecasts",
        report_title=f"Catalog Demand Forecasts ({horizon_days}-Day Horizon)",
        key_prefix="all_fc_exp",
    )
