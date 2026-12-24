import unittest

from fin.parsers import decimal_to_minor, parse_csv_text
from fin.reconcile import reconcile


class TestParsersAndReconcile(unittest.TestCase):
    def test_decimal_to_minor_avoids_float_drift(self) -> None:
        self.assertEqual(decimal_to_minor("0.10") + decimal_to_minor("0.20"), 30)
        self.assertEqual(decimal_to_minor("-1234.56"), -123456)
        self.assertEqual(decimal_to_minor("1,200.05"), 120005)

    def test_reconcile_accepts_exact_penny_match(self) -> None:
        csv_data = (
            "posted_at,amount,description,category\n"
            "2026-12-01,2000.00,Salary,income\n"
            "2026-12-02,-45.50,Groceries,food\n"
        )
        draft = parse_csv_text(
            csv_data,
            opening_minor=100000,
            closing_minor=295450,
        )
        res = reconcile(draft)
        self.assertTrue(res.passed)
        self.assertEqual(res.diff_minor, 0)
        self.assertEqual(res.tx_sum_minor, 195450)

    def test_reconcile_rejects_one_penny_mismatch(self) -> None:
        csv_data = (
            "posted_at,amount,description,category\n"
            "2026-12-01,-10.00,Coffee,food\n"
        )
        draft = parse_csv_text(
            csv_data,
            opening_minor=5000,
            closing_minor=4001,
        )
        res = reconcile(draft)
        self.assertFalse(res.passed)
        self.assertEqual(res.diff_minor, 1)
        self.assertIn("REJECTED", res.message)


if __name__ == "__main__":
    unittest.main()
