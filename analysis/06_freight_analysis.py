from pathlib import Path
import pandas as pd
import numpy as np
import plotly.express as px
import unicodedata
import re

RAW_DIR = Path("raw")
OUTPUT_DIR = Path("visualizations/freight")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def normalize(value):
    value = str(value).strip().casefold()

    value = unicodedata.normalize("NFKD", value)

    value = "".join(
        c for c in value
        if not unicodedata.combining(c)
    )

    return re.sub(r"\s+", " ", value).strip()


def save_chart(fig, name):

    fig.update_layout(
        template="plotly_white",
        font=dict(size=14)
    )

    path = OUTPUT_DIR / f"{name}.html"

    fig.write_html(path)

    print(f"Created: {path}")


# --------------------------------------------------
# 1. Load historical traffic
# --------------------------------------------------

frames = []

for file in sorted(RAW_DIR.glob("*traffic*.csv")):

    df = pd.read_csv(file, low_memory=False)

    df["year"] = int(file.stem.split("_")[-1])

    df["operator_key"] = df["concessionaria"].map(normalize)

    df["plaza_key"] = df["praca"].map(normalize)

    df["vehicle_type"] = df["tipo_de_veiculo"].map(normalize)

    df["entity"] = (
        df["operator_key"] + " | " + df["plaza_key"]
    )

    df["volume_total"] = pd.to_numeric(
        df["volume_total"],
        errors="coerce"
    )

    df["date"] = pd.to_datetime(
        df["mes_ano"],
        errors="coerce"
    )

    df["month"] = df["date"].dt.to_period("M")

    frames.append(df)

traffic = pd.concat(frames, ignore_index=True)

print(f"Total traffic records: {len(traffic):,}")


# --------------------------------------------------
# 2. Identify consistent reporting entities
# --------------------------------------------------

coverage = pd.read_csv(
    "analysis/04_entity_coverage.csv"
)

complete = coverage[
    (coverage["years_reported"] == 8)
    & (coverage["months_reported"] == 96)
].copy()

complete["entity"] = (
    complete["operator_key"]
    + " | "
    + complete["plaza_key"]
)

cohort = traffic[
    traffic["entity"].isin(complete["entity"])
].copy()

commercial = cohort[
    cohort["vehicle_type"] == "comercial"
].copy()

# Require commercial reporting in every month,
# not merely reporting of any vehicle category.

commercial_coverage = commercial.groupby(
    "entity"
)["month"].nunique()

eligible = commercial_coverage[
    commercial_coverage == 96
].index

commercial = commercial[
    commercial["entity"].isin(eligible)
].copy()

cohort = cohort[
    cohort["entity"].isin(eligible)
].copy()

print(f"General reporting cohort: {len(complete):,}")
print(f"Complete commercial reporting cohort: {len(eligible):,}")
print(f"Commercial traffic records: {len(commercial):,}")


# --------------------------------------------------
# 3. Annual commercial traffic
# --------------------------------------------------

annual = commercial.groupby(
    ["entity", "year"]
)["volume_total"].sum().unstack()

annual.columns = [
    f"volume_{year}"
    for year in annual.columns
]

annual = annual.reset_index()


# --------------------------------------------------
# 4. Calculate growth indicators
# --------------------------------------------------

baseline = annual["volume_2019"].where(
    annual["volume_2019"] > 0
)

annual["growth_2019_2023_pct"] = (
    annual["volume_2023"] / baseline - 1
) * 100

annual["cagr_2019_2023_pct"] = (
    (annual["volume_2023"] / baseline) ** (1 / 4) - 1
) * 100

annual["change_2020_pct"] = (
    annual["volume_2020"] / baseline - 1
) * 100

annual["absolute_growth"] = (
    annual["volume_2023"]
    - annual["volume_2019"]
)


# --------------------------------------------------
# 5. Commercial traffic share
# --------------------------------------------------

total_2023 = cohort[
    cohort["year"] == 2023
].groupby("entity")["volume_total"].sum()

annual["total_traffic_2023"] = annual["entity"].map(
    total_2023
)

annual["commercial_share_pct"] = (
    annual["volume_2023"]
    / annual["total_traffic_2023"].where(
        annual["total_traffic_2023"] > 0
    )
) * 100


# --------------------------------------------------
# 6. Monthly demand variability
# --------------------------------------------------

monthly = commercial[
    commercial["year"] == 2023
].groupby(
    ["entity", "month"]
)["volume_total"].sum().reset_index()

variability = monthly.groupby("entity").agg(
    average_monthly_volume=("volume_total", "mean"),
    peak_monthly_volume=("volume_total", "max"),
    minimum_monthly_volume=("volume_total", "min"),
    monthly_std=("volume_total", "std"),
    months_reported=("month", "nunique")
)

positive_mean = variability["average_monthly_volume"].where(
    variability["average_monthly_volume"] > 0
)

variability["coefficient_of_variation_pct"] = (
    variability["monthly_std"] / positive_mean
) * 100

variability["peak_to_average_ratio"] = (
    variability["peak_monthly_volume"] / positive_mean
)

