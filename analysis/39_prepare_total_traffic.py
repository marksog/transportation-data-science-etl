from pathlib import Path
import unicodedata
import pandas as pd
import numpy as np

def normalize(value):
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(
        c for c in value
        if not unicodedata.combining(c)
    )
    return " ".join(value.upper().split())

projects = pd.read_csv(
    "processed/business/osso_project_register.csv"
)

operators = set(
    projects["concessionaria"].map(normalize)
)

frames = []

for year in range(2016, 2024):

    path = Path(
        f"raw/antt_toll_plaza_traffic_volume_{year}.csv"
    )

    for encoding in ["utf-8-sig", "cp1252", "latin1"]:
        try:
            df = pd.read_csv(
                path,
                sep=None,
                engine="python",
                encoding=encoding
            )
            break
        except UnicodeDecodeError:
            continue

    df.columns = [
        normalize(c).lower()
        for c in df.columns
    ]

    for col in [
        "concessionaria",
        "praca",
        "sentido",
        "tipo_de_veiculo"
    ]:
        df[col] = df[col].map(normalize)

    df = df[
        df["concessionaria"].isin(operators)
    ].copy()

    dates = pd.to_datetime(
        df["mes_ano"],
        format="%Y-%m-%d",
        errors="coerce"
    )

    assert dates.notna().all(), (
        f"Invalid dates in {year}"
    )

    assert dates.dt.year.eq(year).all()

    df["month"] = (
        dates.dt.to_period("M").astype(str)
    )

    df["volume_total"] = pd.to_numeric(
        df["volume_total"],
        errors="coerce"
    )

    assert df["volume_total"].notna().all()
    assert np.isfinite(df["volume_total"]).all()
    assert df["volume_total"].ge(0).all()

    frames.append(df[[
        "concessionaria",
        "praca",
        "sentido",
        "month",
        "tipo_de_veiculo",
        "volume_total"
    ]])

traffic = pd.concat(
    frames,
    ignore_index=True
)

print("RAW SELECTED RECORDS:", len(traffic))

print("\nVEHICLE CATEGORIES")
print(
    traffic["tipo_de_veiculo"]
    .value_counts().to_string()
)

print("\nDIRECTION CATEGORIES")
print(
    traffic["sentido"]
    .value_counts().to_string()
)

assert set(traffic["tipo_de_veiculo"]).issubset({
    "COMERCIAL",
    "PASSEIO",
    "MOTO"
})

monthly = traffic.groupby([
    "concessionaria",
    "praca",
    "sentido",
    "month",
    "tipo_de_veiculo"
])["volume_total"].sum().unstack()

monthly = monthly.reindex(
    columns=["COMERCIAL", "PASSEIO", "MOTO"]
)

monthly = monthly.reset_index()

monthly = monthly.rename(columns={
    "COMERCIAL": "commercial_passages",
    "PASSEIO": "passenger_passages",
    "MOTO": "motorcycle_passages"
})

monthly.columns.name = None

vehicle_columns = [
    "commercial_passages",
    "passenger_passages",
    "motorcycle_passages"
]

monthly["complete_vehicle_categories"] = (
    monthly[vehicle_columns]
    .notna().all(axis=1)
)

monthly["total_passages"] = (
    monthly[vehicle_columns]
    .sum(axis=1, min_count=3)
)

monthly.to_csv(
    "processed/monthly_total_directional_traffic.csv",
    index=False
)

coverage = monthly.groupby([
    "concessionaria",
    "praca",
    "sentido"
]).agg(
    observed_months=("month", "nunique"),
    complete_months=(
        "complete_vehicle_categories", "sum"
    )
).reset_index()

coverage["complete_96_months"] = (
    coverage["observed_months"].eq(96)
    & coverage["complete_months"].eq(96)
)

coverage.to_csv(
    "analysis/39_total_traffic_coverage.csv",
    index=False
)

print("\nCOVERAGE BY OPERATOR")

print(
    coverage.groupby("concessionaria").agg(
        directional_entities=("praca", "size"),
        complete_entities=("complete_96_months", "sum")
    ).to_string()
)

print("\nMONTHLY DIRECTIONAL RECORDS:", len(monthly))

print(
    "INCOMPLETE VEHICLE CATEGORY RECORDS:",
    (~monthly["complete_vehicle_categories"]).sum()
)

print(
    "COMPLETE 96-MONTH DIRECTIONAL ENTITIES:",
    coverage["complete_96_months"].sum()
)

print("\nTOTAL TRAFFIC PREPARATION COMPLETE")
