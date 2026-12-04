"""Unit tests for inventory CRUD, FEFO sales allocation, ETL validation, and stock integrity."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import pytest

from models.database_models import StockMovement
from services.etl_service import (
    commit_etl_result,
    get_template_bytes,
    read_tabular_file,
    validate_and_transform,
)
from services.exceptions import (
    BusinessRuleError,
    InsufficientStockError,
    ValidationError,
)
from services.inventory_service import (
    add_batch,
    add_medicine,
    add_supplier,
    adjust_stock,
    delete_medicine,
    get_medicine_stock_summary_df,
)
from services.sales_service import record_sale


def test_medicine_creation_and_duplicate_rejection(db_session):
    med = add_medicine(
        db_session,
        medicine_code="med-901",
        medicine_name="Ibuprofen 400mg",
        category="Analgesics",
        unit="Strips",
        minimum_stock_level=15.0,
        default_lead_time_days=6,
    )
    assert med.medicine_id is not None
    assert med.medicine_code == "MED-901"

    with pytest.raises(ValidationError, match="already exists"):
        add_medicine(
            db_session,
            medicine_code="MED-901",
            medicine_name="Duplicate Code",
            category="Analgesics",
            unit="Strips",
        )


def test_safe_delete_medicine_blocked_when_referenced(sample_catalog):
    session = sample_catalog["session"]
    med = sample_catalog["medicine"]
    sup = sample_catalog["supplier"]
    today = sample_catalog["today"]

    # Unreferenced medicine deletes cleanly
    unused = add_medicine(session, "TMP-001", "Unused Med", "Other", "Bottles")
    delete_medicine(session, unused.medicine_id)

    # Referenced medicine cannot be deleted
    add_batch(
        session=session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="B-REF-1",
        purchase_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=100),
        quantity_received=50,
        unit_cost=10.0,
    )
    with pytest.raises(BusinessRuleError, match="Cannot delete"):
        delete_medicine(session, med.medicine_id)


def test_fefo_allocation_and_stock_update_after_sale(sample_catalog):
    session = sample_catalog["session"]
    med = sample_catalog["medicine"]
    sup = sample_catalog["supplier"]
    today = sample_catalog["today"]

    # Create later-expiring batch first, earlier-expiring batch second
    b_later = add_batch(
        session=session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="BATCH-LATER",
        purchase_date=today - timedelta(days=20),
        expiry_date=today + timedelta(days=180),
        quantity_received=40,
        unit_cost=12.0,
    )
    b_earlier = add_batch(
        session=session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="BATCH-EARLIER",
        purchase_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=30),
        quantity_received=15,
        unit_cost=12.0,
    )

    sale = record_sale(
        session=session,
        sale_date=today,
        items=[{"medicine_id": med.medicine_id, "quantity": 25, "selling_price": 20.0}],
        invoice_number="INV-FEFO-1",
    )
    session.refresh(b_earlier)
    session.refresh(b_later)

    # FEFO must deplete BATCH-EARLIER (15) completely before taking 10 from BATCH-LATER
    assert b_earlier.quantity_on_hand == 0.0
    assert b_later.quantity_on_hand == 30.0
    assert len(sale.items) == 2
    allocs = {item.allocated_batch_id: item.allocated_quantity for item in sale.items}
    assert allocs[b_earlier.batch_id] == 15.0
    assert allocs[b_later.batch_id] == 10.0

    # Verify audit trail movements
    movements = session.query(StockMovement).filter_by(reference="INV-FEFO-1").all()
    assert sum(m.quantity for m in movements) == -25.0


def test_expired_stock_excluded_and_negative_stock_prevented(sample_catalog):
    session = sample_catalog["session"]
    med = sample_catalog["medicine"]
    sup = sample_catalog["supplier"]
    today = sample_catalog["today"]

    # Expired batch (50 units) + active batch (10 units)
    b_expired = add_batch(
        session=session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="BATCH-EXP",
        purchase_date=today - timedelta(days=200),
        expiry_date=today - timedelta(days=2),
        quantity_received=50,
        unit_cost=10.0,
    )
    b_active = add_batch(
        session=session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="BATCH-ACT",
        purchase_date=today - timedelta(days=20),
        expiry_date=today + timedelta(days=60),
        quantity_received=10,
        unit_cost=10.0,
    )

    summary = get_medicine_stock_summary_df(session, as_of_date=today)
    row = summary.iloc[0]
    assert row["usable_stock"] == 10.0
    assert row["expired_stock"] == 50.0

    # Requesting 15 units must fail even though raw total is 60 (because 50 are expired)
    with pytest.raises(InsufficientStockError, match="expired"):
        record_sale(
            session=session,
            sale_date=today,
            items=[{"medicine_id": med.medicine_id, "quantity": 15, "selling_price": 20.0}],
            invoice_number="INV-FAIL-1",
        )

    # Stock adjustment cannot push batch below zero
    with pytest.raises(BusinessRuleError, match="Negative stock prevented"):
        adjust_stock(
            session=session,
            batch_id=b_active.batch_id,
            adjustment_quantity=12,
            adjustment_type="ADJUSTMENT_OUT",
            reason="Test over-deduction",
        )
    assert b_expired.quantity_on_hand == 50.0
    assert b_active.quantity_on_hand == 10.0


def test_csv_etl_validation_duplicates_and_invalid_quantities(db_session):
    add_supplier(db_session, "Alpha Pharma", "alpha@example.com", 5)

    csv_content = (
        "Medicine Code,Medicine Name,Category,Unit,Minimum Stock Level,Default Lead Time Days\n"
        "MED-A,Med Alpha,Analgesics,Strips,10,5\n"
        "MED-A,Med Alpha Duplicate,Analgesics,Strips,10,5\n"
        "MED-B,Negative Stock Med,Analgesics,Strips,-5,5\n"
        "MED-C,,Antibiotics,Capsules,15,7\n"
    ).encode("utf-8")

    df_raw, raw_bytes, ext = read_tabular_file(csv_content, filename="medicines.csv")
    etl_res = validate_and_transform(
        df_raw=df_raw,
        dataset_type="medicines",
        session=db_session,
        raw_bytes=raw_bytes,
        source_ext=ext,
        save_artifacts=False,
    )

    assert etl_res.total_rows == 4
    assert etl_res.accepted_count == 1
    assert etl_res.rejected_count == 3
    err_texts = " | ".join(e["errors"] for e in etl_res.errors)
    assert "Duplicate medicine_code" in err_texts
    assert "cannot be negative" in err_texts
    assert "medicine_name is missing" in err_texts

    inserted = commit_etl_result(db_session, etl_res)
    assert inserted["inserted"] == 1

    # Re-validating the same accepted code must catch existing DB duplicate
    etl_res_2 = validate_and_transform(
        df_raw=pd.DataFrame(
            [
                {
                    "medicine_code": "MED-A",
                    "medicine_name": "Med Alpha Again",
                    "category": "Analgesics",
                    "unit": "Strips",
                    "minimum_stock_level": 10,
                    "default_lead_time_days": 5,
                }
            ]
        ),
        dataset_type="medicines",
        session=db_session,
        save_artifacts=False,
    )
    assert etl_res_2.accepted_count == 0
    assert etl_res_2.rejected_count == 1
    assert "already exists in database" in etl_res_2.errors[0]["errors"]


def test_batch_etl_rejects_invalid_expiry_and_unknown_medicine(db_session):
    add_supplier(db_session, "Beta Supply", "beta@example.com", 6)
    add_medicine(db_session, "MED-X", "Test Med X", "Respiratory", "Bottles", 10, 6)

    bad_batches_df = pd.DataFrame(
        [
            {
                "medicine_code": "MED-X",
                "supplier_name": "Beta Supply",
                "batch_number": "B-BAD-EXP",
                "purchase_date": "2026-10-10",
                "expiry_date": "2026-10-01",
                "quantity_received": 50,
                "quantity_on_hand": 50,
                "unit_cost": 15.0,
            },
            {
                "medicine_code": "UNKNOWN-999",
                "supplier_name": "Beta Supply",
                "batch_number": "B-UNK",
                "purchase_date": "2026-10-10",
                "expiry_date": "2027-10-10",
                "quantity_received": 50,
                "quantity_on_hand": 50,
                "unit_cost": 15.0,
            },
            {
                "medicine_code": "MED-X",
                "supplier_name": "Beta Supply",
                "batch_number": "B-OVER-HAND",
                "purchase_date": "2026-10-10",
                "expiry_date": "2027-10-10",
                "quantity_received": 20,
                "quantity_on_hand": 30,
                "unit_cost": 15.0,
            },
        ]
    )
    res = validate_and_transform(bad_batches_df, "batches", session=db_session, save_artifacts=False)
    assert res.accepted_count == 0
    assert res.rejected_count == 3


def test_template_generation_csv_and_excel():
    csv_bytes = get_template_bytes("medicines", "csv")
    xlsx_bytes = get_template_bytes("medicines", "xlsx")
    assert b"medicine_code" in csv_bytes
    assert len(xlsx_bytes) > 100


def test_excel_import_and_historical_sales_etl(db_session):
    from io import BytesIO
    from models.database_models import SaleItem

    sup = add_supplier(db_session, "Excel Supplier", "excel@example.com", 5)
    med = add_medicine(db_session, "XLS-01", "Excel Test Med", "Analgesics", "Strips", 10, 5)
    add_batch(
        db_session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="XLS-B1",
        purchase_date=date(2026, 11, 1),
        expiry_date=date(2027, 11, 1),
        quantity_received=100,
        unit_cost=12.0,
    )

    sales_df = pd.DataFrame(
        [
            {
                "sale_date": "2026-10-15",
                "invoice_number": "HIST-XLS-1",
                "medicine_code": "XLS-01",
                "quantity_sold": 12,
                "selling_price": 20.0,
                "batch_number": "",
            },
            {
                "sale_date": "bad-date",
                "invoice_number": "HIST-XLS-2",
                "medicine_code": "XLS-01",
                "quantity_sold": 5,
                "selling_price": 20.0,
                "batch_number": "",
            },
        ]
    )
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        sales_df.to_excel(writer, index=False, sheet_name="Sales")

    df_raw, raw_bytes, ext = read_tabular_file(buf.getvalue(), filename="hist_sales.xlsx")
    etl_res = validate_and_transform(
        df_raw=df_raw,
        dataset_type="sales",
        session=db_session,
        raw_bytes=raw_bytes,
        source_ext=ext,
        save_artifacts=False,
    )
    assert etl_res.accepted_count == 1
    assert etl_res.rejected_count == 1
    assert "not a valid date" in etl_res.errors[0]["errors"]

    commit_etl_result(db_session, etl_res, sales_deduct_inventory=False)
    items = db_session.query(SaleItem).all()
    assert len(items) == 1
    assert items[0].quantity_sold == 12.0
    # Historical log mode preserves current batch stock unchanged
    summary = get_medicine_stock_summary_df(db_session, as_of_date=date(2026, 12, 4))
    assert summary.iloc[0]["usable_stock"] == 100.0

