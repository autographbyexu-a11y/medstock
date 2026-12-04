"""Unit tests for FEFO batch-level expiry-risk simulation."""

from __future__ import annotations

from datetime import date, timedelta

from config import ExpiryThresholds
from services.expiry_service import evaluate_batch_expiry_risk
from services.forecasting_service import ForecastResult
from services.inventory_service import add_batch


def test_fefo_expiry_simulation_prevents_double_counting(sample_catalog):
    session = sample_catalog["session"]
    med = sample_catalog["medicine"]
    sup = sample_catalog["supplier"]
    today = sample_catalog["today"]

    # Batch 1 expires in 10 days (40 units); Batch 2 expires in 20 days (80 units);
    # Batch 3 expires in 45 days (140 units)
    # With daily demand = 5 units/day:
    # - Days 0..7 (8 days): consumes all 40 units from Batch 1 -> 0 unsold (Low risk)
    # - Days 8..19 (12 usable days before Batch 2 expires at day 20):
    #   consumes 12 * 5 = 60 units from Batch 2 -> 20 unsold (25% risk, 20d left <= 30d -> High risk)
    # - Days 20..44 (25 usable days before Batch 3 expires at day 45):
    #   consumes 25 * 5 = 125 units from Batch 3 -> 15 unsold (~10.7%... let's use 160 -> 35 unsold = 21.9% -> Medium!)
    # Note: If demand were naively applied independently, Batch 2 would consume 20*5=100 -> 0 unsold!
    add_batch(
        session=session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="FEFO-1",
        purchase_date=today - timedelta(days=30),
        expiry_date=today + timedelta(days=10),
        quantity_received=40,
        unit_cost=10.0,
    )
    add_batch(
        session=session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="FEFO-2",
        purchase_date=today - timedelta(days=20),
        expiry_date=today + timedelta(days=20),
        quantity_received=80,
        unit_cost=10.0,
    )
    add_batch(
        session=session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="FEFO-3",
        purchase_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=45),
        quantity_received=160,
        unit_cost=10.0,
    )

    import pandas as pd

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
            avg_forecast_daily_demand=5.0,
            total_forecast_demand=150.0,
            historical_df=pd.DataFrame(),
            forecast_df=pd.DataFrame(
                {
                    "date": [today + timedelta(days=i) for i in range(1, 31)],
                    "forecast_demand": [5.0] * 30,
                    "lower_95": [4.0] * 30,
                    "upper_95": [6.0] * 30,
                }
            ),
            test_comparison_df=pd.DataFrame(),
        )
    }

    risk_df = evaluate_batch_expiry_risk(
        session=session,
        as_of_date=today,
        thresholds=ExpiryThresholds(),
        forecast_cache=mock_fc,
    )

    r1 = risk_df[risk_df["batch_number"] == "FEFO-1"].iloc[0]
    r2 = risk_df[risk_df["batch_number"] == "FEFO-2"].iloc[0]
    r3 = risk_df[risk_df["batch_number"] == "FEFO-3"].iloc[0]

    assert r1["projected_consumed_before_expiry"] == 40.0
    assert r1["estimated_unsold_quantity"] == 0.0
    assert r1["expiry_risk_pct"] == 0.0
    assert r1["risk_classification"] == "Low"

    assert r2["projected_consumed_before_expiry"] == 60.0
    assert r2["estimated_unsold_quantity"] == 20.0
    assert r2["expiry_risk_pct"] == 25.0
    assert r2["risk_classification"] == "High"  # 25% unsold within 30-day high-risk window

    assert r3["projected_consumed_before_expiry"] == 125.0
    assert r3["estimated_unsold_quantity"] == 35.0
    assert r3["expiry_risk_pct"] == 21.9
    assert r3["risk_classification"] == "Medium"


def test_expired_batch_and_policy_buffer_handling(sample_catalog):
    session = sample_catalog["session"]
    med = sample_catalog["medicine"]
    sup = sample_catalog["supplier"]
    today = sample_catalog["today"]

    add_batch(
        session=session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="ALREADY-EXP",
        purchase_date=today - timedelta(days=200),
        expiry_date=today - timedelta(days=1),
        quantity_received=25,
        unit_cost=15.0,
    )
    add_batch(
        session=session,
        medicine_id=med.medicine_id,
        supplier_id=sup.supplier_id,
        batch_number="BUFFER-CUTOFF",
        purchase_date=today - timedelta(days=50),
        expiry_date=today + timedelta(days=5),
        quantity_received=30,
        unit_cost=15.0,
    )

    import pandas as pd

    mock_fc = {
        med.medicine_id: ForecastResult(
            medicine_id=med.medicine_id,
            medicine_code=med.medicine_code,
            medicine_name=med.medicine_name,
            category=med.category,
            unit=med.unit,
            horizon_days=14,
            as_of_date=today,
            data_sufficiency="Sufficient Data",
            selected_model="Mock",
            model_limitations="",
            uncertainty_explanation="",
            mae=0.0,
            rmse=0.0,
            avg_forecast_daily_demand=10.0,
            total_forecast_demand=140.0,
            historical_df=pd.DataFrame(),
            forecast_df=pd.DataFrame(),
            test_comparison_df=pd.DataFrame(),
        )
    }

    # With 7-day policy buffer, a batch expiring in 5 days has 0 usable days -> 100% High Risk
    thresholds = ExpiryThresholds(policy_buffer_days=7)
    risk_df = evaluate_batch_expiry_risk(
        session=session,
        as_of_date=today,
        thresholds=thresholds,
        forecast_cache=mock_fc,
    )

    r_exp = risk_df[risk_df["batch_number"] == "ALREADY-EXP"].iloc[0]
    r_buf = risk_df[risk_df["batch_number"] == "BUFFER-CUTOFF"].iloc[0]

    assert r_exp["risk_classification"] == "Expired"
    assert r_exp["expiry_risk_pct"] == 100.0
    assert r_exp["estimated_unsold_quantity"] == 25.0

    assert r_buf["risk_classification"] == "High"
    assert r_buf["estimated_unsold_quantity"] == 30.0
