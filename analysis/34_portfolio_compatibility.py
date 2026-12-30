from pathlib import Path
from itertools import combinations
import pandas as pd

root = Path("processed/business")

engineering = pd.read_csv(
    root / "osso_engineering_prototype.csv"
)

projects = pd.read_csv(
    root / "osso_project_register.csv"
)

resources = pd.read_csv(
    root / "osso_resource_availability.csv"
).set_index("year")

df = engineering.merge(
    projects[["project_id", "capital_cost_brl"]],
    on="project_id",
    validate="one_to_one"
)

team_columns = [
    "civil_teams",
    "electrical_teams",
    "traffic_management_teams",
    "incident_response_teams"
]

budget = 500_000_000
severe_multiplier = 1.20

records = []

for size in [2, 3]:

    for group in combinations(
        df.to_dict("records"), size
    ):

        base_cost = sum(
            p["capital_cost_brl"] for p in group
        )

        stressed_cost = base_cost * severe_multiplier

        if stressed_cost > budget:
            continue

        conflicts = []

        for month in range(1, 37):

            year = 2024 + (month - 1) // 12

            # Projects must be active during the
            # intersection of all permissible schedules.

            mandatory = [
                p for p in group
                if p["latest_start_month"] <= month
                <= (
                    p["earliest_start_month"]
                    + p["duration_months"] - 1
                )
            ]

            for resource in team_columns:

                demand = sum(
                    p[resource] for p in mandatory
                )

                capacity = resources.loc[
                    year, resource
                ]

                if demand > capacity:

                    conflicts.append(
                        f"Month {month}: {resource} "
                        f"{demand}>{capacity}"
                    )

        records.append({
            "portfolio_size": size,
            "projects": " | ".join(
                p["project_id"] for p in group
            ),
            "base_capital_brl": base_cost,
            "stressed_capital_brl": stressed_cost,
            "mandatory_resource_conflict": bool(conflicts),
            "conflict_count": len(conflicts),
            "conflict_details": "; ".join(conflicts)
        })

result = pd.DataFrame(records)

result.to_csv(
    "analysis/34_portfolio_compatibility.csv",
    index=False
)

print("=" * 80)
print("PORTFOLIO COMPATIBILITY ANALYSIS")
print("=" * 80)

print("\nAFFORDABLE COMBINATIONS")

print(
    result.groupby("portfolio_size")
    .size().to_string()
)

conflicts = result[
    result["mandatory_resource_conflict"]
]

print("\nAFFORDABLE BUT RESOURCE-INFEASIBLE")

print(
    conflicts.groupby("portfolio_size")
    .size().reindex([2, 3], fill_value=0)
    .to_string()
)

print("\nEXAMPLE CONFLICTS")

print(conflicts[[
    "projects",
    "stressed_capital_brl",
    "conflict_count"
]].head(15).to_string(index=False))

print("\nTOTAL AFFORDABLE COMBINATIONS:", len(result))
print("PROVEN RESOURCE CONFLICTS:", len(conflicts))

print("\nPORTFOLIO COMPATIBILITY ANALYSIS COMPLETE")
