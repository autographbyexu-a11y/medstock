"""Page 2: Inventory Management (Medicines CRUD, Suppliers, Batches, Stock Adjustments)."""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from database import get_session
from services.exceptions import MedStockError
from services.inventory_service import (
    add_batch,
    add_medicine,
    add_supplier,
    adjust_stock,
    delete_medicine,
    get_batch_inventory_df,
    get_stock_movements_df,
    list_medicines_df,
    list_suppliers_df,
    update_medicine,
)
from utils.ui_helpers import (
    configure_page,
    ensure_initialized,
    format_currency,
    render_export_buttons,
    render_page_header,
)


configure_page("Inventory Management", "📦")
if not ensure_initialized():
    st.stop()

render_page_header(
    "Inventory Management",
    "Manage medicine master catalog, suppliers, batch-level inventory, and audited stock adjustments.",
)

tab_batches, tab_meds, tab_suppliers, tab_adjust = st.tabs(
    [
        "Batch-Level Stock",
        "Medicines Catalog (Add / Edit / Delete)",
        "Suppliers & Add Batch",
        "Stock Adjustments & Audit Log",
    ]
)

with get_session() as session:
    meds_df = list_medicines_df(session)
    sups_df = list_suppliers_df(session)

# ------------------------------------------------------------------
# TAB 1: Batch-Level Stock View & Filter
# ------------------------------------------------------------------
with tab_batches:
    f1, f2, f3, f4 = st.columns([1.4, 1.0, 1.0, 1.0])
    with f1:
        search_txt = st.text_input("Search Medicine, Code, or Batch #", key="inv_search")
    with f2:
        cats = ["All"] + (sorted(meds_df["category"].unique().tolist()) if not meds_df.empty else [])
        cat_filter = st.selectbox("Category", options=cats, key="inv_cat")
    with f3:
        sup_names = {"All": None}
        for _, r in sups_df.iterrows():
            sup_names[r["supplier_name"]] = int(r["supplier_id"])
        sup_choice = st.selectbox("Supplier", options=list(sup_names.keys()), key="inv_sup")
    with f4:
        status_choice = st.selectbox(
            "Batch Status",
            options=["All", "Active", "Approaching Expiry", "Expired", "Depleted"],
            key="inv_status",
        )

    include_zero = st.checkbox("Include Depleted (Zero-Stock) Batches", value=False, key="inv_zero")

    with get_session() as session:
        batches_df = get_batch_inventory_df(
            session=session,
            search=search_txt,
            category=cat_filter,
            supplier_id=sup_names[sup_choice],
            status_filter=status_choice,
            include_zero_stock=include_zero,
        )

    m1, m2, m3, m4 = st.columns(4)
    usable_df = batches_df[batches_df["is_usable"]] if not batches_df.empty else batches_df
    expired_df = batches_df[batches_df["batch_status"] == "Expired"] if not batches_df.empty else batches_df
    m1.metric("Matching Batches", len(batches_df))
    m2.metric("Usable Units", f"{usable_df['quantity_on_hand'].sum():,.0f}" if not usable_df.empty else "0")
    m3.metric("Expired Units (Excluded)", f"{expired_df['quantity_on_hand'].sum():,.0f}" if not expired_df.empty else "0")
    m4.metric("Usable Stock Value", format_currency(float(usable_df["stock_value"].sum())) if not usable_df.empty else format_currency(0.0))

    if batches_df.empty:
        if meds_df.empty:
            st.info("No batch inventory records exist yet. Add medicines, suppliers, and opening batches first.")
        else:
            st.info("No batches match the selected filters. Adjust search text, category, supplier, or status filters above.")
    else:
        display_cols = [
            "medicine_code",
            "medicine_name",
            "category",
            "unit",
            "supplier_name",
            "batch_number",
            "purchase_date",
            "expiry_date",
            "days_remaining",
            "quantity_received",
            "quantity_on_hand",
            "unit_cost",
            "stock_value",
            "batch_status",
        ]
        st.dataframe(batches_df[display_cols], width="stretch", hide_index=True)
        render_export_buttons(
            batches_df[display_cols],
            filename_prefix="medstock_batch_inventory",
            sheet_name="Batch Inventory",
            report_title="Batch-Level Inventory Export",
            key_prefix="inv_batch_exp",
        )

