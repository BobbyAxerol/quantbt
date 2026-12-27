"""Validate and normalize committed quantities on a declared instrument lattice."""
import math


def normalize_lot_quantity(value, step):
    units = round(value / step)
    actual = units * step
    if not math.isclose(value, actual, rel_tol=1e-12, abs_tol=step * 1e-8):
        raise ValueError("committed native quantity is outside its declared lot lattice")
    return actual if units else 0.0


def below_grid_minimum(amount, step, price, multiplier, minimum):
    """Inclusive grid minimum for quantity or notional, shared with Numba.

    Only reconstruct integer decimal factors near the boundary. Both the
    numerator and power-of-ten denominator must remain exact binary64 integers.
    Fallback to the actual binary value for unrepresentable factors, without
    an absolute epsilon. Mirror the native owned_execution::minimum decision.
    """
    if minimum <= 0.0:
        return False
    value = amount * price * multiplier
    fallback = value < minimum
    if not math.isfinite(value) or abs(value - minimum) > 2e-15 * minimum:
        return fallback

    return grid_notional(amount, step, price, multiplier) < minimum


def grid_notional(amount, step, price, multiplier):
    """Decimal-grid notional at an admission or valuation frontier."""
    fallback = amount * price * multiplier
    if amount == 0.0 or not math.isfinite(fallback):
        return fallback
    numerator = round(amount / step, 0) if step > 0.0 else 1.0
    denominator = 1.0
    for part in (step if step > 0.0 else amount, price, multiplier):
        scale = 1.0
        while True:
            digits = round(part * scale, 0)
            if digits / scale == part:
                numerator *= digits
                denominator *= scale
                if numerator > 9_007_199_254_740_991.0 or denominator > 1e22:
                    return fallback
                break
            if scale >= 1e22:
                return fallback
            scale *= 10.0
    return numerator / denominator


def signed_grid_value(quantity, price, multiplier, step):
    """Value a committed lot quantity at a signed price or price change."""
    if step <= 0.0 or price == 0.0 or quantity == 0.0:
        return quantity * price * multiplier
    value = grid_notional(abs(quantity), step, abs(price), multiplier)
    return -value if (quantity < 0.0) != (price < 0.0) else value
