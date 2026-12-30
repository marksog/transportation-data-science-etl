from pathlib import Path
import pandas as pd
import numpy as np

df = pd.read_csv(
    "analysis/25_eligible_candidates.csv"
)

criteria = {
    "forecast_growth_pct": "max",
    "holdout_wape_pct": "min",
    "worst_annual_expenditure_coverage": "max",
    "single_lane_pct": "max",
    "manual_dependency_pct": "max"
}

records = []

for _, candidate in df.iterrows():

    dominators = []

    for _, competitor in df.iterrows():

        if (
            competitor["concessionaria"]
            == candidate["concessionaria"]
        ):
            continue

        comparisons = []
        strict = []

        for metric, direction in criteria.items():

            a = competitor[metric]
            b = candidate[metric]

            if direction == "max":
                comparisons.append(a >= b)
                strict.append(a > b)
            else:
                comparisons.append(a <= b)
                strict.append(a < b)

        if all(comparisons) and any(strict):
            dominators.append(
                competitor["concessionaria"]
            )

    records.append({
        "concessionaria": candidate["concessionaria"],
        "pareto_efficient": len(dominators) == 0,
        "dominated_by": "; ".join(dominators)
    })

pareto = pd.DataFrame(records)

result = df.merge(
    pareto,
    on="concessionaria",
    validate="one_to_one"
)

print("=" * 90)
print("PARETO FRONTIER ANALYSIS")
print("=" * 90)

print("Candidates:", len(result))

print(
    "Pareto-efficient candidates:",
    result["pareto_efficient"].sum()
)

print("\nPARETO RESULTS")

print(
    result[
        ["concessionaria"]
        + list(criteria)
        + ["pareto_efficient", "dominated_by"]
    ].round(3).to_string(index=False)
)

result.to_csv(
    "analysis/26_pareto_results.csv",
    index=False
)

print("\nAnalysis completed.")
