"""Medicine-wise demand forecasting engine with chronological evaluation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from statsmodels.tsa.holtwinters import ExponentialSmoothing, SimpleExpSmoothing

from models.database_models import Medicine, Sale, SaleItem
from services.exceptions import NotFoundError, ValidationError


@dataclass
class ModelEvaluation:
    """Out-of-sample chronological validation metrics for one candidate model."""

    model_name: str
    mae: Optional[float]
    rmse: Optional[float]
    eligible: bool
    notes: str
    test_predictions: Optional[pd.Series] = None


@dataclass
class ForecastResult:
    """Complete medicine-wise demand forecast, evaluation comparison, and uncertainty metadata."""

    medicine_id: int
    medicine_code: str
    medicine_name: str
    category: str
    unit: str
    horizon_days: int
    as_of_date: date
    data_sufficiency: str
    selected_model: str
    model_limitations: str
    uncertainty_explanation: str
    mae: Optional[float]
    rmse: Optional[float]
    avg_forecast_daily_demand: float
    total_forecast_demand: float
    historical_df: pd.DataFrame
    forecast_df: pd.DataFrame
    test_comparison_df: pd.DataFrame
    model_comparisons: List[ModelEvaluation] = field(default_factory=list)
    data_summary: Dict[str, Any] = field(default_factory=dict)


def build_daily_demand_series(
    session: Session,
    medicine_id: int,
    as_of_date: Optional[date] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Aggregate historical sales into a daily series while separating zero-sales from reporting gaps.

    Missing store-wide activity days (when zero sales occurred for ANY medicine) are marked as
    reporting gaps (`NaN` in `observed_quantity`) rather than blindly treated as zero demand.
    """
    ref_date = as_of_date or date.today()
    medicine = session.get(Medicine, medicine_id)
    if medicine is None:
        raise NotFoundError(f"Medicine ID {medicine_id} does not exist.")

    # Store-wide active sale dates up to ref_date
    store_dates_raw = session.scalars(
        select(Sale.sale_date).where(Sale.sale_date <= ref_date).distinct()
    ).all()
    store_active_dates = set(store_dates_raw)

    # Medicine-specific daily sales totals
    med_sales_rows = session.execute(
        select(Sale.sale_date, func.sum(SaleItem.quantity_sold))
        .join(SaleItem, Sale.sale_id == SaleItem.sale_id)
        .where(SaleItem.medicine_id == medicine_id, Sale.sale_date <= ref_date)
        .group_by(Sale.sale_date)
        .order_by(Sale.sale_date.asc())
    ).all()

    if not med_sales_rows:
        empty_df = pd.DataFrame(
            columns=[
                "date",
                "observed_quantity",
                "imputed_quantity",
                "day_status",
                "is_reporting_gap",
            ]
        )
        return empty_df, {
            "total_calendar_days": 0,
            "observed_days": 0,
            "nonzero_sale_days": 0,
            "reporting_gap_days": 0,
            "first_sale_date": None,
            "last_sale_date": None,
        }

    sales_map: Dict[date, float] = {d: float(qty) for d, qty in med_sales_rows}
    first_sale_date = min(sales_map.keys())
    max_store_date = max(store_active_dates) if store_active_dates else max(sales_map.keys())
    last_obs_date = min(ref_date, max_store_date)

    records = []
    cur = first_sale_date
    while cur <= last_obs_date:
        if cur in sales_map:
            obs_qty: Optional[float] = sales_map[cur]
            status = "Observed Sale"
            is_gap = False
        elif cur in store_active_dates:
            obs_qty = 0.0
            status = "Zero Sale (Store Active)"
            is_gap = False
        else:
            # No store sales on this date -> reporting gap / closed clinic day, not assumed zero
            obs_qty = np.nan
            status = "Reporting Gap (No Store Activity)"
            is_gap = True

        records.append(
            {
                "date": cur,
                "observed_quantity": obs_qty,
                "day_status": status,
                "is_reporting_gap": is_gap,
            }
        )
        cur += timedelta(days=1)

    df = pd.DataFrame(records)
    # Build continuous series for time-series algorithms by interpolating internal reporting gaps only
    series = pd.Series(df["observed_quantity"].to_numpy(dtype=float))
    if series.isna().all():
        imputed = pd.Series(np.zeros(len(series), dtype=float))
    else:
        imputed = series.interpolate(method="linear").bfill().ffill()
    df["imputed_quantity"] = np.clip(imputed.to_numpy(dtype=float), 0.0, None)

    summary = {
        "total_calendar_days": int(len(df)),
        "observed_days": int((~df["is_reporting_gap"]).sum()),
        "nonzero_sale_days": int((df["observed_quantity"].fillna(0.0) > 0).sum()),
        "reporting_gap_days": int(df["is_reporting_gap"].sum()),
        "first_sale_date": first_sale_date,
        "last_sale_date": max(sales_map.keys()),
        "last_observed_date": last_obs_date,
    }
    return df, summary


