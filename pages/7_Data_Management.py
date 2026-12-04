"""Page 7: Data Import / Export, Templates, Quality Reports, and Demo Seeding."""

from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import func, select
import streamlit as st

from database import get_session
from models.database_models import Batch, Medicine, Purchase, Sale, Supplier
from services.analytics_service import get_medicine_sales_summary
from services.demo_data_service import (
    database_is_empty,
    export_demo_csv_snapshot,
    seed_synthetic_demo_data,
)
from services.etl_service import (
    TEMPLATE_SCHEMAS,
    commit_etl_result,
    get_template_bytes,
    get_template_dataframe,
    read_tabular_file,
    validate_and_transform,
)
from services.exceptions import MedStockError
from services.expiry_service import evaluate_batch_expiry_risk
from services.export_service import get_latest_data_quality_report
from services.forecasting_service import forecast_all_medicines_summary
from services.inventory_service import (
    get_batch_inventory_df,
    get_medicine_stock_summary_df,
)
from services.reorder_service import evaluate_replenishment_alerts
from services.sales_service import get_purchases_history_df, get_sales_history_df
from utils.ui_helpers import (
    configure_page,
    ensure_initialized,
    render_export_buttons,
    render_page_header,
)


configure_page("Data Import and Export", "🗂️")
if not ensure_initialized():
    st.stop()

render_page_header(
    "Data Import, Templates & Report Exports",
    "Validate and load CSV/Excel datasets with transparent row-level error reporting, download templates, and export all system reports.",
)

tab_import, tab_templates, tab_reports, tab_demo = st.tabs(
    [
        "Import CSV / Excel",
        "Download Templates",
        "Export Application Reports",
        "Demo Dataset Status",
    ]
)

# ------------------------------------------------------------------
# TAB 1: CSV / Excel Import with ETL Validation
# ------------------------------------------------------------------
with tab_import:
    st.subheader("Upload & Validate Data")
    st.caption(
        "Raw uploaded files are archived separately in `data/raw/`, cleaned accepted records in `data/processed/`, "
        "and validation error reports in `reports/` without silently modifying or dropping invalid rows."
    )

    dataset_options = {
        schema["display_name"]: key for key, schema in TEMPLATE_SCHEMAS.items()
    }
    sel_disp = st.selectbox("Select Dataset Type", options=list(dataset_options.keys()))
    dtype = dataset_options[sel_disp]

    sales_deduct = False
    if dtype == "sales":
        sales_deduct = st.checkbox(
            "Deduct current batch stock using FEFO when importing sales",
            value=False,
            help=(
                "Keep unchecked when importing past historical sales logs so current batch quantities "
                "remain intact. Check only when importing current POS sales against active batches."
            ),
        )

    uploaded = st.file_uploader(
        f"Upload {sel_disp} (.csv or .xlsx)",
        type=["csv", "xlsx", "xls"],
        key="etl_uploader",
    )

    if uploaded is not None:
        try:
            df_raw, raw_bytes, ext = read_tabular_file(uploaded, filename=uploaded.name)
            with get_session() as session:
                etl_res = validate_and_transform(
                    df_raw=df_raw,
                    dataset_type=dtype,
                    session=session,
                    raw_bytes=raw_bytes,
                    source_ext=ext,
                    save_artifacts=True,
                )

            c1, c2, c3 = st.columns(3)
            c1.metric("Total Rows Read", etl_res.total_rows)
            c2.metric("Accepted Valid Rows", etl_res.accepted_count)
            c3.metric("Rejected Invalid Rows", etl_res.rejected_count)

            if etl_res.raw_path:
                st.caption(
                    f"Raw archived: `{etl_res.raw_path.name}` | "
                    f"Processed cleaned: `{etl_res.processed_path.name if etl_res.processed_path else ''}`"
                )

            if etl_res.rejected_count > 0:
                st.error(
                    f"{etl_res.rejected_count} row(s) failed validation and were NOT imported. "
                    "Review validation errors below:"
                )
                st.dataframe(etl_res.rejected_df, width="stretch", hide_index=True)
                st.markdown("##### Download Data-Quality Rejection Report")
                render_export_buttons(
                    etl_res.rejected_df,
                    filename_prefix=f"data_quality_{dtype}",
                    sheet_name="Data Quality",
                    report_title=f"ETL Data Quality Report — {sel_disp}",
                    key_prefix="etl_rej_dl",
                )

            if etl_res.accepted_count > 0:
                st.success(f"{etl_res.accepted_count} valid row(s) ready to load into database.")
                st.dataframe(etl_res.accepted_df.head(50), width="stretch", hide_index=True)

                if st.button(
                    f"Commit {etl_res.accepted_count} Accepted Row(s) to Database",
                    type="primary",
                    key="commit_etl_btn",
                ):
                    try:
                        with get_session() as session:
                            outcome = commit_etl_result(
                                session=session,
                                etl_result=etl_res,
                                sales_deduct_inventory=sales_deduct,
                            )
                        st.success(
                            f"Successfully inserted {outcome['inserted']} record(s) into the database."
                        )
                    except MedStockError as exc:
                        st.error(f"Database commit blocked: {exc}")
                    except Exception as exc:
                        st.error(f"Unexpected error during database commit: {exc}")
            elif etl_res.rejected_count == 0:
                st.info("Uploaded file contained zero data rows.")

        except MedStockError as exc:
            st.error(f"ETL Validation Error: {exc}")
        except Exception as exc:
            st.error(f"Unexpected error reading or validating uploaded file: {exc}")

