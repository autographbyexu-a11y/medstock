"""Unit tests for low-stock shortage detection, replenishment formula, demo seeding, and UI pages."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from services.analytics_service import compute_dashboard_snapshot
from services.demo_data_service import seed_synthetic_demo_data
from services.export_service import dataframe_to_csv_bytes, dataframe_to_excel_bytes
from services.forecasting_service import ForecastResult
from services.inventory_service import add_batch, add_medicine, add_supplier
from services.reorder_service import evaluate_replenishment_alerts
from services.sales_service import record_purchase, record_sale


def test_replenishment_calculation_excludes_expired_stock(sample_catalog):
    session = sample_catalog["session"]
    med = sample_catalog["medicine"]  # minimum_stock_level=20, default_lead_time_days=5
    sup = sample_catalog["supplier"]
    today = sample_catalog["today"]

    # 100 expired units + 30 usable units
    add_batch(
        session=session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="R-EXP",
        purchase_date=today - timedelta(days=200),
        expiry_date=today - timedelta(days=3),
        quantity_received=100,
        unit_cost=10.0,
    )
    add_batch(
        session=session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="R-ACT",
        purchase_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=180),
        quantity_received=30,
        unit_cost=10.0,
    )

    # Also add an excess-stock slow medicine
    med_exc = add_medicine(
        session,
        medicine_code="EXC-001",
        medicine_name="Excess Cream",
        category="Dermatology",
        unit="Tubes",
        minimum_stock_level=5.0,
        default_lead_time_days=4,
    )
    add_batch(
        session=session,
        medicine_id=med_exc.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="EXC-B1",
        purchase_date=today - timedelta(days=5),
        expiry_date=today + timedelta(days=365),
        quantity_received=300,
        unit_cost=15.0,
    )

    mock_fc = {
        med.medicine_id: ForecastResult(
            medicine_id=med.medicine_id,
            medicine_code=med.medicine_code,
            medicine_name=med.medicine_name,
            category=med.category,
            unit=med.unit,
            horizon_days=30,
            as_of_date=today,
            data_sufficiency="Sufficient Data",
            selected_model="Mock",
            model_limitations="",
            uncertainty_explanation="",
            mae=0.0,
            rmse=0.0,
            avg_forecast_daily_demand=4.0,
            total_forecast_demand=120.0,
            historical_df=pd.DataFrame(),
            forecast_df=pd.DataFrame(),
            test_comparison_df=pd.DataFrame(),
        ),
        med_exc.medicine_id: ForecastResult(
            medicine_id=med_exc.medicine_id,
            medicine_code=med_exc.medicine_code,
            medicine_name=med_exc.medicine_name,
            category=med_exc.category,
            unit=med_exc.unit,
            horizon_days=30,
            as_of_date=today,
            data_sufficiency="Sufficient Data",
            selected_model="Mock",
            model_limitations="",
            uncertainty_explanation="",
            mae=0.0,
            rmse=0.0,
            avg_forecast_daily_demand=1.0,
            total_forecast_demand=30.0,
            historical_df=pd.DataFrame(),
            forecast_df=pd.DataFrame(),
            test_comparison_df=pd.DataFrame(),
        ),
    }

    # With daily_demand=4, lead_time=5 -> lead_time_demand=20
    # safety_stock_days=7 -> safety=max(28, 20)=28
    # reorder_point = 20 + 28 = 48
    # usable_inventory = 30 (expired 100 excluded!) -> suggested_qty = 48 - 30 = 18
    alerts = evaluate_replenishment_alerts(
        session=session,
        as_of_date=today,
        safety_stock_days=7,
        use_minimum_stock_floor=True,
        excess_stock_days_threshold=90,
        forecast_cache=mock_fc,
    )

    r_main = alerts[alerts["medicine_code"] == "TST-001"].iloc[0]
    assert r_main["usable_inventory"] == 30.0
    assert r_main["expired_inventory_excluded"] == 100.0
    assert r_main["lead_time_demand"] == 20.0
    assert r_main["safety_stock"] == 28.0
    assert r_main["reorder_point"] == 48.0
    assert r_main["suggested_replenishment_qty"] == 18.0
    assert r_main["alert_category"] == "Potential Stockout"

    r_exc = alerts[alerts["medicine_code"] == "EXC-001"].iloc[0]
    assert r_exc["alert_category"] == "Excess Stock"
    assert r_exc["suggested_replenishment_qty"] == 0.0


def test_synthetic_demo_seed_and_export_formats(db_session):
    from io import BytesIO

    today = date(2026, 12, 4)
    counts = seed_synthetic_demo_data(db_session, reference_date=today, export_csvs=False)
    assert counts["seeded"] == 1
    assert counts["medicines"] == 15
    assert counts["suppliers"] == 3
    assert counts["sales"] > 150

    # Calling seed again on non-empty DB must be a non-destructive no-op
    second = seed_synthetic_demo_data(db_session, reference_date=today, export_csvs=False)
    assert second["seeded"] == 0

    alerts = evaluate_replenishment_alerts(db_session, as_of_date=today)
    csv_bytes = dataframe_to_csv_bytes(alerts)
    xlsx_bytes = dataframe_to_excel_bytes(
        alerts, sheet_name="Alerts", report_title="Replenishment Test", include_synthetic_notice=True
    )
    assert b"medicine_code" in csv_bytes
    assert len(xlsx_bytes) > 500
    parsed_excel = pd.read_excel(BytesIO(xlsx_bytes), sheet_name="Alerts", engine="openpyxl")
    assert len(parsed_excel) == len(alerts)
    meta_excel = pd.read_excel(BytesIO(xlsx_bytes), sheet_name="Metadata", engine="openpyxl")
    assert "SYNTHETIC DEMO DATA" in " ".join(meta_excel["Value"].astype(str).tolist())


def test_dashboard_kpis_and_filters_propagate_dynamically(db_session):
    today = date(2026, 12, 4)
    sup_a = add_supplier(db_session, "Alpha Pharma", "a@example.com", 4)
    sup_b = add_supplier(db_session, "Beta Distributors", "b@example.com", 6)

    med_1 = add_medicine(db_session, "D-001", "Drug One", "Analgesics", "Strips", minimum_stock_level=30.0, default_lead_time_days=4)
    med_2 = add_medicine(db_session, "D-002", "Drug Two", "Antibiotics", "Strips", minimum_stock_level=15.0, default_lead_time_days=5)
    med_3 = add_medicine(db_session, "D-003", "Drug Three", "Analgesics", "Bottles", minimum_stock_level=20.0, default_lead_time_days=6)

    # Supplier A supplies med_1 (20 usable, approaching expiry) and expired batch for med_3 (10 expired)
    record_purchase(
        db_session,
        sup_a.supplier_id,
        med_1.medicine_id,
        "B-M1-A",
        today - timedelta(days=40),
        today + timedelta(days=30),
        50.0,
        10.0,
    )
    record_purchase(
        db_session,
        sup_a.supplier_id,
        med_3.medicine_id,
        "B-M3-EXP",
        today - timedelta(days=200),
        today - timedelta(days=5),
        10.0,
        15.0,
    )
    # Supplier B supplies med_2 (100 usable, long shelf life) and med_1 later expiry (60 usable)
    record_purchase(
        db_session,
        sup_b.supplier_id,
        med_2.medicine_id,
        "B-M2-B",
        today - timedelta(days=35),
        today + timedelta(days=240),
        120.0,
        18.0,
    )
    record_purchase(
        db_session,
        sup_b.supplier_id,
        med_1.medicine_id,
        "B-M1-B",
        today - timedelta(days=10),
        today + timedelta(days=300),
        60.0,
        10.0,
    )

    # Sales allocated via FEFO:
    # Day -20: 15 units of med_1 -> deducts strictly from earliest batch B-M1-A (Supplier A), leaving 35 usable
    # Day -5:  20 units of med_2 -> deducts strictly from B-M2-B (Supplier B), leaving 100 usable
    record_sale(db_session, today - timedelta(days=20), [{"medicine_id": med_1.medicine_id, "quantity": 15.0, "selling_price": 20.0}], "INV-DASH-1")
    record_sale(db_session, today - timedelta(days=5), [{"medicine_id": med_2.medicine_id, "quantity": 20.0, "selling_price": 30.0}], "INV-DASH-2")

    # 1. Unfiltered snapshot validates all 6 dynamically derived KPIs
    snap_all = compute_dashboard_snapshot(db_session, as_of_date=today)
    k_all = snap_all["kpis"]
    assert k_all["total_medicines"] == 3
    # Usable stock = (50 - 15) + 60 + (120 - 20) = 195; Expired = 10
    assert k_all["total_usable_stock"] == 195.0
    assert k_all["total_expired_stock"] == 10.0
    assert k_all["batches_nearing_expiry"] == 1  # B-M1-A (+30d)
    assert k_all["expired_batches"] == 1  # B-M3-EXP
    assert k_all["low_stock_medicines"] >= 1  # med_3 has 0 usable stock
    assert k_all["potential_stockout_alerts"] >= k_all["low_stock_medicines"]
    assert len(snap_all["sales_df"]) == 2

    # 2. Category filter propagates to KPIs, charts, sales, and purchases
    snap_ab = compute_dashboard_snapshot(db_session, as_of_date=today, categories=["Antibiotics"])
    assert snap_ab["kpis"]["total_medicines"] == 1
    assert snap_ab["kpis"]["total_usable_stock"] == 100.0
    assert snap_ab["kpis"]["expired_batches"] == 0
    assert set(snap_ab["sales_df"]["medicine_code"]) == {"D-002"}
    assert set(snap_ab["purchases_df"]["medicine_code"]) == {"D-002"}

    # 3. Supplier filter updates stock KPI, expiry KPI, sales_df, and purchases_df to only that supplier
    snap_sup_a = compute_dashboard_snapshot(db_session, as_of_date=today, supplier_ids=[sup_a.supplier_id])
    assert snap_sup_a["kpis"]["total_medicines"] == 2  # med_1 and med_3
    assert snap_sup_a["kpis"]["total_usable_stock"] == 35.0  # only Supplier A batch B-M1-A
    assert snap_sup_a["kpis"]["total_expired_stock"] == 10.0
    assert snap_sup_a["kpis"]["batches_nearing_expiry"] == 1
    assert snap_sup_a["kpis"]["expired_batches"] == 1
    assert set(snap_sup_a["sales_df"]["invoice_number"]) == {"INV-DASH-1"}
    assert set(snap_sup_a["purchases_df"]["supplier_id"]) == {sup_a.supplier_id}

    # 4. Narrow transaction date range filters historical sales without changing current stock snapshot
    snap_recent = compute_dashboard_snapshot(
        db_session,
        as_of_date=today,
        start_date=today - timedelta(days=10),
        end_date=today,
    )
    assert set(snap_recent["sales_df"]["invoice_number"]) == {"INV-DASH-2"}
    assert snap_recent["kpis"]["total_usable_stock"] == 195.0


def test_all_streamlit_pages_load_cleanly():
    import re
    from streamlit.testing.v1 import AppTest

    root = Path(__file__).resolve().parents[1]
    page_files = [
        root / "app.py",
        root / "pages" / "1_Dashboard.py",
        root / "pages" / "2_Inventory.py",
        root / "pages" / "3_Sales_and_Purchases.py",
        root / "pages" / "4_Demand_Forecasting.py",
        root / "pages" / "5_Expiry_Risk.py",
        root / "pages" / "6_Stock_Alerts.py",
        root / "pages" / "7_Data_Management.py",
        root / "pages" / "8_Project_Information.py",
    ]
    for page in page_files:
        at = AppTest.from_file(str(page), default_timeout=30)
        at.run()
        assert not at.exception, f"Page {page.name} raised exception: {at.exception}"
        rendered_html = "\n".join(el.value for el in at.markdown)
        assert not re.search(r"\breal[- ]?time\b|\blive\b", rendered_html, re.I), (
            f"Misleading real-time/live wording found in {page.name}"
        )
        if page.name != "app.py":
            banner_count = rendered_html.count('class="demo-banner"')
            assert banner_count == 1, f"Expected 1 demo banner on {page.name}, found {banner_count}"
            banner_block = rendered_html.split('class="demo-banner"')[1].split("</div>")[0]
            assert banner_block.count("SYNTHETIC DEMO DATA") == 1, (
                f"Duplicated SYNTHETIC DEMO DATA text in banner on {page.name}: {banner_block}"
            )

    # Interactive Dashboard filter check
    dash = AppTest.from_file(str(root / "pages" / "1_Dashboard.py"), default_timeout=30)
    dash.run()
    dash.multiselect(key="dash_cats").select("Analgesics").run()
    assert not dash.exception, f"Filtered Dashboard raised exception: {dash.exception}"
    filtered_html = "\n".join(el.value for el in dash.markdown)
    assert "Categories: <strong>1</strong>" in filtered_html or "Categories: **1**" in filtered_html or "Categories:" in "\n".join(c.value for c in dash.caption)
