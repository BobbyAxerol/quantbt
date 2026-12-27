"""Price levels derived from declared decimal distances and percentages."""


def offset_price(base: float, offset: float, relative: bool) -> float:
    """Round once for compact decimal inputs. Also compiled by Numba.

    The numerator and denominator must stay exactly representable.
    Mirror quantbt_engine::session::owned_execution::offset_price.
    """
    if offset == 0.0:
        return base
    fallback = base * (1.0 + offset) if relative else base + offset
    limit = 9_007_199_254_740_991.0
    base_scale = 1.0
    base_digits = 0.0
    for i in range(2):
        part = base if i == 0 else offset
        scale = 1.0
        while True:
            digits = round(part * scale, 0)
            if abs(digits) > limit or scale > 1e22:
                return fallback
            if digits / scale == part:
                break
            scale *= 10.0
        if i == 0:
            base_scale = scale
            base_digits = digits
    left = base_digits * scale
    right = digits * (base_digits if relative else base_scale)
    divisor = base_scale * scale
    if max(abs(left), abs(right), abs(left + right)) > limit or divisor > 1e22:
        return fallback
    return (left + right) / divisor