# ------------------------------------------------------------------
# TAB 2: Medicines CRUD
# ------------------------------------------------------------------
with tab_meds:
    c_add, c_edit = st.columns(2)
    with c_add:
        st.subheader("Add New Medicine")
        with st.form("add_medicine_form", clear_on_submit=True):
            m_code = st.text_input("Medicine Code (unique)", placeholder="e.g. MED-016")
            m_name = st.text_input("Medicine Name", placeholder="e.g. Ibuprofen 400mg")
            m_cat = st.text_input("Category", placeholder="e.g. Analgesics")
            m_unit = st.selectbox("Unit", options=["Strips", "Tablets", "Capsules", "Bottles", "Sachets", "Tubes", "Vials", "Inhalers"])
            m_min = st.number_input("Minimum Stock Level", min_value=0.0, value=20.0, step=5.0)
            m_lead = st.number_input("Default Lead Time (Days)", min_value=0, value=7, step=1)
            submit_add = st.form_submit_button("Add Medicine", type="primary")
            if submit_add:
                try:
                    with get_session() as session:
                        med = add_medicine(
                            session=session,
                            medicine_code=m_code,
                            medicine_name=m_name,
                            category=m_cat,
                            unit=m_unit,
                            minimum_stock_level=float(m_min),
                            default_lead_time_days=int(m_lead),
                        )
                    st.success(f"Added medicine '{med.medicine_name}' ({med.medicine_code}).")
                    st.rerun()
                except MedStockError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"Unexpected error while adding medicine: {exc}")

    with c_edit:
        st.subheader("Edit or Delete Medicine")
        if meds_df.empty:
            st.info("No medicines available to edit.")
        else:
            edit_map = {
                f"{r['medicine_name']} ({r['medicine_code']})": r
                for _, r in meds_df.iterrows()
            }
            sel_label = st.selectbox("Select Medicine", options=list(edit_map.keys()), key="edit_med_sel")
            sel_row = edit_map[sel_label]
            sel_id = int(sel_row["medicine_id"])

            with st.form("edit_medicine_form"):
                e_code = st.text_input("Medicine Code", value=str(sel_row["medicine_code"]))
                e_name = st.text_input("Medicine Name", value=str(sel_row["medicine_name"]))
                e_cat = st.text_input("Category", value=str(sel_row["category"]))
                e_unit = st.text_input("Unit", value=str(sel_row["unit"]))
                e_min = st.number_input(
                    "Minimum Stock Level",
                    min_value=0.0,
                    value=float(sel_row["minimum_stock_level"]),
                    step=1.0,
                )
                e_lead = st.number_input(
                    "Default Lead Time (Days)",
                    min_value=0,
                    value=int(sel_row["default_lead_time_days"]),
                    step=1,
                )
                if st.form_submit_button("Save Changes"):
                    try:
                        with get_session() as session:
                            update_medicine(
                                session=session,
                                medicine_id=sel_id,
                                medicine_code=e_code,
                                medicine_name=e_name,
                                category=e_cat,
                                unit=e_unit,
                                minimum_stock_level=float(e_min),
                                default_lead_time_days=int(e_lead),
                            )
                        st.success("Medicine updated successfully.")
                        st.rerun()
                    except MedStockError as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        st.error(f"Unexpected error while updating medicine: {exc}")

            st.markdown("##### Safe Delete Medicine")
            st.caption("Deletion is allowed only when the medicine has no historical batches, sales, purchases, or movements.")
            confirm_del = st.checkbox(
                f"Confirm permanent deletion of '{sel_row['medicine_name']}'",
                key="confirm_del_med",
            )
            if st.button("Delete Selected Medicine", disabled=not confirm_del):
                try:
                    with get_session() as session:
                        delete_medicine(session, sel_id)
                    st.success(f"Deleted medicine '{sel_row['medicine_name']}'.")
                    st.rerun()
                except MedStockError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"Unexpected error while deleting medicine: {exc}")

    st.subheader("Master Medicine Catalog")
    if meds_df.empty:
        st.info("No medicines registered in the catalog yet. Use the form above to add your first medicine.")
    else:
        st.dataframe(
            meds_df.drop(columns=["is_demo"], errors="ignore"),
            width="stretch",
            hide_index=True,
        )

