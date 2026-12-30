from pathlib import Path
import pandas as pd

ROOT = Path("external/antt")

def read_csv(path):
    for encoding in ["utf-8-sig", "cp1252", "latin1"]:
        try:
            df = pd.read_csv(
                path,
                sep=None,
                engine="python",
                encoding=encoding,
                dtype=str,
                keep_default_na=False
            )
            return df, encoding
        except Exception:
            continue

    raise ValueError("Unable to parse CSV")

summary = []

for path in sorted(ROOT.rglob("*.csv")):

    print("\n" + "=" * 100)
    print("DATASET:", path.parent.name)
    print("FILE:", path.name)
    print("=" * 100)

    try:
        df, encoding = read_csv(path)

        print("Encoding:", encoding)
        print("Rows:", f"{len(df):,}")
        print("Columns:", len(df.columns))
        print("Exact duplicates:", df.duplicated().sum())

        print("\nCOLUMN PROFILE")
        print("-" * 80)

        for col in df.columns:

            values = df[col].astype(str).str.strip()
            missing = values.eq("").sum()

            print(f"\nColumn: {col}")
            print("  Unique:", values.nunique())
            print("  Blank:", missing)
            print(
                "  Examples:",
                values[values.ne("")].unique()[:5].tolist()
            )

        print("\nFIRST THREE RECORDS")
        print(df.head(3).to_string(index=False))

        summary.append({
            "dataset": path.parent.name,
            "filename": path.name,
            "rows": len(df),
            "columns": len(df.columns),
            "duplicates": df.duplicated().sum(),
            "encoding": encoding,
            "size_bytes": path.stat().st_size,
            "status": "success"
        })

    except Exception as exc:

        print("ERROR:", exc)

        summary.append({
            "dataset": path.parent.name,
            "filename": path.name,
            "status": str(exc)
        })

summary_df = pd.DataFrame(summary)

summary_df.to_csv(
    "analysis/08_external_data_summary.csv",
    index=False
)

print("\n" + "=" * 100)
print("FINAL SUMMARY")
print("=" * 100)

print(summary_df.to_string(index=False))
