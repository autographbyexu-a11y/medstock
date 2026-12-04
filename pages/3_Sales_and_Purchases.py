"""Page 3: Sales (with FEFO allocation preview) and Purchases management."""

from __future__ import annotations

from datetime import date, timedelta

import plotly.express as px
import streamlit as st

from config import CURRENCY_SYMBOL
from database import get_session
from services.analytics_service import get_supplier_purchases_summary
from services.exceptions import MedStockError
from services.inventory_service import (
    get_medicine_stock_summary_df,
    list_medicines_df,
    list_suppliers_df,
)
from services.sales_service import (
    generate_invoice_number,
    get_purchases_history_df,
    get_sales_history_df,
    preview_fefo_allocation,
    record_purchase,
    record_sale,
)
from utils.ui_helpers import (
    apply_plotly_theme,
    configure_page,
    ensure_initialized,
    format_currency,
    render_export_buttons,
    render_page_header,
)


configure_page("Sales and Purchases", "🧾")
if not ensure_initialized():
    st.stop()

render_page_header(
    "Sales & Purchase Transactions",
    "Record medicine sales using automatic First-Expiry-First-Out (FEFO) batch deduction and log supplier purchases.",
)

if "sale_cart" not in st.session_state:
    st.session_state["sale_cart"] = []

with get_session() as session:
    meds_df = list_medicines_df(session)
    sups_df = list_suppliers_df(session)
    stock_df = get_medicine_stock_summary_df(session)

tab_sale, tab_purchase, tab_sales_hist, tab_pur_hist = st.tabs(
    [
        "Record Sale (FEFO)",
        "Record Purchase",
        "Sales History",
        "Purchase History",
    ]
)

# ------------------------------------------------------------------
# TAB 1: Record Sale with FEFO Allocation Preview
# ------------------------------------------------------------------
with tab_sale:
    if stock_df.empty:
        st.warning("Add medicines and batches first before recording sales.")
    else:
        if stock_df["usable_stock"].sum() <= 0:
            st.warning(
                "All catalog medicines currently have 0 usable non-expired stock. "
                "Record a supplier purchase or add an active batch before recording sales."
            )
        st.markdown(
            "Sales automatically allocate stock from the **earliest-expiring usable batch (FEFO)** "
            "and strictly exclude expired batches."
        )
        stock_map = {
            f"{r['medicine_name']} ({r['medicine_code']}) — Usable: {r['usable_stock']:g} {r['unit']}": r
            for _, r in stock_df.iterrows()
        }

        c1, c2 = st.columns([1.15, 1.0])
        with c1:
            st.subheader("1. Build Sale Invoice Lines")
            sale_dt = st.date_input("Sale Date", value=date.today(), key="sale_date_input")
            inv_num = st.text_input(
                "Invoice Number (optional — auto-generated if left blank)",
                placeholder=generate_invoice_number(sale_dt),
                key="sale_inv_input",
            )
            sel_med_lbl = st.selectbox("Select Medicine", options=list(stock_map.keys()), key="sale_med_sel")
            sel_med_row = stock_map[sel_med_lbl]
            sel_med_id = int(sel_med_row["medicine_id"])

            q_col, p_col = st.columns(2)
            qty_req = q_col.number_input("Quantity Sold", min_value=0.01, value=1.0, step=1.0, key="sale_qty_in")
            sell_price = p_col.number_input(
                f"Unit Selling Price ({CURRENCY_SYMBOL})",
                min_value=0.0,
                value=25.0,
                step=1.0,
                key="sale_price_in",
            )

            # Interactive FEFO Preview
            pending_used = {}
            for item in st.session_state["sale_cart"]:
                for alloc in item["preview_allocations"]:
                    bid = alloc["batch_id"]
                    pending_used[bid] = pending_used.get(bid, 0.0) + alloc["allocated_quantity"]

            preview_ok = False
            preview_allocs = []
            try:
                with get_session() as session:
                    preview_allocs = preview_fefo_allocation(
                        session=session,
                        medicine_id=sel_med_id,
                        quantity_needed=float(qty_req),
                        as_of_date=sale_dt,
                        pending_deductions=pending_used,
                    )
                preview_ok = True
                st.caption("FEFO Batch Allocation Preview (earliest expiry first):")
                st.dataframe(preview_allocs, width="stretch", hide_index=True)
            except MedStockError as exc:
                st.warning(str(exc))

            b1, b2 = st.columns(2)
            if b1.button("Add Item to Invoice", disabled=not preview_ok, width="stretch"):
                st.session_state["sale_cart"].append(
                    {
                        "medicine_id": sel_med_id,
                        "medicine_name": sel_med_row["medicine_name"],
                        "medicine_code": sel_med_row["medicine_code"],
                        "quantity": float(qty_req),
                        "selling_price": float(sell_price),
                        "line_total": round(float(qty_req) * float(sell_price), 2),
                        "preview_allocations": preview_allocs,
                    }
                )
                st.rerun()

            if b2.button("Clear Invoice Cart", width="stretch"):
                st.session_state["sale_cart"] = []
                st.rerun()

        with c2:
            st.subheader("2. Current Invoice Summary")
            cart = st.session_state["sale_cart"]
            if not cart:
                st.info("Add one or more medicines on the left to build an invoice.")
            else:
                cart_view = [
                    {
                        "Medicine": c["medicine_name"],
                        "Code": c["medicine_code"],
                        "Qty": c["quantity"],
                        "Unit Price": c["selling_price"],
                        "Line Total": c["line_total"],
                        "FEFO Batches": ", ".join(
                            f"{a['batch_number']} ({a['allocated_quantity']:g})"
                            for a in c["preview_allocations"]
                        ),
                    }
                    for c in cart
                ]
                st.dataframe(cart_view, width="stretch", hide_index=True)
                grand_total = sum(c["line_total"] for c in cart)
                st.metric("Invoice Total", format_currency(grand_total))

                if st.button("Confirm & Record Sale (Deduct FEFO Stock)", type="primary", width="stretch"):
                    try:
                        with get_session() as session:
                            sale = record_sale(
                                session=session,
                                sale_date=sale_dt,
                                items=[
                                    {
                                        "medicine_id": c["medicine_id"],
                                        "quantity": c["quantity"],
                                        "selling_price": c["selling_price"],
                                    }
                                    for c in cart
                                ],
                                invoice_number=inv_num.strip() or None,
                            )
                        st.session_state["sale_cart"] = []
                        st.success(f"Sale recorded under invoice '{sale.invoice_number}' using FEFO.")
                        st.rerun()
                    except MedStockError as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        st.error(f"Unexpected error while recording sale: {exc}")

