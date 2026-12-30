from pathlib import Path
import pandas as pd
import unicodedata
import re

RAW_DIR = Path("raw")


def normalize(value):
    value = str(value).strip().casefold()
    value = unicodedata.normalize("NFKD", value)

    value = "".join(
        c for c in value
        if not unicodedata.combining(c)
    )

    return re.sub(r"\s+", " ", value).strip()


frames = []

for file in sorted(RAW_DIR.glob("*traffic*.csv")):

    df = pd.read_csv(file, low_memory=False)

    df["file_year"] = int(file.stem.split("_")[-1])

    df["operator_key"] = df["concessionaria"].map(normalize)
    df["plaza_key"] = df["praca"].map(normalize)

    df["vehicle_key"] = df["tipo_de_veiculo"].map(normalize)

    df["volume_total"] = pd.to_numeric(
        df["volume_total"],
        errors="coerce"
    )

    df["date"] = pd.to_datetime(
        df["mes_ano"],
        errors="coerce"
    )

    df["month"] = df["date"].dt.to_period("M")

    frames.append(df)

traffic = pd.concat(frames, ignore_index=True)

KEY = ["operator_key", "plaza_key"]

print("=" * 80)
print("HISTORICAL COVERAGE ANALYSIS")
print("=" * 80)

print(f"Total records: {len(traffic):,}")

print(
    f"Unique operator/plaza entities: "
    f"{len(traffic[KEY].drop_duplicates()):,}"
)

print("\n1. ANNUAL COVERAGE")

annual = traffic.groupby("file_year").agg(
    records=("volume_total", "size"),
    operators=("operator_key", "nunique"),
    reported_volume=("volume_total", "sum")
)

annual["entities"] = (
    traffic[["file_year"] + KEY]
    .drop_duplicates()
    .groupby("file_year")
    .size()
)

print(annual.to_string())

print("\n2. ENTITY REPORTING HISTORY")

coverage = traffic.groupby(KEY).agg(
    first_year=("file_year", "min"),
    last_year=("file_year", "max"),
    years_reported=("file_year", "nunique"),
    months_reported=("month", "nunique"),
    reported_volume=("volume_total", "sum")
).reset_index()

print("\nNumber of entities by years reported:")

print(
    coverage["years_reported"]
    .value_counts()
    .sort_index()
    .to_string()
)

print("\n3. ENTITIES REPORTING ALL EIGHT YEARS")

continuous = coverage[
    coverage["years_reported"] == 8
]

print(f"Entities: {len(continuous):,}")

print(
    continuous.sort_values(
        "reported_volume",
        ascending=False
    )
    .head(20)
    .to_string(index=False)
)

print("\n4. ENTITIES WITH ALL 96 REPORTING MONTHS")

complete = continuous[
    continuous["months_reported"] == 96
]

print(f"Entities: {len(complete):,}")

print(
    complete.sort_values(
        "reported_volume",
        ascending=False
    )
    .head(20)
    .to_string(index=False)
)

print("\n5. NEWLY OBSERVED ENTITIES BY YEAR")

print(
    coverage["first_year"]
    .value_counts()
    .sort_index()
    .to_string()
)

print("\n6. ANNUAL VEHICLE TYPE VOLUMES")

vehicle = traffic.pivot_table(
    index="file_year",
    columns="vehicle_key",
    values="volume_total",
    aggfunc="sum",
    fill_value=0
)

print(vehicle.to_string())

print("\n7. MONTHLY REPORTING COMPLETENESS")

monthly = traffic.groupby(
    KEY + ["file_year"]
).agg(
    months_reported=("month", "nunique"),
    reported_volume=("volume_total", "sum")
).reset_index()

print(
    monthly.groupby(
        ["file_year", "months_reported"]
    ).size().to_string()
)

print("\n8. DATE AND FILE YEAR CONSISTENCY")

print(f"Invalid dates: {traffic['date'].isna().sum():,}")

mismatch = traffic[
    traffic["date"].notna()
    & (traffic["date"].dt.year != traffic["file_year"])
]

print(f"Date/year mismatches: {len(mismatch):,}")

print("\n9. SAVE COVERAGE RESULTS")

coverage.to_csv(
    "analysis/04_entity_coverage.csv",
    index=False
)

monthly.to_csv(
    "analysis/04_monthly_coverage.csv",
    index=False
)

print("Coverage files saved successfully.")

