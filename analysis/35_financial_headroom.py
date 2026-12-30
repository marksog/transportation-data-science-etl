from pathlib import Path
import pandas as pd

root = Path("processed/business")

projects = pd.read_csv(
    root / "osso_project_register.csv"
)

financial = pd.read_csv(
    "processed/integrated_financial_2019_2023.csv"
)

scenarios = pd.read_csv(
    root / "osso_scenarios.csv"
)

thresholds = pd.read_csv(
    root / "osso_financial_thresholds.csv"
)

operators = projects["concessionaria"].unique()

financial = financial[
    financial["concessionaria"].isin(operators)
].copy()

assert len(financial) == 35

assert not financial[
    ["annual_revenue_brl", "opex", "capex"]
].isna().any().any()

assert (financial["opex"] > 0).all()

assert not financial.duplicated(
    ["concessionaria", "ano"]
).any()

assert financial.groupby(
    "concessionaria"
)["ano"].nunique().eq(5).all()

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

assert {"MODERATE", "SEVERE"}.issubset(
    set(stress["scenario"])
)

records = []

for row in financial.to_dict("records"):

    for scenario in stress.to_dict("records"):

        revenue = (
            row["annual_revenue_brl"]
            * scenario["revenue_multiplier"]
        )

        opex = (
            row["opex"]
            * scenario["opex_multiplier"]
        )

        minimum = scenario["minimum_opex_coverage"]

        headroom = revenue / minimum - opex

        # Convert stressed headroom into equivalent
        # unstressed annual project OPEX capacity.

        base_headroom = (
            headroom / scenario["opex_multiplier"]
        )

        records.append({
            "concessionaria": row["concessionaria"],
            "year": row["ano"],
            "scenario": scenario["scenario"],
            "historical_revenue_brl":
                row["annual_revenue_brl"],
            "historical_opex_brl": row["opex"],
            "historical_capex_brl": row["capex"],
            "stressed_revenue_brl": revenue,
            "stressed_opex_brl": opex,
            "coverage_ratio": revenue / opex,
            "minimum_coverage": minimum,
            "baseline_pass": revenue / opex >= minimum,
            "stressed_headroom_brl": headroom,
            "base_project_opex_headroom_brl":
                base_headroom
        })

result = pd.DataFrame(records)

summary = result.groupby(
    ["concessionaria", "scenario"]
).agg(
    years_observed=("year", "nunique"),
    years_passing=("baseline_pass", "sum"),
    worst_coverage=("coverage_ratio", "min"),
    minimum_headroom_brl=(
        "base_project_opex_headroom_brl", "min"
    ),
    median_headroom_brl=(
        "base_project_opex_headroom_brl", "median"
    )
).reset_index()

latest = result[result["year"] == 2023].copy()

print("=" * 90)
print("OSSO HISTORICAL FINANCIAL STRESS TEST")
print("=" * 90)

print("\nHISTORICAL RESILIENCE SUMMARY")
print(summary.round(2).to_string(index=False))

print("\n2023 FINANCIAL HEADROOM")

print(latest[[
    "concessionaria",
    "scenario",
    "coverage_ratio",
    "minimum_coverage",
    "baseline_pass",
    "base_project_opex_headroom_brl"
]].round(2).to_string(index=False))

print("\nBASELINE FAILURES")

print(result.loc[
    ~result["baseline_pass"],
    [
        "concessionaria",
        "year",
        "scenario",
        "coverage_ratio",
        "minimum_coverage"
    ]
].round(2).to_string(index=False))

result.to_csv(
    "analysis/35_historical_financial_stress.csv",
    index=False
)

summary.to_csv(
    "analysis/35_financial_headroom_summary.csv",
    index=False
)

print("\nFINANCIAL HEADROOM ANALYSIS COMPLETE")