# ------------------------------------------------------------------
# TAB 2: Record Purchase
# ------------------------------------------------------------------
with tab_purchase:
    st.subheader("Record Supplier Purchase & Create New Batch")
    if meds_df.empty or sups_df.empty:
        st.warning("Ensure medicines and suppliers exist before recording purchases.")
    else:
        med_opts = {
            f"{r['medicine_name']} ({r['medicine_code']})": int(r["medicine_id"])
            for _, r in meds_df.iterrows()
        }
        sup_opts = {r["supplier_name"]: int(r["supplier_id"]) for _, r in sups_df.iterrows()}

        with st.form("record_purchase_form", clear_on_submit=True):
            p1, p2 = st.columns(2)
            pur_sup = p1.selectbox("Supplier", options=list(sup_opts.keys()))
            pur_med = p2.selectbox("Medicine", options=list(med_opts.keys()))

            p3, p4, p5 = st.columns(3)
            pur_date = p3.date_input("Purchase Date", value=date.today())
            pur_exp = p4.date_input("Batch Expiry Date", value=date.today() + timedelta(days=365))
            pur_batch = p5.text_input("Batch Number", placeholder="e.g. PO-2026-501")

            p6, p7, p8 = st.columns(3)
            pur_qty = p6.number_input("Quantity Purchased", min_value=1.0, value=100.0, step=1.0)
            pur_cost = p7.number_input(f"Unit Cost ({CURRENCY_SYMBOL})", min_value=0.0, value=20.0, step=0.5)
            pur_ref = p8.text_input("Purchase Reference", placeholder="e.g. PO-1042 (optional)")
            st.caption("Recording a purchase creates a new batch, logs the supplier purchase, and appends a PURCHASE audit entry.")

            if st.form_submit_button("Record Purchase & Receive Batch", type="primary"):
                try:
                    with get_session() as session:
                        pur = record_purchase(
                            session=session,
                            supplier_id=sup_opts[pur_sup],
                            medicine_id=med_opts[pur_med],
                            batch_number=pur_batch,
                            purchase_date=pur_date,
                            expiry_date=pur_exp,
                            quantity_purchased=float(pur_qty),
                            unit_cost=float(pur_cost),
                            reference=pur_ref.strip() or None,
                        )
                    st.success(
                        f"Purchase #{pur.purchase_id} recorded ({pur.quantity_purchased:g} units, "
                        f"total cost {format_currency(pur.cost)})."
                    )
                    st.rerun()
                except MedStockError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"Unexpected error while recording purchase: {exc}")

