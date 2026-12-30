from pathlib import Path
import pandas as pd
import unicodedata

def normalize(value):
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(
        c for c in value
        if not unicodedata.combining(c)
    )
    return " ".join(value.upper().split())

frames = []

for path in sorted(Path("raw").glob("*traffic_volume*.csv")):

    df = pd.read_csv(path, keep_default_na=False)

    df["concessionaria"] = df["concessionaria"].map(normalize)
    df["praca"] = df["praca"].map(normalize)
    df["tipo_de_veiculo"] = df["tipo_de_veiculo"].map(normalize)

    df["date"] = pd.to_datetime(
        df["mes_ano"],
        format="%Y-%m-%d",
        errors="coerce"
    )

    expected_year = int(path.stem.split("_")[-1])

    if df["date"].isna().any():
        print(df.loc[df["date"].isna(), "mes_ano"].head(10))
        raise ValueError(f"Invalid dates in {path.name}")

    if df["date"].dt.year.ne(expected_year).any():
        raise ValueError(f"Year mismatch in {path.name}")

    print(
        f"{path.name}: "
        f"{df['date'].min()} to {df['date'].max()} | "
        f"{df['date'].dt.to_period('M').nunique()} months"
    )

    df["month"] = df["date"].dt.to_period("M")

    df["volume_total"] = pd.to_numeric(
        df["volume_total"],
        errors="coerce"
    )

    if df["date"].isna().any():
        raise ValueError(f"Invalid dates: {path.name}")

    if df["volume_total"].isna().any():
        raise ValueError(f"Invalid traffic values: {path.name}")

    frames.append(df)

traffic = pd.concat(frames, ignore_index=True)

commercial = traffic[
    traffic["tipo_de_veiculo"].eq("COMERCIAL")
].copy()

monthly = (
    commercial.groupby(
        ["concessionaria", "praca", "month"],
        as_index=False
    )
    .agg(commercial_volume=("volume_total", "sum"))
)

expected_months = set(
    pd.period_range("2016-01", "2023-12", freq="M")
)

coverage = (
    monthly.groupby(["concessionaria", "praca"])["month"]
    .agg(lambda x: set(x) == expected_months)
    .rename("complete_history")
    .reset_index()
)

stable = coverage[coverage["complete_history"]]

stable_monthly = monthly.merge(
    stable[["concessionaria", "praca"]],
    on=["concessionaria", "praca"],
    how="inner",
    validate="many_to_one"
)

operator_monthly = (
    stable_monthly.groupby(
        ["concessionaria", "month"],
        as_index=False
    )
    .agg(
        commercial_volume=("commercial_volume", "sum"),
        plaza_count=("praca", "nunique")
    )
)

operator_monthly["month"] = (
    operator_monthly["month"].dt.to_timestamp()
)

summary = (
    operator_monthly.groupby("concessionaria")
    .agg(
        months=("month", "nunique"),
        stable_plazas=("plaza_count", "max"),
        total_commercial_volume=("commercial_volume", "sum"),
        mean_monthly_volume=("commercial_volume", "mean")
    )
    .reset_index()
)

print("=" * 90)
print("FREIGHT FORECAST DATASET")
print("=" * 90)

print("Original records:", len(traffic))
print("Commercial records:", len(commercial))
print("Stable plazas:", len(stable))
print("Stable concessionaires:", len(summary))

print("\nCONCESSIONAIRE COVERAGE")
print(summary.round(2).to_string(index=False))

operator_monthly.to_csv(
    "processed/monthly_commercial_traffic.csv",
    index=False
)

summary.to_csv(
    "analysis/19_forecast_population.csv",
    index=False
)

print("\nForecast dataset prepared.")