# ------------------------------------------------------------------
# TAB 3: Suppliers & Add Batch
# ------------------------------------------------------------------
with tab_suppliers:
    s_col, b_col = st.columns(2)
    with s_col:
        st.subheader("Add New Supplier")
        with st.form("add_supplier_form", clear_on_submit=True):
            s_name = st.text_input("Supplier Name", placeholder="e.g. Lifeline Pharma Distributors")
            s_contact = st.text_input("Contact Information", placeholder="Phone or email")
            s_lead = st.number_input("Lead Time (Days)", min_value=0, value=7, step=1)
            if st.form_submit_button("Add Supplier", type="primary"):
                try:
                    with get_session() as session:
                        sup = add_supplier(session, s_name, s_contact, int(s_lead))
                    st.success(f"Added supplier '{sup.supplier_name}'.")
                    st.rerun()
                except MedStockError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"Unexpected error while adding supplier: {exc}")

        st.subheader("Registered Suppliers")
        if sups_df.empty:
            st.info("No suppliers registered yet. Add a supplier using the form above.")
        else:
            st.dataframe(
                sups_df.drop(columns=["is_demo"], errors="ignore"),
                width="stretch",
                hide_index=True,
            )

    with b_col:
        st.subheader("Add Opening / Manual Batch")
        if meds_df.empty or sups_df.empty:
            st.warning("At least one medicine and one supplier are required before adding a batch.")
        else:
            med_choice_map = {
                f"{r['medicine_name']} ({r['medicine_code']})": int(r["medicine_id"])
                for _, r in meds_df.iterrows()
            }
            sup_choice_map = {
                r["supplier_name"]: int(r["supplier_id"]) for _, r in sups_df.iterrows()
            }
            with st.form("add_batch_form", clear_on_submit=True):
                b_med = st.selectbox("Medicine", options=list(med_choice_map.keys()))
                b_sup = st.selectbox("Supplier", options=list(sup_choice_map.keys()))
                b_num = st.text_input("Batch Number", placeholder="e.g. B2026-101")
                d1, d2 = st.columns(2)
                b_pdate = d1.date_input("Purchase / Receipt Date", value=date.today())
                b_edate = d2.date_input("Expiry Date", value=date.today() + timedelta(days=365))
                q1, q2, q3 = st.columns(3)
                b_qrec = q1.number_input("Qty Received", min_value=1.0, value=50.0, step=1.0)
                b_qhand = q2.number_input("Qty On Hand", min_value=0.0, value=50.0, step=1.0)
                b_cost = q3.number_input("Unit Cost", min_value=0.0, value=25.0, step=0.5)
                st.caption("Integrity rules: Expiry date must be after purchase date, and Qty On Hand cannot exceed Qty Received.")
                if st.form_submit_button("Create Batch", type="primary"):
                    try:
                        with get_session() as session:
                            batch = add_batch(
                                session=session,
                                medicine_id=med_choice_map[b_med],
                                supplier_id=sup_choice_map[b_sup],
                                batch_number=b_num,
                                purchase_date=b_pdate,
                                expiry_date=b_edate,
                                quantity_received=float(b_qrec),
                                quantity_on_hand=float(b_qhand),
                                unit_cost=float(b_cost),
                            )
                        st.success(f"Batch '{batch.batch_number}' added successfully.")
                        st.rerun()
                    except MedStockError as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        st.error(f"Unexpected error while creating batch: {exc}")

# ------------------------------------------------------------------
# TAB 4: Stock Adjustments & Audit Log
# ------------------------------------------------------------------
with tab_adjust:
    st.subheader("Record Stock Adjustment")
    with get_session() as session:
        all_batches_df = get_batch_inventory_df(session, include_zero_stock=True)
        movements_df = get_stock_movements_df(session, limit=250)

    if all_batches_df.empty:
        st.info("No batches available to adjust.")
    else:
        batch_map = {
            (
                f"{r['medicine_name']} | Batch {r['batch_number']} | "
                f"On Hand: {r['quantity_on_hand']:g} | Exp: {r['expiry_date']} ({r['batch_status']})"
            ): int(r["batch_id"])
            for _, r in all_batches_df.iterrows()
        }
        with st.form("adjust_stock_form", clear_on_submit=True):
            sel_batch_lbl = st.selectbox("Select Batch", options=list(batch_map.keys()))
            a1, a2 = st.columns(2)
            adj_type = a1.selectbox(
                "Adjustment Type",
                options=["ADJUSTMENT_OUT", "ADJUSTMENT_IN", "EXPIRED_WRITE_OFF"],
                help="Negative stock is strictly prevented for outward adjustments and write-offs.",
            )
            adj_qty = a2.number_input("Adjustment Quantity", min_value=0.01, value=1.0, step=1.0)
            adj_reason = st.text_input(
                "Documented Reason (Required)",
                placeholder="e.g. Damaged packaging write-off / Physical audit count variance",
            )
            if st.form_submit_button("Apply Stock Adjustment", type="primary"):
                try:
                    with get_session() as session:
                        updated = adjust_stock(
                            session=session,
                            batch_id=batch_map[sel_batch_lbl],
                            adjustment_quantity=float(adj_qty),
                            adjustment_type=adj_type,
                            reason=adj_reason,
                        )
                    st.success(
                        f"Adjustment recorded. Batch '{updated.batch_number}' now has "
                        f"{updated.quantity_on_hand:g} units on hand."
                    )
                    st.rerun()
                except MedStockError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"Unexpected error while adjusting stock: {exc}")

    st.subheader("Stock Movement Audit Trail (Recent 250)")
    if movements_df.empty:
        st.info("No stock movements recorded yet.")
    else:
        st.dataframe(movements_df, width="stretch", hide_index=True)
        render_export_buttons(
            movements_df,
            filename_prefix="medstock_stock_movements",
            sheet_name="Stock Movements",
            report_title="Stock Movement Audit Trail Export",
            key_prefix="inv_mv_exp",
        )