# ------------------------------------------------------------------
# TAB 3: Sales History
# ------------------------------------------------------------------
with tab_sales_hist:
    with get_session() as session:
        full_sales_df = get_sales_history_df(session)

    if full_sales_df.empty:
        st.info("No sales transactions recorded yet.")
    else:
        s1, s2 = st.columns([1.2, 1.5])
        min_sd, max_sd = full_sales_df["sale_date"].min(), full_sales_df["sale_date"].max()
        sd_range = s1.date_input("Filter Sales Date Range", value=(min_sd, max_sd), key="sh_dates")
        if isinstance(sd_range, (tuple, list)) and len(sd_range) == 2:
            sd_start, sd_end = sd_range[0], sd_range[1]
        elif isinstance(sd_range, (tuple, list)) and len(sd_range) == 1:
            sd_start, sd_end = sd_range[0], max_sd
        else:
            sd_start, sd_end = min_sd, max_sd
        if sd_start > sd_end:
            sd_start, sd_end = sd_end, sd_start

        med_filter = s2.multiselect(
            "Filter by Medicine",
            options=sorted(full_sales_df["medicine_name"].unique().tolist()),
            default=[],
            key="sh_meds",
        )

        filt_sales = full_sales_df[
            (full_sales_df["sale_date"] >= sd_start) & (full_sales_df["sale_date"] <= sd_end)
        ]
        if med_filter:
            filt_sales = filt_sales[filt_sales["medicine_name"].isin(med_filter)]

        k1, k2, k3 = st.columns(3)
        k1.metric("Unique Invoices", filt_sales["invoice_number"].nunique())
        k2.metric("Total Units Sold", f"{filt_sales['quantity_sold'].sum():,.0f}")
        k3.metric("Total Sales Revenue", format_currency(float(filt_sales["line_revenue"].sum())))

        if filt_sales.empty:
            st.info("No sales transactions match the selected date range and medicine filters.")
        else:
            fig_dist = px.histogram(
                filt_sales,
                x="quantity_sold",
                nbins=20,
                title="Sales Line Quantity Distribution",
                labels={"quantity_sold": "Quantity Sold per Line (Units)", "count": "Number of Sale Lines"},
                color_discrete_sequence=["#0F766E"],
            )
            fig_dist.update_traces(showlegend=True, name="Sale Lines")
            apply_plotly_theme(fig_dist, height=320)
            fig_dist.update_layout(legend_title_text="Series")
            fig_dist.update_yaxes(title_text="Number of Sale Lines", rangemode="tozero")
            st.plotly_chart(fig_dist, width="stretch")

            st.dataframe(
                filt_sales.drop(columns=["is_demo"], errors="ignore"),
                width="stretch",
                hide_index=True,
            )
            render_export_buttons(
                filt_sales.drop(columns=["is_demo"], errors="ignore"),
                filename_prefix="medstock_sales_history",
                sheet_name="Sales History",
                report_title="Sales & FEFO Batch Allocation Report",
                key_prefix="sh_exp",
            )

# ------------------------------------------------------------------
# TAB 4: Purchase History
# ------------------------------------------------------------------
with tab_pur_hist:
    with get_session() as session:
        full_pur_df = get_purchases_history_df(session)

    if full_pur_df.empty:
        st.info("No purchase transactions recorded yet.")
    else:
        p_sup_filter = st.multiselect(
            "Filter by Supplier",
            options=sorted(full_pur_df["supplier_name"].unique().tolist()),
            default=[],
            key="ph_sup",
        )
        filt_pur = (
            full_pur_df[full_pur_df["supplier_name"].isin(p_sup_filter)]
            if p_sup_filter
            else full_pur_df
        )
        pk1, pk2, pk3 = st.columns(3)
        pk1.metric("Purchase Records", len(filt_pur))
        pk2.metric("Total Units Purchased", f"{filt_pur['quantity_purchased'].sum():,.0f}" if not filt_pur.empty else "0")
        pk3.metric("Total Purchase Spend", format_currency(float(filt_pur["total_cost"].sum())) if not filt_pur.empty else format_currency(0.0))

        if filt_pur.empty:
            st.info("No purchase records match the selected supplier filter.")
        else:
            sup_agg = get_supplier_purchases_summary(filt_pur)
            if not sup_agg.empty:
                fig_p = px.bar(
                    sup_agg,
                    x="supplier_name",
                    y="total_quantity_purchased",
                    color="total_spend",
                    text="total_quantity_purchased",
                    title="Supplier-Wise Total Units Purchased & Spend",
                    labels={
                        "supplier_name": "Supplier",
                        "total_quantity_purchased": "Total Units Purchased (Units)",
                        "total_spend": f"Total Cost ({CURRENCY_SYMBOL})",
                    },
                    color_continuous_scale="Teal",
                )
                fig_p.update_traces(texttemplate="%{text:,.0f}", textposition="outside")
                apply_plotly_theme(fig_p, height=330)
                fig_p.update_xaxes(tickangle=-15)
                max_p = max(float(sup_agg["total_quantity_purchased"].max()), 1.0)
                fig_p.update_yaxes(range=[0, max_p * 1.2])
                st.plotly_chart(fig_p, width="stretch")

            st.dataframe(
                filt_pur.drop(columns=["is_demo"], errors="ignore"),
                width="stretch",
                hide_index=True,
            )
            render_export_buttons(
                filt_pur.drop(columns=["is_demo"], errors="ignore"),
                filename_prefix="medstock_purchase_history",
                sheet_name="Purchase History",
                report_title="Supplier Purchase History Report",
                key_prefix="ph_exp",
            )
