"""
quantbt.sizing.modes
--------------------
Position scaling: converts raw signal weights into target *units* (contracts)
that the numba engine can consume directly.

Five modes
~~~~~~~~~~
notional
    target_units[i] = signal[i] × (alloc / (close[i] × contract_size))
    Units recomputed every bar → constant notional exposure.
    Generates a trade whenever signal OR price changes.  High turnover on
    intraday data; intended for EOD / multi-day bars.

unit
    target_units[i] = signal[i] × (alloc / (close[0] × contract_size))
    Scale fixed at the *first* bar's price.  Units stable as price moves;
    notional drifts with the market.

signal_notional  ← recommended for systematic strategies
    Units are re-anchored to current price ONLY when the signal weight
    changes.  Between signal changes the unit count is frozen → no
    spurious micro-trades due to price drift.
    target_units[i] = signal[i] × (alloc / (close[change_bar] × contract_size))

pct_equity
    Raw weight is passed straight through to the %_equity numba kernel,
    which sizes units from live equity at execution time.
    Returns the raw signal unchanged; no pre-scaling needed.

dca_ladder
    Raw signed structural level is passed straight through to the DCA ladder
    execution kernel.  The kernel turns High/Low limit touches into actual
    filled units at each grid trigger price.

Parameters
----------
signal : pd.Series       raw weight (float), e.g. 1.0 / -0.5 / 0.3
close  : pd.Series       closing price, same index as signal
alloc  : float           notional allocation per full signal unit (USD)
use_pyramiding : bool    if False, signal is clipped to {-1, 0, 1}
contract_size : float    positive notional/PnL multiplier per contract (default 1)

Returns
-------
pd.Series  target units (float), same index as signal
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _contract_multiplier(contract_size: float) -> float:
    value = float(contract_size)
    if not np.isfinite(value) or value <= 0.0:
        raise ValueError("contract_size must be finite and > 0")
    return value


def scale_notional(
    signal: pd.Series,
    close: pd.Series,
    alloc: float,
    use_pyramiding: bool = True,
    contract_size: float = 1.0,
) -> pd.Series:
    sig = signal if use_pyramiding else np.sign(signal)
    denom = close * _contract_multiplier(contract_size)
    valid = np.isfinite(denom) & (denom > 0.0)
    return (sig * (alloc / denom.where(valid))).fillna(0.0)


def scale_unit(
    signal: pd.Series,
    close: pd.Series,
    alloc: float,
    use_pyramiding: bool = True,
    contract_size: float = 1.0,
) -> pd.Series:
    sig   = signal if use_pyramiding else np.sign(signal)
    denom = close.to_numpy(dtype=np.float64) * _contract_multiplier(contract_size)
    valid = np.flatnonzero(np.isfinite(denom) & (denom > 0.0))
    if not len(valid):
        return pd.Series(0.0, index=signal.index)
    first = int(valid[0])
    scale = np.zeros(len(signal), dtype=np.float64)
    scale[first:] = alloc / denom[first]
    return sig * scale


def scale_signal_notional(
    signal: pd.Series,
    close: pd.Series,
    alloc: float,
    use_pyramiding: bool = True,
    contract_size: float = 1.0,
    *,
    tradable: np.ndarray | None = None,
    first_executable_bar: int = 0,
) -> pd.Series:
    """
    Anchor-on-change scaling.

    The first eligible price fixes the units until the signal changes. When
    a tradability mask is supplied, a valuation-only price gives an indicative
    target while the scale is waiting for an executable quote.
    """
    sig_vals = signal.values if use_pyramiding else np.sign(signal.values)
    pr_vals  = close.to_numpy(dtype=np.float64) * _contract_multiplier(contract_size)
    n        = len(sig_vals)
    target   = np.zeros(n, dtype=np.float64)

    current_scale = 0.0
    for i in range(n):
        if i == 0 or sig_vals[i] != sig_vals[i - 1]:
            current_scale = 0.0
        scale = current_scale
        if scale == 0.0:
            if sig_vals[i] != 0 and np.isfinite(pr_vals[i]) and pr_vals[i] > 0.0:
                scale = alloc / pr_vals[i]
                if i >= first_executable_bar and (tradable is None or tradable[i]):
                    current_scale = scale
        target[i] = sig_vals[i] * scale

    return pd.Series(target, index=signal.index)


def scale_pct_equity(
    signal: pd.Series,
    use_pyramiding: bool = True,
) -> pd.Series:
    """
    No pre-scaling.  Pass raw weight directly; the numba kernel sizes from
    live equity at execution time.
    """
    return signal if use_pyramiding else np.sign(signal).astype(float)


def scale_dca_ladder(signal: pd.Series) -> pd.Series:
    """
    No pre-scaling.  Pass signed structural levels directly:
    +1..+N for long ladders, -1..-N for short ladders, 0 for flat.
    """
    return signal.astype(float)


# ── dispatcher ──────────────────────────────────────────────────────────────

def compute_target_units(
    hedge_type:     str,
    signal:         pd.Series,
    close:          pd.Series,
    alloc:          float,
    use_pyramiding: bool = True,
    contract_size: float = 1.0,
    *,
    tradable: np.ndarray | None = None,
    first_executable_bar: int = 0,
) -> pd.Series:
    """
    Central dispatcher.  Returns target-unit series for any supported mode.

    Parameters
    ----------
    hedge_type : {'notional', 'unit', 'signal_notional', '%_equity', 'dca_ladder'}
    signal     : raw weight series
    close      : close price series
    alloc      : notional per full unit of signal
    use_pyramiding : allow fractional weights; if False snaps to {-1,0,1}
    contract_size : positive notional/PnL multiplier per contract
    """
    ht = hedge_type.lower().strip()

    if ht == "notional":
        return scale_notional(signal, close, alloc, use_pyramiding, contract_size)

    if ht == "unit":
        return scale_unit(signal, close, alloc, use_pyramiding, contract_size)

    if ht in ("signal_notional", "signal"):
        return scale_signal_notional(
            signal, close, alloc, use_pyramiding, contract_size,
            tradable=tradable, first_executable_bar=first_executable_bar,
        )

    if ht in ("%_equity", "pct_equity"):
        return scale_pct_equity(signal, use_pyramiding)

    if ht in ("dca_ladder", "dca"):
        return scale_dca_ladder(signal)

    raise ValueError(
        f"Unknown hedge_type '{hedge_type}'. "
        "Choose from: 'notional', 'unit', 'signal_notional', '%_equity', 'dca_ladder'."
    )
