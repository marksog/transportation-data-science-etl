from pathlib import Path
import warnings

import numpy as np
import pandas as pd

from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

warnings.filterwarnings("ignore")

OUT = Path("analysis/forecasting")
OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(
    "processed/monthly_commercial_traffic.csv",
    parse_dates=["month"]
)

MODELS = [
    "Seasonal Naive",
    "Holt-Winters",
    "SARIMA"
]

def forecast(series, model, horizon=12):

    if model == "Seasonal Naive":
        return np.resize(
            series.iloc[-12:].to_numpy(),
            horizon
        )

    if model == "Holt-Winters":
        fitted = ExponentialSmoothing(
            series,
            trend="add",
            damped_trend=True,
            seasonal="add",
            seasonal_periods=12,
            initialization_method="estimated"
        ).fit(optimized=True)

        return np.maximum(
            fitted.forecast(horizon).to_numpy(),
            0
        )

    if model == "SARIMA":
        fitted = SARIMAX(
            series,
            order=(1, 1, 1),
            seasonal_order=(1, 1, 1, 12),
            enforce_stationarity=False,
            enforce_invertibility=False
        ).fit(disp=False, maxiter=200)

        if not fitted.mle_retvals.get("converged", False):
            raise RuntimeError("SARIMA failed to converge")

        return np.maximum(
            fitted.forecast(horizon).to_numpy(),
            0
        )

    raise ValueError(model)

def metrics(actual, predicted):

    actual = np.asarray(actual)
    predicted = np.asarray(predicted)

    errors = predicted - actual

    return {
        "mae": np.abs(errors).mean(),
        "wape_pct": (
            np.abs(errors).sum() / actual.sum() * 100
        ),
        "bias_pct": (
            errors.sum() / actual.sum() * 100
        )
    }

validation_records = []
forecast_records = []
summary_records = []

for operator, group in df.groupby("concessionaria"):

    print("\n" + "=" * 75, flush=True)
    print("OPERATOR:", operator, flush=True)

    series = (
        group.set_index("month")["commercial_volume"]
        .sort_index()
        .asfreq("MS")
    )

    if len(series) != 96 or series.isna().any():
        raise ValueError(f"Incomplete series: {operator}")

    model_scores = {}

    for model in MODELS:

        scores = []

        try:

            for validation_year in [2021, 2022]:

                train = series[
                    series.index.year < validation_year
                ]

                actual = series[
                    series.index.year == validation_year
                ]

                predicted = forecast(train, model)

                score = metrics(actual, predicted)

                scores.append(score["wape_pct"])

                validation_records.append({
                    "concessionaire": operator,
                    "model": model,
                    "validation_year": validation_year,
                    **score
                })

            model_scores[model] = np.mean(scores)

            print(
                f"{model}: "
                f"validation WAPE "
                f"{model_scores[model]:.2f}%",
                flush=True
            )

        except Exception as exc:
            print(f"{model} FAILED: {exc}", flush=True)

    if not model_scores:
        raise RuntimeError(f"No valid models: {operator}")

    selected = min(
        model_scores,
        key=model_scores.get
    )

    # Evaluate the selected model on unseen 2023 data.
    train = series[series.index.year < 2023]
    actual = series[series.index.year == 2023]

    holdout = forecast(train, selected)
    holdout_metrics = metrics(actual, holdout)

    # Refit using all available observations.
    future = forecast(series, selected)

    future_dates = pd.date_range(
        "2024-01-01",
        periods=12,
        freq="MS"
    )

    actual_2023 = actual.sum()
    forecast_2024 = future.sum()

    growth = (
        forecast_2024 / actual_2023 - 1
    ) * 100

    summary_records.append({
        "concessionaire": operator,
        "selected_model": selected,
        "validation_wape_pct": model_scores[selected],
        "holdout_wape_pct": holdout_metrics["wape_pct"],
        "holdout_mae": holdout_metrics["mae"],
        "holdout_bias_pct": holdout_metrics["bias_pct"],
        "actual_2023": actual_2023,
        "forecast_2024": forecast_2024,
        "forecast_growth_pct": growth
    })

    for date, value in zip(future_dates, future):
        forecast_records.append({
            "concessionaire": operator,
            "month": date,
            "forecast_commercial_volume": value,
            "model": selected
        })

    print("Selected model:", selected)
    print("2023 WAPE:", round(holdout_metrics["wape_pct"], 2))
    print("2023 actual:", round(actual_2023))
    print("2024 forecast:", round(forecast_2024))
    print("Forecast growth:", round(growth, 2), "%")

validation = pd.DataFrame(validation_records)
forecasts = pd.DataFrame(forecast_records)

summary = pd.DataFrame(summary_records).sort_values(
    "forecast_growth_pct",
    ascending=False
)

validation.to_csv(
    OUT / "model_validation.csv",
    index=False
)

forecasts.to_csv(
    OUT / "monthly_forecasts_2024.csv",
    index=False
)

summary.to_csv(
    OUT / "forecast_summary.csv",
    index=False
)

print("\n" + "=" * 100)
print("FINAL FORECAST RANKING")
print("=" * 100)

print(summary.round(2).to_string(index=False))

print("\nMODEL SELECTION FREQUENCY")
print(summary["selected_model"].value_counts())

print("\nForecasting completed.")
