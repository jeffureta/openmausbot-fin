import unittest
from decimal import Decimal

from fin.math_engine import (
    amortization_payment_minor,
    deterministic_forecast,
    net_worth_gbp,
    savings_rate_pct,
)


class TestMathEngine(unittest.TestCase):
    def test_net_worth_gbp_with_fx(self) -> None:
        snapshots = [
            {"type": "cash", "balance_minor": 100000, "fx_rate_to_gbp": "1.0"},
            {"type": "investment", "balance_minor": 100000, "fx_rate_to_gbp": "0.8"},
            {"type": "liability", "balance_minor": 50000, "fx_rate_to_gbp": "1.0"},
        ]
        res = net_worth_gbp(snapshots)
        self.assertEqual(res["assets_minor"], 180000)
        self.assertEqual(res["liabilities_minor"], 50000)
        self.assertEqual(res["net_worth_minor"], 130000)

    def test_known_answer_mortgage_payment(self) -> None:
        # £200,000 at 5.0% APR for 30 years (360 months) -> £1,073.64/month
        pmt = amortization_payment_minor(20_000_000, Decimal("5.0"), 360)
        self.assertEqual(pmt, 107364)

    def test_zero_apr_loan_payment(self) -> None:
        pmt = amortization_payment_minor(120000, "0", 12)
        self.assertEqual(pmt, 10000)

    def test_savings_rate_pct(self) -> None:
        self.assertEqual(savings_rate_pct(400000, 300000), "25.00")
        self.assertEqual(savings_rate_pct(0, 10000), "0.00")

    def test_deterministic_forecast_scenarios(self) -> None:
        res = deterministic_forecast(
            starting_minor=100000,
            monthly_contrib_minor=10000,
            annual_return_pct="6.0",
            horizon_months=12,
        )
        scenarios = res["scenarios"]
        self.assertLess(scenarios["low"]["ending_minor"], scenarios["base"]["ending_minor"])
        self.assertLess(scenarios["base"]["ending_minor"], scenarios["high"]["ending_minor"])


if __name__ == "__main__":
    unittest.main()
