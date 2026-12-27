"""Terminal deficit disclosures, in account currency. Never post cash twice."""

from math import fsum

import numpy as np

from .event import LIQ_AFTER_FUNDING


def terminal_record(index, bar, equity, treatment, source):
    """A single memo on the terminal transition, distinct from a fee or fill."""
    deficit = max(0., -equity)
    path = np.zeros(len(index), dtype=np.float64)
    path[bar] = deficit
    return path, {
        "bankruptcy_deficit": deficit,
        "bankruptcy_ledger_v1": {
            "bar": bar,
            "timestamp_ns": int(index[bar].value),
            "equity_treatment": treatment,
            "source": source,
            "pre_floor_equity": equity,
            "deficit": deficit,
        },
    }


def disclose_funding_floor(result, contract_sizes):
    """Read the legacy post-funding transition before its zero-equity allocation.

    Legacy funding precedes every order in this bar. Chronological execution
    can instead have earlier fills within the bar, so use its point witness.
    Executed closeouts account separately for price, fees and writeoffs.
    """
    metadata = result.metadata
    bar = result.liquidation_bar
    if (not result.liquidated or metadata.get("liquidation_reason") != LIQ_AFTER_FUNDING
            or metadata.get("liquidation_execution_v1") is not None
            or not 0 <= bar < len(result.equity)):
        return
    point = metadata.get("chronological_liquidation_v1")
    if point is not None:
        equity = float(point["pre_liquidation_equity"])
        source = "chronological_liquidation_v1"
    elif bar and "chronological_profile_v1" not in metadata:
        # Read only the transition. Never use future fills, terminal (flat)
        # quantities, or unscaled price returns to infer the carried PnL.
        position = result.positions.iloc[bar - 1].to_numpy()
        move = result.closes.iloc[bar].to_numpy() - result.closes.iloc[bar - 1].to_numpy()
        changes = (qty * delta * size for qty, delta, size in
                   zip(position, move, contract_sizes, strict=True) if qty != 0.)
        equity = fsum((result.equity.iloc[bar - 1], *changes, -result.funding.iloc[bar]))
        source = "carried_close_pnl_and_funding"
    else:
        return
    path, record = terminal_record(result.equity.index, bar, equity, "zero_equity_legacy", source)
    result.diagnostics["bankruptcy_deficit"] = path
    metadata.update(record)
