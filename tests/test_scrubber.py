import unittest

from fin.scrubber import scrub_pii


class TestScrubber(unittest.TestCase):
    def test_redacts_uk_sort_code_and_account_number(self) -> None:
        raw = "Sort code 12-34-56 Account 87654321 paid £45.50 to Tesco"
        out = scrub_pii(raw)
        self.assertNotIn("12-34-56", out)
        self.assertNotIn("87654321", out)
        self.assertIn("[SORT_CODE]", out)
        self.assertIn("[ACCOUNT_NUM]", out)
        self.assertIn("£45.50", out)
        self.assertIn("Tesco", out)

    def test_redacts_iban_postcode_and_names(self) -> None:
        raw = "Jane Doe at SW1A 1AA IBAN GB29NWBK60161331926819 balance 1200.00"
        out = scrub_pii(raw, names=["Jane Doe"])
        self.assertNotIn("Jane Doe", out)
        self.assertNotIn("SW1A 1AA", out)
        self.assertNotIn("GB29NWBK60161331926819", out)
        self.assertIn("[REDACTED_NAME]", out)
        self.assertIn("[POSTCODE]", out)
        self.assertIn("[IBAN]", out)
        self.assertIn("1200.00", out)

    def test_redacts_card_pan(self) -> None:
        raw = "Card 4532 0151 1283 0366 charged £19.99"
        out = scrub_pii(raw)
        self.assertNotIn("4532 0151 1283 0366", out)
        self.assertIn("[CARD_PAN]", out)
        self.assertIn("£19.99", out)


if __name__ == "__main__":
    unittest.main()
