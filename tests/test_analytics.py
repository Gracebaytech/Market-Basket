import unittest

import pandas as pd

from analytics import evaluate_three_month_average, report_is_recent


class ForecastEvaluationTests(unittest.TestCase):
    def test_old_state_data_is_not_treated_as_a_current_report(self) -> None:
        state_latest = pd.Timestamp("2023-01-01")
        dataset_latest = pd.Timestamp("2026-11-01")

        self.assertFalse(report_is_recent(state_latest, dataset_latest))

    def test_report_within_two_months_of_dataset_latest_is_recent(self) -> None:
        state_latest = pd.Timestamp("2026-10-01")
        dataset_latest = pd.Timestamp("2026-11-01")

        self.assertTrue(report_is_recent(state_latest, dataset_latest))

    def test_withholds_forecast_when_history_is_too_short(self) -> None:
        prices = pd.Series([10.0] * 17)

        self.assertIsNone(evaluate_three_month_average(prices))

    def test_reports_forecast_and_benchmark_errors_with_enough_history(self) -> None:
        prices = pd.Series([10.0] * 24)

        result = evaluate_three_month_average(prices)

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result["forecast"], 10.0)
        self.assertEqual(result["model_mae"], 0.0)
        self.assertEqual(result["baseline_mae"], 0.0)
        self.assertEqual(result["backtest_points"], 3)

    def test_reports_when_the_baseline_beats_the_moving_average(self) -> None:
        prices = pd.Series(range(1, 19))

        result = evaluate_three_month_average(prices)

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result["forecast"], 17.0)
        self.assertEqual(result["model_mae"], 2.0)
        self.assertEqual(result["baseline_mae"], 1.0)


if __name__ == "__main__":
    unittest.main()
