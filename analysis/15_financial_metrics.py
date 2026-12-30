from pathlib import Path
import pandas as pd
import numpy as np
import re

START_YEAR = 2019
END_YEAR = 2023

def parse_brl(value):
    value = str(value).strip()
    value = value.replace("R$", "").strip()

    if not value:
        return np.nan

    if re.fullmatch(r"-?\d+", value):
        return float(value)

    if re.fullmatch(
        r"-?(?:\d+|\d{1,3}(?:\.\d{3})+),\d{1,2}",
        value
    ):
        return float(
            value.replace(".", "").replace(",", ".")
        )

    return np.nan

def load_financial(name):

    df = pd.read_csv(
        f"processed/{name}_raw_candidates.csv",
        dtype=str,
        keep_default_na=False
    )

    df["ano"] = pd.to_numeric(
        df["ano"], errors="coerce"
    )

    df[name] = df["valor"].map(parse_brl)

    invalid = df[
        df["valor"].str.strip().ne("")
        & df[name].isna()
    ]

    print(f"\n{name.upper()} VALIDATION")
    print("Total records:", len(df))
    print("Missing amounts:", df[name].isna().sum())
    print("Unrecognized nonblank values:", len(invalid))
    print("Negative amounts:", df[name].lt(0).sum())
    print("Zero amounts:", df[name].eq(0).sum())

    if not invalid.empty:
        print(invalid.to_string(index=False))

    return df[["concessionaria", "ano", name]]

capex = load_financial("capex")
opex = load_financial("opex")

financial = capex.merge(
    opex,
    on=["concessionaria", "ano"],
    how="outer",
    validate="one_to_one"
)

financial = financial[
    financial["ano"].between(START_YEAR, END_YEAR)
].copy()

financial["valid_pair"] = (
    financial["capex"].notna()
    & financial["opex"].notna()
)

financial["total_expenditure"] = (
    financial["capex"] + financial["opex"]
)

financial["capex_share_pct"] = (
    financial["capex"]
    / financial["total_expenditure"].where(
        financial["total_expenditure"] > 0
    )
    * 100
)

records = []

for operator, group in financial.groupby("concessionaria"):

    group = group.sort_values("ano")

    complete = (
        set(group["ano"]) == set(range(2019, 2024))
        and group["valid_pair"].all()
        and group[["capex", "opex"]].ge(0).all().all()
    )

    row = {
        "concessionaire": operator,
        "valid_years": int(group["valid_pair"].sum()),
        "complete_financial_history": complete
    }

    if complete:

        capex_total = group["capex"].sum()
        opex_total = group["opex"].sum()

        row.update({
            "capex_total_brl": capex_total,
            "opex_total_brl": opex_total,
            "annual_average_capex_brl": group["capex"].mean(),
            "annual_average_opex_brl": group["opex"].mean(),
            "capex_share_pct": (
                capex_total / (capex_total + opex_total) * 100
                if capex_total + opex_total > 0
                else np.nan
            ),
            "capex_variability_pct": (
                group["capex"].std(ddof=0)
                / group["capex"].mean() * 100
                if group["capex"].mean() > 0
                else np.nan
            ),
            "opex_variability_pct": (
                group["opex"].std(ddof=0)
                / group["opex"].mean() * 100
                if group["opex"].mean() > 0
                else np.nan
            )
        })

    records.append(row)

summary = pd.DataFrame(records)

print("\n" + "=" * 100)
print("FINANCIAL ELIGIBILITY")
print("=" * 100)

print(
    summary[
        [
            "concessionaire",
            "valid_years",
            "complete_financial_history"
        ]
    ].to_string(index=False)
)

eligible = summary[
    summary["complete_financial_history"]
].copy()

print("\nEligible operators:", len(eligible))

print("\nFINANCIAL METRICS — 2019 TO 2023")

print(
    eligible.round(2).to_string(index=False)
)

financial.to_csv(
    "processed/financial_2019_2023.csv",
    index=False
)

summary.to_csv(
    "analysis/15_financial_metrics.csv",
    index=False
)

print("\nFinancial analysis completed.")
