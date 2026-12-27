"""Compiled single-position boundary geometry, without account/fill mutation."""

import numpy as np
from numba import njit
from numba.extending import register_jitable

from .intrabar_primitives import _snap_protective_touch
from .equity_accumulation import post_equity, post_fill
from .quantity_lattice import grid_notional, signed_grid_value


register_jitable(post_equity)
register_jitable(post_fill)
_grid_notional_numba = register_jitable(grid_notional)
_signed_grid_value = register_jitable(signed_grid_value)
_snap_protective_touch_numba = register_jitable(_snap_protective_touch)

# Frozen admission codes; importing intrabar_kernel here would create a cycle.
REASON_NONE = 0
REASON_STOP = 5
REASON_TP = 6
REASON_LIQUIDATION = 7


@register_jitable
def _real_scalar(value):
    if isinstance(value, (bool, np.bool_)) or not isinstance(
        value,
        (int, float, np.int8, np.int16, np.int32, np.int64,
         np.uint8, np.uint16, np.uint32, np.uint64, np.float32, np.float64),
    ):
        raise TypeError("boundary inputs require real numeric scalars, not booleans")
    return float(value)


@register_jitable
def _finite_scalar(value):
    value = _real_scalar(value)
    if not np.isfinite(value):
        raise ValueError("boundary inputs must be finite")
    return value


@register_jitable
def _positive_scalar(value):
    value = _finite_scalar(value)
    if value <= 0.0:
        raise ValueError("boundary prices and contract_size must be positive")
    return value


@register_jitable
def _level_scalar(value):
    value = _real_scalar(value)
    if not np.isnan(value) and (not np.isfinite(value) or value <= 0.0):
        raise ValueError("stop and target must be NaN or finite positive prices")
    return value


@register_jitable
def _checked(value):
    if not np.isfinite(value):
        raise ValueError("boundary arithmetic overflow")
    return value


@register_jitable
def _first_passage(start, end, level, above, tick_size):
    start = _snap_protective_touch_numba(start, level, tick_size)
    end = _snap_protective_touch_numba(end, level, tick_size)
    if (start >= level if above else start <= level):
        return 0.0
    if (end >= level if above else end <= level):
        return _checked((level - start) / (end - start))
    return np.nan


@register_jitable
def _notional(amount, price, multiplier, step):
    if step > 0.0:
        return _grid_notional_numba(amount, step, price, multiplier)
    return amount * price * multiplier


@register_jitable
def _risk_fraction(equity, position, start, end, contract_size, maintenance_ratio, qty_step, residual=0.):
    pnl = _checked(_signed_grid_value(position, end - start, contract_size, qty_step))
    equity_end, _ = post_equity(equity, residual, pnl)
    _checked(equity_end)
    mm_start = _checked(_notional(abs(position), start, contract_size, qty_step) * maintenance_ratio)
    mm_end = _checked(_notional(abs(position), end, contract_size, qty_step) * maintenance_ratio)
    head_start = _checked(equity - mm_start)
    head_end = _checked(equity_end - mm_end)
    if head_start <= 0.0:
        return 0.0
    if head_end > 0.0:
        return np.nan
    return _checked(head_start / _checked(head_start - head_end))


@njit(cache=True, nogil=True)
def ordered_intrabar_boundary_numba(
    equity, position, last_reference, open_price, high, low, close, stop, target,
    contract_size, maintenance_ratio, high_first, has_close_funding,
    close_funding_rate, improve_tp_gap, tick_size=0.,
):
    """Scalar geometry for inventory without an instrument lattice."""
    return _ordered_boundary_impl(
        equity, position, last_reference, open_price, high, low, close, stop, target,
        contract_size, maintenance_ratio, high_first, has_close_funding,
        close_funding_rate, improve_tp_gap, tick_size, 0., 0.,
    )[:7]


