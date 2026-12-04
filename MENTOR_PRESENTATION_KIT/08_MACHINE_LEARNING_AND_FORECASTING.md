# 08. Machine Learning & Demand Forecasting (Zero to Hero)

This guide breaks down the entire demand forecasting engine inside [services/forecasting_service.py](../services/forecasting_service.py) (569 lines) and [notebooks/04_demand_forecasting.ipynb](../notebooks/04_demand_forecasting.ipynb). It covers every mathematical formula, data-engineering safeguard, and real verified evaluation outcome.

See the complete pipeline flowchart in [diagrams/forecasting_workflow.md](./diagrams/forecasting_workflow.md).

---

## 1. Fundamental Concepts First

### What Is Time-Series Data & Demand Forecasting?
- **Time-series data** is a sequence of observations indexed strictly in chronological order: $(y_1, y_2, \dots, y_T)$, where today's demand $y_t$ depends on yesterday's momentum ($y_{t-1}$), last week's pattern ($y_{t-7}$), and day of week. Unlike shuffling student exam scores, **order cannot be randomized**.
- **Why Pharmacies Need Forecasting:** Buying relies on expected sales *over upcoming days* (especially during the supplier delivery lead time and before slow-moving batches expire). Simple "average over all time" misses upward growth (`MED-005`) or weekday spikes (`MED-006`).

### Missing Store Days vs. True Zero Sales (`build_daily_demand_series()`, lines 60–159)
Suppose *Hydrocortisone Cream* (`MED-012`) had zero invoice lines on two consecutive days:
- **Case A — Store Active, Zero Sold:** Other medicines were invoiced that day (`cur in store_active_dates`), meaning the pharmacy was open and *nobody bought Hydrocortisone* -> `observed_quantity = 0.0` (`"Zero Sale (Store Active)"`).
- **Case B — Store Closed / Reporting Gap:** **No medicine at all** had any invoice that date (`cur not in store_active_dates`, e.g., closed holiday or missing POS sync; our synthetic generator models 4 store-closed gap offsets `{35, 78, 121, 156}` in `demo_data_service.py`). Treating a closed store day as `0` sales artificially drags demand down!
- **How MedStock Fixes It:** Marks closed days as `np.nan` (`is_reporting_gap = True`) in `observed_quantity`, and builds `imputed_quantity` via linear interpolation `.interpolate(method="linear").bfill().ffill()` clipped `>= 0` before fitting algorithms. On Page 4 charts, gaps render cleanly with open amber diamonds (`"Reporting Gap (Interpolated for Model)"`) while observed series sets `connectgaps=False`!

### Insufficient Historical Data Fallback (lines 275–338)
Can you fit a 7-day seasonal Holt-Winters model or Ridge lag model with only 6 days of data? **No!** It would crash or hallucinate accuracy.
- **Gate Rule:** A medicine must have **`observed_days >= 14` AND `nonzero_sale_days >= 5`**.
- If below threshold (such as **`MED-015 Calcium + D3 Tablets`** with only `6` active days), MedStock:
  1. Labels `data_sufficiency = "Insufficient historical data"`.
  2. Falls back to `Historical Mean Baseline` (`2.67 units/day` for `MED-015`).
  3. Sets **`mae = None` and `rmse = None`** (`N/A` in UI) — strictly refusing to manufacture fake backtest error scores!

---

## 2. Chronological Splitting & Data Leakage Prevention

Look at lines 344–354 of `services/forecasting_service.py`:
```python
if n >= 21:
    test_size = min(horizon_days, max(7, int(round(0.2 * n))))
    test_size = min(test_size, n - 14)
else:
    test_size = max(3, n - 12)

train_vals = series_vals[:-test_size]
test_vals = series_vals[-test_size:]
```
- **Example for 180-day series with `horizon_days = 14`:** `round(0.2 * 180) = 36`, `min(14, 36) = 14` -> **First `166` days = Training, Last `14` days = Chronological Holdout Test.**
- **What is Data Leakage?** Using future information while training or testing a model (for example, calling random `train_test_split(shuffle=True)` so Tuesday `Day 150` trains on Wednesday `Day 151`, or letting a lag feature peek ahead during multi-step evaluation). Chronological slicing ensures `max(train_dates) < min(test_dates) < min(forecast_dates)`.
- **Why Compare Multiple Models?** Because no single algorithm wins across every demand curve! A steady chronic drug (`Metformin`) fits a Moving Average; a weekly cyclical OTC item (`Cetirizine`) or growing antibiotic (`Azithromycin`) rewards lag/calendar features or Exponential Smoothing.

