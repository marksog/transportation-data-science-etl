from pathlib import Path

import pandas as pd

for file in sorted(Path("raw").glob("*.csv")):
    df = pd.read_csv(file, low_memory=False)
    print("=" * 75)
    print(f"File: {file.name}")
    print(f"Rows: {len(df):,}")
    print(f"Columns: {len(df.columns)}")
    print(f"Duplicate rows: {df.duplicated().sum():,}")
    print("\nMissing values:")
    print(df.isna().sum())
    print("\nUnique values per column:")
    print(df.nunique())
    print()