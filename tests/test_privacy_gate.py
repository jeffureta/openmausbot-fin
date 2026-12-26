import unittest

from fin.privacy_gate import AuditFinding, PrivacyLeakError, assert_safe_for_ai, audit_text
from fin.scrubber import scrub_pii


class TestPrivacyGate(unittest.TestCase):
    def test_clean_scrubbed_text_passes_gate(self) -> None:
        raw = (
            "2026-12-01 Statement for Jane Doe\n"
            "Email: jane@example.com Phone: +44 7700 900123\n"
            "Sort code 12-34-56 Account 87654321\n"
            "2026-12-02 Tesco -45.50\n"
        )
        scrubbed = scrub_pii(raw, names=["Jane Doe"])
        findings = audit_text(scrubbed, forbidden_terms=["Jane Doe"])
        self.assertEqual(findings, [])
        assert_safe_for_ai(scrubbed, forbidden_terms=["Jane Doe"])

    def test_detects_residual_email_and_phone_and_never_leaks_secret_in_error(self) -> None:
        dirty = "line 1 ok\ncontact secret.person@private.org or 07700900123\n"
        findings = audit_text(dirty)
        categories = {f.category for f in findings}
        self.assertIn("email", categories)
        self.assertIn("phone", categories)
        self.assertTrue(all(isinstance(f, AuditFinding) for f in findings))
        self.assertEqual(findings[0].line_number, 2)

        with self.assertRaises(PrivacyLeakError) as ctx:
            assert_safe_for_ai(dirty)
        msg = str(ctx.exception)
        self.assertNotIn("secret.person@private.org", msg)
        self.assertNotIn("07700900123", msg)

    def test_detects_forbidden_custom_term_case_insensitive(self) -> None:
        text = "Transfer to ACME HOLDINGS LTD -1200.00\n"
        findings = audit_text(text, forbidden_terms=["acme holdings ltd"])
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].category, "forbidden_term")
        self.assertNotIn("ACME HOLDINGS LTD", findings[0].redacted_preview)


if __name__ == "__main__":
    unittest.main()