---

## 3. Deep Dive: All 3 Implemented Forecasting Models

### Model 1: Moving Average Baseline (7-Day)

1. **Basic Concept:** Predicts future daily demand as a flat line equal to the arithmetic mean of the most recent $w = 7$ training days.
2. **Mathematical Formula:**
   $$\hat{y}_{T+h} = \frac{1}{w}\sum_{i=T-w+1}^{T} y_i, \qquad w = \min(7,\; |y_{\text{train}}|), \quad h \ge 1$$
3. **Python Location:** `_forecast_moving_average(train, steps, window=7)` in [services/forecasting_service.py](../services/forecasting_service.py#L162-L176).
4. **Input Data:** 1D NumPy array `train` of continuous `imputed_quantity` values + integer `steps`.
5. **Output:** `(preds, resid_std)` — constant forecast array clipped `>= 0` and 1-step rolling residual standard deviation.
6. **Advantages:** Simple, fast, zero tuning instability, resilient to noisy daily demand, great benchmark baseline.
7. **Limitations:** Flat forward curve cannot extrapolate trends or day-of-week peaks; slow to react to sharp demand regime shifts.
8. **Why Relevant to MedStock:** Actually **wins holdout RMSE on 4 steady/noisy SKUs** (`MED-003 Metformin`, `MED-004 Amlodipine`, `MED-009 Vitamin C`, `MED-011 Salbutamol`). Proves we don't force complex ML when a simpler statistical baseline generalizes better!

---

### Model 2: Exponential Smoothing (Holt-Winters / Simple Exponential Smoothing)

1. **Basic Concept:** Assigns exponentially decaying weights to older observations so recent sales matter most. When sufficient data exists (`len(train) >= 35` and `std > 1e-6`), MedStock uses **Holt-Winters Damped Additive Trend + Weekly Seasonality (`period = 7`)**; on shorter/low-variance series, it gracefully falls back to **Simple Exponential Smoothing (SES)**.
2. **Mathematical Formulas:**
   - *Simple Exponential Smoothing (level only):*
     $$\ell_t = \alpha y_t + (1 - \alpha)\ell_{t-1}, \qquad \hat{y}_{T+h} = \ell_T$$
   - *Holt-Winters Damped Additive Trend + 7-Day Seasonal (`seasonality period m = 7`):*
     $$\ell_t = \alpha(y_t - s_{t-m}) + (1 - \alpha)(\ell_{t-1} + \phi b_{t-1})$$
     $$b_t = \beta(\ell_t - \ell_{t-1}) + (1 - \beta)\phi b_{t-1}$$
     $$s_t = \gamma(y_t - \ell_{t-1} - \phi b_{t-1}) + (1 - \gamma)s_{t-m}$$
     $$\hat{y}_{T+h} = \ell_T + \left(\sum_{j=1}^{h}\phi^j\right) b_T + s_{T + h - m\lceil h/m \rceil}$$
     where $\alpha,\beta,\gamma \in [0,1]$ are smoothing parameters optimized automatically (`fit(optimized=True)`), and $\phi \in (0,1]$ damps runaway long-term trend extrapolation.
3. **Python Location:** `_forecast_exponential_smoothing(train, steps)` in [services/forecasting_service.py](../services/forecasting_service.py#L179-L204) using `statsmodels.tsa.holtwinters.ExponentialSmoothing` and `SimpleExpSmoothing`.
4. **Input Data:** Training array `train` (`>= 35` days enables full Holt-Winters 7-day seasonal model).
5. **Output:** `(preds, resid_std, variant_label)` clipped `>= 0`.
6. **Advantages:** Captures weekly pharmacy cycles (Monday/Friday peaks vs. Sunday dips) natively without overfitting; damping prevents infinite linear trends.
7. **Limitations:** Univariate only — blind to external price changes, disease outbreaks, or stockout-censored past sales.
8. **Why Relevant to MedStock:** Wins on **4 core SKUs** including our highest-volume drug **`MED-001 Paracetamol 500mg` (`RMSE=1.684`, `MAE=1.304`)**, plus `MED-002`, `MED-007`, and `MED-008`.

---

### Model 3: Ridge Regression with Lag & Calendar Features (`Scikit-learn`)

1. **Basic Concept:** Transforms the univariate time series into a supervised tabular regression dataset where each day $t$ is predicted from 7 engineered lag and cyclical calendar features, regularized with an $L_2$ penalty ($\alpha = 5.0$) to keep weights small and generalize on `~150–180` rows. Uses **recursive multi-step forecasting** at test/inference time so zero future actuals leak in!
2. **Mathematical Formulas:**
   - *Feature Vector $\mathbf{x}_t \in \mathbb{R}^7$ (`_build_lag_features_row()`, lines 207–216):*
     $$\mathbf{x}_t = \Big[\text{idx}_t,\; \sin\!\left(\tfrac{2\pi d_t}{7}\right),\; \cos\!\left(\tfrac{2\pi d_t}{7}\right),\; y_{t-1},\; y_{t-7},\; \bar{y}_{t-1:t-7},\; \bar{y}_{t-1:t-14}\Big]$$
     where $\text{idx}_t = (t - t_0)$ captures linear drift and $\sin/\cos$ encode Monday–Sunday cyclically so Sunday (`6`) smoothly wraps next to Monday (`0`)!
   - *Ridge Optimization Objective (`alpha = 5.0`):*
     $$\min_{\mathbf{w}, b}\; \sum_{t=14}^{T-1}\bigl(y_t - (\mathbf{w}^\top \mathbf{x}_t + b)\bigr)^2 + \lambda \|\mathbf{w}\|_2^2, \qquad \lambda = 5.0$$
3. **Python Location:** `_build_lag_features_row()` + `_forecast_ridge_lag_model()` in [services/forecasting_service.py](../services/forecasting_service.py#L207-L254) using `sklearn.linear_model.Ridge`.
4. **Input Data:** Requires **`len(train_vals) >= 30`** chronological training days with positive variance (`std > 1e-6`), using `min_lookback = 14` days per feature row (`i = 14..N-1`).
5. **Output:** Recursive array `(preds, resid_std)` clipped `>= 0`. When predicting future day $T+2$, `lag_1` is the **predicted** $\hat{y}_{T+1}$ (`roll_hist.append(pred)` — zero leakage!).
6. **Advantages:** Combines linear upward growth (`idx`), weekly cyclicality (`sin/cos` + `lag_7`), and recent momentum (`roll_7`, `roll_14`) in one regularized linear model.
7. **Limitations:** Assumes stationarity; during recursive multi-step prediction, errors at step $h$ propagate slightly into later lags.
8. **Why Relevant to MedStock:** Wins on **6 SKUs**, notably upward-trending `MED-005 Azithromycin` (`RMSE=2.180`), weekly-cyclic `MED-006 Cetirizine` (`RMSE=2.289`), `MED-010`, and slow movers `MED-012` (`RMSE=0.615`), `MED-013`, and `MED-014`.

---

## 4. Evaluation Metrics (`MAE` & `RMSE`), Selection Rule & Prediction Intervals

### Out-of-Sample Error Metrics (computed on chronological test window)
$$\text{MAE} = \frac{1}{k}\sum_{i=1}^{k}|y_i - \hat{y}_i|, \qquad \text{RMSE} = \sqrt{\frac{1}{k}\sum_{i=1}^{k}(y_i - \hat{y}_i)^2}$$
- **MAE (`mean_absolute_error`):** Average units off per day (easy to interpret: *"off by ~1.3 strips/day"*).
- **RMSE (`root_mean_squared_error`):** Squares errors before averaging, **penalizing rare large misses harder** than MAE.
- **Model Selection Rule (line 443):** Picks the eligible model minimizing **`(rmse, mae)`** on the holdout window, then **refits that winning model on 100% of historical series** before forecasting forward!

### Verified Model Evaluation Results (`as_of_date = 2026-12-04`, 14-day Horizon)

| Medicine | Moving Avg (MAE / RMSE) | Exponential Smoothing (MAE / RMSE) | Ridge Lag (MAE / RMSE) | Winner Selected | 14d Forecast Avg/Day |
| :--- | :---: | :---: | :---: | :--- | :---: |
| `MED-001` Paracetamol 500mg | `1.367 / 1.807` | **`1.304 / 1.684`** | `1.449 / 1.832` | **Holt-Winters Exp Smoothing** | `7.45 /d` |
| `MED-005` Azithromycin 500mg | `1.980 / 2.429` | `1.739 / 2.245` | **`1.775 / 2.180`** | **Ridge Regression** | `6.17 /d` |
| `MED-011` Salbutamol Inhaler | **`1.969 / 2.332`** | `2.146 / 2.521` | `2.261 / 2.589` | **Moving Average (7-Day)** | `2.29 /d` |
| `MED-012` Hydrocortisone Cream | `0.673 / 0.756` | `0.614 / 0.676` | **`0.559 / 0.615`** | **Ridge Regression** | `0.44 /d` |
| `MED-013` Povidone Iodine | `0.643 / 0.749` | `0.638 / 0.724` | **`0.634 / 0.710`** | **Ridge Regression** | `0.67 /d` |
| `MED-015` Calcium + D3 *(6d)* | *—* | *—* | *—* | **Insufficient History Fallback** (`MAE/RMSE=N/A`) | `2.67 /d` |

Across all 15 synthetic SKUs: **6 Ridge Regression**, **4 Holt-Winters Exponential Smoothing**, **4 Moving Average (7-Day)**, and **1 Historical Mean Baseline fallback**.

### How Forecast Horizons & 95% Prediction Intervals Work
- **Horizon Selection:** Page 4 lets users choose `7`, `14` (default), or `30` days (API validates `1 <= horizon_days <= 90`). Notice why 14 days works naturally inside dashboards: short-to-medium pharmacy supplier lead times range `4–10` days.
- **95% Uncertainty Interval (lines 466–480):**
  $$\sigma_{\text{interval}} = \max(\sigma_{\text{resid}},\; 0.85 \times \text{RMSE}_{\text{best}},\; 0.1), \qquad \text{scale}(h) = 1.0 + 0.18\bigl(\sqrt{h} - 1\bigr)$$
  $$\text{Margin}_{95}(h) = 1.96 \times \sigma_{\text{interval}} \times \text{scale}(h), \qquad \text{Band} = \bigl[\max(0,\; \hat{y}_{T+h} - \text{Margin}_{95}),\;\; \hat{y}_{T+h} + \text{Margin}_{95}\bigr]$$
  - **How to interpret it:** Longer horizons naturally show a **widening fan** ($\propto \sqrt{h}$), reflecting growing future uncertainty, and lower bounds are **clipped at zero** because physical medicine demand cannot be negative!

---

## 5. What to Say to Your Mentor
> *"We deliberately avoided deep-learning black boxes and instead built a disciplined chronological backtesting framework per medicine. We distinguish true zero-sales from store-closed reporting gaps so closed days don't depress demand, strictly enforce >=14 observed and >=5 non-zero days before computing holdout MAE/RMSE (honestly returning N/A on `MED-015`), prevent data leakage via chronological splitting and recursive multi-step lag generation, select the winner among Moving Average, Statsmodels Exponential Smoothing, and Scikit-learn Ridge Regression by lowest out-of-sample RMSE, and emit widened zero-clipped 95% prediction bands."*
