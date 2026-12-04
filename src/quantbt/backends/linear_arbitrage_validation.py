"""Fail-closed boundaries for the legacy linear package account."""
from math import isfinite

from ..contracts._shared import ContractError
from ..core.arbitrage import ContractType


def validate_linear_arbitrage_spec(spec):
    unsupported = tuple(leg.symbol for leg in spec.legs if leg.contract_type is not ContractType.LINEAR)
    if unsupported:
        raise ContractError("ARBITRAGE_NATIVE_CURRENCY_REQUIRED", "spec.legs",
            "legacy linear packages cannot account for spot assets, debt, inverse or options; "
            "use the explicit native_currency_v1 family request", details={"symbols": unsupported})
    for name in ("borrow_rate", "cash_yield"):
        value = float(getattr(spec.carry_model, name))
        if not isfinite(value) or value != 0:
            raise ContractError("ARBITRAGE_NATIVE_CURRENCY_REQUIRED", f"carry_model.{name}",
                "legacy linear packages do not post borrowing or yield; supply native carry events")


def linear_arbitrage_funding(spec, funding_rate):
    validate_linear_arbitrage_spec(spec)
    enabled = {leg.symbol for leg in spec.legs if leg.funding_enabled}
    if isinstance(funding_rate, dict):
        missing = enabled - funding_rate.keys()
        if missing:
            raise KeyError(f"funding_rate dict is missing funding-enabled symbol(s) {sorted(missing)!r}; "
                           "pass 0.0 explicitly or set use_funding=False")
        unknown = funding_rate.keys() - {leg.symbol for leg in spec.legs}
        if unknown:
            raise KeyError(f"funding_rate dict has unknown symbol(s) {sorted(unknown, key=repr)!r}")
        return {leg.symbol: funding_rate[leg.symbol] if leg.symbol in enabled else 0.0
                for leg in spec.legs}
    return {leg.symbol: funding_rate if leg.symbol in enabled else 0.0 for leg in spec.legs}
