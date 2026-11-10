"""Exact equations for registered fixtures, not an execution or account engine."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Mapping


def exact(value) -> Fraction:
    if type(value) not in (int, str, Fraction, Decimal):
        raise ValueError("explicit exact number required, not float/bool")
    try:
        return Fraction(value)
    except (ValueError, OverflowError, ZeroDivisionError) as exc:
        raise ValueError("finite exact number required") from exc


def _count(value):
    if type(value) is not int or value < 0:
        raise ValueError("nonnegative exact count required")
    return value


def book_count(amount, quantum, *, rounding: str) -> int:
    q = exact(quantum)
    if q <= 0:
        raise ValueError("positive quantum required")
    ratio = exact(amount) / q
    if rounding == "floor":
        return ratio.numerator // ratio.denominator
    if rounding == "ceil":
        return -((-ratio.numerator) // ratio.denominator)
    if rounding == "nearest_even":
        return round(ratio)
    raise ValueError("explicit registered rounding policy required")


def funding_difference_counts(quantity, reference, old_rate, new_rate, quantum, *, rounding):
    q, price = exact(quantity), exact(reference)
    if price <= 0:
        raise ValueError("positive reference required")
    return (book_count(-q * price * exact(new_rate), quantum, rounding=rounding)
            - book_count(-q * price * exact(old_rate), quantum, rounding=rounding))


def receipt_observation(*, cash, receipt_base, growth_base, principal_base, hedge_base, price,
                        growth_available: bool):
    if type(growth_available) is not bool:
        raise ValueError("explicit growth availability required")
    receipt, debt, hedge, mark = map(exact, (receipt_base, principal_base, hedge_base, price))
    if min(receipt, debt) < 0 or mark <= 0:
        raise ValueError("valid receipt/debt/price required")
    growth = exact(growth_base) if growth_available else Fraction(0)
    # The registered derivative hedge has zero UPL here; its notional is not an asset.
    return exact(cash) + (receipt + growth - debt) * mark, receipt + growth - debt + hedge


def claim_payment_counts(available: int, receivable: int, payment: int):
    for value in (available, receivable, payment):
        _count(value)
    if payment > receivable:
        raise ValueError("claim payment exceeds sealed entitlement")
    return available + payment, receivable - payment


def provider_rate(value):
    if value is None:
        raise ValueError("provider rate unavailable; no unknown-to-zero fallback")
    rate = exact(value)
    if rate < 0:
        raise ValueError("negative borrowing rate unsupported")
    return rate


def within_borrow_capacity(principal: int, requested: int, capacity: int) -> bool:
    for value in (principal, requested, capacity):
        _count(value)
    return principal + requested <= capacity


def per_period_interest_counts(*, principal: int, free: int, rate, start: int, end: int,
                               period: int, grace_until: int, terms_available: int,
                               maximum_age: int, minimum: int, rounding: str,
                               law: str = "flat_per_period") -> int:
    for value in (principal, free, maximum_age, minimum):
        _count(value)
    if law != "flat_per_period":
        raise ValueError("unsupported borrowing law; quota is not nonlinear tiers")
    if any(type(t) is not int for t in (start, end, period, grace_until, terms_available)) or period <= 0 or end < start:
        raise ValueError("explicit valid borrowing clocks required")
    if terms_available > start or end > terms_available + maximum_age:
        raise ValueError("missing/future/stale borrow terms")
    r = provider_rate(rate)
    eligible, dt = max(principal - free, 0), max(end - max(start, grace_until), 0)
    if not eligible or not dt or r == 0:
        return 0
    return max(book_count(Fraction(eligible) * r * dt / period, 1, rounding=rounding), minimum)


@dataclass(frozen=True)
class MarginProjection:
    nav: Fraction
    im: Fraction
    mm: Fraction

    @property
    def im_deficit(self):
        return max(self.im - self.nav, Fraction(0))

    @property
    def mm_deficit(self):
        return max(self.mm - self.nav, Fraction(0))


def short_option_projection(*, cash, mark, shocked_mark, short_lots=1, im_scale="1", mm_scale="0.5"):
    c, base, shock, lots, im, mm = map(exact, (cash, mark, shocked_mark, short_lots, im_scale, mm_scale))
    if lots < 0 or base <= 0 or min(im, mm) < 0:
        raise ValueError("invalid short-option fixture")
    loss = max(lots * (shock - base), Fraction(0))
    return MarginProjection(c, loss * im, loss * mm), c + lots * base


def linear_projection(*, cash, principal, position, entry, mark, paid_fees, im_rate, mm_rate):
    c, debt, qty, opened, price, fees, im, mm = map(exact, (cash, principal, position, entry, mark,
                                                         paid_fees, im_rate, mm_rate))
    if min(debt, fees, im, mm) < 0 or min(opened, price) <= 0:
        raise ValueError("invalid linear fixture")
    return MarginProjection(c - debt + qty * (price - opened) - fees, abs(qty * price) * im,
                            abs(qty * price) * mm)


def fee_reserve_counts(*, opening_cash: int, paid_fee: int, remaining_lots: int, per_lot_fee: int):
    for value in (opening_cash, paid_fee, remaining_lots, per_lot_fee):
        _count(value)
    reserve = remaining_lots * per_lot_fee
    available = opening_cash - paid_fee - reserve
    if available < 0:
        raise ValueError("insufficient currency for declared fee reserve")
    return available, reserve


def scale_exact_fields(values: Mapping, dimensions: Mapping, currency_scales: Mapping):
    """Apply only declared dimensions; raw counts/rates have an explicit empty unit."""
    if set(values) != set(dimensions):
        raise ValueError("complete exact field-unit registry required")
    scales = {currency: exact(value) for currency, value in currency_scales.items()}
    if not scales or any(value <= 0 for value in scales.values()):
        raise ValueError("positive explicit currency scales required")
    result = {}
    for name, value in values.items():
        unit = dimensions[name]
        if type(unit) is not tuple or len({c for c, _ in unit}) != len(unit):
            raise ValueError("explicit unique field dimensions required")
        factor = Fraction(1)
        for currency, power in unit:
            if currency not in scales or type(power) is not int:
                raise ValueError("unknown currency unit or noninteger exponent")
            factor *= scales[currency] ** power
        result[name] = exact(value) * factor
    return result


def rename_ids(ids: tuple[int, ...], mapping: Mapping[int, int]):
    if (type(ids) is not tuple or any(type(i) is not int or i < 0 for i in (*ids, *mapping, *mapping.values()))
            or len(set(mapping.values())) != len(mapping) or not set(ids) <= mapping.keys()):
        raise ValueError("complete nonnegative bijective ID map required")
    ordered = sorted(mapping)
    if [mapping[i] for i in ordered] != sorted(mapping.values()):
        raise ValueError("rename must preserve semantic tie-break order")
    return tuple(mapping[i] for i in ids)
