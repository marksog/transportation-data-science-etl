from pathlib import Path
import pandas as pd

root = Path("processed/business")

engineering = pd.read_csv(
    root / "osso_engineering_prototype.csv"
)

resources = pd.read_csv(
    root / "osso_resource_availability.csv"
)

projects = pd.read_csv(
    root / "osso_project_register.csv"
)

team_columns = [
    "civil_teams",
    "electrical_teams",
    "traffic_management_teams",
    "incident_response_teams"
]

records = []

for resource in team_columns:

    required = (
        engineering[resource]
        * engineering["duration_months"]
    ).sum()

    available = (
        resources[resource] * 12
    ).sum()

    records.append({
        "resource": resource,
        "required_team_months": required,
        "available_team_months": available,
        "utilization_pct": required / available * 100,
        "shortfall_team_months": max(
            0, required - available
        )
    })

summary = pd.DataFrame(records)

print("=" * 80)
print("ENGINEERING RESOURCE SCARCITY")
print("=" * 80)

print(summary.round(2).to_string(index=False))

print("\nRESOURCE DEMAND BY PROJECT CATEGORY")

for resource in team_columns:
    engineering[f"{resource}_months"] = (
        engineering[resource]
        * engineering["duration_months"]
    )

print(
    engineering.groupby("project_type")[
        [f"{r}_months" for r in team_columns]
    ].sum().to_string()
)

print("\nPROJECTS WITH RESTRICTED START WINDOWS")

restricted = engineering[
    engineering["latest_start_month"] <= 7
]

print(restricted[[
    "project_id",
    "project_type",
    "duration_months",
    "earliest_start_month",
    "latest_start_month",
    "civil_teams"
]].to_string(index=False))

print("\nCAPITAL PRESSURE")

total_capital = projects["capital_cost_brl"].sum()
budget = 500_000_000

print(f"Total proposed capital: R${total_capital:,.0f}")
print(f"Available budget: R${budget:,.0f}")
print(f"Base funding coverage: {budget / total_capital:.2%}")

print(
    f"Maximum base capital under severe scenario: "
    f"R${budget / 1.20:,.2f}"
)

summary.to_csv(
    "analysis/33_resource_scarcity.csv",
    index=False
)

print("\nRESOURCE SCARCITY ANALYSIS COMPLETE")
