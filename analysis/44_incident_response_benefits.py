from pathlib import Path
import pandas as pd
import numpy as np

root = Path("processed/business")

incident = pd.read_excel(
    root / "osso_evidence_working.xlsx",
    sheet_name="Incident Response"
)

projects = pd.read_csv(
    root / "osso_project_register.csv"
)

traffic = pd.read_csv(
    "analysis/40_project_traffic_mapping.csv"
)

df = incident.merge(
    projects[[
        "project_id",
        "capital_cost_brl",
        "annual_opex_brl"
    ]],
    on="project_id",
    validate="one_to_one"
)

df = df.merge(
    traffic[[
        "project_id",
        "commercial_passages_2023"
    ]],
    on="project_id",
    validate="one_to_one"
)

assert len(df) == 4
assert df["project_id"].is_unique
assert not df.isna().any().any()

assert (
    df["existing_clearance_minutes"]
    > df["improved_clearance_minutes"]
).all()

assert df["operational_availability_pct"].between(
    0, 100
).all()

assert df["annual_incidents"].gt(0).all()
assert df["commercial_arrivals_per_hour"].gt(0).all()
assert df["improved_clearance_minutes"].gt(0).all()
assert df["commercial_passages_2023"].gt(0).all()

df["existing_clearance_hours"] = (
    df["existing_clearance_minutes"] / 60
)

df["improved_clearance_hours"] = (
    df["improved_clearance_minutes"] / 60
)

df["existing_delay_per_incident"] = (
    0.5
    * df["commercial_arrivals_per_hour"]
    * df["existing_clearance_hours"] ** 2
)

df["improved_delay_per_incident"] = (
    0.5
    * df["commercial_arrivals_per_hour"]
    * df["improved_clearance_hours"] ** 2
)

df["hours_saved_per_incident"] = (
    df["existing_delay_per_incident"]
    - df["improved_delay_per_incident"]
)

df["annual_commercial_hours_saved"] = (
    df["hours_saved_per_incident"]
    * df["annual_incidents"]
    * df["operational_availability_pct"] / 100
)

df["annual_gross_benefit_brl"] = (
    df["annual_commercial_hours_saved"] * 150
)

df["annual_net_benefit_brl"] = (
    df["annual_gross_benefit_brl"]
    - df["annual_opex_brl"]
)

df["average_minutes_saved_per_passage"] = (
    df["annual_commercial_hours_saved"]
    / df["commercial_passages_2023"] * 60
)

df["simple_payback_years"] = np.nan

positive = df["annual_net_benefit_brl"] > 0

df.loc[positive, "simple_payback_years"] = (
    df.loc[positive, "capital_cost_brl"]
    / df.loc[positive, "annual_net_benefit_brl"]
)

assert df["annual_commercial_hours_saved"].ge(0).all()

assert np.isfinite(
    df["annual_commercial_hours_saved"]
).all()

df = df.sort_values(
    "annual_net_benefit_brl",
    ascending=False
)

df.to_csv(
    "analysis/44_incident_response_benefits.csv",
    index=False
)

print("=" * 90)
print("OSSO INCIDENT RESPONSE BENEFITS")
print("=" * 90)

print("\nCOMMERCIAL VEHICLE-HOURS SAVED")

print(df[[
    "project_id",
    "hours_saved_per_incident",
    "annual_commercial_hours_saved",
    "average_minutes_saved_per_passage"
]].round(3).to_string(index=False))

print("\nECONOMIC BENEFITS (BRL MILLIONS)")

display = df[[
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

print("\nPROJECTS ANALYZED:", len(df))
print("POSITIVE ANNUAL NET BENEFIT:", positive.sum())

print("\nINCIDENT RESPONSE BENEFIT ANALYSIS COMPLETE")