# ------------------------------------------------------------------
# TAB 2: Downloadable Templates
# ------------------------------------------------------------------
with tab_templates:
    st.subheader("Download Standardized CSV & Excel Templates")
    for key, schema in TEMPLATE_SCHEMAS.items():
        with st.expander(f"{schema['display_name']} (`{key}`)", expanded=True):
            tdf = get_template_dataframe(key)
            st.caption(f"Required columns: `{', '.join(schema['required_columns'])}`")
            st.dataframe(tdf, width="stretch", hide_index=True)
            b1, b2 = st.columns(2)
            b1.download_button(
                label=f"Download {schema['display_name']} CSV",
                data=get_template_bytes(key, "csv"),
                file_name=f"{key}_template.csv",
                mime="text/csv",
                key=f"tpl_csv_{key}",
                width="stretch",
            )
            b2.download_button(
                label=f"Download {schema['display_name']} Excel (.xlsx)",
                data=get_template_bytes(key, "xlsx"),
                file_name=f"{key}_template.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key=f"tpl_xlsx_{key}",
                width="stretch",
            )

# ------------------------------------------------------------------
# TAB 3: Export Application Reports
# ------------------------------------------------------------------
with tab_reports:
    st.subheader("Export System & Analytics Reports (CSV & Excel)")
    with get_session() as session:
        inv_df = get_batch_inventory_df(session, include_zero_stock=True)
        stock_sum_df = get_medicine_stock_summary_df(session)
        sales_df = get_sales_history_df(session)
        sales_summary_df = get_medicine_sales_summary(sales_df, stock_sum_df)
        pur_df = get_purchases_history_df(session)
        fc_df, fc_cache = forecast_all_medicines_summary(session, horizon_days=14, as_of_date=date.today())
        exp_df = evaluate_batch_expiry_risk(session, as_of_date=date.today(), forecast_cache=fc_cache)
        low_df = evaluate_replenishment_alerts(session, as_of_date=date.today(), forecast_cache=fc_cache)

    try:
        dq_df, dq_path = get_latest_data_quality_report()
    except Exception as exc:
        dq_df = pd.DataFrame([{"status": "Unable to read latest data-quality log", "error": str(exc)}])
        dq_path = None

    report_specs = [
        ("1. Current Inventory (Batch-Level)", inv_df, "current_inventory", "Inventory"),
        ("2. Sales Summary (Medicine-Wise)", sales_summary_df, "sales_summary", "Sales Summary"),
        ("3. Purchase History", pur_df, "purchase_history", "Purchases"),
        ("4. Demand Forecasts (14-Day)", fc_df, "demand_forecasts", "Forecasts"),
        ("5. Batch Expiry-Risk Report", exp_df, "batch_expiry_risk_report", "Expiry Risk"),
        ("6. Low-Stock & Replenishment Report", low_df, "low_stock_report", "Low Stock"),
        (
            f"7. Latest Data-Quality Report ({dq_path.name if dq_path else 'Status'})",
            dq_df,
            "data_quality_report",
            "Data Quality",
        ),
    ]

    for idx, (label, df, fname, sheet) in enumerate(report_specs):
        with st.expander(f"{label} — {len(df)} row(s)", expanded=False):
            if df.empty:
                st.info("No records available for this report yet.")
            else:
                st.dataframe(df.head(15), width="stretch", hide_index=True)
                render_export_buttons(
                    df,
                    filename_prefix=f"medstock_{fname}",
                    sheet_name=sheet,
                    report_title=label,
                    key_prefix=f"rpt_{idx}",
                )

# ------------------------------------------------------------------
# TAB 4: Demo Dataset Management (Non-Destructive)
# ------------------------------------------------------------------
with tab_demo:
    st.subheader("Synthetic Demo Dataset Status & Management")
    st.info(
        "MedStock Analytics preserves all existing database and historical records and avoids destructive wipes. "
        "SYNTHETIC DEMO DATA is auto-seeded only when the database is completely empty."
    )
    with get_session() as session:
        is_empty = database_is_empty(session)
        provenance_rows = []
        for tbl_label, model in [
            ("Medicines", Medicine),
            ("Suppliers", Supplier),
            ("Batches", Batch),
            ("Sales Invoices", Sale),
            ("Purchases", Purchase),
        ]:
            demo_cnt = int(session.scalar(select(func.count()).select_from(model).where(model.is_demo.is_(True))) or 0)
            user_cnt = int(session.scalar(select(func.count()).select_from(model).where(model.is_demo.is_(False))) or 0)
            provenance_rows.append(
                {
                    "Table": tbl_label,
                    "Total Records": demo_cnt + user_cnt,
                    "SYNTHETIC DEMO DATA": demo_cnt,
                    "User-Entered / Imported": user_cnt,
                }
            )
    st.dataframe(pd.DataFrame(provenance_rows), width="stretch", hide_index=True)

    if is_empty:
        st.warning("The database is currently empty.")
        if st.button("Load SYNTHETIC DEMO DATA Now", type="primary"):
            with get_session() as session:
                counts = seed_synthetic_demo_data(session)
            st.success(
                f"Loaded SYNTHETIC DEMO DATA: {counts['medicines']} medicines, "
                f"{counts['suppliers']} suppliers, {counts['batches']} batches, {counts['sales']} sale days."
            )
            st.rerun()
    else:
        st.success("Database currently contains preserved records.")
        if st.button("Export Current Database Snapshot to data/demo/"):
            with get_session() as session:
                written = export_demo_csv_snapshot(session)
            st.success(f"Exported {len(written)} snapshot files to data/demo/.")
