from pathlib import Path
import pandas as pd

RAW_DIR = Path("raw")

for file in sorted(RAW_DIR.glob("*traffic*.csv")):

    df = pd.read_csv(
        file,
        low_memory=False,
        keep_default_na=False
    )

    print("\n" + "=" * 80)
    print(f"FILE: {file.name}")
    print("=" * 80)

    print("\n1. COLLECTION METHODS")
    print(df["tipo_cobranca"].value_counts())

    print("\n2. VEHICLE TYPES")
    print(df["tipo_de_veiculo"].value_counts())

    print("\n3. DIRECTIONS")
    print(df["sentido"].value_counts())

    print("\n4. DATE VALUES")
    print(df["mes_ano"].value_counts().sort_index().to_string())

    print("\n5. TRAFFIC VOLUME STATISTICS")

    volume = pd.to_numeric(
        df["volume_total"],
        errors="coerce"
    )

    print(f"Raw total volume: {volume.sum():,.2f}")

    clean = df.drop_duplicates()

    clean_volume = pd.to_numeric(
        clean["volume_total"],
        errors="coerce"
    )

    print(f"Deduplicated total: {clean_volume.sum():,.2f}")
    print(f"Difference: {volume.sum() - clean_volume.sum():,.2f}")

    print(f"Invalid numeric values: {volume.isna().sum():,}")
    print(f"Zero values: {(volume == 0).sum():,}")
    print(f"Negative values: {(volume < 0).sum():,}")

    print("\n6. SAMPLE EXACT DUPLICATES")

    duplicates = df[df.duplicated(keep=False)]

    print(duplicates.head(10).to_string(index=False))

