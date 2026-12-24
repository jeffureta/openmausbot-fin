import json
import tempfile
import unittest
from pathlib import Path

from fin.market_data import fetch_fx_rates, parse_frankfurter_rates


class TestMarketData(unittest.TestCase):
    def test_parse_frankfurter_rates(self) -> None:
        payload = {"base": "GBP", "date": "2026-12-24", "rates": {"USD": 1.27, "EUR": 1.18, "PHP": 74.5}}
        rates = parse_frankfurter_rates(payload)
        self.assertEqual(rates["USD"], "1.27")
        self.assertEqual(rates["EUR"], "1.18")
        self.assertEqual(rates["PHP"], "74.5")

    def test_fetch_fx_rates_caches_and_falls_back_offline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "fx.json"
            sample = {"base": "GBP", "date": "2026-12-24", "rates": {"USD": 1.27}}
            first = fetch_fx_rates(cache_path=cache, opener=lambda _url: sample)
            self.assertEqual(first["rates"]["USD"], "1.27")
            self.assertTrue(cache.exists())

            def fail_opener(_url: str):
                raise OSError("offline")

            second = fetch_fx_rates(cache_path=cache, opener=fail_opener)
            self.assertEqual(second["rates"]["USD"], "1.27")
            self.assertEqual(json.loads(cache.read_text())["date"], "2026-12-24")


if __name__ == "__main__":
    unittest.main()
