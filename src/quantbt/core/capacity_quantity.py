"""Lot-floor arithmetic for a finite exogenous quantity budget, without fills."""
import math
from numbers import Real
import numpy as np

MAX_QUANTIZED_CAPACITY_COUNT = 9_007_199_254_740_991


def capacity_tolerance(capacity, step):
    """Bound representation noise by both eight ULPs and a fraction of one lot."""
    ulps = 8 * math.ulp(capacity)
    return min(ulps, step * 1e-8) if step > 0. else ulps


def capacity_quantity_floor(available, step):
    if (isinstance(available, bool) or isinstance(step, bool)
            or not isinstance(available, Real) or not isinstance(step, Real)):
        raise ValueError('finite nonnegative capacity and lot step required')
    available, step = float(available), float(step)
    return capacity_quantity_floor_scalar_v2(available,step)


def capacity_quantity_floor_scalar_v2(available,step):
    """Shared f64 primitive, also compiled by the optional Numba owner."""
    if not math.isfinite(available) or not math.isfinite(step) or available < 0. or step < 0.:
        raise ValueError('finite nonnegative capacity and lot step required')
    if step == 0.:
        return available
    units = available / step
    if not math.isfinite(units) or units > MAX_QUANTIZED_CAPACITY_COUNT:
        raise ValueError('quantized capacity exceeds the exact f64 integer-count range')
    candidate = round(units) * step
    if math.isfinite(candidate):
        high=max(candidate,available)
        ulp=(high-np.nextafter(high,0.) if high==1.7976931348623157e308 else np.nextafter(high,math.inf)-high)
        if candidate<=available+min(8*ulp,step*1e-8):return candidate
    lower = math.floor(units) * step
    high=max(lower,available)
    ulp=(high-np.nextafter(high,0.) if high==1.7976931348623157e308 else np.nextafter(high,math.inf)-high)
    if lower > available + min(8*ulp,step*1e-8):
        lower = max(0, math.floor(units)-1) * step
    if not math.isfinite(lower):
        raise ValueError('quantized capacity cannot produce a finite quantity')
    return lower
