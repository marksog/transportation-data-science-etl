from pathlib import Path
import pandas as pd
import numpy as np

root = Path("processed/business")

df = pd.read_csv(
    "analysis/42_monthly_highway_capacity.csv"
)

projects = pd.read_csv(
    root / "osso_project_register.csv"
)

df["off_peak_hours"] = (
    24 - df["peak_period_hours"]
)

df["off_peak_hourly_pce"] = (
    df["daily_pce"]
    * (1 - df["peak_demand_share_pct"] / 100)
    / df["off_peak_hours"]
)

assert df["off_peak_hours"].gt(0).all()
assert df["monthly_pce"].gt(0).all()

def calculate_delay(data, capacity_column):

    capacity = data[capacity_column]

    queue = (
        data["peak_hourly_pce"] - capacity
    ).clip(lower=0) * data["peak_period_hours"]

    spare_capacity = (
        capacity - data["off_peak_hourly_pce"]
    )

    assert spare_capacity.gt(0).all(), (
        "Off-peak demand exceeds capacity"
    )

    clearance = queue / spare_capacity

    assert (
        clearance <= data["off_peak_hours"]
    ).all(), "Queue does not clear daily"

    formation_delay = (
        0.5 * queue * data["peak_period_hours"]
    )

    clearance_delay = (
        0.5 * queue * clearance
    )

    return formation_delay + clearance_delay

df["existing_daily_pce_delay"] = calculate_delay(
    df,
    "existing_capacity_pce_hour"
)

df["proposed_daily_pce_delay"] = calculate_delay(
    df,
    "proposed_capacity_pce_hour"
)

df["daily_pce_hours_saved"] = (
    df["existing_daily_pce_delay"]
    - df["proposed_daily_pce_delay"]
)

df["commercial_conversion_factor"] = (
    df["commercial_passages"]
    / df["monthly_pce"]
)

df["monthly_commercial_hours_saved"] = (
    df["daily_pce_hours_saved"]
    * df["commercial_conversion_factor"]
    * df["days_in_month"]
    * df["affected_passage_pct"] / 100
)

assert df["monthly_commercial_hours_saved"].ge(0).all()

assert np.isfinite(
    df["monthly_commercial_hours_saved"]
).all()

summary = df.groupby("project_id").agg(
    annual_commercial_hours_saved=(
        "monthly_commercial_hours_saved", "sum"
    ),
    commercial_passages_2023=(
        "commercial_passages", "sum"
    )
).reset_index()

summary = summary.merge(
    projects[[
        "project_id",
        "concessionaria",
        "capital_cost_brl",
        "annual_opex_brl"
    ]],
    on="project_id",
    validate="one_to_one"
)

summary["annual_gross_benefit_brl"] = (
    summary["annual_commercial_hours_saved"] * 150
)

summary["annual_net_benefit_brl"] = (
    summary["annual_gross_benefit_brl"]
    - summary["annual_opex_brl"]
)

summary["average_minutes_saved_per_passage"] = (
    summary["annual_commercial_hours_saved"]
    / summary["commercial_passages_2023"] * 60
)

summary["simple_payback_years"] = np.nan

positive = summary["annual_net_benefit_brl"] > 0

summary.loc[positive, "simple_payback_years"] = (
    summary.loc[positive, "capital_cost_brl"]
    / summary.loc[positive, "annual_net_benefit_brl"]
)

assert len(summary) == 7

summary = summary.sort_values(
    "annual_net_benefit_brl",
    ascending=False
)

df.to_csv(
    "analysis/43_monthly_congestion_benefits.csv",
    index=False
)

summary.to_csv(
    "analysis/43_congestion_benefits.csv",
    index=False
)

print("=" * 90)
print("OSSO CONGESTION BENEFITS")
print("=" * 90)

print("\nCOMMERCIAL VEHICLE-HOURS SAVED")

print(summary[[
    "project_id",
    "annual_commercial_hours_saved",
    "average_minutes_saved_per_passage"
]].round(3).to_string(index=False))

print("\nECONOMIC BENEFITS (BRL MILLIONS)")

display = summary[[
    "project_id",
    "capital_cost_brl",
    "annual_gross_benefit_brl",
    "annual_opex_brl",
    "annual_net_benefit_brl",
    "simple_payback_years"
]].copy()

for col in display.columns:
    if col.endswith("_brl"):
        display[col] /= 1_000_000

print(display.round(3).to_string(index=False))

print("\nPROJECTS ANALYZED:", len(summary))
print("POSITIVE ANNUAL NET BENEFIT:", positive.sum())

print("\nCONGESTION BENEFIT ANALYSIS COMPLETE")
