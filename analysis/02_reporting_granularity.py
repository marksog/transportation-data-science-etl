from pathlib import Path
import pandas as pd

RAW_DIR = Path("raw")

KEY = [
    "concessionaria",
    "mes_ano",
    "sentido",
    "praca",
    "tipo_cobranca",
    "categoria",
    "tipo_de_veiculo"
]

for file in sorted(RAW_DIR.glob("*traffic*.csv")):

    df = pd.read_csv(file, low_memory=False)

    print("\n" + "=" * 80)
    print(f"FILE: {file.name}")
    print("=" * 80)

    df["volume_total"] = pd.to_numeric(
        df["volume_total"], errors="coerce"
    )

    dates = pd.to_datetime(
        df["mes_ano"], errors="coerce"
    )

    # Investigate reporting dates
    print("\n1. DATE GRANULARITY")

    print(f"Invalid dates: {dates.isna().sum():,}")
    print(f"First date: {dates.min()}")
    print(f"Last date: {dates.max()}")
    print(f"First-of-month records: {(dates.dt.day == 1).sum():,}")
    print(f"Other-day records: {(dates.dt.day > 1).sum():,}")

    print("\nRecords by day of month:")
    print(dates.dt.day.value_counts().sort_index())

    # Investigate candidate key
    print("\n2. CANDIDATE KEY ANALYSIS")

    groups = df.groupby(KEY, dropna=False).agg(
        records=("volume_total", "size"),
        unique_volumes=("volume_total", "nunique"),
        total_volume=("volume_total", "sum")
    ).reset_index()

    repeated = groups[groups["records"] > 1]

    conflicting = repeated[
        repeated["unique_volumes"] > 1
    ]

    print(f"Total rows: {len(df):,}")
    print(f"Unique candidate keys: {len(groups):,}")
    print(f"Repeated keys: {len(repeated):,}")
    print(f"Repeated keys with different volumes: {len(conflicting):,}")

    print("\n3. RECORDS PER CANDIDATE KEY")

    print(
        groups["records"]
        .value_counts()
        .sort_index()
        .to_string()
    )

    print("\n4. OPERATORS WITH REPEATED KEYS")

    print(
        repeated.groupby("concessionaria")
        .agg(
            repeated_keys=("records", "size"),
            max_records_per_key=("records", "max"),
            total_volume=("total_volume", "sum")
        )
        .sort_values("repeated_keys", ascending=False)
        .head(15)
        .to_string()
    )

    print("\n5. OPERATORS REPORTING NON-FIRST-OF-MONTH DATES")

    non_first = df[dates.dt.day > 1]

    print(
        non_first.groupby("concessionaria")
        .agg(
            records=("volume_total", "size"),
            unique_dates=("mes_ano", "nunique"),
            total_volume=("volume_total", "sum")
        )
        .sort_values("records", ascending=False)
        .to_string()
    )

    print("\n6. SAMPLE HIGH-MULTIPLICITY KEYS")

    print(
        repeated.sort_values("records", ascending=False)
        .head(10)
        .to_string(index=False)
    )

    print("\n7. FRACTIONAL TRAFFIC VOLUMES")

    fractional = df[
        df["volume_total"].notna()
        & (df["volume_total"] % 1 != 0)
    ]

    print(f"Fractional records: {len(fractional):,}")

    if not fractional.empty:
        print(fractional.head(10).to_string(index=False))

