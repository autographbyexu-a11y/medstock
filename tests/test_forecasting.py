"""Unit tests for demand forecasting, gap handling, chronological splitting, and fallback."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np

from services.forecasting_service import (
    build_daily_demand_series,
    generate_medicine_forecast,
)
from services.inventory_service import add_batch, add_medicine, add_supplier
from services.sales_service import record_sale


def test_forecasting_fallback_for_insufficient_history(db_session):
    today = date(2026, 12, 4)
    sup = add_supplier(db_session, "Fast Meds", "fast@example.com", 4)
    med = add_medicine(db_session, "NEW-01", "New Launch Med", "Vitamins", "Bottles", 10, 4)

    add_batch(
        session=db_session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="NEW-B1",
        purchase_date=today - timedelta(days=15),
        expiry_date=today + timedelta(days=300),
        quantity_received=100,
        unit_cost=20.0,
    )

    # Record only 4 days of sales (< 14 days threshold)
    for d_off in (4, 3, 2, 1):
        d = today - timedelta(days=d_off)
        record_sale(
            session=db_session,
            sale_date=d,
            items=[{"medicine_id": med.medicine_id, "quantity": 3, "selling_price": 35.0}],
            invoice_number=f"NEW-INV-{d_off}",
        )

    res = generate_medicine_forecast(db_session, med.medicine_id, horizon_days=14, as_of_date=today)
    assert res.data_sufficiency == "Insufficient historical data"
    assert res.mae is None
    assert res.rmse is None
    assert len(res.forecast_df) == 14
    assert res.avg_forecast_daily_demand == 3.0


def test_chronological_evaluation_and_reporting_gap_handling(db_session):
    today = date(2026, 12, 4)
    sup = add_supplier(db_session, "Steady Supply", "steady@example.com", 5)
    med_main = add_medicine(db_session, "MAIN-01", "Main Steady Med", "Analgesics", "Strips", 20, 5)
    med_other = add_medicine(db_session, "OTH-01", "Other Store Med", "Analgesics", "Strips", 20, 5)

    add_batch(
        session=db_session,
        medicine_id=med_main.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="M-B1",
        purchase_date=today - timedelta(days=100),
        expiry_date=today + timedelta(days=400),
        quantity_received=2000,
        unit_cost=10.0,
    )
    add_batch(
        session=db_session,
        medicine_id=med_other.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="O-B1",
        purchase_date=today - timedelta(days=100),
        expiry_date=today + timedelta(days=400),
        quantity_received=2000,
        unit_cost=10.0,
    )

    rng = np.random.default_rng(7)
    # 70 days history:
    # - Day offset 30 has NO sales for ANY medicine -> reporting gap (must NOT become 0)
    # - Day offset 40 has sale ONLY for med_other -> store active, med_main genuinely sold 0
    for off in range(70, 0, -1):
        d = today - timedelta(days=off)
        if off == 30:
            continue
        if off == 40:
            record_sale(
                db_session,
                d,
                [{"medicine_id": med_other.medicine_id, "quantity": 2, "selling_price": 15.0}],
                invoice_number=f"INV-OTH-{off}",
            )
            continue
        qty = int(5 + (off % 7 == 0) * 2 + rng.integers(0, 3))
        record_sale(
            db_session,
            d,
            [
                {"medicine_id": med_main.medicine_id, "quantity": qty, "selling_price": 18.0},
                {"medicine_id": med_other.medicine_id, "quantity": 2, "selling_price": 15.0},
            ],
            invoice_number=f"INV-MAIN-{off}",
        )

    hist_df, summary = build_daily_demand_series(db_session, med_main.medicine_id, as_of_date=today)
    assert summary["reporting_gap_days"] == 1
    gap_row = hist_df[hist_df["date"] == (today - timedelta(days=30))].iloc[0]
    assert gap_row["is_reporting_gap"]
    assert np.isnan(gap_row["observed_quantity"])

    zero_active_row = hist_df[hist_df["date"] == (today - timedelta(days=40))].iloc[0]
    assert not zero_active_row["is_reporting_gap"]
    assert zero_active_row["observed_quantity"] == 0.0

    fc = generate_medicine_forecast(db_session, med_main.medicine_id, horizon_days=14, as_of_date=today)
    assert fc.data_sufficiency == "Sufficient Data"
    assert fc.mae is not None and fc.mae >= 0.0
    assert fc.rmse is not None and fc.rmse >= 0.0
    assert len(fc.forecast_df) == 14
    assert (fc.forecast_df["forecast_demand"] >= 0.0).all()
    # Test comparison dates must be strictly chronologically after training dates
    assert len(fc.test_comparison_df) >= 7
    assert fc.test_comparison_df["date"].max() < fc.forecast_df["date"].min()
    # All 3 models should be evaluated since training span >= 30 days
    assert all(m.eligible for m in fc.model_comparisons)
