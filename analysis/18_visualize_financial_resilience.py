from pathlib import Path
import pandas as pd
import plotly.express as px

out = Path("visualizations/investment")
out.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(
    "analysis/17_financial_resilience_metrics.csv"
)

df = df[df["eligible"]].copy()

if df.empty:
    raise SystemExit("No eligible operators.")

df["revenue_billion"] = df["total_revenue_brl"] / 1e9

fig = px.bar(
    df.sort_values("revenue_billion"),
    x="revenue_billion",
    y="concessionaire",
    orientation="h",
    title="Total Toll Revenue — 2019–2023",
    labels={"revenue_billion": "Revenue (Billion BRL)"}
)
fig.write_html(out / "05_total_revenue.html")

fig = px.bar(
    df.sort_values("expenditure_coverage"),
    x="expenditure_coverage",
    y="concessionaire",
    orientation="h",
    title="Reported Expenditure Coverage"
)
fig.add_vline(x=1, line_dash="dash")
fig.write_html(out / "06_expenditure_coverage.html")

fig = px.scatter(
    df,
    x="revenue_cagr_pct",
    y="revenue_opex_ratio",
    size="revenue_billion",
    color="capex_revenue_pct",
    hover_name="concessionaire",
    text="concessionaire",
    title="Revenue Growth vs Operating Expenditure Coverage"
)
fig.write_html(out / "07_growth_vs_coverage.html")

fig = px.scatter(
    df,
    x="mean_monthly_revenue_cv_pct",
    y="worst_annual_opex_coverage",
    hover_name="concessionaire",
    text="concessionaire",
    title="Revenue Variability vs Downside Operating Coverage"
)
fig.write_html(out / "08_financial_resilience.html")

print("Four financial resilience charts generated.")
