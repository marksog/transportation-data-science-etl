from pathlib import Path
import pandas as pd
import numpy as np
import unicodedata
import re

START = 2019
END = 2023

def normalize(value):
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(
        c for c in value
        if not unicodedata.combining(c)
    )
    return " ".join(value.upper().split())

def parse_brl(value):
    value = str(value).strip().replace("R$", "").strip()

    if not value:
        return np.nan

    if re.fullmatch(r"-?\d+", value):
        return float(value)

    if re.fullmatch(
        r"-?(?:\d+|\d{1,3}(?:\.\d{3})+),\d+",
        value
    ):
        return float(
            value.replace(".", "").replace(",", ".")
        )

    return np.nan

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

frames = []

for year in range(START, END + 1):

    path = Path(
        f"external/antt/receita-por-praca/"
        f"receita_por_praca_{year}.csv"
    )

    df = read_csv(path)

    df.columns = [
        normalize(c).lower()
        for c in df.columns
    ]

    df["concessionaria"] = (
        df["concessionaria"].map(normalize)
    )

    df["period"] = pd.to_datetime(
        df["mes_ano"],
        format="%m/%Y",
        errors="coerce"
    )

    df["revenue_brl"] = (
        df["receita_praca_de_pedagio"].map(parse_brl)
    )

    df["ano"] = df["period"].dt.year

    print(f"\nYEAR: {year}")
    print("Records:", len(df))
    print("Invalid dates:", df["period"].isna().sum())
    print("Year mismatches:", df["ano"].ne(year).sum())
    print("Invalid revenue:", df["revenue_brl"].isna().sum())
    print("Negative revenue:", df["revenue_brl"].lt(0).sum())

    if (
        df["period"].isna().any()
        or df["ano"].ne(year).any()
        or df["revenue_brl"].isna().any()
        or df["revenue_brl"].lt(0).any()
    ):
        raise ValueError(f"Investigate invalid records in {year}")

    frames.append(df)

revenue = pd.concat(frames, ignore_index=True)

monthly = (
    revenue.groupby(
        ["concessionaria", "period"],
        as_index=False
    )
    .agg(
        revenue_brl=("revenue_brl", "sum"),
        reported_plazas=("praca_de_pedagio", "nunique")
    )
)

monthly["ano"] = monthly["period"].dt.year

annual = (
    monthly.groupby(
        ["concessionaria", "ano"],
        as_index=False
    )
    .agg(
        annual_revenue_brl=("revenue_brl", "sum"),
        reporting_months=("period", "nunique"),
        average_reported_plazas=("reported_plazas", "mean"),
        monthly_revenue_cv=(
            "revenue_brl",
            lambda x: x.std(ddof=0) / x.mean()
            if x.mean() > 0 else np.nan
        )
    )
)

financial = pd.read_csv(
    "processed/financial_2019_2023.csv"
)

combined = financial.merge(
    annual,
    on=["concessionaria", "ano"],
    how="outer",
    validate="one_to_one",
    indicator=True
)

combined["valid_year"] = (
    combined["_merge"].eq("both")
    & combined["reporting_months"].eq(12)
    & combined["annual_revenue_brl"].gt(0)
    & combined["opex"].gt(0)
    & combined["capex"].ge(0)
)

combined["revenue_opex_ratio"] = (
    combined["annual_revenue_brl"]
    / combined["opex"].where(combined["opex"] > 0)
)

combined["capex_revenue_pct"] = (
    combined["capex"]
    / combined["annual_revenue_brl"].where(
        combined["annual_revenue_brl"] > 0
    )
    * 100
)

combined["expenditure_coverage"] = (
    combined["annual_revenue_brl"]
    / (combined["capex"] + combined["opex"]).where(
        combined["capex"] + combined["opex"] > 0
    )
)

combined["revenue_less_expenditure_brl"] = (
    combined["annual_revenue_brl"]
    - combined["capex"]
    - combined["opex"]
)

records = []

for operator, group in combined.groupby("concessionaria"):

    group = group.sort_values("ano")

    complete = (
        set(group["ano"]) == set(range(START, END + 1))
        and group["valid_year"].all()
    )

    row = {
        "concessionaire": operator,
        "valid_years": int(group["valid_year"].sum()),
        "eligible": complete
    }

    if complete:

        total_revenue = group["annual_revenue_brl"].sum()
        total_opex = group["opex"].sum()
        total_capex = group["capex"].sum()

        first = group.iloc[0]["annual_revenue_brl"]
        last = group.iloc[-1]["annual_revenue_brl"]

        row.update({
            "total_revenue_brl": total_revenue,
            "revenue_cagr_pct": (
                (last / first)**(1 / (END - START)) - 1
            ) * 100,
            "revenue_opex_ratio": total_revenue / total_opex,
            "capex_revenue_pct": total_capex / total_revenue * 100,
            "expenditure_coverage": (
                total_revenue / (total_capex + total_opex)
            ),
            "worst_annual_opex_coverage": (
                group["revenue_opex_ratio"].min()
            ),
            "worst_annual_expenditure_coverage": (
                group["expenditure_coverage"].min()
            ),
            "mean_monthly_revenue_cv_pct": (
                group["monthly_revenue_cv"].mean() * 100
            ),
            "revenue_less_expenditure_brl": (
                total_revenue - total_capex - total_opex
            )
        })

    records.append(row)

summary = pd.DataFrame(records)

eligible = summary[
    summary["eligible"]
].sort_values(
    "expenditure_coverage",
    ascending=False
)

print("\n" + "=" * 100)
print("REVENUE INTEGRATION SUMMARY")
print("=" * 100)

print("Revenue records:", len(revenue))
print("Monthly operator records:", len(monthly))
print("Annual operator records:", len(annual))
print("Eligible operators:", len(eligible))

print("\nMERGE COVERAGE")
print(combined["_merge"].value_counts())

print("\nOPERATOR ELIGIBILITY")
print(
    summary[
        ["concessionaire", "valid_years", "eligible"]
    ].to_string(index=False)
)

print("\nFINANCIAL METRICS")
print(eligible.round(3).to_string(index=False))

monthly.to_csv(
    "processed/monthly_concession_revenue.csv",
    index=False
)

combined.to_csv(
    "processed/integrated_financial_2019_2023.csv",
    index=False
)

summary.to_csv(
    "analysis/17_financial_resilience_metrics.csv",
    index=False
)

print("\nRevenue integration completed.")
