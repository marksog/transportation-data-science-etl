import pandas as pd
import plotly.express as px
from pathlib import Path

df = pd.read_csv(
    "analysis/10_concessionaire_coverage.csv"
)

columns = [
    "traffic",
    "revenue",
    "capex",
    "opex",
    "authorizations",
    "completions",
    "booths",
    "lanes"
]

fig = px.imshow(
    df[columns].values,
    x=columns,
    y=df["concessionaire"].tolist(),
    color_continuous_scale=[
        [0, "#ef4444"],
        [1, "#22c55e"]
    ],
    zmin=0,
    zmax=1,
    aspect="auto",
    title="ANTT — Concessionaire Data Availability",
    labels={"color": "Available"}
)

fig.update_layout(
    height=max(800, len(df) * 25),
    width=1300
)

Path("visualizations/investment").mkdir(
    parents=True,
    exist_ok=True
)

fig.write_html(
    "visualizations/investment/concessionaire_coverage.html"
)

print("Visualization created successfully.")
