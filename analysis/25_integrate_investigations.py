from pathlib import Path
import unicodedata
import pandas as pd

def normalize(value):
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(
        c for c in value
        if not unicodedata.combining(c)
    )
    return " ".join(value.upper().split())

financial = pd.read_csv(
    "analysis/17_financial_resilience_metrics.csv"
)

freight = pd.read_csv(
    "analysis/forecasting/forecast_summary.csv"
)

infrastructure = pd.read_csv(
    "analysis/24_infrastructure_metrics.csv"
)

datasets = {
    "financial": financial,
    "freight": freight,
    "infrastructure": infrastructure
}

for name, df in datasets.items():

    if "concessionaire" in df.columns:
        df.rename(
            columns={"concessionaire": "concessionaria"},
            inplace=True
        )

    df["concessionaria"] = (
        df["concessionaria"].map(normalize)
    )

    if df["concessionaria"].duplicated().any():
        raise ValueError(
            f"Duplicate operator keys in {name}"
        )

    print(f"\n{name.upper()}")
    print("Operators:", len(df))

financial = financial[
    financial["eligible"].astype(str)
    .str.lower().eq("true")
].copy()

financial["has_financial"] = True
freight["has_freight"] = True
infrastructure["has_infrastructure"] = True

combined = financial.merge(
    freight,
    on="concessionaria",
    how="outer",
    validate="one_to_one"
).merge(
    infrastructure,
    on="concessionaria",
    how="outer",
    validate="one_to_one"
)

flags = [
    "has_financial",
    "has_freight",
    "has_infrastructure"
]

for col in flags:
    combined[col] = combined[col].eq(True)

combined["complete_infrastructure"] = (
    combined["directional_km"].gt(0)
    & combined["total_booths"].gt(0)
    & combined["single_lane_pct"].notna()
    & combined["manual_dependency_pct"].notna()
)

combined["complete_evidence"] = (
    combined[flags].all(axis=1)
    & combined["complete_infrastructure"]
)

eligible = combined[
    combined["complete_evidence"]
].copy()

columns = [
    "concessionaria",
    "forecast_growth_pct",
    "holdout_wape_pct",
    "revenue_cagr_pct",
    "expenditure_coverage",
    "worst_annual_expenditure_coverage",
    "single_lane_pct",
    "weighted_lanes",
    "manual_dependency_pct",
    "third_lane_pct"
]

print("\n" + "=" * 100)
print("INTEGRATED INVESTMENT EVIDENCE")
print("=" * 100)

print("Total operators:", len(combined))
print("Financially eligible:", len(financial))
print("Complete evidence:", len(eligible))

print("\nCOVERAGE MATRIX")
print(
    combined[
        ["concessionaria"] + flags
        + ["complete_evidence"]
    ].to_string(index=False)
)

print("\nCOMPLETE EVIDENCE CANDIDATES")
print(
    eligible[columns]
    .sort_values(
        "forecast_growth_pct",
        ascending=False
    )
    .round(3)
    .to_string(index=False)
)

combined.to_csv(
    "analysis/25_integrated_evidence.csv",
    index=False
)

eligible.to_csv(
    "analysis/25_eligible_candidates.csv",
    index=False
)

print("\nIntegration completed.")
