from pathlib import Path
import pandas as pd
import unicodedata
import re

def normalize(value):
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(
        c for c in value
        if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", " ", value).strip().upper()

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
        except Exception:
            continue

    raise ValueError(f"Cannot read {path}")

sources = {
    "traffic": sorted(
        Path("raw").glob("*traffic_volume*.csv")
    ),
    "revenue": sorted(
        Path("external/antt/receita-por-praca").glob("*.csv")
    ),
    "capex": sorted(
        Path("external/antt/investimentos").glob("*.csv")
    ),
    "opex": sorted(
        Path("external/antt/custos-operacionais").glob("*.csv")
    ),
    "authorizations": sorted(
        Path("external/antt/autorizacao-investimento").glob("*.csv")
    ),
    "completions": sorted(
        Path("external/antt/encerramento-investimentos").glob("*.csv")
    ),
    "booths": sorted(
        Path("external/antt/cabine").glob("*.csv")
    ),
    "lanes": sorted(
        Path("external/antt/tipo-faixa").glob("*.csv")
    )
}

coverage = {}

for source, files in sources.items():

    operators = set()

    print(f"\nSOURCE: {source}")
    print("-" * 60)

    for path in files:

        df = read_csv(path)

        columns = {
            normalize(c): c for c in df.columns
        }

        col = columns.get("CONCESSIONARIA")

        if col is None:
            print(f"No operator column: {path.name}")
            continue

        names = {
            normalize(v)
            for v in df[col]
            if str(v).strip()
        }

        operators.update(names)

        print(
            f"{path.name}: "
            f"{len(df):,} rows, "
            f"{len(names)} operators"
        )

    coverage[source] = operators

    print(f"Total unique operators: {len(operators)}")

all_operators = sorted(set().union(*coverage.values()))

records = []

for operator in all_operators:

    row = {"concessionaire": operator}

    for source, operators in coverage.items():
        row[source] = int(operator in operators)

    row["sources_available"] = sum(
        row[source] for source in sources
    )

    records.append(row)

matrix = pd.DataFrame(records)

matrix = matrix.sort_values(
    ["sources_available", "concessionaire"],
    ascending=[False, True]
)

matrix.to_csv(
    "analysis/10_concessionaire_coverage.csv",
    index=False
)

print("\n" + "=" * 100)
print("CONCESSIONAIRE COVERAGE MATRIX")
print("=" * 100)

print(matrix.to_string(index=False))

print("\nCOVERAGE SUMMARY")

print(matrix["sources_available"].value_counts().sort_index())

core_sources = [
    "traffic",
    "revenue",
    "capex",
    "opex",
    "authorizations",
    "completions"
]

eligible = matrix[
    matrix[core_sources].eq(1).all(axis=1)
]

print("\nOPERATORS PRESENT IN ALL SIX CORE SOURCES")
print("=" * 100)

print(eligible.to_string(index=False))
print("\nTotal:", len(eligible))
