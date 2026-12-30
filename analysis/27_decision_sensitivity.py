from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px

df = pd.read_csv("analysis/25_eligible_candidates.csv")

out = Path("validation/sensitivity")
out.mkdir(parents=True, exist_ok=True)

viz = Path("visualizations/investment")
viz.mkdir(parents=True, exist_ok=True)

def scale(series, reverse=False):
    spread = series.max() - series.min()

    if spread == 0:
        return pd.Series(0.5, index=series.index)

    result = (series - series.min()) / spread

    return 1 - result if reverse else result

required = [
    "forecast_growth_pct",
    "holdout_wape_pct",
    "expenditure_coverage",
    "worst_annual_expenditure_coverage",
    "single_lane_pct",
    "manual_dependency_pct"
]

assert df[required].notna().all().all()
assert df["concessionaria"].is_unique

# Independent dimension scores

df["demand_score"] = (
    0.7 * scale(df["forecast_growth_pct"])
    + 0.3 * scale(
        df["holdout_wape_pct"],
        reverse=True
    )
)

df["financial_score"] = (
    0.7 * scale(
        df["worst_annual_expenditure_coverage"]
    )
    + 0.3 * scale(df["expenditure_coverage"])
)

df["infrastructure_score"] = (
    0.7 * scale(df["single_lane_pct"])
    + 0.3 * scale(df["manual_dependency_pct"])
)

dimensions = [
    "demand_score",
    "financial_score",
    "infrastructure_score"
]

scores = df[dimensions].to_numpy()

# Equal-weight baseline

df["equal_weight_score"] = scores.mean(axis=1)

# Reproducible weight simulation

rng = np.random.default_rng(42)

weights = rng.dirichlet(
    [1, 1, 1],
    size=100_000
)

simulation_scores = weights @ scores.T

winners = simulation_scores.argmax(axis=1)

counts = np.bincount(
    winners,
    minlength=len(df)
)

df["winning_scenarios"] = counts

df["win_frequency_pct"] = (
    counts / len(weights) * 100
)

# Regret relative to the best candidate
# under each simulated weighting

regret = (
    simulation_scores.max(axis=1, keepdims=True)
    - simulation_scores
)

df["mean_regret"] = regret.mean(axis=0)
df["worst_simulated_regret"] = regret.max(axis=0)

# Exact worst-case regret over the full
# three-dimensional weight simplex

df["worst_case_regret"] = (
    scores.max(axis=0) - scores
).max(axis=1)

# Alternative stakeholder priorities

scenarios = {
    "Balanced": [1/3, 1/3, 1/3],
    "Demand-led": [0.6, 0.2, 0.2],
    "Financial-led": [0.2, 0.6, 0.2],
    "Infrastructure-led": [0.2, 0.2, 0.6]
}

records = []

for name, w in scenarios.items():

    scenario_scores = scores @ np.array(w)

    for operator, score in zip(
        df["concessionaria"],
        scenario_scores
    ):
        records.append({
            "scenario": name,
            "concessionaria": operator,
            "score": score
        })

scenario_df = pd.DataFrame(records)

scenario_df["rank"] = (
    scenario_df.groupby("scenario")["score"]
    .rank(ascending=False, method="min")
)

summary = df.sort_values(
    "win_frequency_pct",
    ascending=False
)

print("=" * 100)
print("INVESTMENT DECISION SENSITIVITY")
print("=" * 100)

print("\nSIMULATED WEIGHT COMBINATIONS:", len(weights))

print("\nDIMENSION SCORES AND ROBUSTNESS")

print(
    summary[
        ["concessionaria"]
        + dimensions
        + [
            "equal_weight_score",
            "win_frequency_pct",
            "mean_regret",
            "worst_case_regret"
        ]
    ].round(4).to_string(index=False)
)

print("\nWINNERS BY STAKEHOLDER PRIORITY")

print(
    scenario_df[
        scenario_df["rank"].eq(1)
    ].round(4).to_string(index=False)
)

print("\nMINIMAX REGRET CANDIDATE")

print(
    df.loc[
        df["worst_case_regret"].eq(
            df["worst_case_regret"].min()
        ),
        ["concessionaria", "worst_case_regret"]
    ].to_string(index=False)
)

summary.to_csv(
    out / "decision_robustness.csv",
    index=False
)

scenario_df.to_csv(
    out / "stakeholder_scenarios.csv",
    index=False
)

fig = px.bar(
    summary.sort_values("win_frequency_pct"),
    x="win_frequency_pct",
    y="concessionaria",
    orientation="h",
    title="Recommendation Sensitivity Across 100,000 Weight Combinations",
    labels={
        "win_frequency_pct": "Winning scenarios (%)",
        "concessionaria": "Concessionaire"
    }
)

fig.write_html(
    viz / "09_decision_robustness.html"
)

fig = px.imshow(
    df.set_index("concessionaria")[dimensions],
    text_auto=".2f",
    aspect="auto",
    title="Independent Investment Dimension Scores"
)

fig.write_html(
    viz / "10_investment_dimension_scores.html"
)

fig = px.bar(
    scenario_df,
    x="scenario",
    y="score",
    color="concessionaria",
    barmode="group",
    title="Investment Ranking Under Different Stakeholder Priorities"
)

fig.write_html(
    viz / "11_stakeholder_scenarios.html"
)

print("\nDecision sensitivity analysis completed.")
