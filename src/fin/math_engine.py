"""Exact Decimal financial math engine (zero floating-point arithmetic)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from decimal import Decimal, ROUND_HALF_UP, getcontext


getcontext().prec = 28
_PENNY = Decimal("1")
_HUNDRED = Decimal("100")


def _round_minor(value: Decimal) -> int:
    return int(value.quantize(_PENNY, rounding=ROUND_HALF_UP))


def net_worth_gbp(snapshots: Iterable[Mapping[str, object]]) -> dict[str, object]:
    """Compute assets, liabilities, and net worth in GBP minor units using exact Decimal FX."""
    assets = 0
    liabilities = 0
    for snap in snapshots:
        balance_minor = int(snap["balance_minor"])  # type: ignore[arg-type]
        fx_rate = Decimal(str(snap.get("fx_rate_to_gbp", "1")))
        gbp_minor = _round_minor(Decimal(balance_minor) * fx_rate)
        acct_type = str(snap.get("type", "asset"))
        if acct_type == "liability":
            liabilities += abs(gbp_minor)
        else:
            assets += gbp_minor

    return {
        "currency": "GBP",
        "assets_minor": assets,
        "liabilities_minor": liabilities,
        "net_worth_minor": assets - liabilities,
    }


def amortization_payment_minor(
    principal_minor: int,
    annual_apr_pct: str | Decimal,
    term_months: int,
) -> int:
    """Compute exact monthly payment (minor units) for a fixed-rate amortizing loan."""
    if term_months <= 0:
        raise ValueError("term_months must be positive.")
    principal = Decimal(principal_minor)
    apr = Decimal(str(annual_apr_pct))
    if apr == 0:
        return _round_minor(principal / Decimal(term_months))

    monthly_rate = (apr / _HUNDRED) / Decimal("12")
    factor = (Decimal("1") + monthly_rate) ** term_months
    payment = principal * (monthly_rate * factor) / (factor - Decimal("1"))
    return _round_minor(payment)


def savings_rate_pct(inflows_minor: int, outflows_minor: int) -> str:
    """Compute savings rate as a percentage string rounded to 2 decimal places."""
    if inflows_minor <= 0:
        return "0.00"
    rate = (Decimal(inflows_minor - abs(outflows_minor)) / Decimal(inflows_minor)) * _HUNDRED
    return str(rate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def deterministic_forecast(
    *,
    starting_minor: int,
    monthly_contrib_minor: int,
    annual_return_pct: str | Decimal,
    horizon_months: int,
    scenario_deltas_pct: Mapping[str, str | Decimal] | None = None,
) -> dict[str, object]:
    """Run deterministic low / base / high compound growth scenarios."""
    base_return = Decimal(str(annual_return_pct))
    deltas = scenario_deltas_pct or {"low": "-2.0", "base": "0.0", "high": "2.0"}
    scenarios: dict[str, dict[str, object]] = {}

    for name, delta in deltas.items():
        effective_apr = base_return + Decimal(str(delta))
        monthly_rate = (effective_apr / _HUNDRED) / Decimal("12")
        balance = Decimal(starting_minor)
        for _ in range(horizon_months):
            balance = balance * (Decimal("1") + monthly_rate) + Decimal(monthly_contrib_minor)
        scenarios[name] = {
            "annual_return_pct": str(effective_apr),
            "ending_minor": _round_minor(balance),
        }

    return {
        "starting_minor": starting_minor,
        "monthly_contrib_minor": monthly_contrib_minor,
        "horizon_months": horizon_months,
        "scenarios": scenarios,
    }
