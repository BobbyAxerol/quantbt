"""Validate and normalize committed quantities on a declared instrument lattice."""
import math


def normalize_lot_quantity(value, step):
    units = round(value / step)
    actual = units * step
    if not math.isclose(value, actual, rel_tol=1e-12, abs_tol=step * 1e-8):
        raise ValueError("committed native quantity is outside its declared lot lattice")
    return actual if units else 0.0
