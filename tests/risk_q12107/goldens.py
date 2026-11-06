"""Small exact oracles derived from ADR-Q121-007, not production risk code."""

from decimal import Decimal
from fractions import Fraction


QUANTUM = Fraction(1, 100)
TIERS = ((Fraction(100), Fraction(1)), (Fraction(200), Fraction(1, 2)),
         (None, Fraction(1, 4)))


def rational(value):
    return value if isinstance(value, Fraction) else Fraction(str(value))


def counts(amount):
    value = Decimal(str(amount)) / Decimal("0.01")
    assert value == value.to_integral_value(), "fixture must lie on the cent grid"
    return int(value)


def tier_value(amount, tiers=TIERS, mode="marginal"):
    amount = rational(amount)
    assert amount >= 0
    if mode == "whole_balance":
        for upper, factor in tiers:
            if upper is None or amount <= upper:
                return amount * factor
    assert mode == "marginal"
    result, lower = Fraction(0), Fraction(0)
    for upper, factor in tiers:
        width = max(Fraction(0), amount - lower)
        result += (width if upper is None else min(width, upper - lower)) * factor
        if upper is None or amount <= upper:
            return result
        lower = upper
    raise AssertionError("golden requires an unbounded final tier")


def wallet_nav(fields, fx=1):
    available, reserved, locked, principal, interest, receivable, payable = fields
    return (available + reserved + locked - principal - interest + receivable - payable) * QUANTUM * rational(fx)


def wallet_collateral(fields, factor=1, fx=1, locked_eligible=False):
    available, reserved, locked, principal, interest, _, payable = fields
    assets = (available, reserved) + ((locked,) if locked_eligible else ())
    positive = sum(max(value, 0) for value in assets) * rational(factor)
    negative = sum(min(value, 0) for value in assets)
    return (positive + negative - principal - interest - payable) * QUANTUM * rational(fx)


def requirement(exposure, rate, floor=0, addon=0, live_charge=0):
    return max(rational(floor), rational(exposure) * rational(rate) + rational(addon)) + rational(live_charge)


def scenario_loss(base_nav, base_collateral, nav, collateral):
    nav_loss = max(Fraction(0), rational(base_nav) - rational(nav))
    collateral_loss = max(Fraction(0), rational(base_collateral) - rational(collateral))
    return nav_loss, collateral_loss, max(nav_loss, collateral_loss)
