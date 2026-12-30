from pathlib import Path
import pandas as pd

root = Path("processed/business")

projects = pd.read_csv(
    root / "osso_project_register.csv"
)

stress = pd.read_csv(
    "analysis/35_historical_financial_stress.csv"
)

latest = stress[stress["year"] == 2023].copy()

headroom = latest.pivot(
    index="concessionaria",
    columns="scenario",
    values="base_project_opex_headroom_brl"
).reset_index()

headroom = headroom.rename(columns={
    "MODERATE": "moderate_headroom_brl",
    "SEVERE": "severe_headroom_brl"
})

headroom["binding_headroom_brl"] = headroom[
    [
        "moderate_headroom_brl",
        "severe_headroom_brl"
    ]
].min(axis=1)

exposure = projects.merge(
    headroom,
    on="concessionaria",
    validate="many_to_one"
)

assert len(exposure) == 21

exposure["individual_project_pass"] = (
    exposure["annual_opex_brl"]
    <= exposure["binding_headroom_brl"]
)

exposure["remaining_headroom_brl"] = (
    exposure["binding_headroom_brl"]
    - exposure["annual_opex_brl"]
)

summary = exposure.groupby(
    "concessionaria"
).agg(
    proposed_projects=("project_id", "count"),
    total_project_opex_brl=("annual_opex_brl", "sum"),
    binding_headroom_brl=("binding_headroom_brl", "first"),
    individually_passing=("individual_project_pass", "sum")
).reset_index()

summary["combined_projects_pass"] = (
    summary["total_project_opex_brl"]
    <= summary["binding_headroom_brl"]
)

summary["remaining_headroom_brl"] = (
    summary["binding_headroom_brl"]
    - summary["total_project_opex_brl"]
)

print("=" * 90)
print("OSSO PROJECT FINANCIAL EXPOSURE")
print("=" * 90)

print("\nINDIVIDUAL PROJECT EXPOSURE")

print(exposure[[
    "project_id",
    "concessionaria",
    "annual_opex_brl",
    "binding_headroom_brl",
    "individual_project_pass"
]].round(2).to_string(index=False))

print("\nCOMBINED OPERATOR EXPOSURE")

print(summary.round(2).to_string(index=False))

print("\nINDIVIDUAL PROJECTS PASSING:",
      exposure["individual_project_pass"].sum())

print("INDIVIDUAL PROJECTS FAILING:",
      (~exposure["individual_project_pass"]).sum())

print("\nOPERATORS WITH COMBINED PROJECT EXPOSURE FAILURE")

print(summary.loc[
    ~summary["combined_projects_pass"]
].round(2).to_string(index=False))

exposure.to_csv(
    "analysis/36_project_financial_exposure.csv",
    index=False
)

summary.to_csv(
    "analysis/36_operator_financial_exposure.csv",
    index=False
)

print("\nPROJECT FINANCIAL EXPOSURE ANALYSIS COMPLETE")