@register_jitable
def _ordered_boundary_impl(
    equity, position, last_reference, open_price, high, low, close, stop, target,
    contract_size, maintenance_ratio, high_first, has_close_funding,
    close_funding_rate, improve_tp_gap, tick_size=0., qty_step=0., residual=0.,
):
    """Return (equity, reference, reason, limit, funding, ambiguous, applied, residual).

    Stop/target and an absent limit use NaN. The funding rate must be finite
    even when its explicit presence flag is false. Quantities are actual signed
    inventory, never rounded here. Callers own OHLC tape validation and fills.
    All arithmetic helpers remain ordinary Python functions under ``py_func``.
    """
    equity = _finite_scalar(equity)
    position = _finite_scalar(position)
    last_reference = _positive_scalar(last_reference)
    open_price = _positive_scalar(open_price)
    high = _positive_scalar(high)
    low = _positive_scalar(low)
    close = _positive_scalar(close)
    stop = _level_scalar(stop)
    target = _level_scalar(target)
    contract_size = _positive_scalar(contract_size)
    maintenance_ratio = _finite_scalar(maintenance_ratio)
    close_funding_rate = _finite_scalar(close_funding_rate)
    if maintenance_ratio < 0.0:
        raise ValueError("maintenance_ratio must be nonnegative")
    if not isinstance(high_first, (bool, np.bool_)):
        raise TypeError("high_first requires a boolean")
    if not isinstance(has_close_funding, (bool, np.bool_)):
        raise TypeError("has_close_funding requires a boolean")
    if not isinstance(improve_tp_gap, (bool, np.bool_)):
        raise TypeError("improve_tp_gap requires a boolean")

    side = 1 if position > 0.0 else -1
    equity, residual = post_equity(equity, residual, _checked(_signed_grid_value(position, open_price - last_reference, contract_size, qty_step)))
    _checked(equity)
    current = open_price
    funding = 0.0
    stop_point = _snap_protective_touch_numba(low if side > 0 else high, stop, tick_size)
    target_point = _snap_protective_touch_numba(high if side > 0 else low, target, tick_size)
    stop_hit = np.isfinite(stop) and (stop_point <= stop if side > 0 else stop_point >= stop)
    tp_hit = np.isfinite(target) and (target_point >= target if side > 0 else target_point <= target)
    ambiguous = bool(stop_hit and tp_hit)
    first_extreme = high if high_first else low
    second_extreme = low if high_first else high
    # The duplicate opening point resolves gaps before either modeled extreme.
    points = (open_price, open_price, first_extreme, second_extreme, close)

    for segment in range(4):
        end = points[segment + 1]
        fraction = 1.0
        reason = REASON_NONE
        if np.isfinite(stop):
            crossed = _first_passage(current, end, stop, side < 0, tick_size)
            if not np.isnan(crossed) and (reason == REASON_NONE or crossed < fraction):
                fraction = crossed
                reason = REASON_STOP
        if np.isfinite(target):
            crossed = _first_passage(current, end, target, side > 0, tick_size)
            if not np.isnan(crossed) and (reason == REASON_NONE or crossed < fraction):
                fraction = crossed
                reason = REASON_TP

        # Bound the risk segment by the exact first touch, as in the reference.
        reference = end
        if fraction == 0.0:
            reference = current
        elif fraction < 1.0:
            reference = stop if reason == REASON_STOP else target
        crossed = _risk_fraction(equity, position, current, reference, contract_size, maintenance_ratio, qty_step, residual)
        if not np.isnan(crossed):
            if crossed < 1.0:
                reference = _checked(current + (reference - current) * crossed)
            reason = REASON_LIQUIDATION
        if reason != REASON_NONE and (
            segment != 3 or fraction < 1.0 or reason == REASON_LIQUIDATION
        ):
            equity, residual = post_equity(equity, residual, _checked(_signed_grid_value(position, reference - current, contract_size, qty_step)))
            _checked(equity)
            limit = target if reason == REASON_TP else np.nan
            if reason == REASON_TP and segment == 0 and improve_tp_gap:
                limit = max(open_price, target) if side > 0 else min(open_price, target)
            return equity, reference, reason, limit, funding, ambiguous, False, residual

        equity, residual = post_equity(equity, residual, _checked(_signed_grid_value(position, end - current, contract_size, qty_step)))
        _checked(equity)
        current = end
        if segment == 3:
            # A close credit cannot rescue arrival insolvency; settlement can
            # still cause insolvency before a protective event at the close.
            if not np.isnan(_risk_fraction(
                equity, position, current, current, contract_size, maintenance_ratio, qty_step, residual,
            )):
                return equity, current, REASON_LIQUIDATION, np.nan, funding, ambiguous, False, residual
            if has_close_funding:
                funding = _checked(_signed_grid_value(position, current, contract_size, qty_step) * close_funding_rate)
                equity, residual = post_equity(equity, residual, -funding)
                _checked(equity)
            funding_applied = bool(has_close_funding)
            if not np.isnan(_risk_fraction(
                equity, position, current, current, contract_size, maintenance_ratio, qty_step, residual,
            )):
                return equity, current, REASON_LIQUIDATION, np.nan, funding, ambiguous, funding_applied, residual
            if reason != REASON_NONE:
                limit = target if reason == REASON_TP else np.nan
                return equity, current, reason, limit, funding, ambiguous, funding_applied, residual

    return equity, current, REASON_NONE, np.nan, funding, ambiguous, bool(has_close_funding), residual


__all__ = ["ordered_intrabar_boundary_numba"]
