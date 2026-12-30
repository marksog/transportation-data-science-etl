from pathlib import Path
import pandas as pd
import numpy as np

root = Path("processed/business")

expansion = pd.read_excel(
    root / "osso_evidence_working.xlsx",
    sheet_name="Highway Expansion"
)

traffic = pd.read_csv(
    "processed/project_monthly_traffic.csv"
)

traffic["date"] = pd.to_datetime(
    traffic["month"]
)

traffic = traffic[
    traffic["date"].dt.year == 2023
].copy()

traffic["days_in_month"] = (
    traffic["date"].dt.days_in_month
)

df = traffic.merge(
    expansion[[
        "project_id",
        "section_length_km",
        "existing_capacity_pce_hour",
        "proposed_capacity_pce_hour",
        "peak_period_hours",
        "peak_demand_share_pct",
        "commercial_vehicle_pce",
        "affected_passage_pct"
    ]],
    on="project_id",
    validate="many_to_one"
)

assert df["project_id"].nunique() == 7
assert len(df) == 168

vehicle_columns = [
    "commercial_passages",
    "passenger_passages",
    "motorcycle_passages"
]

assert not df[vehicle_columns].isna().any().any()

# Provisional passenger-car equivalents:
# Passenger car = 1.0
# Motorcycle = 0.5
# Commercial vehicle = project-specific PCE

df["monthly_pce"] = (
    df["commercial_passages"]
    * df["commercial_vehicle_pce"]
    + df["passenger_passages"]
    + df["motorcycle_passages"] * 0.5
)

df["daily_pce"] = (
    df["monthly_pce"]
    / df["days_in_month"]
)

df["peak_hourly_pce"] = (
    df["daily_pce"]
    * df["peak_demand_share_pct"] / 100
    / df["peak_period_hours"]
)

df["existing_vcr"] = (
    df["peak_hourly_pce"]
    / df["existing_capacity_pce_hour"]
)

df["proposed_vcr"] = (
    df["peak_hourly_pce"]
    / df["proposed_capacity_pce_hour"]
)

df["existing_over_capacity"] = (
    df["existing_vcr"] > 1
)

df["proposed_over_capacity"] = (
    df["proposed_vcr"] > 1
)

df["existing_near_capacity"] = (
    df["existing_vcr"] >= 0.8
)

assert np.isfinite(
    df[["existing_vcr", "proposed_vcr"]]
).all().all()

assert (
    df["proposed_vcr"] <= df["existing_vcr"]
).all()

summary = df.groupby("project_id").agg(
    directional_months=("month", "size"),
    mean_existing_vcr=("existing_vcr", "mean"),
    maximum_existing_vcr=("existing_vcr", "max"),
    mean_proposed_vcr=("proposed_vcr", "mean"),
    maximum_proposed_vcr=("proposed_vcr", "max"),
    existing_over_capacity_months=(
        "existing_over_capacity", "sum"
    ),
    proposed_over_capacity_months=(
        "proposed_over_capacity", "sum"
    ),
    near_capacity_months=(
        "existing_near_capacity", "sum"
    )
).reset_index()

summary = summary.sort_values(
    "maximum_existing_vcr",
    ascending=False
)

df.to_csv(
    "analysis/42_monthly_highway_capacity.csv",
    index=False
)

summary.to_csv(
    "analysis/42_highway_capacity_summary.csv",
    index=False
)

print("=" * 90)
print("OSSO HIGHWAY CAPACITY ANALYSIS")
print("=" * 90)

print("\nPROJECT CAPACITY UTILIZATION")
print(summary.round(3).to_string(index=False))

print("\nHIGHEST ESTIMATED CAPACITY UTILIZATION")

print(df.sort_values(
    "existing_vcr",
    ascending=False
)[[
    "project_id",
    "month",
    "sentido",
    "peak_hourly_pce",
    "existing_vcr",
    "proposed_vcr"
]].head(15).round(3).to_string(index=False))

print("\nPROJECTS ANALYZED:", len(summary))
print("DIRECTIONAL MONTHLY RECORDS:", len(df))

print("\nHIGHWAY CAPACITY ANALYSIS COMPLETE")
