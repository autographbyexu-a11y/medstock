# Demand Forecasting & Chronological Evaluation Workflow

Exact logic implemented inside `services/forecasting_service.py` (`build_daily_demand_series()` and `generate_medicine_forecast()`).

```mermaid
flowchart TD
    IN(["Input: medicine_id, horizon_days (7/14/30), as_of_date"]) --> AGG["Query Store Active Sale Dates & Medicine Daily Quantities"]
    AGG --> SPAN["Iterate Calendar Days from first_sale_date to last_obs_date"]
    SPAN --> CHECKDAY{"Sale occurred on day d?"}
    CHECKDAY -->|"Med sold qty > 0"| OBS["observed_quantity = qty (Observed Sale)"]
    CHECKDAY -->|"Other meds sold, med = 0"| ZERO["observed_quantity = 0.0 (Zero Sale - Store Active)"]
    CHECKDAY -->|"No sales store-wide"| GAP["observed_quantity = NaN (Reporting Gap)"]
    OBS --> IMP["Interpolate internal gaps for continuous models"]
    ZERO --> IMP
    GAP --> IMP

    IMP --> GATE{"Sufficiency Gate: observed_days >= 14 AND nonzero_days >= 5?"}
    GATE -->|"No"| FALLBACK["Flag: Insufficient historical data | Use Historical Mean Baseline | MAE = None, RMSE = None"]
    GATE -->|"Yes"| SPLIT["Chronological Split: test_size = min(horizon, max(7, 20% of n)), cap n - 14"]

    SPLIT --> TRAIN["Train Slice: series[:-test_size]"]
    SPLIT --> TEST["Holdout Slice: series[-test_size:]"]

    TRAIN --> M1["Model 1: Moving Average (7-Day Baseline)"]
    TRAIN --> M2["Model 2: Statsmodels Exponential Smoothing (HW Damped Additive or SES)"]
    TRAIN --> CHECK3{"len(train) >= 30 and std(train) > 1e-6?"}
    CHECK3 -->|"Yes"| M3["Model 3: Ridge Regression (7 Lag & Cyclical Weekday Features, Recursive Predict)"]
    CHECK3 -->|"No"| M3SKIP["Mark Ridge Ineligible"]

    M1 --> EVAL["Compute Out-of-Sample MAE & RMSE vs test Slice"]
    M2 --> EVAL
    M3 --> EVAL

    EVAL --> PICK["Select Model with Lowest RMSE (Tie-break: Lowest MAE)"]
    PICK --> REFIT["Refit Winning Model on Full Series -> Generate horizon_days Forecast"]
    REFIT --> CI["Compute 95% Prediction Band using max(resid_sigma, 0.85 * RMSE) * sqrt(step), Clipped >= 0"]
    CI --> OUT(["Return ForecastResult (Tables, Metrics, Limitations, Uncertainty)"])
    FALLBACK --> OUT
```