annual = annual.merge(
    variability.reset_index(),
    on="entity",
    how="left",
    validate="one_to_one"
)


# --------------------------------------------------
# 7. Display analytical results
# --------------------------------------------------

print("\n" + "=" * 80)
print("TOP 15 ENTITIES BY 2023 COMMERCIAL TRAFFIC")
print("=" * 80)

columns = [
    "entity",
    "volume_2019",
    "volume_2023",
    "growth_2019_2023_pct",
    "cagr_2019_2023_pct",
    "commercial_share_pct"
]

print(
    annual.nlargest(15, "volume_2023")[columns]
    .round(2)
    .to_string(index=False)
)

print("\n" + "=" * 80)
print("TOP 15 ENTITIES BY ABSOLUTE COMMERCIAL GROWTH")
print("=" * 80)

print(
    annual.nlargest(15, "absolute_growth")[columns]
    .round(2)
    .to_string(index=False)
)

print("\n" + "=" * 80)
print("TOP 15 ENTITIES BY COMMERCIAL TRAFFIC SHARE")
print("=" * 80)

print(
    annual.nlargest(15, "commercial_share_pct")[columns]
    .round(2)
    .to_string(index=False)
)


# --------------------------------------------------
# 8. Save analytical dataset
# --------------------------------------------------

annual.to_csv(
    "analysis/06_freight_metrics.csv",
    index=False
)


# --------------------------------------------------
# CHART 1: Commercial demand trends
# --------------------------------------------------

trend = commercial.groupby(
    "year",
    as_index=False
)["volume_total"].sum()

fig = px.line(
    trend,
    x="year",
    y="volume_total",
    markers=True,
    title="Commercial Traffic — Consistent Reporting Cohort",
    labels={
        "year": "Year",
        "volume_total": "Reported Commercial Vehicle Passages"
    }
)

save_chart(fig, "01_commercial_demand_trend")


# --------------------------------------------------
# CHART 2: Demand versus growth
# --------------------------------------------------

fig = px.scatter(
    annual,
    x="volume_2023",
    y="cagr_2019_2023_pct",
    hover_name="entity",
    hover_data=[
        "volume_2019",
        "commercial_share_pct",
        "absolute_growth"
    ],
    title="Commercial Traffic Demand vs Annualized Growth",
    labels={
        "volume_2023": "2023 Commercial Traffic",
        "cagr_2019_2023_pct": "2019–2023 CAGR (%)"
    }
)

fig.add_hline(y=0, line_dash="dash")

fig.add_vline(
    x=annual["volume_2023"].median(),
    line_dash="dash"
)

save_chart(fig, "02_demand_vs_growth")


# --------------------------------------------------
# CHART 3: Commercial traffic share
# --------------------------------------------------

top = annual.nlargest(
    20,
    "commercial_share_pct"
).sort_values("commercial_share_pct")

fig = px.bar(
    top,
    x="commercial_share_pct",
    y="entity",
    orientation="h",
    title="Top 20 Entities by Commercial Traffic Share",
    labels={
        "commercial_share_pct": "Commercial Traffic Share (%)",
        "entity": "Operator / Plaza"
    }
)

fig.update_layout(height=850)

save_chart(fig, "03_commercial_share")


# --------------------------------------------------
# CHART 4: Absolute traffic growth
# --------------------------------------------------

top = annual.nlargest(
    20,
    "absolute_growth"
).sort_values("absolute_growth")

fig = px.bar(
    top,
    x="absolute_growth",
    y="entity",
    orientation="h",
    title="Largest Commercial Traffic Increases — 2019 to 2023",
    labels={
        "absolute_growth": "Additional Reported Vehicle Passages",
        "entity": "Operator / Plaza"
    }
)

fig.update_layout(height=850)

save_chart(fig, "04_absolute_growth")


# --------------------------------------------------
# CHART 5: Monthly demand heatmap
# --------------------------------------------------

top_entities = annual.nlargest(
    20,
    "volume_2023"
)["entity"]

heatmap = monthly[
    monthly["entity"].isin(top_entities)
].copy()

heatmap["month"] = heatmap["month"].astype(str)

heatmap = heatmap.pivot(
    index="entity",
    columns="month",
    values="volume_total"
)

fig = px.imshow(
    heatmap,
    aspect="auto",
    title="Monthly Commercial Demand — Top 20 Entities",
    labels={
        "x": "Month",
        "y": "Operator / Plaza",
        "color": "Reported Traffic"
    }
)

fig.update_layout(height=900)

save_chart(fig, "05_monthly_demand_heatmap")


# --------------------------------------------------
# CHART 6: Demand versus monthly variability
# --------------------------------------------------

fig = px.scatter(
    annual,
    x="average_monthly_volume",
    y="coefficient_of_variation_pct",
    hover_name="entity",
    hover_data=[
        "peak_monthly_volume",
        "peak_to_average_ratio"
    ],
    title="Commercial Demand vs Monthly Variability",
    labels={
        "average_monthly_volume": "Average Monthly Traffic",
        "coefficient_of_variation_pct": "Monthly Variability (%)"
    }
)

save_chart(fig, "06_demand_variability")

print("\nFreight feasibility analysis complete.")

