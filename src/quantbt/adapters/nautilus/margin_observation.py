"""Report the margin rules that a Nautilus route leaves unenforced.

Nautilus 1.230 skips margin-account risk checks and has no maintenance
liquidation here. This observer changes no fill, position or equity. It only
compares the finished account with the requested leverage and maintenance ratio
at bar closes, so an intrabar breach can go unseen and a bar-close shortfall
does not prove that entry admission would have rejected the order.
"""
from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
import math
import warnings
from typing import Dict

import numpy as np
import pandas as pd


def _symbol_values(symbols, spec, *, default: float, label: str, allow_zero: bool = False) -> np.ndarray:
    if spec is None:
        return np.full(len(symbols), float(default), dtype=float)
    if isinstance(spec, Mapping):
        out = []
        for symbol in symbols:
            if symbol not in spec or spec[symbol] is None:
                raise ValueError(f"missing {label} for {symbol!r}")
            raw = spec[symbol]
            val = float(raw)
            if not math.isfinite(val) or (val < 0.0 if allow_zero else val <= 0.0):
                raise ValueError(f"invalid {label} for {symbol!r}: {raw!r}")
            out.append(val)
        return np.asarray(out, dtype=float)
    val = float(spec)
    if not math.isfinite(val) or (val < 0.0 if allow_zero else val <= 0.0):
        raise ValueError(f"invalid {label}: {spec!r}")
    return np.full(len(symbols), val, dtype=float)


def _growth_mask(units: np.ndarray, size_increments: np.ndarray | None) -> np.ndarray:
    before = np.vstack([np.zeros((1, units.shape[1]), dtype=float), units[:-1]])
    flipped = units * before < 0.0
    nonfinite = ~np.isfinite(units) | ~np.isfinite(before)
    abs_u = np.abs(units)
    abs_b = np.abs(before)
    if size_increments is None:
        increased = abs_u > abs_b
    else:
        increased = np.zeros_like(units, dtype=bool)
        for j, step in enumerate(size_increments):
            if step <= 0.0:
                increased[:, j] = abs_u[:, j] > abs_b[:, j]
            else:
                # Compare rounded integer step counts so binary-float drift (e.g. 0.3 vs 0.4 at step 0.1)
                # cannot drop real step increases.
                increased[:, j] = np.rint(abs_u[:, j] / step) > np.rint(abs_b[:, j] / step)
    return (increased | flipped | nonfinite).any(axis=1)


def _exact_gross_fraction(units_row: np.ndarray, marks_row: np.ndarray, active_row: np.ndarray, mult_d: list[Fraction]) -> Fraction:
    return sum(
        (
            abs(Fraction(str(float(units_row[j]))) * Fraction(str(float(marks_row[j]))) * mult_d[j])
            for j in range(len(mult_d))
            if active_row[j]
        ),
        Fraction(0),
    )


