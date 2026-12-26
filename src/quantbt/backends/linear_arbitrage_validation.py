"""Fail-closed boundaries for the legacy linear package account."""
from dataclasses import replace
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
        # The plan is compiled before the account can see liquidation.
        # Keep its original schedule as input evidence only. An actual fill on
        # the terminal bar must never be discarded from an execution report.
        terminal = target.index[stop]
        if any(row.timestamp > terminal for row in result.fills):
            raise RuntimeError("atomic fill after terminal liquidation")
        end = stop + int(any(row.timestamp == terminal for row in result.fills))
        allowed = target.index[:end]
        orders = tuple(o for o in result.orders if o.timestamp in allowed)
        if "order_report" in result.metadata:
            report = result.metadata["order_report"]
            result.metadata["order_report"] = report[report.original_index < len(orders)].copy()
        result.orders = orders
        units = target.copy()
        units.iloc[stop:] = 0.0
        ratios = plan.entry_ratios.copy()
        ratios.iloc[stop:] = np.nan
        executed = replace(
            plan, target_units=units, entry_ratios=ratios,
            orders=tuple(o for o in plan.orders if o.timestamp in allowed),
            rejections=tuple(r for r in plan.rejections if r.timestamp in allowed),
            metadata={**plan.metadata, "ioc_submissions": tuple(
                i for i in plan.metadata["ioc_submissions"] if i < end
            )},
        )
        result.metadata.update(
            scheduled_arbitrage_plan=plan, arbitrage_plan=executed,
            package_target_units=units, package_rejection_report=executed.rejection_report,
        )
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
        "ratio_policy": ("freeze_on_signal_transition" if plan.spec.hedge_policy.freeze_on_entry
                         else "signal_or_ratio_transition"),
        "symbols": symbols,
        "min_free_equity": plan.spec.min_free_equity,
        "max_gross_notional": plan.spec.max_gross_notional,
        "inventory_rows_checked": stop, "liquidation_bar": stop if result.liquidated else None,
    }


def validate_package_controls(values, *, backend_maps=False):
    """Check the raw package controls before numeric aliases discard their types."""
    from ..core.preprocessor import _check_package_values, _package_number
    from ..core.funding_clock import FundingEventRates

    if type(values.get("use_funding", True)) is not bool:
        raise ValueError("use_funding must be a boolean")
    for owner, fields in (
        (values, ("fee", "fee_rate", "slippage_bps", "slippage", "initial_capital", "leverage", "maintenance_ratio")),
        (values.get("execution"), ("slippage_bps",)),
        (values.get("account"), ("initial_capital", "leverage", "maintenance_ratio")),
    ):
        for name in fields:
            amount = values.get(name) if owner is values else getattr(owner, name, None)
            if backend_maps and owner is values and name in ("fee_rate", "leverage") and isinstance(amount, dict):
                if not all(_package_number(item) for item in amount.values()):
                    raise ValueError(f"{name} requires numeric amounts by symbol")
            elif amount is not None and not _package_number(amount):
                raise ValueError(f"{name} requires a numeric amount")
    sizes = values.get("contract_size")
    if sizes is not None:
        for size in sizes.values() if isinstance(sizes, dict) else (sizes,):
            if not _package_number(size):
                raise ValueError("contract_size requires numeric multipliers")
    rate = values.get("funding_rate")
    if rate is not None:
        for value in rate.values() if isinstance(rate, dict) else (rate,):
            _check_package_values("funding_rate", value.rates if isinstance(value, FundingEventRates) else value)


def validate_direct_package(spec, config, closes, contract_size, leverage, funding_rate):
    """Bind direct backend inputs before per-symbol float conversion or funding selection."""
    spec = replace(spec)
    validate_package_controls(
        dict(account=config.account, execution=config.execution, use_funding=config.use_funding,
             fee_rate=config.fee_rate, contract_size=contract_size, leverage=leverage,
             funding_rate=funding_rate),
        backend_maps=True,
    )
    spec._validate_closes(closes)
    return spec
