from pathlib import Path
import pandas as pd

root = Path("processed/business")

projects = pd.read_csv(
    root / "osso_project_register.csv"
)

historical = pd.read_csv(
    "processed/integrated_financial_2019_2023.csv"
)

forecast = pd.read_csv(
    "analysis/37_financial_projections.csv"
)

scenarios = pd.read_csv(
    root / "osso_scenarios.csv"
)

thresholds = pd.read_csv(
    root / "osso_financial_thresholds.csv"
)

operators = projects["concessionaria"].unique()

historical = historical[
    historical["concessionaria"].isin(operators)
].copy()

scenarios["scenario"] = (
    scenarios["scenario"].str.upper().str.strip()
)

thresholds["scenario"] = (
    thresholds["scenario"].str.upper().str.strip()
)

stress = scenarios.merge(
    thresholds,
    on="scenario",
    validate="one_to_one"
)

assert len(historical) == 35
assert len(forecast) == 70
assert len(stress) == 2

latest = historical[
    historical["ano"] == 2023
].set_index("concessionaria")

median = historical.groupby(
    "concessionaria"
)[["annual_revenue_brl", "opex"]].median()

records = []

for row in forecast.to_dict("records"):

    operator = row["concessionaria"]
    year = row["year"]

    cases = {
        "CONSTANT_2023": (
            latest.loc[operator, "annual_revenue_brl"],
            latest.loc[operator, "opex"]
        ),
        "SELECTED_FORECAST": (
            row["forecast_revenue_brl"],
            row["forecast_opex_brl"]
        ),
        "HISTORICAL_MEDIAN": (
            median.loc[operator, "annual_revenue_brl"],
            median.loc[operator, "opex"]
        )
    }

    for case, (revenue, opex) in cases.items():

        for scenario in stress.to_dict("records"):

            stressed_revenue = (
                revenue * scenario["revenue_multiplier"]
            )

            stressed_opex = (
                opex * scenario["opex_multiplier"]
            )

            minimum = scenario["minimum_opex_coverage"]

            headroom = (
                stressed_revenue / minimum
                - stressed_opex
            ) / scenario["opex_multiplier"]

            records.append({
                "concessionaria": operator,
                "year": year,
                "planning_case": case,
                "scenario": scenario["scenario"],
                "baseline_revenue_brl": revenue,
                "baseline_opex_brl": opex,
                "stressed_coverage":
                    stressed_revenue / stressed_opex,
                "minimum_coverage": minimum,
                "project_opex_headroom_brl": headroom
            })

result = pd.DataFrame(records)

assert len(result) == 420

summary = result.groupby([
    "concessionaria",
    "planning_case"
]).agg(
    minimum_headroom_brl=(
        "project_opex_headroom_brl", "min"
    ),
    maximum_headroom_brl=(
        "project_opex_headroom_brl", "max"
    )
).reset_index()

comparison = summary.pivot(
    index="concessionaria",
    columns="planning_case",
    values="minimum_headroom_brl"
).reset_index()

project_opex = projects.groupby(
    "concessionaria"
)["annual_opex_brl"].sum()

comparison["all_projects_opex_brl"] = (
    comparison["concessionaria"].map(project_opex)
)

cases = [
    "CONSTANT_2023",
    "SELECTED_FORECAST",
    "HISTORICAL_MEDIAN"
]

for case in cases:

    comparison[f"{case}_pass"] = (
        comparison[case]
        >= comparison["all_projects_opex_brl"]
    )

print("=" * 90)
print("OSSO FINANCIAL SENSITIVITY ANALYSIS")
print("=" * 90)

print("\nMINIMUM ANNUAL HEADROOM (BRL MILLIONS)")

display = comparison[
    ["concessionaria", *cases, "all_projects_opex_brl"]
].copy()

for col in cases + ["all_projects_opex_brl"]:
    display[col] /= 1_000_000

print(display.round(2).to_string(index=False))

print("\nCOMBINED PROJECT OPEX COVERAGE")

print(comparison[[
    "concessionaria",
    *[f"{c}_pass" for c in cases]
]].to_string(index=False))

result.to_csv(
    "analysis/38_financial_sensitivity.csv",
    index=False
)

comparison.to_csv(
    "analysis/38_financial_case_comparison.csv",
    index=False
)

print("\nFINANCIAL SCENARIO RECORDS:", len(result))
print("FINANCIAL SENSITIVITY ANALYSIS COMPLETE")
