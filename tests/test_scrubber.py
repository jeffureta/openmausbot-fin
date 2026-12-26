import unittest

from fin.scrubber import scrub_pii, scrub_with_report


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

    def test_redacts_emails_and_phones_without_corrupting_amounts(self) -> None:
        raw = (
            "2026-12-01 email alice.smith@example.co.uk "
            "uk +44 7700 900123 ph +63 917 123 4567 "
            "local 07700900456 amount £1,234.56 tx -50.00"
        )
        out = scrub_pii(raw)
        self.assertNotIn("alice.smith@example.co.uk", out)
        self.assertNotIn("+44 7700 900123", out)
        self.assertNotIn("+63 917 123 4567", out)
        self.assertNotIn("07700900456", out)
        self.assertIn("[EMAIL]", out)
        self.assertIn("[PHONE]", out)
        self.assertIn("2026-12-01", out)
        self.assertIn("£1,234.56", out)
        self.assertIn("-50.00", out)

    def test_redacts_gov_ids_uk_ni_ph_tin_sss_us_ssn(self) -> None:
        raw = "NI AB 12 34 56 C TIN 123-456-789-000 SSS 04-1234567-8 SSN 123-45-6789"
        out = scrub_pii(raw)
        self.assertNotIn("AB 12 34 56 C", out)
        self.assertNotIn("123-456-789-000", out)
        self.assertNotIn("04-1234567-8", out)
        self.assertNotIn("123-45-6789", out)
        self.assertIn("[NI_NUMBER]", out)
        self.assertEqual(out.count("[GOV_ID]"), 3)

    def test_scrub_with_report_counts_categories(self) -> None:
        raw = "John Doe alice@example.com +44 7700 900123 12-34-56 87654321"
        report = scrub_with_report(raw, names=["John Doe"])
        self.assertEqual(report.counts["name"], 1)
        self.assertEqual(report.counts["email"], 1)
        self.assertEqual(report.counts["phone"], 1)
        self.assertEqual(report.counts["sort_code"], 1)
        self.assertEqual(report.counts["account_num"], 1)
        self.assertNotIn("John Doe", report.scrubbed_text)


if __name__ == "__main__":
    unittest.main()
