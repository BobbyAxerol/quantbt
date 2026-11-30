"""Accurate sums of amounts already represented as floats."""

from fractions import Fraction
import math


def sum_amounts(values):
    """Sum a reusable collection, preserving a finite total after cancellation."""
    try:
        return math.fsum(values)
    except ValueError:
        return math.nan
    except OverflowError:
        # An intermediate can overflow even when the final sum fits in a float.
        if any(not math.isfinite(value) for value in values):
            return math.nan
        exact = sum(Fraction(float(value)) for value in values)
        try:
            return float(exact)
        except OverflowError:
            return math.inf if exact > 0 else -math.inf
