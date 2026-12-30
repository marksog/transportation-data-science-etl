from pathlib import Path
import unicodedata
import numpy as np
import pandas as pd

def normalize(value):
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(
        c for c in value
        if not unicodedata.combining(c)
    )
    return " ".join(value.upper().split())

def load(dataset):
    paths = sorted(
        Path(f"external/antt/{dataset}").glob("*.csv")
    )

    if len(paths) != 1:
        raise ValueError(
            f"Expected one CSV for {dataset}: {paths}"
        )

    for encoding in ["utf-8-sig", "cp1252", "latin1"]:
        try:
            df = pd.read_csv(
                paths[0],
                sep=None,
                engine="python",
                encoding=encoding,
                dtype=str,
                keep_default_na=False
            )
            df.columns = [
                normalize(c).lower() for c in df.columns
            ]
            return df
        except UnicodeDecodeError:
            continue

    raise ValueError(f"Cannot read {dataset}")

def prepare_segments(df):
    df = df.copy()

    for col in [
        "concessionaria",
        "rodovia_uf",
        "sentido"
    ]:
        df[col] = df[col].map(normalize)

    for col in ["km_m_inicial", "km_m_final"]:
        df[col] = pd.to_numeric(
            df[col].str.replace(",", ".", regex=False),
            errors="coerce"
        )

    if df[["km_m_inicial", "km_m_final"]].isna().any().any():
        raise ValueError("Invalid kilometer coordinates")

    df["start"] = df[
        ["km_m_inicial", "km_m_final"]
    ].min(axis=1)

    df["end"] = df[
        ["km_m_inicial", "km_m_final"]
    ].max(axis=1)

    return df

roads = prepare_segments(load("pista-principal"))
features = prepare_segments(load("tipo-faixa"))
booths = load("cabine")

roads["lanes"] = pd.to_numeric(
    roads["numero_de_faixas"],
    errors="coerce"
)

if roads["lanes"].isna().any() or roads["lanes"].le(0).any():
    raise ValueError("Invalid lane counts")

features["tipo_de_faixa"] = (
    features["tipo_de_faixa"].map(normalize)
)

features["tipo_de_pista"] = (
    features["tipo_de_pista"].map(normalize)
)

third = features[
    features["tipo_de_faixa"].eq("TERCEIRA FAIXA")
    & features["tipo_de_pista"].eq("PRINCIPAL")
].drop_duplicates()

keys = [
    "concessionaria",
    "rodovia_uf",
    "sentido",
    "ano_do_pnv_snv"
]

third_groups = {
    key: group
    for key, group in third.groupby(keys)
}

records = []

for key, group in roads.groupby(keys):

    starts = group["start"].to_numpy()
    ends = group["end"].to_numpy()
    lanes = group["lanes"].to_numpy()

    extra = third_groups.get(key)

    boundaries = np.unique(
        np.concatenate([starts, ends])
    )

    total_km = 0
    single_km = 0
    lane_km = 0
    conflict_km = 0
    overlap_km = 0
    third_lane_km = 0

    for left, right in zip(
        boundaries[:-1], boundaries[1:]
    ):

        length = right - left
        midpoint = (left + right) / 2

        active = (
            (starts <= midpoint)
            & (ends > midpoint)
        )

        if not active.any():
            continue

        total_km += length

        active_lanes = np.unique(lanes[active])

        if active.sum() > 1:
            overlap_km += length

        if len(active_lanes) > 1:
            conflict_km += length
        else:
            lane_count = active_lanes[0]
            lane_km += length * lane_count

            if lane_count == 1:
                single_km += length

        if extra is not None:

            intersections = []

            for a, b in zip(
                extra["start"], extra["end"]
            ):
                lo = max(left, a)
                hi = min(right, b)

                if hi > lo:
                    intersections.append((lo, hi))

            merged = []

            for a, b in sorted(intersections):
                if merged and a <= merged[-1][1]:
                    merged[-1][1] = max(
                        merged[-1][1], b
                    )
                else:
                    merged.append([a, b])

            third_lane_km += sum(
                b - a for a, b in merged
            )

    records.append({
        **dict(zip(keys, key)),
        "directional_km": total_km,
        "single_lane_km": single_km,
        "lane_km": lane_km,
        "conflict_km": conflict_km,
        "overlap_km": overlap_km,
        "third_lane_km": third_lane_km
    })

segments = pd.DataFrame(records)

road_summary = (
    segments.groupby("concessionaria")[
        [
            "directional_km",
            "single_lane_km",
            "lane_km",
            "conflict_km",
            "overlap_km",
            "third_lane_km"
        ]
    ].sum()
)

known_km = (
    road_summary["directional_km"]
    - road_summary["conflict_km"]
).replace(0, np.nan)

road_summary["single_lane_pct"] = (
    100 * road_summary["single_lane_km"] / known_km
)

road_summary["weighted_lanes"] = (
    road_summary["lane_km"] / known_km
)

road_summary["conflict_pct"] = (
    100 * road_summary["conflict_km"]
    / road_summary["directional_km"]
)

road_summary["third_lane_pct"] = (
    100 * road_summary["third_lane_km"]
    / road_summary["directional_km"]
)

booths["concessionaria"] = (
    booths["concessionaria"].map(normalize)
)

booths["tipo_de_cobranca"] = (
    booths["tipo_de_cobranca"].map(normalize)
)

booths["situacao"] = booths["situacao"].map(normalize)

active = booths[booths["situacao"].eq("ATIVO")]

counts = pd.crosstab(
    active["concessionaria"],
    active["tipo_de_cobranca"]
).reindex(
    columns=["MANUAL", "AUTOMATICA", "MISTA"],
    fill_value=0
)

counts.columns = [
    "manual_booths",
    "automatic_booths",
    "mixed_booths"
]

counts["total_booths"] = counts.sum(axis=1)

counts["manual_dependency_pct"] = (
    100 * counts["manual_booths"]
    / counts["total_booths"]
)

counts["electronic_availability_pct"] = (
    100 * (
        counts["automatic_booths"]
        + counts["mixed_booths"]
    ) / counts["total_booths"]
)

summary = road_summary.join(counts, how="outer")

summary = summary.sort_values(
    "single_lane_pct",
    ascending=False
)

segments.to_csv(
    "analysis/24_directional_road_metrics.csv",
    index=False
)

summary.to_csv(
    "analysis/24_infrastructure_metrics.csv"
)

print("=" * 100)
print("INFRASTRUCTURE ASSESSMENT")
print("=" * 100)

print("Road records:", len(roads))
print("Third-lane records:", len(third))
print("Active booth records:", len(active))
print("Concessionaires:", len(summary))

print("\nINFRASTRUCTURE METRICS")
print(summary.round(2).to_string())

print("\nCONCESSIONAIRES WITH CONFLICTING LANE RECORDS")
print(
    summary.loc[
        summary["conflict_km"].gt(0),
        ["conflict_km", "conflict_pct"]
    ].round(3).to_string()
)

print("\nInfrastructure analysis completed.")
