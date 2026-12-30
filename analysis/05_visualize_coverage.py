from pathlib import Path
import pandas as pd
import plotly.express as px
import unicodedata
import re

RAW_DIR = Path("raw")
OUTPUT_DIR = Path("visualizations")

OUTPUT_DIR.mkdir(exist_ok=True)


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
        font=dict(size=14),
        hovermode="closest"
    )

    path = OUTPUT_DIR / f"{name}.html"

    fig.write_html(path)

    print(f"Created: {path}")


# Load traffic datasets

frames = []

for file in sorted(RAW_DIR.glob("*traffic*.csv")):

    df = pd.read_csv(file, low_memory=False)

    df["year"] = int(file.stem.split("_")[-1])

    df["operator_key"] = df["concessionaria"].map(normalize)

    df["plaza_key"] = df["praca"].map(normalize)

    df["vehicle_type"] = df["tipo_de_veiculo"].map(normalize)

    df["volume_total"] = pd.to_numeric(
        df["volume_total"], errors="coerce"
    )

    df["date"] = pd.to_datetime(
        df["mes_ano"], errors="coerce"
    )

    df["month"] = df["date"].dt.to_period("M")

    df["entity"] = (
        df["operator_key"] + " | " + df["plaza_key"]
    )

    frames.append(df)

traffic = pd.concat(frames, ignore_index=True)

print(f"Loaded {len(traffic):,} traffic records")


# Load historical coverage results

coverage = pd.read_csv(
    "analysis/04_entity_coverage.csv"
)

monthly = pd.read_csv(
    "analysis/04_monthly_coverage.csv"
)


# CHART 1: Annual reported traffic

annual = traffic.groupby("year", as_index=False).agg(
    reported_volume=("volume_total", "sum"),
    entities=("entity", "nunique"),
    records=("volume_total", "size")
)

fig = px.line(
    annual,
    x="year",
    y="reported_volume",
    markers=True,
    title="Annual Reported Traffic Volume",
    labels={
        "year": "Year",
        "reported_volume": "Reported Vehicle Passages"
    }
)

save_chart(fig, "01_annual_traffic")


# CHART 2: Annual reporting entities

fig = px.bar(
    annual,
    x="year",
    y="entities",
    text="entities",
    title="Annual Toll Plaza Reporting Coverage",
    labels={
        "year": "Year",
        "entities": "Reporting Entities"
    }
)

save_chart(fig, "02_annual_entities")


# CHART 3: Annual record counts

fig = px.bar(
    annual,
    x="year",
    y="records",
    text_auto=".3s",
    title="Annual Dataset Record Counts",
    labels={
        "year": "Year",
        "records": "Number of Records"
    }
)

save_chart(fig, "03_annual_record_counts")


# CHART 4: Vehicle classification trends

vehicle = traffic.groupby(
    ["year", "vehicle_type"],
    as_index=False
)["volume_total"].sum()

fig = px.line(
    vehicle,
    x="year",
    y="volume_total",
    color="vehicle_type",
    markers=True,
    title="Traffic Trends by Vehicle Classification",
    labels={
        "year": "Year",
        "volume_total": "Reported Vehicle Passages",
        "vehicle_type": "Vehicle Classification"
    }
)

save_chart(fig, "04_vehicle_trends")


# CHART 5: Historical reporting consistency

history = (
    coverage["years_reported"]
    .value_counts()
    .sort_index()
    .rename_axis("years_reported")
    .reset_index(name="entities")
)

fig = px.bar(
    history,
    x="years_reported",
    y="entities",
    text="entities",
    title="Distribution of Historical Reporting Coverage"
)

save_chart(fig, "05_reporting_consistency")


# CHART 6: Reporting coverage heatmap

monthly["entity"] = (
    monthly["operator_key"]
    + " | "
    + monthly["plaza_key"]
)

heatmap = monthly.pivot_table(
    index="entity",
    columns="file_year",
    values="months_reported",
    aggfunc="max",
    fill_value=0
)

fig = px.imshow(
    heatmap,
    aspect="auto",
    color_continuous_scale="Viridis",
    zmin=0,
    zmax=12,
    title="Toll Plaza Reporting Completeness by Year",
    labels={
        "x": "Year",
        "y": "Operator / Plaza",
        "color": "Months Reported"
    }
)

fig.update_layout(height=2400)

save_chart(fig, "06_reporting_heatmap")


# CHART 7: Full dataset versus consistent cohort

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
]

all_traffic = traffic.groupby("year")["volume_total"].sum()

cohort_traffic = cohort.groupby("year")["volume_total"].sum()

comparison = pd.DataFrame({
    "All reporting entities": all_traffic,
    "Consistent 96-month cohort": cohort_traffic
}).reset_index()

comparison = comparison.melt(
    id_vars="year",
    var_name="population",
    value_name="reported_volume"
)

fig = px.line(
    comparison,
    x="year",
    y="reported_volume",
    color="population",
    markers=True,
    title="All Entities vs Consistent Reporting Cohort",
    labels={
        "reported_volume": "Reported Vehicle Passages",
        "population": "Reporting Population"
    }
)

save_chart(fig, "07_cohort_comparison")


# CHART 8: Top commercial traffic entities

commercial = traffic[
    (traffic["vehicle_type"] == "comercial")
    & (traffic["year"] == 2023)
]

top = (
    commercial.groupby("entity")["volume_total"]
    .sum()
    .nlargest(20)
    .sort_values()
    .reset_index()
)

fig = px.bar(
    top,
    x="volume_total",
    y="entity",
    orientation="h",
    title="Top 20 Commercial Traffic Entities — 2023",
    labels={
        "volume_total": "Reported Commercial Vehicle Passages",
        "entity": "Operator / Plaza"
    }
)

fig.update_layout(height=850)

save_chart(fig, "08_top_commercial_entities")


print("\nVisualization generation complete.")

