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
