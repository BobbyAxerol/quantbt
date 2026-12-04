"""Exact research input units, not financial accounting."""
from decimal import Decimal
from fractions import Fraction

I64 = (1 << 63) - 1
MS = 1_000_000


def integer(value, *, minimum=0):
    if type(value) is not int or not minimum <= value <= I64:
        raise ValueError("EXACT_INT64_REQUIRED")
    return value


def grid(text, quantum, *, positive=False):
    if type(text) is not str or not Decimal(text).is_finite():
        raise ValueError("FINITE_DECIMAL_TEXT_REQUIRED")
    value = Fraction(text) / Fraction(quantum)
    if value.denominator != 1:
        raise ValueError("OFF_GRID_SOURCE_VALUE")
    return integer(value.numerator, minimum=1 if positive else 0)


def ns(milliseconds):
    return integer(integer(milliseconds) * MS)


def costs(price, lots):
    integer(price, minimum=1); integer(lots)
    principal, fee = 10_000 * price * lots, 4 * price * lots
    integer(principal); integer(fee); integer(principal + fee)
    return principal, fee


def sized(price, cap, *, visible=None):
    cap_count = grid(cap, "0.000000000001", positive=True)
    quantity = cap_count // (10_004 * integer(price, minimum=1))
    if visible is not None:
        quantity = min(quantity, 3 * integer(visible) // 4)
    integer(quantity)
    costs(price, quantity)
    return quantity
