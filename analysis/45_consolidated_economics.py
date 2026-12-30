from pathlib import Path
import pandas as pd
import numpy as np

root = Path("processed/business")

projects = pd.read_csv(
    root / "osso_project_register.csv"
)

direct = pd.read_csv(
    "analysis/41_direct_time_benefits.csv"
)

congestion = pd.read_csv(
    "analysis/43_congestion_benefits.csv"
)

incident = pd.read_csv(
    "analysis/44_incident_response_benefits.csv"
)

direct = direct[[
    "project_id",
    "initial_annual_hours_saved",
    "mature_annual_hours_saved"
]]

def standardize(df):

    result = df[[
        "project_id",
        "annual_commercial_hours_saved"
    ]].copy()

    result["initial_annual_hours_saved"] = (
        result["annual_commercial_hours_saved"]
    )

    result["mature_annual_hours_saved"] = (
        result["annual_commercial_hours_saved"]
    )

    return result[[
        "project_id",
        "initial_annual_hours_saved",
        "mature_annual_hours_saved"
    ]]

benefits = pd.concat([
    direct,
    standardize(congestion),
    standardize(incident)
], ignore_index=True)

assert len(benefits) == 21
assert benefits["project_id"].is_unique

df = projects.merge(
    benefits,
    on="project_id",
    validate="one_to_one"
)

assert len(df) == 21
assert not df.isna().any().any()

df["annual_gross_benefit_brl"] = (
    df["mature_annual_hours_saved"] * 150
)

df["annual_net_benefit_brl"] = (
    df["annual_gross_benefit_brl"]
    - df["annual_opex_brl"]
)

# Simplified screening only:
# Constant 2023 traffic
# Base scenario
# Mature benefits immediately after construction
# Capital expenditure paid upfront
# Monthly discounting

monthly_rate = (1.12 ** (1 / 12)) - 1

def screening_npv(row):

    duration = int(row["duration_months"])

    operating_months = np.arange(
        duration + 1, 121
    )

    monthly_net = (
        row["annual_net_benefit_brl"] / 12
    )

    pv_operating = np.sum(
        monthly_net
        / (1 + monthly_rate) ** operating_months
    )

    return (
        pv_operating
        - row["capital_cost_brl"]
    )

df["screening_npv_brl"] = df.apply(
    screening_npv,
    axis=1
)

df["positive_screening_npv"] = (
    df["screening_npv_brl"] > 0
)

df = df.sort_values(
    "screening_npv_brl",
    ascending=False
)

df.to_csv(
    "analysis/45_consolidated_economics.csv",
    index=False
)

print("=" * 90)
print("OSSO CONSOLIDATED ECONOMIC ASSESSMENT")
print("=" * 90)

display = df[[
    "project_id",
    "project_type",
    "capital_cost_brl",
    "annual_net_benefit_brl",
    "screening_npv_brl"
]].copy()

for col in display.columns:
    if col.endswith("_brl"):
        display[col] /= 1_000_000

print("\nMONETARY VALUES IN BRL MILLIONS")
print(display.round(3).to_string(index=False))

positive = df[df["positive_screening_npv"]]

print("\nPROJECTS ANALYZED:", len(df))

print(
    "POSITIVE ANNUAL NET BENEFIT:",
    df["annual_net_benefit_brl"].gt(0).sum()
)

print(
    "POSITIVE SCREENING NPV:",
    len(positive)
)

capital = positive["capital_cost_brl"].sum()

print(
    f"CAPITAL FOR POSITIVE NPV PROJECTS: "
    f"R${capital:,.2f}"
)

print(
    f"STRESSED CAPITAL REQUIREMENT: "
    f"R${capital * 1.20:,.2f}"
)

print(
    f"BASE BUDGET UTILIZATION: "
    f"{capital / 500_000_000:.2%}"
)

print("\nCONSOLIDATED ECONOMIC ASSESSMENT COMPLETE")
