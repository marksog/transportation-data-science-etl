from pathlib import Path
import pandas as pd

projects = pd.read_csv(
    "processed/business/osso_project_register.csv"
)

feasibility = pd.read_csv(
    "analysis/28_project_benefit_feasibility.csv"
)

traffic = pd.read_csv(
    "processed/monthly_commercial_traffic.csv"
)

traffic["month"] = pd.to_datetime(traffic["month"])

traffic_2023 = (
    traffic.loc[traffic["month"].dt.year == 2023]
    .groupby("concessionaria")
    .agg(
        commercial_passages_2023=("commercial_volume", "sum"),
        reporting_months=("month", "nunique"),
        stable_plazas=("plaza_count", "max")
    )
    .reset_index()
)

result = projects.merge(
    feasibility[[
        "project_id",
        "break_even_annual_vehicle_hours"
    ]],
    on="project_id",
    validate="one_to_one"
)

result = result.merge(
    traffic_2023,
    on="concessionaria",
    how="left",
    validate="many_to_one"
)

assert len(result) == 21
assert result["commercial_passages_2023"].notna().all()
assert (result["commercial_passages_2023"] > 0).all()
assert (result["reporting_months"] == 12).all()

result["break_even_seconds_per_passage"] = (
    result["break_even_annual_vehicle_hours"]
    * 3600
    / result["commercial_passages_2023"]
)

for affected_share in [0.20, 0.40, 0.60]:

    column = f"required_minutes_at_{int(affected_share*100)}pct"

    result[column] = (
        result["break_even_annual_vehicle_hours"]
        * 60
        / (
            result["commercial_passages_2023"]
            * affected_share
        )
    )

result.to_csv(
    "analysis/29_benefit_plausibility.csv",
    index=False
)

print("=" * 100)
print("OSSO HISTORICAL DEMAND AND BENEFIT PLAUSIBILITY")
print("=" * 100)

print("\n2023 COMMERCIAL VEHICLE PASSAGES")
print(traffic_2023.to_string(index=False))

print("\nPROJECT BENEFIT REQUIREMENTS")

columns = [
    "project_id",
    "project_type",
    "commercial_passages_2023",
    "break_even_annual_vehicle_hours",
    "required_minutes_at_20pct",
    "required_minutes_at_40pct",
    "required_minutes_at_60pct"
]

print(
    result[columns]
    .round(2)
    .to_string(index=False)
)

print("\nVALIDATION PASSED")
print("All 21 projects connected to historical freight demand.")

