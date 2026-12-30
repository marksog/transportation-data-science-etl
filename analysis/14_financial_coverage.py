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

def read_csv(path):
    for encoding in ["utf-8-sig", "cp1252", "latin1"]:
        try:
            return pd.read_csv(
                path,
                sep=None,
                engine="python",
                encoding=encoding,
                dtype=str,
                keep_default_na=False
            )
        except (UnicodeError, pd.errors.ParserError):
            continue

    raise ValueError(f"Cannot read {path}")

candidates = pd.read_csv(
    "analysis/13_candidate_concessionaires.csv"
)

operators = set(candidates["concessionaire"])

datasets = {
    "capex": "investimentos",
    "opex": "custos-operacionais"
}

results = {}

for label, folder in datasets.items():

    frames = []

    for path in Path(
        f"external/antt/{folder}"
    ).glob("*.csv"):

        df = read_csv(path)
        df.columns = [
            normalize(c).lower()
            for c in df.columns
        ]

        df["concessionaria"] = (
            df["concessionaria"].map(normalize)
        )

        df["ano"] = pd.to_numeric(
            df["ano"], errors="coerce"
        )

        df["source_file"] = path.name
        frames.append(df)

    data = pd.concat(frames, ignore_index=True)

    data = data[
        data["concessionaria"].isin(operators)
    ].copy()

    results[label] = data

    print("\n" + "=" * 80)
    print(label.upper())
    print("=" * 80)

    print("Year range:", data["ano"].min(),
          "-", data["ano"].max())

    print("\nRaw monetary value examples:")
    print(data["valor"].head(15).tolist())

    print("\nRepeated operator-year records:")
    repeated = data[
        data.duplicated(
            ["concessionaria", "ano"],
            keep=False
        )
    ]

    print(repeated.to_string(index=False))

    print("\nAnnual coverage:")

    coverage = pd.crosstab(
        data["concessionaria"],
        data["ano"]
    )

    print(coverage.to_string())

    coverage.to_csv(
        f"analysis/14_{label}_year_coverage.csv"
    )

    data.to_csv(
        f"processed/{label}_raw_candidates.csv",
        index=False
    )

print("\n" + "=" * 80)
print("COMMON FINANCIAL COVERAGE")
print("=" * 80)

records = []

for operator in sorted(operators):

    capex_years = set(
        results["capex"].loc[
            results["capex"]["concessionaria"] == operator,
            "ano"
        ].dropna().astype(int)
    )

    opex_years = set(
        results["opex"].loc[
            results["opex"]["concessionaria"] == operator,
            "ano"
        ].dropna().astype(int)
    )

    common = sorted(capex_years & opex_years)

    records.append({
        "concessionaire": operator,
        "capex_years": len(capex_years),
        "opex_years": len(opex_years),
        "common_years": len(common),
        "available_years": ",".join(map(str, common)),
        "complete_2019_2023": set(
            range(2019, 2024)
        ).issubset(common)
    })

summary = pd.DataFrame(records)

print(summary.to_string(index=False))

summary.to_csv(
    "analysis/14_financial_coverage.csv",
    index=False
)
