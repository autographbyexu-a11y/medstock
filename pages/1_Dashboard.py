"""Page 1: Executive Dashboard with inventory snapshot KPIs, dynamic filters, and Plotly EDA."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config import CURRENCY_SYMBOL
from database import get_session
from services.analytics_service import (
    compute_dashboard_snapshot,
    get_daily_sales_trend,
    get_medicine_sales_summary,
    get_monthly_sales_trend,
    get_stock_by_category,
    get_supplier_purchases_summary,
    get_top_and_slow_moving,
)
from services.forecasting_service import generate_medicine_forecast
from services.inventory_service import list_medicines_df, list_suppliers_df
from services.sales_service import get_sales_history_df
from utils.ui_helpers import (
    apply_plotly_theme,
    configure_page,
    ensure_initialized,
    render_kpi_cards,
    render_page_header,
)


configure_page("Dashboard", "📊")
if not ensure_initialized():
    st.stop()

snapshot_today = date.today()
render_page_header(
    "MedStock Analytics — Inventory Snapshot Dashboard",
    (
        f"Current inventory snapshot (as of {snapshot_today.isoformat()}), historical sales & purchase "
        "trends, FEFO expiry exposure, demand forecasts, and replenishment alerts."
    ),
)

with get_session() as session:
    all_meds = list_medicines_df(session)
    all_sups = list_suppliers_df(session)
    all_sales = get_sales_history_df(session)

if all_meds.empty:
    st.info(
        "The inventory catalog is currently empty. Add medicines in **Inventory Management** or "
        "import CSV/Excel data in **Data Import and Export** to populate dashboard analytics."
    )
    st.stop()

if all_sales.empty:
    default_start = snapshot_today - timedelta(days=180)
    default_end = snapshot_today
else:
    default_start = all_sales["sale_date"].min()
    default_end = max(all_sales["sale_date"].max(), snapshot_today)

# Dashboard Filter Bar
with st.expander("Dashboard Filters", expanded=True):
    f1, f2, f3, f4 = st.columns([1.25, 1.15, 1.45, 1.15], gap="small")
    with f1:
        date_range = st.date_input(
            "Transaction Date Range",
            value=(default_start, default_end),
            key="dash_date_range",
            help="Filters historical sales and purchase trends. Stock & expiry KPIs reflect current inventory snapshot.",
        )
        if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
            start_dt, end_dt = date_range[0], date_range[1]
        elif isinstance(date_range, (tuple, list)) and len(date_range) == 1:
            start_dt, end_dt = date_range[0], snapshot_today
        else:
            start_dt, end_dt = default_start, default_end
        if start_dt > end_dt:
            start_dt, end_dt = end_dt, start_dt

    with f2:
        categories_avail = sorted(all_meds["category"].unique().tolist())
        selected_cats = st.multiselect(
            "Category",
            options=categories_avail,
            default=[],
            placeholder="All categories",
            key="dash_cats",
        )

    with f3:
        med_options = {
            f"{r['medicine_name']} ({r['medicine_code']})": int(r["medicine_id"])
            for _, r in all_meds.iterrows()
        }
        selected_med_labels = st.multiselect(
            "Medicine",
            options=list(med_options.keys()),
            default=[],
            placeholder="All medicines",
            key="dash_meds",
        )
        selected_med_ids = [med_options[lbl] for lbl in selected_med_labels]

    with f4:
        sup_options = {
            r["supplier_name"]: int(r["supplier_id"]) for _, r in all_sups.iterrows()
        }
        selected_sup_labels = st.multiselect(
            "Supplier",
            options=list(sup_options.keys()),
            default=[],
            placeholder="All suppliers",
            key="dash_sups",
        )
        selected_sup_ids = [sup_options[lbl] for lbl in selected_sup_labels]

with get_session() as session:
    snap = compute_dashboard_snapshot(
        session=session,
        as_of_date=snapshot_today,
        start_date=start_dt,
        end_date=end_dt,
        medicine_ids=selected_med_ids or None,
        categories=selected_cats or None,
        supplier_ids=selected_sup_ids or None,
    )

scope_parts = [f"Snapshot Date: **{snapshot_today.isoformat()}**", f"Transactions: **{start_dt} to {end_dt}**"]
if selected_cats:
    scope_parts.append(f"Categories: **{len(selected_cats)}**")
if selected_med_ids:
    scope_parts.append(f"Medicines: **{len(selected_med_ids)}**")
if selected_sup_ids:
    scope_parts.append(f"Suppliers: **{len(selected_sup_ids)}**")
if snap["has_demo_data"]:
    scope_parts.append("Provenance: **Contains SYNTHETIC DEMO DATA**")
st.caption(" | ".join(scope_parts))

kpis = snap["kpis"]
render_kpi_cards(
    [
        {
            "label": "Total Medicines",
            "value": f"{kpis['total_medicines']:,}",
            "sub": "Catalog SKUs matching active filters",
            "variant": "",
        },
        {
            "label": "Total Available Stock",
            "value": f"{kpis['total_usable_stock']:,.0f}",
            "sub": f"Usable non-expired units ({kpis['total_expired_stock']:,.0f} expired excluded)",
            "variant": "ok",
        },
        {
            "label": "Low-Stock Medicines",
            "value": f"{kpis['low_stock_medicines']:,}",
            "sub": "At or below minimum / safety stock",
            "variant": "danger" if kpis["low_stock_medicines"] > 0 else "ok",
        },
        {
            "label": "Batches Nearing Expiry",
            "value": f"{kpis['batches_nearing_expiry']:,}",
            "sub": "Active batches expiring within 90 days",
            "variant": "warn" if kpis["batches_nearing_expiry"] > 0 else "ok",
        },
        {
            "label": "Expired Batches",
            "value": f"{kpis['expired_batches']:,}",
            "sub": "Batches with stock past expiry date",
            "variant": "danger" if kpis["expired_batches"] > 0 else "ok",
        },
        {
            "label": "Potential Stockout Alerts",
            "value": f"{kpis['potential_stockout_alerts']:,}",
            "sub": "Critical + Potential stockout medicines",
            "variant": "warn" if kpis["potential_stockout_alerts"] > 0 else "ok",
        },
    ],
    columns_per_row=3,
)

if snap["medicines_df"].empty:
    st.warning("No medicines match the selected filter combination. Broaden or clear filters above to inspect charts and alerts.")
    st.stop()

st.markdown("---")

sales_df = snap["sales_df"]
stock_df = snap["stock_summary_df"]
expiry_df = snap["expiry_df"]
alerts_df = snap["alerts_df"]
purchases_df = snap["purchases_df"]

monthly_df = get_monthly_sales_trend(sales_df)
daily_df = get_daily_sales_trend(sales_df)
med_sales_df = get_medicine_sales_summary(sales_df, stock_df, start_dt, end_dt)
top_df, slow_df = get_top_and_slow_moving(med_sales_df, top_n=7)
cat_stock_df = get_stock_by_category(stock_df)
sup_pur_df = get_supplier_purchases_summary(purchases_df)

# Row 1: Monthly Sales Trend & Stock by Category
st.subheader("Sales Performance & Category Inventory Snapshot")
col_a, col_b = st.columns(2, gap="large")
with col_a:
    if not monthly_df.empty:
        fig_m = go.Figure()
        fig_m.add_trace(
            go.Bar(
                x=monthly_df["month"],
                y=monthly_df["units_sold"],
                name="Units Sold (Units)",
                marker_color="#0F766E",
            )
        )
        fig_m.add_trace(
            go.Scatter(
                x=monthly_df["month"],
                y=monthly_df["revenue"],
                name=f"Revenue ({CURRENCY_SYMBOL})",
                yaxis="y2",
                mode="lines+markers",
                line=dict(color="#0284C7", width=2.5),
                marker=dict(size=7),
            )
        )
        fig_m.update_layout(
            title="Monthly Sales Trend (Units Sold & Revenue)",
            xaxis_title="Month (YYYY-MM)",
            yaxis_title="Quantity Sold (Units)",
            hovermode="x unified",
            legend_title_text="Metric",
            yaxis2=dict(
                title=f"Sales Revenue ({CURRENCY_SYMBOL})",
                overlaying="y",
                side="right",
                showgrid=False,
                rangemode="tozero",
                automargin=True,
            ),
        )
        apply_plotly_theme(fig_m, height=420)
        fig_m.update_xaxes(type="category")
        fig_m.update_yaxes(rangemode="tozero")
        st.plotly_chart(fig_m, width="stretch")
    else:
        st.info("No sales transactions found for the selected filter window.")

with col_b:
    if not cat_stock_df.empty and (cat_stock_df["usable_stock"].sum() + cat_stock_df["expired_stock"].sum()) > 0:
        fig_cat = go.Figure()
        fig_cat.add_trace(
            go.Bar(
                x=cat_stock_df["category"],
                y=cat_stock_df["usable_stock"],
                name="Usable Stock (Units)",
                marker_color="#0D9488",
            )
        )
        fig_cat.add_trace(
            go.Bar(
                x=cat_stock_df["category"],
                y=cat_stock_df["expired_stock"],
                name="Expired Stock (Excluded)",
                marker_color="#DC2626",
            )
        )
        fig_cat.update_layout(
            barmode="stack",
            title="Inventory Snapshot by Therapeutic Category",
            xaxis_title="Medicine Category",
            yaxis_title="Stock Quantity (Units)",
            legend_title_text="Stock Status",
            hovermode="x unified",
        )
        apply_plotly_theme(fig_cat, height=420)
        fig_cat.update_xaxes(tickangle=-20)
        fig_cat.update_yaxes(rangemode="tozero")
        st.plotly_chart(fig_cat, width="stretch")
    else:
        st.info("No stock quantities found for the selected category/supplier filters.")

# Row 2: Top-Selling vs Slow-Moving Medicines
st.subheader("Medicine Demand Velocity (Top-Selling vs. Slow-Moving)")
col_c, col_d = st.columns(2, gap="large")
with col_c:
    if not top_df.empty and top_df["total_units_sold"].sum() > 0:
        plot_top = top_df[top_df["total_units_sold"] > 0].sort_values("total_units_sold", ascending=True)
        fig_top = px.bar(
            plot_top,
            x="total_units_sold",
            y="medicine_name",
            orientation="h",
            color="category",
            text="total_units_sold",
            title="Top-Selling Medicines (Filtered Period)",
            labels={
                "total_units_sold": "Total Units Sold (Units)",
                "medicine_name": "Medicine",
                "category": "Category",
            },
        )
        fig_top.update_traces(texttemplate="%{text:,.0f}", textposition="outside")
        apply_plotly_theme(fig_top, height=430)
        fig_top.update_layout(legend_title_text="Category")
        max_x = float(plot_top["total_units_sold"].max()) if not plot_top.empty else 10.0
        fig_top.update_xaxes(range=[0, max_x * 1.18])
        st.plotly_chart(fig_top, width="stretch")
    else:
        st.info("No positive sales volume found for the selected filter window.")

with col_d:
    if not slow_df.empty:
        plot_slow = slow_df.sort_values("avg_daily_demand", ascending=False)
        fig_slow = px.bar(
            plot_slow,
            x="avg_daily_demand",
            y="medicine_name",
            orientation="h",
            color="usable_stock",
            color_continuous_scale="Teal",
            text="avg_daily_demand",
            title="Slow-Moving Medicines (Lowest Average Daily Demand)",
            labels={
                "avg_daily_demand": "Average Daily Demand (Units/Day)",
                "medicine_name": "Medicine",
                "usable_stock": "Usable Stock (Units)",
            },
        )
        fig_slow.update_traces(texttemplate="%{text:.2f}/d", textposition="outside")
        apply_plotly_theme(fig_slow, height=430)
        max_slow_x = max(float(plot_slow["avg_daily_demand"].max()), 0.5)
        fig_slow.update_xaxes(range=[0, max_slow_x * 1.25])
        st.plotly_chart(fig_slow, width="stretch")
    else:
        st.info("No medicine velocity data matches the selected filters.")

# Row 3: Expiry-Risk Distribution & Demand Forecast Snapshot (Aligned Headers & Controls)
st.subheader("FEFO Expiry-Risk Distribution & Demand Forecast Snapshot")
col_e, col_f = st.columns(2, gap="large")
with col_e:
    exp_metric = st.selectbox(
        "Expiry-Risk Chart Metric",
        options=["Number of Batches", "Estimated Unsold Units"],
        key="dash_exp_metric",
    )
    if not expiry_df.empty:
        risk_order = ["Expired", "High", "Medium", "Low"]
        risk_agg = (
            expiry_df.groupby("risk_classification", as_index=False)
            .agg(
                batch_count=("batch_id", "count"),
                unsold_units=("estimated_unsold_quantity", "sum"),
            )
        )
        risk_agg["risk_classification"] = pd.Categorical(
            risk_agg["risk_classification"], categories=risk_order, ordered=True
        )
        risk_agg = risk_agg.sort_values("risk_classification")

        y_col = "batch_count" if exp_metric == "Number of Batches" else "unsold_units"
        y_label = "Batches (Count)" if exp_metric == "Number of Batches" else "Projected Unsold Quantity (Units)"
        color_map = {
            "Expired": "#DC2626",
            "High": "#EA580C",
            "Medium": "#D97706",
            "Low": "#059669",
        }
        fig_exp = px.bar(
            risk_agg,
            x="risk_classification",
            y=y_col,
            color="risk_classification",
            color_discrete_map=color_map,
            text=y_col,
            title=f"Batch Expiry-Risk Distribution ({exp_metric})",
            labels={
                "risk_classification": "Expiry Risk Tier",
                "batch_count": "Batches (Count)",
                "unsold_units": "Projected Unsold Quantity (Units)",
            },
        )
        fmt = "%{text:.0f}" if exp_metric == "Number of Batches" else "%{text:,.1f}"
        fig_exp.update_traces(texttemplate=fmt, textposition="outside")
        apply_plotly_theme(fig_exp, height=390)
        fig_exp.update_layout(legend_title_text="Risk Tier")
        max_y = max(float(risk_agg[y_col].max()), 1.0)
        fig_exp.update_yaxes(title_text=y_label, range=[0, max_y * 1.22])
        st.plotly_chart(fig_exp, width="stretch")
        expired_cnt_chart = int(
            risk_agg.loc[risk_agg["risk_classification"] == "Expired", "batch_count"].sum()
        )
        high_cnt_chart = int(
            risk_agg.loc[risk_agg["risk_classification"] == "High", "batch_count"].sum()
        )
        st.caption(
            f"Batches Evaluated: **{len(expiry_df)}** | Expired: **{expired_cnt_chart}** | "
            f"High Risk: **{high_cnt_chart}** (Approaching window: 90 days)"
        )
    else:
        st.info("No active or expired batches with remaining stock match current filters.")

with col_f:
    f_meds_df = snap["medicines_df"]
    med_choice_map = {
        f"{r['medicine_name']} ({r['medicine_code']})": int(r["medicine_id"])
        for _, r in f_meds_df.iterrows()
    }
    chosen_lbl = st.selectbox(
        "Quick Demand Forecast Snapshot (14-Day Horizon)",
        options=list(med_choice_map.keys()),
        key="dash_forecast_med",
    )
    chosen_id = med_choice_map[chosen_lbl]
    with get_session() as session:
        f_res = generate_medicine_forecast(session, chosen_id, horizon_days=14, as_of_date=snapshot_today)

    if f_res.historical_df.empty and f_res.forecast_df.empty:
        st.info(f"No historical sales recorded for {f_res.medicine_name} to generate a forecast chart.")
    else:
        hist_tail = f_res.historical_df.tail(45) if not f_res.historical_df.empty else pd.DataFrame()
        fig_fc = go.Figure()
        if not hist_tail.empty:
            fig_fc.add_trace(
                go.Scatter(
                    x=hist_tail["date"],
                    y=hist_tail["observed_quantity"],
                    name="Observed Daily Sales",
                    mode="lines+markers",
                    line=dict(color="#334155", width=2),
                    marker=dict(size=4),
                    connectgaps=False,
                )
            )
        if not f_res.forecast_df.empty:
            fig_fc.add_trace(
                go.Scatter(
                    x=f_res.forecast_df["date"],
                    y=f_res.forecast_df["forecast_demand"],
                    name=f"Forecast ({f_res.selected_model.split('(')[0].strip()})",
                    mode="lines+markers",
                    line=dict(color="#0F766E", width=2.5, dash="dash"),
                    marker=dict(size=5),
                )
            )
            fig_fc.add_trace(
                go.Scatter(
                    x=list(f_res.forecast_df["date"]) + list(f_res.forecast_df["date"])[::-1],
                    y=list(f_res.forecast_df["upper_95"]) + list(f_res.forecast_df["lower_95"])[::-1],
                    fill="toself",
                    fillcolor="rgba(15, 118, 110, 0.14)",
                    line=dict(color="rgba(255,255,255,0)"),
                    name="95% Prediction Interval",
                    hoverinfo="skip",
                )
            )
        fig_fc.update_layout(
            title=f"14-Day Demand Forecast — {f_res.medicine_name}",
            xaxis_title="Date",
            yaxis_title=f"Daily Demand ({f_res.unit}/Day)",
            legend_title_text="Series",
            hovermode="x unified",
        )
        apply_plotly_theme(fig_fc, height=390)
        fig_fc.update_yaxes(rangemode="tozero")
        st.plotly_chart(fig_fc, width="stretch")
        mae_txt = f"{f_res.mae:.2f}" if f_res.mae is not None else "N/A"
        rmse_txt = f"{f_res.rmse:.2f}" if f_res.rmse is not None else "N/A"
        st.caption(
            f"Status: **{f_res.data_sufficiency}** | Model: **{f_res.selected_model}** | "
            f"Holdout MAE: `{mae_txt}`, RMSE: `{rmse_txt}`"
        )

# Row 4: Low-Stock & Replenishment Alerts Table
st.subheader("Low-Stock & Replenishment Alerts")
if not alerts_df.empty:
    flagged = alerts_df[alerts_df["alert_category"] != "Normal Stock"]
    if flagged.empty:
        st.success("All filtered medicines currently maintain Normal Stock levels.")
    else:
        show_cols = [
            "medicine_code",
            "medicine_name",
            "category",
            "usable_inventory",
            "reorder_point",
            "suggested_replenishment_qty",
            "estimated_days_of_stock",
            "alert_category",
            "alert_reason",
        ]
        st.dataframe(flagged[show_cols], width="stretch", hide_index=True)
else:
    st.info("No replenishment alerts available for the active filters.")

with st.expander("Additional EDA Summary: Daily Sales Trend & Supplier Purchases"):
    e1, e2 = st.columns(2, gap="large")
    with e1:
        if not daily_df.empty:
            fig_d = px.line(
                daily_df,
                x="sale_date",
                y="units_sold",
                title="Daily Aggregate Sales Trend",
                labels={"sale_date": "Date", "units_sold": "Total Units Sold (Units/Day)"},
                color_discrete_sequence=["#0F766E"],
            )
            fig_d.update_traces(showlegend=True, name="Daily Units Sold")
            apply_plotly_theme(fig_d, height=370)
            fig_d.update_layout(hovermode="x unified", legend_title_text="Series")
            fig_d.update_yaxes(rangemode="tozero")
            st.plotly_chart(fig_d, width="stretch")
        else:
            st.info("No daily sales records in the selected filter window.")
    with e2:
        if not sup_pur_df.empty:
            fig_sp = px.bar(
                sup_pur_df,
                x="supplier_name",
                y="total_spend",
                color="lead_time_days",
                text="total_spend",
                title="Supplier-Wise Purchase Spend",
                labels={
                    "supplier_name": "Supplier",
                    "total_spend": f"Total Purchase Cost ({CURRENCY_SYMBOL})",
                    "lead_time_days": "Lead Time (Days)",
                },
                color_continuous_scale="Teal",
            )
            fig_sp.update_traces(texttemplate=f"{CURRENCY_SYMBOL}%{{text:,.0f}}", textposition="outside")
            apply_plotly_theme(fig_sp, height=370)
            fig_sp.update_xaxes(tickangle=-15)
            max_sp = max(float(sup_pur_df["total_spend"].max()), 1.0)
            fig_sp.update_yaxes(range=[0, max_sp * 1.2])
            st.plotly_chart(fig_sp, width="stretch")
        else:
            st.info("No purchase records in the selected filter window.")
    st.caption(
        "Note: Regional/rural analysis is intentionally omitted because the database contains "
        "no location fields (no geographic attributes are fabricated)."
    )
