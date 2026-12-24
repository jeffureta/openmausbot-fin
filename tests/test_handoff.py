import json
import unittest

from fin.handoff import build_handoff_payload, import_gemma_json


class TestHandoff(unittest.TestCase):
    def test_build_handoff_payload_strips_pii(self) -> None:
        raw = "Sort 12-34-56 Acct 12345678 Jane Doe SW1A 1AA Paid £25.00"
        payload = build_handoff_payload(raw, mode="extract_transactions", names=["Jane Doe"])
        self.assertNotIn("12-34-56", payload["prompt"])
        self.assertNotIn("12345678", payload["prompt"])
        self.assertNotIn("Jane Doe", payload["prompt"])
        self.assertNotIn("SW1A 1AA", payload["prompt"])
        self.assertIn("£25.00", payload["prompt"])

    def test_import_gemma_json_accepts_balanced_output(self) -> None:
        gemma_json = json.dumps(
            {
                "currency": "GBP",
                "opening_balance": "1000.00",
                "closing_balance": "949.50",
                "transactions": [
                    {"posted_at": "2026-12-01", "amount": "-50.50", "description": "Shop"}
                ],
            }
        )
        draft, res = import_gemma_json(gemma_json)
        self.assertEqual(draft.parser, "edge_gallery_gemma")
        self.assertTrue(res.passed)
        self.assertEqual(res.diff_minor, 0)

    def test_import_gemma_json_rejects_hallucinated_math(self) -> None:
        gemma_json = json.dumps(
            {
                "currency": "GBP",
                "opening_balance": "1000.00",
                "closing_balance": "900.00",
                "transactions": [
                    {"posted_at": "2026-12-01", "amount": "-50.50", "description": "Shop"}
                ],
            }
        )
        _, res = import_gemma_json(gemma_json)
        self.assertFalse(res.passed)
        self.assertEqual(res.diff_minor, -4950)


if __name__ == "__main__":
    unittest.main()
