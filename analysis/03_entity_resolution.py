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

    value = re.sub(r"\s+", " ", value)

    return value.strip()


# Load toll plaza registry
registry = pd.read_csv(
    RAW_DIR / "antt_toll_plaza_register.csv",
    low_memory=False
)

registry["operator_key"] = registry["concessionaria"].map(normalize)
registry["plaza_key"] = registry["praca_de_pedagio"].map(normalize)

KEY = ["operator_key", "plaza_key"]

print("=" * 80)
print("REGISTRY ANALYSIS")
print("=" * 80)

print(f"Registry rows: {len(registry):,}")
print(f"Unique operators: {registry['operator_key'].nunique():,}")
print(f"Unique plazas: {registry['plaza_key'].nunique():,}")

print(
    f"Unique operator/plaza combinations: "
    f"{len(registry[KEY].drop_duplicates()):,}"
)

print("\n1. REGISTRY STATUS")
print(registry["situacao"].value_counts())

print("\n2. DUPLICATE REGISTRY KEYS")

duplicates = registry[
    registry.duplicated(KEY, keep=False)
]

print(
    duplicates[
        [
            "concessionaria",
            "praca_de_pedagio",
            "rodovia",
            "uf",
            "sentido",
            "situacao",
            "latitude",
            "longitude"
        ]
    ].to_string(index=False)
)

registry_keys = set(
    registry[KEY].itertuples(index=False, name=None)
)

summary = []

# Investigate annual traffic files
for file in sorted(RAW_DIR.glob("*traffic*.csv")):

    df = pd.read_csv(file, low_memory=False)

    df["operator_key"] = df["concessionaria"].map(normalize)
    df["plaza_key"] = df["praca"].map(normalize)

    df["volume_total"] = pd.to_numeric(
        df["volume_total"],
        errors="coerce"
    )

    df["matched"] = [
        key in registry_keys
        for key in df[KEY].itertuples(index=False, name=None)
    ]

    matched = df[df["matched"]]
    unmatched = df[~df["matched"]]

    entities = df[KEY].drop_duplicates()
    matched_entities = matched[KEY].drop_duplicates()

    total_volume = df["volume_total"].sum()
    matched_volume = matched["volume_total"].sum()

    entity_rate = len(matched_entities) / len(entities)
    row_rate = len(matched) / len(df)
    volume_rate = matched_volume / total_volume

    print("\n" + "=" * 80)
    print(file.name)
    print("=" * 80)

    print(f"Traffic rows: {len(df):,}")
    print(f"Unique entities: {len(entities):,}")
    print(f"Matched entities: {len(matched_entities):,}")
    print(f"Entity match rate: {entity_rate:.2%}")
    print(f"Row match rate: {row_rate:.2%}")
    print(f"Traffic volume match rate: {volume_rate:.2%}")

    print("\nUNMATCHED OPERATOR/PLAZA COMBINATIONS")

    print(
        unmatched.groupby(["concessionaria", "praca"])
        .agg(
            records=("volume_total", "size"),
            volume=("volume_total", "sum")
        )
        .sort_values("volume", ascending=False)
        .head(20)
        .to_string()
    )

    summary.append({
        "year": file.stem.split("_")[-1],
        "traffic_rows": len(df),
        "unique_entities": len(entities),
        "matched_entities": len(matched_entities),
        "entity_match_pct": round(entity_rate * 100, 2),
        "row_match_pct": round(row_rate * 100, 2),
        "volume_match_pct": round(volume_rate * 100, 2)
    })

print("\n" + "=" * 80)
print("ANNUAL MATCHING SUMMARY")
print("=" * 80)

print(pd.DataFrame(summary).to_string(index=False))

