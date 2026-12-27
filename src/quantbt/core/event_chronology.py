"""Price-boundary arithmetic for the chronological event-clock correction.

These pure functions do not mutate an account or certify an execution route.
Valuation and risk prices are separate, already-admitted observations.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from numbers import Real
from typing import Sequence

from quantbt.core.equity_accumulation import post_equity
from quantbt.core.quantity_lattice import signed_grid_value


@dataclass(frozen=True, slots=True)
class BoundaryAccountV1:
    equity: float
    initial_margin: float
    maintenance_margin: float
    gross_notional: float
    free_initial_margin: float
    residual: float = 0.0


def _finite(value: Real, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} requires a real number, not a boolean")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def _vector(values: Sequence[Real], name: str, *, positive=False, nonnegative=False) -> tuple[float, ...]:
    result = tuple(_finite(value, name) for value in values)
    if not result:
        raise ValueError(f"{name} must not be empty")
    if positive and any(value <= 0.0 for value in result):
        raise ValueError(f"{name} must be positive")
    if nonnegative and any(value < 0.0 for value in result):
        raise ValueError(f"{name} must be nonnegative")
    return result


def _aligned(positions, **vectors):
    quantity = _vector(positions, "positions")
    result = {name: _vector(values, name, positive=name != "maintenance_ratios",
                             nonnegative=name == "maintenance_ratios")
              for name, values in vectors.items()}
    if any(len(values) != len(quantity) for values in result.values()):
        raise ValueError("boundary vectors must have identical lengths")
    return quantity, result


def _checked(value: float) -> float:
    if not math.isfinite(value):
        raise ValueError("boundary arithmetic overflow")
    return value


def simultaneous_sum(values: Sequence[Real], label: str = "boundary") -> float:
    """Round a finite set of simultaneous legs once at its account boundary."""
    try:
        total = math.fsum(values)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{label} arithmetic overflow") from exc
    if not math.isfinite(total):
        raise ValueError(f"{label} arithmetic overflow")
    return total


def mark_boundary(
    equity: Real,
    positions: Sequence[Real],
    previous_valuation_prices: Sequence[Real],
    valuation_prices: Sequence[Real],
    risk_prices: Sequence[Real],
    multipliers: Sequence[Real],
    leverages: Sequence[Real],
    maintenance_ratios: Sequence[Real],
    *, quantity_steps: Sequence[Real] | None = None,
    residual: float = 0.0,
) -> BoundaryAccountV1:
    """Mark actual inventory and compute gross-cross margins at one boundary.

    Free initial margin is descriptive, not a liquidation predicate. A caller
    must still distinguish reducing orders from orders that add exposure.
    """
    equity = _finite(equity, "equity")
    quantity, v = _aligned(positions, previous_valuation_prices=previous_valuation_prices,
        valuation_prices=valuation_prices, risk_prices=risk_prices, multipliers=multipliers,
        leverages=leverages, maintenance_ratios=maintenance_ratios)
    if quantity_steps is not None and len(quantity_steps) != len(quantity):
        raise ValueError("quantity_steps must align with positions")
    im, mm, notionals = [], [], []
    for i, position in enumerate(quantity):
        step = 0.0 if quantity_steps is None else quantity_steps[i]
        change = v["valuation_prices"][i] - v["previous_valuation_prices"][i]
        pnl = _checked(signed_grid_value(position, change, v["multipliers"][i], step))
        equity, residual = post_equity(equity, residual, pnl)
        _checked(equity)
        notional = _checked(signed_grid_value(abs(position), v["risk_prices"][i], v["multipliers"][i], step))
        notionals.append(notional)
        im.append(notional / v["leverages"][i])
        mm.append(notional * v["maintenance_ratios"][i])
    initial, maintenance, gross = map(simultaneous_sum, (im, mm, notionals))
    return BoundaryAccountV1(equity, initial, maintenance, gross, _checked(equity - initial), residual)


def first_passage_fraction(start: Real, end: Real, threshold: Real, at_or_above: bool) -> float | None:
    """Find the first inclusive threshold crossing on the remaining segment."""
    if type(at_or_above) is not bool:
        raise TypeError("at_or_above requires an exact boolean")
    start, end, threshold = (_finite(value, name) for value, name in
                             ((start, "start"), (end, "end"), (threshold, "threshold")))
    if min(start, end, threshold) <= 0.0:
        raise ValueError("segment prices and threshold must be positive")
    satisfied = start >= threshold if at_or_above else start <= threshold
    if satisfied:
        return 0.0
    reached = end >= threshold if at_or_above else end <= threshold
    if not reached:
        return None
    if threshold == end:
        return 1.0
    # Keep strict interior touches separate from open and close processing.
    fraction = _checked((threshold - start) / (end - start))
    return min(math.nextafter(1.0, 0.0), max(math.nextafter(0.0, 1.0), fraction))


def risk_crossing_fraction(
    equity_start: Real,
    positions: Sequence[Real],
    valuation_start: Sequence[Real],
    valuation_end: Sequence[Real],
    risk_start: Sequence[Real],
    risk_end: Sequence[Real],
    multipliers: Sequence[Real],
    maintenance_ratios: Sequence[Real],
    *, quantity_steps: Sequence[Real] | None = None,
    residual: float = 0.0,
) -> float | None:
    """First E-MM crossing while inventory is constant and prices are linear.

    Endpoint prices describe a declared modeled segment, not information the
    strategy or admission logic receives at the starting boundary. A zero
    fraction also covers nonpositive equity with no exposure; the account
    owner, not this helper, decides bankruptcy versus liquidation disposition.
    """
    equity_start = _finite(equity_start, "equity_start")
    quantity, v = _aligned(positions, valuation_start=valuation_start, valuation_end=valuation_end,
        risk_start=risk_start, risk_end=risk_end, multipliers=multipliers,
        maintenance_ratios=maintenance_ratios)
    if quantity_steps is not None and len(quantity_steps) != len(quantity):
        raise ValueError("quantity_steps must align with positions")
    # Only the hypothetical end mark consumes the unposted low part.
    # The start is already the rounded account snapshot.
    balances, before, after = [equity_start, _finite(residual, "residual")], [], []
    for i, position in enumerate(quantity):
        multiplier = v["multipliers"][i]
        step = 0.0 if quantity_steps is None else quantity_steps[i]
        change = v["valuation_end"][i] - v["valuation_start"][i]
        pnl = _checked(signed_grid_value(position, change, multiplier, step))
        balances.append(pnl)
        start = signed_grid_value(abs(position), v["risk_start"][i], multiplier, step)
        end = signed_grid_value(abs(position), v["risk_end"][i], multiplier, step)
        before.append(start * v["maintenance_ratios"][i])
        after.append(end * v["maintenance_ratios"][i])
    equity_end, mm_start, mm_end = map(simultaneous_sum, (balances, before, after))
    head_start = _checked(equity_start - mm_start)
    head_end = _checked(equity_end - mm_end)
    if head_start <= 0.0:
        return 0.0
    if head_end > 0.0:
        return None
    return _checked(head_start / _checked(head_start - head_end))


__all__ = ["BoundaryAccountV1", "mark_boundary", "first_passage_fraction", "risk_crossing_fraction"]
