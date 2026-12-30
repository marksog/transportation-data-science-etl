from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path("processed/business")

projects = pd.read_csv(
    ROOT / "osso_project_register.csv"
)

scenarios = pd.read_csv(
    ROOT / "osso_scenarios.csv"
)

DISCOUNT_RATE = 0.12
HORIZON_MONTHS = 120

monthly_rate = (1 + DISCOUNT_RATE)**(1/12) - 1

results = []

for project in projects.itertuples(index=False):

    duration = int(project.duration_months)

    construction_months = np.arange(1, duration + 1)

    operating_months = np.arange(
        duration + 1,
        HORIZON_MONTHS + 1
    )

    construction_discount = (
        1 + monthly_rate
    ) ** (-construction_months)

    operating_discount = (
        1 + monthly_rate
    ) ** (-operating_months)

    expected_capex = 0
    expected_opex = 0
    expected_benefit_factor = 0

    for scenario in scenarios.itertuples(index=False):

        probability = scenario.probability

        monthly_capex = (
            project.capital_cost_brl
            * scenario.capex_multiplier
            / duration
        )

        monthly_opex = (
            project.annual_opex_brl
            * scenario.opex_multiplier
            / 12
        )

        capex_pv = (
            monthly_capex
            * construction_discount.sum()
        )

        opex_pv = (
            monthly_opex
            * operating_discount.sum()
        )

        benefit_factor = (
            scenario.vehicle_hour_value_brl
            * scenario.demand_multiplier
            / 12
            * operating_discount.sum()
        )

        expected_capex += probability * capex_pv

        expected_opex += probability * opex_pv

        expected_benefit_factor += (
            probability * benefit_factor
        )

    break_even_hours = (
        expected_capex + expected_opex
    ) / expected_benefit_factor

    results.append({
        "project_id": project.project_id,
        "concessionaria": project.concessionaria,
        "project_type": project.project_type,
        "capital_cost_brl": project.capital_cost_brl,
        "duration_months": duration,
        "expected_capex_pv": expected_capex,
        "expected_opex_pv": expected_opex,
        "break_even_annual_vehicle_hours": break_even_hours
    })

result = pd.DataFrame(results)

assert len(result) == 21
assert result["project_id"].is_unique
assert (
    result["break_even_annual_vehicle_hours"] > 0
).all()

result.to_csv(
    "analysis/28_project_benefit_feasibility.csv",
    index=False
)

print("=" * 90)
print("OSSO PROJECT BENEFIT FEASIBILITY")
print("=" * 90)

display = result[[
    "project_id",
    "concessionaria",
    "project_type",
    "break_even_annual_vehicle_hours"
]].copy()

display["break_even_annual_vehicle_hours"] = (
    display["break_even_annual_vehicle_hours"]
    .round()
    .astype(int)
)

print(display.to_string(index=False))

print("\nBREAK-EVEN HOURS BY PROJECT CATEGORY")

print(
    result.groupby("project_type")[
        "break_even_annual_vehicle_hours"
    ].agg(["min", "median", "max"])
    .round()
    .to_string()
)

print("\nVALIDATION PASSED")
print("21 project feasibility estimates generated.")