def observe_margin(
    result,
    *,
    leverage: float,
    maintenance_ratio: float,
    admission: bool,
    multiplier=1.0,
    size_increments=None,
) -> Dict:
    """Describe the control and the bar closes where requested limits were broken or unobserved."""
    symbols = list(result.symbols)
    index = result.equity.index
    if not index.is_unique or not index.is_monotonic_increasing:
        raise ValueError("margin observation requires a unique monotonically increasing index")
    if not result.closes.index.equals(index) or not result.positions.index.equals(index):
        raise ValueError("margin observation requires aligned equity, closes, and positions indices")
    marks = result.closes[[f"Close_{symbol}" for symbol in symbols]].to_numpy(float)
    units = result.positions[[f"Position_{symbol}" for symbol in symbols]].to_numpy(float)
    equity = result.equity.to_numpy(float)
    mult = _symbol_values(symbols, multiplier, default=1.0, label="contract multiplier")
    steps = (
        None
        if size_increments is None
        else _symbol_values(symbols, size_increments, default=0.0, label="size increment", allow_zero=True)
    )

    active = units != 0.0
    held = active.any(axis=1)
    bad_mark_or_unit = active & (~np.isfinite(marks) | (marks <= 0.0) | ~np.isfinite(units))
    unobserved_mark = bad_mark_or_unit.any(axis=1)
    unobserved_equity = held & ~np.isfinite(equity)
    observable = held & ~unobserved_mark & ~unobserved_equity

    safe_marks = np.where(active & np.isfinite(marks) & (marks > 0.0), marks, 0.0)
    safe_units = np.where(active & np.isfinite(units), units, 0.0)
    gross = np.abs(safe_units * safe_marks * mult).sum(axis=1)
    grown = _growth_mask(units, steps)

    lev_f = float(leverage)
    mm_f = float(maintenance_ratio)
    im_mask = observable & grown & (equity * lev_f < gross)
    mm_mask = observable & (equity <= gross * mm_f)

    # Re-evaluate only near-equality boundary bars with Fraction to avoid binary-float flips at exact equality
    # while staying vectorized (~ms per 200k bars).
    tol = 1e-9 * np.maximum(1.0, gross)
    near_im = np.flatnonzero(observable & grown & (np.abs(equity * lev_f - gross) <= tol))
    near_mm = np.flatnonzero(observable & (np.abs(equity - gross * mm_f) <= tol))
    if len(near_im) or len(near_mm):
        lev_d = Fraction(str(lev_f))
        mm_d = Fraction(str(mm_f))
        mult_d = [Fraction(str(float(m))) for m in mult]
        for i in near_im:
            im_mask[i] = Fraction(str(float(equity[i]))) * lev_d < _exact_gross_fraction(units[i], marks[i], active[i], mult_d)
        for i in near_mm:
            mm_mask[i] = Fraction(str(float(equity[i]))) <= _exact_gross_fraction(units[i], marks[i], active[i], mult_d) * mm_d

    index = result.equity.index
    return {
        "schema": "nautilus-margin-observation-v1",
        "initial_margin_admission": "portfolio_market_targets" if admission else "not_enforced",
        "maintenance_liquidation": "not_enforced",
        "basis": "bar_close",
        "intrabar_breaches_observed": False,
        "leverage": lev_f,
        "maintenance_ratio": mm_f,
        "multipliers": {s: float(m) for s, m in zip(symbols, mult, strict=True)},
        "initial_margin_shortfall_at": [str(t) for t in index[im_mask]],
        "maintenance_breach_at": [str(t) for t in index[mm_mask]],
        "unobserved_mark_at": [str(t) for t in index[unobserved_mark]],
        "unobserved_equity_at": [str(t) for t in index[unobserved_equity]],
    }


def _first_timestamp(values: list[str]) -> str:
    return str(min(pd.Timestamp(t) for t in values))


def warn_unenforced(observation: Dict, *, stacklevel: int) -> None:
    ignored_cs = observation.get("ignored_contract_size")
    initial = observation.get("initial_margin_shortfall_at", [])
    maintenance = observation.get("maintenance_breach_at", [])
    unobserved_mark = observation.get("unobserved_mark_at", [])
    unobserved_equity = observation.get("unobserved_equity_at", [])
    unobserved = sorted(set(unobserved_mark) | set(unobserved_equity), key=pd.Timestamp)
    if not initial and not maintenance and not unobserved and not ignored_cs:
        return

    admission_mode = observation["initial_margin_admission"]
    if admission_mode == "portfolio_market_targets":
        control = (
            "This Nautilus route runs portfolio_close_admission for initial margin, "
            "but does not enforce maintenance liquidation."
        )
    else:
        control = "This Nautilus route does not enforce initial margin or maintenance liquidation."

    parts = [control]
    if ignored_cs:
        parts.append(
            f"Requested non-unit contract_size {ignored_cs!r} is ignored by this Nautilus route; "
            "the native instrument multiplier 1.0 was used."
        )
    breaches = set(initial) | set(maintenance)
    if breaches:
        first = _first_timestamp(list(breaches))
        if admission_mode == "portfolio_market_targets" and not initial:
            parts.append(
                f"At {len(breaches)} bar close(s) (first at {first}), the finished account was "
                "at or below the maintenance limit; intrabar breaches are not observed."
            )
        else:
            parts.append(
                f"At {len(breaches)} bar close(s) (first at {first}), the finished account was "
                "below the requested margin limit(s); bar-close observation does not prove admission "
                "rejection and intrabar breaches are not observed."
            )
    if unobserved:
        first_u = _first_timestamp(unobserved)
        parts.append(
            f"Margin status was unobserved at {len(unobserved)} bar close(s) (first at {first_u}) "
            "because a held position lacked a finite positive mark or finite equity."
        )
    parts.append("See metadata['nautilus_margin_observation_v1'].")
    warnings.warn(" ".join(parts), UserWarning, stacklevel=stacklevel + 1)
