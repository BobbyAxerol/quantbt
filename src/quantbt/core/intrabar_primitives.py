"""Shared array normalization and side-aware price-grid primitives."""
from typing import Optional

import numpy as np


def _optional_float_array(value) -> Optional[np.ndarray]:
    if value is None:
        return None
    return np.ascontiguousarray(value, dtype=np.float64)


def _optional_bool_array(value) -> Optional[np.ndarray]:
    if value is None:
        return None
    return np.ascontiguousarray(value, dtype=np.bool_)


def _market_price(open_price: float, side: int, slippage_rate: float, *, tick_size: float = 0.0) -> float:
    raw = float(open_price * (1.0 + slippage_rate if side > 0 else 1.0 - slippage_rate))
    return _quantize_price(raw, side, tick_size)


def _quantize_price(price: float, side: int, tick_size: float) -> float:
    tick = float(tick_size)
    if tick <= 0.0 or not np.isfinite(price):
        return float(price)
    units = price / tick
    nearest = _tick_value(round(units, 0), tick)
    if _snap_protective_touch(price, nearest, tick) == nearest:
        return nearest
    ticks = np.ceil(units - 1e-12) if side > 0 else np.floor(units + 1e-12)
    return float(_tick_value(ticks, tick))


def _tick_value(units, tick):
    """Round a compact decimal tick count once, without widening touch tolerance."""
    scale = 1.0
    while scale <= 1e22:
        digits = round(tick * scale, 0)
        if digits / scale == tick:
            numerator = units * digits
            if abs(numerator) <= 9_007_199_254_740_991.0:
                return numerator / scale
            break
        scale *= 10.0
    return units * tick


def _legacy_tp_price(price: float, side: int, tick: float) -> float:
    """Historical second rounding of the legacy TP exit only."""
    if tick <= 0.0 or not np.isfinite(price):
        return float(price)
    if side > 0:
        return float(np.ceil((float(price) / tick) - 1e-12) * tick)
    return float(np.floor((float(price) / tick) + 1e-12) * tick)


def _snap_protective_touch(price: float, level: float, tick_size: float) -> float:
    """Reconcile decimal tick representations for a protective comparison."""
    distance = abs(price - level)
    if 0.0 < distance <= tick_size * 1e-8:
        # The declared tick caps the tolerance even at very large prices.
        if distance <= 2.0 * (np.nextafter(level, np.inf) - level):
            return level
    return price
