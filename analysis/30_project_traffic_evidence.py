from pathlib import Path
import pandas as pd
import unicodedata

ROOT = Path("raw")
OUT = Path("analysis")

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

    path = ROOT / (
        f"antt_toll_plaza_traffic_volume_{year}.csv"
    )

    df = pd.read_csv(path, sep=None, engine="python")

    df.columns = df.columns.str.strip().str.lower()

    for col in [
        "concessionaria",
        "praca",
        "tipo_de_veiculo",
        "sentido"
    ]:
        df[col] = df[col].map(normalize)

    df["date"] = pd.to_datetime(
        df["mes_ano"],
        format="%Y-%m-%d",
        errors="coerce"
    )

    df["volume_total"] = pd.to_numeric(
        df["volume_total"],
        errors="coerce"
    )

    assert df["date"].notna().all()
    assert df["volume_total"].notna().all()
    assert (df["date"].dt.year == year).all()
    assert (df["volume_total"] >= 0).all()

    df = df[
        df["concessionaria"].isin(operators)
        & (df["tipo_de_veiculo"] == "COMERCIAL")
    ].copy()

    df["month"] = df["date"].dt.to_period("M")

    frames.append(df[[
        "concessionaria",
        "praca",
        "sentido",
        "month",
        "volume_total"
    ]])

traffic = pd.concat(frames, ignore_index=True)

monthly = (
    traffic.groupby([
        "concessionaria",
        "praca",
        "sentido",
        "month"
    ])["volume_total"]
    .sum()
    .reset_index(name="commercial_passages")
)

coverage = (
    monthly.groupby([
        "concessionaria",
        "praca",
        "sentido"
    ])["month"]
    .nunique()
    .reset_index(name="observed_months")
)

annual = monthly[
    monthly["month"].dt.year == 2023
].groupby([
    "concessionaria",
    "praca",
    "sentido"
])["commercial_passages"].sum().reset_index(
    name="commercial_passages_2023"
)

evidence = coverage.merge(
    annual,
    on=["concessionaria", "praca", "sentido"],
    how="left",
    validate="one_to_one"
)

evidence["complete_96_months"] = (
    evidence["observed_months"] == 96
)

evidence = evidence.sort_values(
    [
        "concessionaria",
        "praca",
        "sentido"
    ]
)

monthly.to_csv(
    "processed/project_directional_traffic.csv",
    index=False
)

evidence.to_csv(
    OUT / "30_project_traffic_evidence.csv",
    index=False
)

print("=" * 100)
print("OSSO PROJECT-LEVEL TRAFFIC EVIDENCE")
print("=" * 100)

print("\nOperators:", evidence["concessionaria"].nunique())

print("\nPLAZA AND DIRECTION COVERAGE")

print(evidence.to_string(index=False))

print("\nCOMPLETE HISTORICAL DIRECTIONAL SERIES")

complete = evidence[
    evidence["complete_96_months"]
]

print(
    complete.groupby("concessionaria")
    .agg(
        directional_series=("sentido", "size"),
        plazas=("praca", "nunique"),
        passages_2023=("commercial_passages_2023", "sum")
    )
    .to_string()
)

assert evidence["concessionaria"].nunique() == 7

print("\nVALIDATION PASSED")

