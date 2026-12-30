import numpy as np
import pandas as pd

financial = pd.read_csv(
    "processed/integrated_financial_2019_2023.csv"
)

projects = pd.read_csv(
    "processed/business/osso_project_register.csv"
)

financial = financial[
    financial["concessionaria"].isin(
        projects["concessionaria"].unique()
    )
].sort_values(["concessionaria", "ano"])

assert len(financial) == 35

methods = [
    "LAST_OBSERVATION",
    "MEDIAN_GROWTH",
    "LOG_LINEAR_TREND"
]

metrics = [
    "annual_revenue_brl",
    "opex"
]

assert financial[metrics].gt(0).all().all()


def forecast(values, method, horizon):

    values = np.asarray(values, dtype=float)

    if method == "LAST_OBSERVATION":
        return np.repeat(values[-1], horizon)

    if method == "MEDIAN_GROWTH":

        growth = np.median(
            values[1:] / values[:-1] - 1
        )

        return values[-1] * (
            1 + growth
        ) ** np.arange(1, horizon + 1)

    if method == "LOG_LINEAR_TREND":

        x = np.arange(len(values))

        slope, intercept = np.polyfit(
            x, np.log(values), 1
        )

        future = np.arange(
            len(values),
            len(values) + horizon
        )

        return np.exp(
            intercept + slope * future
        )

    raise ValueError(method)


validation = []
projections = []
selection = []

for operator, group in financial.groupby(
    "concessionaria"
):

    group = group.sort_values("ano")

    assert group["ano"].tolist() == list(
        range(2019, 2024)
    )

    for metric in metrics:

        values = group[metric].to_numpy()

        scores = {}

        for method in methods:

            errors = []

            for train_size in [3, 4]:

                train = values[:train_size]
                actual = values[train_size]

                predicted = forecast(
                    train, method, 1
                )[0]

                error = abs(
                    predicted - actual
                ) / actual * 100

                errors.append(error)

                validation.append({
                    "concessionaria": operator,
                    "metric": metric,
                    "method": method,
                    "validation_year":
                        2019 + train_size,
                    "actual_brl": actual,
                    "forecast_brl": predicted,
                    "absolute_pct_error": error
                })

            scores[method] = np.mean(errors)

        selected = min(
            methods,
            key=lambda m: scores[m]
        )

        future = forecast(
            values, selected, 10
        )

        selection.append({
            "concessionaria": operator,
            "metric": metric,
            "selected_method": selected,
            "validation_mape_pct":
                scores[selected],
            "actual_2023_brl": values[-1],
            "forecast_2024_brl": future[0],
            "forecast_2033_brl": future[-1],
            "total_growth_pct":
                (future[-1] / values[-1] - 1)
                * 100
        })

        for year, amount in zip(
            range(2024, 2034), future
        ):

            projections.append({
                "concessionaria": operator,
                "year": year,
                "metric": metric,
                "forecast_brl": amount,
                "selected_method": selected
            })

validation = pd.DataFrame(validation)
selection = pd.DataFrame(selection)
projections = pd.DataFrame(projections)

assert len(validation) == 84
assert len(selection) == 14
assert len(projections) == 140

assert np.isfinite(
    projections["forecast_brl"]
).all()

assert (
    projections["forecast_brl"] > 0
).all()

wide = projections.pivot(
    index=["concessionaria", "year"],
    columns="metric",
    values="forecast_brl"
).reset_index()

wide.columns.name = None

wide = wide.rename(columns={
    "annual_revenue_brl": "forecast_revenue_brl",
    "opex": "forecast_opex_brl"
})

wide["forecast_opex_coverage"] = (
    wide["forecast_revenue_brl"]
    / wide["forecast_opex_brl"]
)

assert len(wide) == 70

validation.to_csv(
    "analysis/37_financial_model_validation.csv",
    index=False
)

selection.to_csv(
    "analysis/37_financial_model_selection.csv",
    index=False
)

wide.to_csv(
    "analysis/37_financial_projections.csv",
    index=False
)

print("=" * 90)
print("OSSO FINANCIAL FORECASTING")
print("=" * 90)

print("\nSELECTED FORECASTING METHODS")

print(selection[[
    "concessionaria",
    "metric",
    "selected_method",
    "validation_mape_pct",
    "total_growth_pct"
]].round(2).to_string(index=False))

print("\n2024 FINANCIAL PROJECTIONS")

print(wide[
    wide["year"] == 2024
].round(2).to_string(index=False))

print("\n2033 FINANCIAL PROJECTIONS")

print(wide[
    wide["year"] == 2033
].round(2).to_string(index=False))

print("\nFORECAST COVERAGE EXTREMES")

print(wide.groupby("concessionaria")[
    "forecast_opex_coverage"
].agg(["min", "max"]).round(2).to_string())

print("\nVALIDATION RECORDS:", len(validation))
print("SELECTED MODELS:", len(selection))
print("ANNUAL PROJECTIONS:", len(wide))

print("\nFINANCIAL FORECASTING COMPLETE")
