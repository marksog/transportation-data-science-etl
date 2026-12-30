from pathlib import Path
import unicodedata
import pandas as pd

root = Path("processed/business")

def normalize(value):
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(
        c for c in value
        if not unicodedata.combining(c)
    )
    return " ".join(value.upper().split())

workbook = root / "osso_evidence_working.xlsx"

projects = pd.read_csv(
    root / "osso_project_register.csv"
)

traffic = pd.read_csv(
    "processed/monthly_total_directional_traffic.csv"
)

traffic["year"] = pd.to_datetime(
    traffic["month"]
).dt.year

sheets = [
    "Toll Operations",
    "Climbing Lanes",
    "Highway Expansion",
    "Incident Response"
]

frames = []

for sheet in sheets:

    df = pd.read_excel(
        workbook,
        sheet_name=sheet
    )

    df = df[[
        "project_id",
        "concessionaria",
        "reference_plaza",
        "affected_direction"
    ]].copy()

    df["source_sheet"] = sheet

    frames.append(df)

mapping = pd.concat(
    frames,
    ignore_index=True
)

assert len(mapping) == 21
assert mapping["project_id"].is_unique

assert set(mapping["project_id"]) == set(
    projects["project_id"]
)

assert not mapping.isna().any().any()

for col in [
    "concessionaria",
    "reference_plaza",
    "affected_direction"
]:
    mapping[col] = mapping[col].map(normalize)

records = []
failures = []
monthly_frames = []

for project in mapping.to_dict("records"):

    selected = traffic[
        (
            traffic["concessionaria"]
            == project["concessionaria"]
        )
        & (
            traffic["praca"]
            == project["reference_plaza"]
        )
    ].copy()

    direction = project["affected_direction"]

    if direction == "BOTH":
        expected = {"CRESCENTE", "DECRESCENTE"}
    elif direction in {"CRESCENTE", "DECRESCENTE"}:
        expected = {direction}
    else:
        raise ValueError(f"Invalid direction: {direction}")

    selected = selected[
        selected["sentido"].isin(expected)
    ].copy()

    actual = set(selected["sentido"])

    if actual != expected:

        failures.append({
            "project_id": project["project_id"],
            "reference_plaza": project["reference_plaza"],
            "reason": "Missing reference plaza or direction"
        })

        continue

    coverage = selected.groupby(
        "sentido"
    )["month"].nunique()

    if not coverage.eq(96).all():

        failures.append({
            "project_id": project["project_id"],
            "reference_plaza": project["reference_plaza"],
            "reason": "Incomplete historical coverage"
        })

        continue

    vehicle_columns = [
        "commercial_passages",
        "passenger_passages",
        "motorcycle_passages"
    ]

    if selected[vehicle_columns].isna().any().any():

        failures.append({
            "project_id": project["project_id"],
            "reference_plaza": project["reference_plaza"],
            "reason": "Missing vehicle category values"
        })

        continue

    annual = selected.groupby(
        "year"
    )[vehicle_columns].sum()

    commercial_2019 = annual.loc[
        2019, "commercial_passages"
    ]

    commercial_2023 = annual.loc[
        2023, "commercial_passages"
    ]

    if commercial_2019 <= 0 or commercial_2023 <= 0:

        failures.append({
            "project_id": project["project_id"],
            "reference_plaza": project["reference_plaza"],
            "reason": "Nonpositive commercial baseline"
        })

        continue

    cagr = (
        (commercial_2023 / commercial_2019)
        ** (1 / 4) - 1
    )

    records.append({
        **project,
        "directions_matched": len(actual),
        "commercial_passages_2019": commercial_2019,
        "commercial_passages_2023": commercial_2023,
        "passenger_passages_2023": annual.loc[
            2023, "passenger_passages"
        ],
        "motorcycle_passages_2023": annual.loc[
            2023, "motorcycle_passages"
        ],
        "commercial_cagr_pct": cagr * 100
    })

    selected["project_id"] = project["project_id"]

    monthly_frames.append(selected)

result = pd.DataFrame(records)

print("=" * 90)
print("OSSO PROJECT TRAFFIC MAPPING")
print("=" * 90)

print("\nSUCCESSFUL PROJECT MAPPINGS")

if not result.empty:

    print(result[[
        "project_id",
        "reference_plaza",
        "affected_direction",
        "commercial_passages_2023",
        "commercial_cagr_pct"
    ]].round(2).to_string(index=False))

print("\nTOTAL PROJECTS:", len(mapping))
print("SUCCESSFUL MAPPINGS:", len(result))
print("FAILED MAPPINGS:", len(failures))

if failures:

    print("\nMAPPING FAILURES")
    print(pd.DataFrame(failures).to_string(index=False))

    raise SystemExit(
        "Resolve mapping failures before benefit modeling."
    )

result.to_csv(
    "analysis/40_project_traffic_mapping.csv",
    index=False
)

monthly = pd.concat(
    monthly_frames,
    ignore_index=True
)

monthly.to_csv(
    "processed/project_monthly_traffic.csv",
    index=False
)

print("\nPROJECT MONTHLY RECORDS:", len(monthly))

print("\nPROJECT TRAFFIC MAPPING COMPLETE")
