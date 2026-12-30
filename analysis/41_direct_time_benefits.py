from pathlib import Path
import pandas as pd
import numpy as np

root = Path("processed/business")

workbook = root / "osso_evidence_working.xlsx"

projects = pd.read_csv(
    root / "osso_project_register.csv"
)

traffic = pd.read_csv(
    "analysis/40_project_traffic_mapping.csv"
)

toll = pd.read_excel(
    workbook,
    sheet_name="Toll Operations"
)

climb = pd.read_excel(
    workbook,
    sheet_name="Climbing Lanes"
)

baseline = traffic[[
    "project_id",
    "commercial_passages_2023"
]]

toll = toll.merge(
    baseline,
    on="project_id",
    validate="one_to_one"
)

climb = climb.merge(
    baseline,
    on="project_id",
    validate="one_to_one"
)

records = []

for row in toll.to_dict("records"):

    time_saved = (
        row["existing_processing_seconds"]
        - row["improved_processing_seconds"]
    ) / 3600

    eligible = row["eligible_passage_pct"] / 100

    initial = row["initial_adoption_pct"] / 100
    mature = row["mature_adoption_pct"] / 100

    assert 0 <= initial <= mature <= 1
    assert 0 <= eligible <= 1
    assert time_saved > 0

    passages = row["commercial_passages_2023"]

    records.append({
        "project_id": row["project_id"],
        "commercial_passages_2023": passages,
        "affected_passage_pct":
            row["eligible_passage_pct"],
        "minutes_saved_per_vehicle":
            time_saved * 60,
        "initial_annual_hours_saved":
            passages * eligible * initial * time_saved,
        "mature_annual_hours_saved":
            passages * eligible * mature * time_saved
    })

for row in climb.to_dict("records"):

    length = row["section_length_km"]

    existing_time = (
        length / row["existing_truck_speed_kmh"]
    )

    improved_time = (
        length / row["improved_truck_speed_kmh"]
    )

    time_saved = existing_time - improved_time

    affected = row["affected_truck_pct"] / 100

    assert time_saved > 0
    assert 0 <= affected <= 1

    passages = row["commercial_passages_2023"]

    annual_hours = (
        passages * affected * time_saved
    )

    records.append({
        "project_id": row["project_id"],
        "commercial_passages_2023": passages,
        "affected_passage_pct":
            row["affected_truck_pct"],
        "minutes_saved_per_vehicle":
            time_saved * 60,
        "initial_annual_hours_saved": annual_hours,
        "mature_annual_hours_saved": annual_hours
    })

result = pd.DataFrame(records)

result = result.merge(
    projects[[
        "project_id",
        "concessionaria",
        "project_type",
        "capital_cost_brl",
        "annual_opex_brl"
    ]],
    on="project_id",
    validate="one_to_one"
)

assert len(result) == 10
assert result["project_id"].is_unique
assert not result.isna().any().any()

assert np.isfinite(
    result["mature_annual_hours_saved"]
).all()

assert (
    result["mature_annual_hours_saved"] >=
    result["initial_annual_hours_saved"]
).all()

# Base scenario diagnostic at 2023 traffic levels.

result["initial_gross_benefit_brl"] = (
    result["initial_annual_hours_saved"] * 150
)

result["mature_gross_benefit_brl"] = (
    result["mature_annual_hours_saved"] * 150
)

result["mature_net_benefit_brl"] = (
    result["mature_gross_benefit_brl"]
    - result["annual_opex_brl"]
)

result["simple_payback_years"] = np.nan

positive = result["mature_net_benefit_brl"] > 0

result.loc[positive, "simple_payback_years"] = (
    result.loc[positive, "capital_cost_brl"]
    / result.loc[positive, "mature_net_benefit_brl"]
)

result = result.sort_values(
    "mature_net_benefit_brl",
    ascending=False
)

result.to_csv(
    "analysis/41_direct_time_benefits.csv",
    index=False
)

print("=" * 90)
print("OSSO DIRECT TRAVEL TIME BENEFITS")
print("=" * 90)

print("\nVEHICLE-HOURS SAVED")

print(result[[
    "project_id",
    "project_type",
    "minutes_saved_per_vehicle",
    "initial_annual_hours_saved",
    "mature_annual_hours_saved"
]].round(2).to_string(index=False))

print("\nBASE SCENARIO ECONOMIC BENEFITS")

display = result[[
    "project_id",
    "capital_cost_brl",
    "mature_gross_benefit_brl",
    "annual_opex_brl",
    "mature_net_benefit_brl",
    "simple_payback_years"
]].copy()

for col in display.columns:
    if col.endswith("_brl"):
        display[col] /= 1_000_000

print("Monetary values in BRL millions")

print(display.round(3).to_string(index=False))

print("\nPROJECTS ANALYZED:", len(result))

print(
    "POSITIVE ANNUAL NET BENEFIT:",
    positive.sum()
)

print(
    "NONPOSITIVE ANNUAL NET BENEFIT:",
    (~positive).sum()
)

print("\nDIRECT TIME BENEFIT ANALYSIS COMPLETE")
