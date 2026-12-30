from pathlib import Path
import shutil
import pandas as pd
from openpyxl import load_workbook

root = Path("processed/business")
path = root / "osso_evidence_working.xlsx"

backup = root / "osso_evidence_before_engineering.xlsx"
shutil.copy2(path, backup)

projects = pd.read_csv(
    root / "osso_project_register.csv"
)

resources = pd.read_csv(
    root / "osso_resource_availability.csv"
)

# Prototype allocation rules.
# Order: civil, electrical, traffic, incident.

allocation = {
    ("TOLL_MODERNIZATION", 1): (0, 1, 0, 0),
    ("TOLL_MODERNIZATION", 2): (0, 1, 1, 0),

    ("CLIMBING_LANES", 2): (1, 0, 1, 0),
    ("CLIMBING_LANES", 3): (2, 0, 1, 0),
    ("CLIMBING_LANES", 4): (3, 0, 1, 0),

    ("HIGHWAY_EXPANSION", 3): (2, 0, 1, 0),
    ("HIGHWAY_EXPANSION", 4): (3, 0, 1, 0),
    ("HIGHWAY_EXPANSION", 5): (3, 1, 1, 0),
    ("HIGHWAY_EXPANSION", 6): (4, 1, 1, 0),

    ("INCIDENT_RESPONSE", 1): (0, 0, 0, 1),
    ("INCIDENT_RESPONSE", 2): (0, 1, 0, 1)
}

wb = load_workbook(path)
ws = wb["Engineering"]

lookup = projects.set_index("project_id")

assert ws.max_row == 22

for row in range(2, ws.max_row + 1):

    project_id = ws.cell(row, 1).value
    project = lookup.loc[project_id]

    key = (
        project["project_type"],
        int(project["engineering_teams"])
    )

    teams = allocation[key]

    assert sum(teams) == int(
        project["engineering_teams"]
    )

    values = [
        1,
        36,
        *teams,
        "CONTINUOUS_CONSTRUCTION",
        "Provisional resource allocation for internal testing"
    ]

    for col, value in enumerate(values, start=5):
        ws.cell(row, col, value)

wb.save(path)

engineering = pd.read_excel(
    path,
    sheet_name="Engineering"
)

team_columns = [
    "civil_teams",
    "electrical_teams",
    "traffic_management_teams",
    "incident_response_teams"
]

engineering["total_teams"] = (
    engineering[team_columns].sum(axis=1)
)

engineering["latest_start_month"] = (
    engineering["latest_completion_month"]
    - engineering["duration_months"] + 1
)

check = engineering.merge(
    projects[["project_id", "engineering_teams"]],
    on="project_id",
    validate="one_to_one"
)

assert len(engineering) == 21
assert engineering["project_id"].is_unique
assert not engineering.isna().any().any()

assert (
    check["total_teams"] ==
    check["engineering_teams"]
).all()

assert (
    engineering["latest_start_month"] >=
    engineering["earliest_start_month"]
).all()

assert (engineering[team_columns] >= 0).all().all()

for col in team_columns:
    assert (
        engineering[col] <= resources[col].min()
    ).all(), f"Individual resource requirement exceeds capacity: {col}"

engineering.to_csv(
    root / "osso_engineering_prototype.csv",
    index=False
)

print("=" * 90)
print("OSSO ENGINEERING PROTOTYPE")
print("=" * 90)

print(engineering[[
    "project_id",
    "duration_months",
    "earliest_start_month",
    "latest_start_month",
    *team_columns,
    "total_teams"
]].to_string(index=False))

print("\nTOTAL PROJECTS:", len(engineering))
print("MISSING VALUES:", engineering.isna().sum().sum())

print("\nENGINEERING VALIDATION PASSED")
print("Workbook updated:", path)
print("Backup created:", backup)
