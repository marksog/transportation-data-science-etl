from pathlib import Path
import pandas as pd
import plotly.express as px

out = Path("visualizations/investment")
out.mkdir(parents=True, exist_ok=True)

df = pd.read_csv("analysis/15_financial_metrics.csv")
df = df[df["complete_financial_history"]].copy()

if df.empty:
    raise SystemExit("No financially eligible operators.")

annual = pd.read_csv("processed/financial_2019_2023.csv")

annual = annual[
    annual["concessionaria"].isin(df["concessionaire"])
].copy()

df["capex_million"] = df["capex_total_brl"] / 1e6
df["opex_million"] = df["opex_total_brl"] / 1e6

annual["capex_million"] = annual["capex"] / 1e6
annual["opex_million"] = annual["opex"] / 1e6

fig = px.bar(
    df,
    x="concessionaire",
    y=["capex_million", "opex_million"],
    barmode="group",
    title="Total Reported Expenditure (2019–2023)",
    labels={"value": "Million BRL"}
)
fig.write_html(out / "01_total_expenditure.html")

fig = px.line(
    annual.sort_values("ano"),
    x="ano",
    y="capex_million",
    color="concessionaria",
    markers=True,
    title="Annual Infrastructure Investment"
)
fig.write_html(out / "02_annual_capex.html")

fig = px.line(
    annual.sort_values("ano"),
    x="ano",
    y="opex_million",
    color="concessionaria",
    markers=True,
    title="Annual Operating Expenditure"
)
fig.write_html(out / "03_annual_opex.html")

fig = px.scatter(
    df,
    x="capex_variability_pct",
    y="capex_share_pct",
    hover_name="concessionaire",
    text="concessionaire",
    title="Investment Allocation vs Investment Variability"
)
fig.write_html(out / "04_investment_variability.html")

print("Four financial charts generated.")
