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


def reconcile_linear_package(result, plan, closes, sizes):
    """Never expose a partial close-bar package as a completed atomic simulation."""
    import numpy as np
    import pandas as pd

    target = plan.target_units
    symbols = list(target.columns)
    if not result.positions.index.equals(target.index):
        raise RuntimeError("linear package account clock mismatch")
    actual = result.positions[[f"Position_{s}" for s in symbols]].copy()
    actual.columns = symbols
    stop = len(target)
    if result.liquidated:
        stop = int(result.liquidation_bar)
        if not 0 <= stop < len(target) or not (actual.iloc[stop:] == 0).all().all():
            raise RuntimeError("unreconciled liquidation inventory")
    for leg in plan.spec.legs:
        s = leg.symbol
        expected = target[s].to_numpy()[:stop]
        held = actual[s].to_numpy()[:stop]
        tol = np.spacing(np.abs(expected)) * 8
        if leg.qty_step:
            tol = np.minimum(tol, leg.qty_step / 4)
        mismatch = ~np.isfinite(held) | (np.abs(expected - held) > tol)
        if mismatch.any():
            ts = target.index[np.flatnonzero(mismatch)[0]]
            raise RuntimeError(f"unreconciled atomic package at {ts}, leg {s}")
    prices = pd.DataFrame(closes, index=target.index)[symbols]
    notionals = actual * prices * pd.Series(sizes).reindex(symbols)
    result.metadata["spread_report"] = pd.DataFrame({
        "gross_notional": notionals.abs().sum(axis=1, skipna=False),
        "signed_notional": notionals.sum(axis=1, skipna=False),
    }, index=target.index)
    result.metadata["linear_package_v1"] = {
        "clock": "observed_close", "atomicity": "modeled_market_ioc",
        "ratio_policy": "freeze_on_signal_transition", "symbols": symbols,
        "inventory_rows_checked": stop, "liquidation_bar": stop if result.liquidated else None,
    }
