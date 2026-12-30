from pathlib import Path
import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

root = Path("processed/business")

projects = pd.read_csv(
    root / "osso_project_register.csv"
)

traffic = pd.read_csv(
    "analysis/30_project_traffic_evidence.csv"
)

output = root / "osso_evidence_working.xlsx"

templates = {
    "Toll Operations": (
        "TOLL_MODERNIZATION",
        [
            "reference_plaza",
            "affected_direction",
            "eligible_passage_pct",
            "existing_processing_seconds",
            "improved_processing_seconds",
            "initial_adoption_pct",
            "mature_adoption_pct",
            "adoption_years"
        ]
    ),
    "Climbing Lanes": (
        "CLIMBING_LANES",
        [
            "reference_plaza",
            "affected_direction",
            "section_length_km",
            "existing_truck_speed_kmh",
            "improved_truck_speed_kmh",
            "affected_truck_pct"
        ]
    ),
    "Highway Expansion": (
        "HIGHWAY_EXPANSION",
        [
            "reference_plaza",
            "affected_direction",
            "section_length_km",
            "existing_capacity_pce_hour",
            "proposed_capacity_pce_hour",
            "peak_period_hours",
            "peak_demand_share_pct",
            "commercial_vehicle_pce",
            "affected_passage_pct"
        ]
    ),
    "Incident Response": (
        "INCIDENT_RESPONSE",
        [
            "reference_plaza",
            "affected_direction",
            "annual_incidents",
            "existing_clearance_minutes",
            "improved_clearance_minutes",
            "commercial_arrivals_per_hour",
            "operational_availability_pct"
        ]
    )
}

with pd.ExcelWriter(
    output,
    engine="openpyxl"
) as writer:

    projects.to_excel(
        writer,
        sheet_name="Project Register",
        index=False
    )

    traffic.to_excel(
        writer,
        sheet_name="Traffic Reference",
        index=False
    )

    for sheet, (category, columns) in templates.items():

        subset = projects.loc[
            projects["project_type"] == category,
            ["project_id", "concessionaria"]
        ].copy()

        for column in columns:
            subset[column] = None

        subset.to_excel(
            writer,
            sheet_name=sheet,
            index=False
        )

    engineering = projects[[
        "project_id",
        "concessionaria",
        "project_type",
        "duration_months"
    ]].copy()

    for column in [
        "earliest_start_month",
        "latest_completion_month",
        "civil_teams",
        "electrical_teams",
        "traffic_management_teams",
        "incident_response_teams",
        "construction_restrictions",
        "engineering_notes"
    ]:
        engineering[column] = None

    engineering.to_excel(
        writer,
        sheet_name="Engineering",
        index=False
    )

    pd.DataFrame(columns=[
        "project_id",
        "related_project_id",
        "relationship",
        "minimum_lag_months",
        "business_reason"
    ]).to_excel(
        writer,
        sheet_name="Dependencies",
        index=False
    )

    for ws in writer.book.worksheets:

        ws.freeze_panes = "C2"
        ws.auto_filter.ref = ws.dimensions

        for cell in ws[1]:
            cell.font = Font(
                bold=True,
                color="FFFFFF"
            )
            cell.fill = PatternFill(
                "solid",
                fgColor="17365D"
            )
            cell.alignment = Alignment(
                wrap_text=True,
                vertical="center"
            )

        ws.row_dimensions[1].height = 42

        for cells in ws.columns:

            width = max(
                len(str(cell.value or ""))
                for cell in cells
            )

            ws.column_dimensions[
                get_column_letter(cells[0].column)
            ].width = min(max(width + 3, 18), 38)

print(f"Workbook created: {output}")
print("Projects:", len(projects))
print("Traffic reference rows:", len(traffic))
print("Worksheets: 8")
print("STATUS: Evidence templates prepared")
