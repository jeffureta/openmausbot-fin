"""Free ($0) no-key FX and UK macroeconomic API clients with local JSON caching."""

from __future__ import annotations

import json
import urllib.request
from decimal import Decimal
from pathlib import Path
from typing import Any


FRANKFURTER_URL = "https://api.frankfurter.dev/v1/latest?base=GBP&symbols=USD,EUR,PHP"
BOE_BANK_RATE_URL = (
    "https://www.bankofengland.co.uk/boeapps/database/fromshowcolumns.asp"
    "?csv.x=yes&SeriesCodes=IUDBEDR&UsingCodes=Y&VPD=Y&CSVF=TT"
)
ONS_CPIH_URL = "https://api.ons.gov.uk/timeseries/l55o/dataset/mm23/data"


def fetch_json(url: str, *, timeout: float = 10.0) -> dict[str, Any]:
    """Fetch JSON over HTTPS using Python stdlib urllib."""
    req = urllib.request.Request(url, headers={"User-Agent": "openmausbot-fin/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw)


def parse_frankfurter_rates(payload: dict[str, Any]) -> dict[str, str]:
    """Extract GBP-based FX rates as exact decimal strings."""
    rates = payload.get("rates", {})
    return {str(code): str(Decimal(str(val))) for code, val in rates.items()}


def fetch_fx_rates(
    *,
    cache_path: Path | None = None,
    opener=fetch_json,
) -> dict[str, Any]:
    """Fetch GBP FX rates from Frankfurter, falling back to cache on error."""
    try:
        payload = opener(FRANKFURTER_URL)
        result = {
            "source": "frankfurter",
            "date": payload.get("date", ""),
            "base": payload.get("base", "GBP"),
            "rates": parse_frankfurter_rates(payload),
        }
        if cache_path is not None:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result
    except Exception:
        if cache_path is not None and cache_path.exists():
            return json.loads(cache_path.read_text(encoding="utf-8"))
        raise
