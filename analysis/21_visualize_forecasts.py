from pathlib import Path
import pandas as pd
import plotly.express as px

out = Path("visualizations/forecasting")
out.mkdir(parents=True, exist_ok=True)

summary = pd.read_csv(
    "analysis/forecasting/forecast_summary.csv"
)

historical = pd.read_csv(
    "processed/monthly_commercial_traffic.csv",
    parse_dates=["month"]
)

future = pd.read_csv(
    "analysis/forecasting/monthly_forecasts_2024.csv",
    parse_dates=["month"]
)

historical["series"] = "Historical"

future = future.rename(columns={
    "forecast_commercial_volume": "commercial_volume",
    "concessionaire": "concessionaria"
})

future["series"] = "Forecast"

combined = pd.concat(
    [historical, future],
    ignore_index=True
)

fig = px.line(
    combined.sort_values("month"),
    x="month",
    y="commercial_volume",
    color="concessionaria",
    line_dash="series",
    title="Historical Commercial Traffic and 2024 Forecast"
)

fig.write_html(out / "01_historical_and_forecast.html")

fig = px.bar(
    summary.sort_values("forecast_growth_pct"),
    x="forecast_growth_pct",
    y="concessionaire",
    orientation="h",
    color="selected_model",
    title="Forecast Commercial Traffic Growth"
)

fig.write_html(out / "02_forecast_growth.html")

fig = px.bar(
    summary.sort_values("holdout_wape_pct"),
    x="holdout_wape_pct",
    y="concessionaire",
    orientation="h",
    color="selected_model",
    title="Forecast Accuracy — Unseen 2023 Observations"
)

fig.write_html(out / "03_forecast_accuracy.html")

fig = px.scatter(
    summary,
    x="forecast_growth_pct",
    y="holdout_wape_pct",
    size="forecast_2024",
    color="selected_model",
    hover_name="concessionaire",
    text="concessionaire",
    title="Forecast Growth vs Historical Prediction Error"
)

fig.write_html(out / "04_growth_vs_uncertainty.html")

print("Four forecasting visualizations generated.")
