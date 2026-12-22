from typing import TypedDict

import pandas as pd


class ForecastEvaluation(TypedDict):
    forecast: float
    model_mae: float
    baseline_mae: float
    backtest_points: int


def report_is_recent(
    last_report_month: pd.Timestamp,
    newest_data_month: pd.Timestamp,
    max_age_months: int = 2,
) -> bool:
    return last_report_month >= newest_data_month - pd.DateOffset(
        months=max_age_months
    )


def evaluate_three_month_average(
    monthly_prices: pd.Series,
    minimum_observations: int = 18,
    backtest_points: int = 3,
) -> ForecastEvaluation | None:
    """Evaluate a trailing three-observation mean against last-price persistence."""
    values = pd.to_numeric(monthly_prices, errors="coerce").dropna().sort_index()
    if len(values) < minimum_observations or backtest_points < 1:
        return None

    model_errors: list[float] = []
    baseline_errors: list[float] = []
    first_test_index = len(values) - backtest_points
    for index in range(first_test_index, len(values)):
        history = values.iloc[:index]
        if len(history) < 12:
            return None
        actual = float(values.iloc[index])
        model_prediction = float(history.iloc[-3:].mean())
        baseline_prediction = float(history.iloc[-1])
        model_errors.append(abs(actual - model_prediction))
        baseline_errors.append(abs(actual - baseline_prediction))

    return {
        "forecast": float(values.iloc[-3:].mean()),
        "model_mae": sum(model_errors) / len(model_errors),
        "baseline_mae": sum(baseline_errors) / len(baseline_errors),
        "backtest_points": len(model_errors),
    }