def _forecast_moving_average(
    train: np.ndarray, steps: int, window: int = 7
) -> Tuple[np.ndarray, float]:
    w = min(window, len(train))
    tail = train[-w:]
    level = float(np.mean(tail))
    preds = np.full(steps, max(0.0, level), dtype=float)
    # In-sample 1-step rolling residual standard deviation for uncertainty bounds
    if len(train) >= w + 2:
        rolling = pd.Series(train).rolling(w).mean().shift(1).dropna()
        actual = pd.Series(train).iloc[rolling.index]
        resid_std = float(np.std(actual.to_numpy() - rolling.to_numpy(), ddof=1))
    else:
        resid_std = float(np.std(train, ddof=1)) if len(train) > 1 else max(0.5, level * 0.25)
    return preds, max(0.1, resid_std)


def _forecast_exponential_smoothing(
    train: np.ndarray, steps: int
) -> Tuple[np.ndarray, float, str]:
    """Fit Statsmodels Exponential Smoothing (Holt-Winters additive or SimpleExpSmoothing)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if len(train) >= 35 and np.std(train) > 1e-6:
            try:
                hw = ExponentialSmoothing(
                    train,
                    trend="add",
                    damped_trend=True,
                    seasonal="add",
                    seasonal_periods=7,
                    initialization_method="estimated",
                ).fit(optimized=True)
                preds = np.clip(np.asarray(hw.forecast(steps), dtype=float), 0.0, None)
                resid_std = float(np.std(hw.resid, ddof=1)) if len(hw.resid) > 2 else float(np.std(train))
                return preds, max(0.1, resid_std), "Holt-Winters Damped Additive (7-day Seasonal)"
            except Exception:
                pass

        ses = SimpleExpSmoothing(train, initialization_method="estimated").fit(optimized=True)
        preds = np.clip(np.asarray(ses.forecast(steps), dtype=float), 0.0, None)
        resid_std = float(np.std(ses.resid, ddof=1)) if len(ses.resid) > 2 else float(np.std(train))
        return preds, max(0.1, resid_std), "Simple Exponential Smoothing (Statsmodels)"


def _build_lag_features_row(history: List[float], target_date: date, start_date: date) -> List[float]:
    idx = (target_date - start_date).days
    dow = target_date.weekday()
    sin_dow = float(np.sin(2.0 * np.pi * dow / 7.0))
    cos_dow = float(np.cos(2.0 * np.pi * dow / 7.0))
    lag_1 = float(history[-1])
    lag_7 = float(history[-7]) if len(history) >= 7 else float(np.mean(history))
    roll_7 = float(np.mean(history[-7:]))
    roll_14 = float(np.mean(history[-14:]))
    return [float(idx), sin_dow, cos_dow, lag_1, lag_7, roll_7, roll_14]


def _forecast_ridge_lag_model(
    train: np.ndarray,
    train_dates: List[date],
    steps: int,
) -> Tuple[np.ndarray, float]:
    """Fit Scikit-learn Ridge regression with calendar + lag features using recursive multi-step prediction."""
    min_lookback = 14
    start_date = train_dates[0]
    X_rows: List[List[float]] = []
    y_rows: List[float] = []

    hist_list = list(map(float, train))
    for i in range(min_lookback, len(train)):
        X_rows.append(_build_lag_features_row(hist_list[:i], train_dates[i], start_date))
        y_rows.append(float(train[i]))

    X = np.asarray(X_rows, dtype=float)
    y = np.asarray(y_rows, dtype=float)
    model = Ridge(alpha=5.0)
    model.fit(X, y)

    fitted = model.predict(X)
    resid_std = float(np.std(y - fitted, ddof=1)) if len(y) > 2 else float(np.std(train))

    # Recursive multi-step prediction (zero leakage)
    roll_hist = list(hist_list)
    last_date = train_dates[-1]
    preds: List[float] = []
    for step in range(1, steps + 1):
        fut_date = last_date + timedelta(days=step)
        feat = np.asarray([_build_lag_features_row(roll_hist, fut_date, start_date)], dtype=float)
        pred = float(max(0.0, model.predict(feat)[0]))
        preds.append(pred)
        roll_hist.append(pred)

    return np.asarray(preds, dtype=float), max(0.1, resid_std)


def generate_medicine_forecast(
    session: Session,
    medicine_id: int,
    horizon_days: int = 14,
    as_of_date: Optional[date] = None,
) -> ForecastResult:
    """Run chronological model comparison and produce a forward daily demand forecast."""
    if horizon_days <= 0 or horizon_days > 90:
        raise ValidationError("Forecast horizon must be between 1 and 90 days.")

    ref_date = as_of_date or date.today()
    medicine = session.get(Medicine, medicine_id)
    if medicine is None:
        raise NotFoundError(f"Medicine ID {medicine_id} does not exist.")

    hist_df, summary = build_daily_demand_series(session, medicine_id, as_of_date=ref_date)

    # Check data sufficiency
    observed_days = summary["observed_days"]
    nonzero_days = summary["nonzero_sale_days"]

    if hist_df.empty or observed_days < 14 or nonzero_days < 5:
        valid_obs = (
            hist_df["observed_quantity"].dropna().to_numpy(dtype=float)
            if not hist_df.empty
            else np.array([], dtype=float)
        )
        mean_level = float(np.mean(valid_obs)) if len(valid_obs) > 0 else 0.0
        std_level = float(np.std(valid_obs, ddof=1)) if len(valid_obs) > 1 else max(0.5, mean_level * 0.3)

        future_dates = [ref_date + timedelta(days=i) for i in range(1, horizon_days + 1)]
        horizon_scale = np.sqrt(np.arange(1, horizon_days + 1, dtype=float))
        f_vals = np.full(horizon_days, round(max(0.0, mean_level), 2))
        lower_95 = np.clip(f_vals - 1.96 * std_level * horizon_scale, 0.0, None)
        upper_95 = f_vals + 1.96 * std_level * horizon_scale

        forecast_df = pd.DataFrame(
            {
                "date": future_dates,
                "forecast_demand": np.round(f_vals, 2),
                "lower_95": np.round(lower_95, 2),
                "upper_95": np.round(upper_95, 2),
            }
        )

        return ForecastResult(
            medicine_id=medicine.medicine_id,
            medicine_code=medicine.medicine_code,
            medicine_name=medicine.medicine_name,
            category=medicine.category,
            unit=medicine.unit,
            horizon_days=horizon_days,
            as_of_date=ref_date,
            data_sufficiency="Insufficient historical data",
            selected_model="Historical Mean Baseline (Insufficient History Fallback)",
            model_limitations=(
                f"Only {observed_days} observed day(s) and {nonzero_days} non-zero sale day(s) "
                "available (minimum 14 observed days and 5 active sale days required for model selection). "
                "No validation MAE/RMSE is reported to avoid manufactured accuracy."
            ),
            uncertainty_explanation=(
                "Wide approximate intervals derived from available sample dispersion; "
                "collect more historical sales before relying on predictive trends."
            ),
            mae=None,
            rmse=None,
            avg_forecast_daily_demand=round(float(np.mean(f_vals)), 2),
            total_forecast_demand=round(float(np.sum(f_vals)), 2),
            historical_df=hist_df,
            forecast_df=forecast_df,
            test_comparison_df=pd.DataFrame(columns=["date", "actual"]),
            model_comparisons=[
                ModelEvaluation(
                    model_name="Historical Mean Baseline",
                    mae=None,
                    rmse=None,
                    eligible=True,
                    notes="Fallback baseline used due to insufficient history.",
                )
            ],
            data_summary=summary,
        )

    series_vals = hist_df["imputed_quantity"].to_numpy(dtype=float)
    series_dates = list(hist_df["date"])
    n = len(series_vals)

    # Strict chronological train/test separation (no random shuffling)
    if n >= 21:
        test_size = min(horizon_days, max(7, int(round(0.2 * n))))
        test_size = min(test_size, n - 14)
    else:
        test_size = max(3, n - 12)

    train_vals = series_vals[:-test_size]
    train_dates = series_dates[:-test_size]
    test_vals = series_vals[-test_size:]
    test_dates = series_dates[-test_size:]

    evaluations: List[ModelEvaluation] = []
    test_comp = pd.DataFrame({"date": test_dates, "actual": np.round(test_vals, 2)})

    # 1. Moving Average Baseline
    ma_test_preds, _ = _forecast_moving_average(train_vals, test_size, window=7)
    ma_mae = float(mean_absolute_error(test_vals, ma_test_preds))
    ma_rmse = float(root_mean_squared_error(test_vals, ma_test_preds))
    test_comp["Moving Average (7D)"] = np.round(ma_test_preds, 2)
    evaluations.append(
        ModelEvaluation(
            model_name="Moving Average Baseline (7-Day)",
            mae=round(ma_mae, 3),
            rmse=round(ma_rmse, 3),
            eligible=True,
            notes="Simple rolling 7-day average baseline.",
            test_predictions=pd.Series(ma_test_preds),
        )
    )

    # 2. Statsmodels Exponential Smoothing
    es_variant = "Simple Exponential Smoothing (Statsmodels)"
    try:
        es_test_preds, _, es_variant = _forecast_exponential_smoothing(train_vals, test_size)
        es_mae = float(mean_absolute_error(test_vals, es_test_preds))
        es_rmse = float(root_mean_squared_error(test_vals, es_test_preds))
        test_comp["Exponential Smoothing"] = np.round(es_test_preds, 2)
        evaluations.append(
            ModelEvaluation(
                model_name=f"Exponential Smoothing ({es_variant})",
                mae=round(es_mae, 3),
                rmse=round(es_rmse, 3),
                eligible=True,
                notes="Statsmodels state-space smoothing trained chronologically.",
                test_predictions=pd.Series(es_test_preds),
            )
        )
    except Exception as exc:
        evaluations.append(
            ModelEvaluation(
                model_name="Exponential Smoothing (Statsmodels)",
                mae=None,
                rmse=None,
                eligible=False,
                notes=f"Not converged on training split: {exc}",
            )
        )

    # 3. Ridge Lag & Calendar Model (only when training span supports >= 30 days & variance)
    if len(train_vals) >= 30 and float(np.std(train_vals)) > 1e-6:
        try:
            ml_test_preds, _ = _forecast_ridge_lag_model(train_vals, train_dates, test_size)
            ml_mae = float(mean_absolute_error(test_vals, ml_test_preds))
            ml_rmse = float(root_mean_squared_error(test_vals, ml_test_preds))
            test_comp["Ridge Lag & Calendar"] = np.round(ml_test_preds, 2)
            evaluations.append(
                ModelEvaluation(
                    model_name="Ridge Regression (Lag & Calendar Features)",
                    mae=round(ml_mae, 3),
                    rmse=round(ml_rmse, 3),
                    eligible=True,
                    notes="Scikit-learn Ridge with recursive lag-1/lag-7/rolling & day-of-week features.",
                    test_predictions=pd.Series(ml_test_preds),
                )
            )
        except Exception as exc:
            evaluations.append(
                ModelEvaluation(
                    model_name="Ridge Regression (Lag & Calendar Features)",
                    mae=None,
                    rmse=None,
                    eligible=False,
                    notes=f"Model ineligible: {exc}",
                )
            )
    else:
        evaluations.append(
            ModelEvaluation(
                model_name="Ridge Regression (Lag & Calendar Features)",
                mae=None,
                rmse=None,
                eligible=False,
                notes="Requires at least 30 chronological training days with demand variance.",
            )
        )

    # Choose best eligible model by lowest out-of-sample RMSE (tie-break by MAE)
    eligible_evals = [e for e in evaluations if e.eligible and e.rmse is not None and e.mae is not None]
    best_eval = min(eligible_evals, key=lambda e: (e.rmse, e.mae))  # type: ignore[arg-type]

    # Refit winning model on the full series to generate forward forecast
    if best_eval.model_name.startswith("Moving Average"):
        future_preds, sigma = _forecast_moving_average(series_vals, horizon_days, window=7)
        limitations = (
            "Moving Average reacts slowly to sudden demand shifts or seasonal spikes and "
            "produces a flat forward projection."
        )
    elif best_eval.model_name.startswith("Exponential Smoothing"):
        future_preds, sigma, es_variant = _forecast_exponential_smoothing(series_vals, horizon_days)
        limitations = (
            f"{es_variant} captures level and recent dynamics, but does not incorporate "
            "external drivers such as seasonal outbreaks, price promotions, or supplier stockouts."
        )
    else:
        future_preds, sigma = _forecast_ridge_lag_model(series_vals, series_dates, horizon_days)
        limitations = (
            "Ridge Lag & Calendar regression assumes historical day-of-week patterns remain "
            "stationary; recursive multi-step errors can accumulate over longer horizons."
        )

    # Combine model residual sigma with out-of-sample RMSE so intervals reflect true holdout uncertainty
    interval_sigma = max(sigma, float(best_eval.rmse or 0.0) * 0.85, 0.1)
    horizon_steps = np.sqrt(np.arange(1, horizon_days + 1, dtype=float))
    # Dampened growth factor for multi-step interval width
    scale = 1.0 + 0.18 * (horizon_steps - 1.0)
    margin_95 = 1.96 * interval_sigma * scale

    future_dates = [ref_date + timedelta(days=i) for i in range(1, horizon_days + 1)]
    forecast_df = pd.DataFrame(
        {
            "date": future_dates,
            "forecast_demand": np.round(np.clip(future_preds, 0.0, None), 2),
            "lower_95": np.round(np.clip(future_preds - margin_95, 0.0, None), 2),
            "upper_95": np.round(np.clip(future_preds + margin_95, 0.0, None), 2),
        }
    )

    uncertainty_explanation = (
        f"95% prediction band computed from model residual & chronological test error "
        f"(holdout RMSE={best_eval.rmse:.2f}, MAE={best_eval.mae:.2f}), widening across "
        f"the {horizon_days}-day horizon and clipped at 0 because demand cannot be negative."
    )

    return ForecastResult(
        medicine_id=medicine.medicine_id,
        medicine_code=medicine.medicine_code,
        medicine_name=medicine.medicine_name,
        category=medicine.category,
        unit=medicine.unit,
        horizon_days=horizon_days,
        as_of_date=ref_date,
        data_sufficiency="Sufficient Data",
        selected_model=best_eval.model_name,
        model_limitations=limitations,
        uncertainty_explanation=uncertainty_explanation,
        mae=best_eval.mae,
        rmse=best_eval.rmse,
        avg_forecast_daily_demand=round(float(forecast_df["forecast_demand"].mean()), 2),
        total_forecast_demand=round(float(forecast_df["forecast_demand"].sum()), 2),
        historical_df=hist_df,
        forecast_df=forecast_df,
        test_comparison_df=test_comp,
        model_comparisons=evaluations,
        data_summary=summary,
    )


def forecast_all_medicines_summary(
    session: Session,
    horizon_days: int = 14,
    as_of_date: Optional[date] = None,
) -> Tuple[pd.DataFrame, Dict[int, ForecastResult]]:
    """Generate forecasts for every medicine in catalog and return summary table + detailed dict."""
    ref_date = as_of_date or date.today()
    meds = session.scalars(select(Medicine).order_by(Medicine.medicine_name.asc())).all()
    rows = []
    details: Dict[int, ForecastResult] = {}

    for med in meds:
        res = generate_medicine_forecast(
            session=session,
            medicine_id=med.medicine_id,
            horizon_days=horizon_days,
            as_of_date=ref_date,
        )
        details[med.medicine_id] = res
        rows.append(
            {
                "medicine_id": res.medicine_id,
                "medicine_code": res.medicine_code,
                "medicine_name": res.medicine_name,
                "category": res.category,
                "unit": res.unit,
                "data_sufficiency": res.data_sufficiency,
                "observed_days": res.data_summary.get("observed_days", 0),
                "reporting_gap_days": res.data_summary.get("reporting_gap_days", 0),
                "selected_model": res.selected_model,
                "mae": res.mae,
                "rmse": res.rmse,
                "horizon_days": res.horizon_days,
                "avg_forecast_daily_demand": res.avg_forecast_daily_demand,
                "total_forecast_demand": res.total_forecast_demand,
            }
        )

    summary_df = pd.DataFrame(
        rows,
        columns=[
            "medicine_id",
            "medicine_code",
            "medicine_name",
            "category",
            "unit",
            "data_sufficiency",
            "observed_days",
            "reporting_gap_days",
            "selected_model",
            "mae",
            "rmse",
            "horizon_days",
            "avg_forecast_daily_demand",
            "total_forecast_demand",
        ],
    )
    return summary_df, details
