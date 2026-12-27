"""Package margin checks decide at one currency unit, not at float rounding.

Two long legs of L lots trade at 100 and are marked at m; one scenario marks both
at s. The package loses 2L(100 - m) at once and must hold 2L(m - s) more, so it
needs 2L(100 - s) of cash. A short of two lots from 10, marked at m with 20%
margin, needs 0.4m - 2(10 - m).
"""
from dataclasses import replace
from fractions import Fraction

import pytest

from test_joint_risk_atomic import joint_request
from test_public_packages import run
from test_risk_recovery import shock_request
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.risk import MarginParameters

UNIT = Fraction(1, 10_000)
GAPS = pytest.mark.parametrize("gap", [-1, 0, 1])


def price(value):
    return FinancialPrice(float(value), 0, 0, maximum_age_ns=1000)


def units(value):
    count = value / UNIT
    assert count.denominator == 1
    return int(count)


def atomic(mark, stressed, lots, gap):
    raw = joint_request()
    book = raw.order_bundle
    plan, = book.package_bundle.plans
    nodes = tuple(replace(n, command=replace(n.command, side=1, demand_count=lots)) for n in plan.nodes)
    initial = book.initial_risk
    marks = (price(mark),) * 2
    frame = replace(initial.frame, marks=marks)
    scenario = replace(initial.scenarios[0], frame=replace(frame, marks=(price(stressed),) * 2))
    risk = replace(initial, frame=frame, scenarios=(scenario,))
    late = replace(risk, frame=replace(frame, as_of=100), scenarios=(replace(scenario, frame=replace(scenario.frame, as_of=100)),))
    cash = units(2 * lots * (100 - Fraction(stressed))) + gap
    return replace(
        raw, marks=marks, risk_request=late, opening_balances=((0, 0, (cash, 0, 0, 0, 0, 0, 0)),),
        order_bundle=replace(
            book, initial_risk=risk, package_bundle=replace(book.package_bundle, plans=(replace(plan, nodes=nodes),)),
            opportunities=tuple(replace(o, side=1, lots=lots) for o in book.opportunities)))


@GAPS
@pytest.mark.parametrize("lots", [1, 3, 7])
@pytest.mark.parametrize("mark,stressed", [("99.1", "80.3"), ("99.7", "81.9"), ("98.3", "90.1"), ("99.9", "70.7")])
def test_an_atomic_package_needs_every_unit_and_no_more(mark, stressed, lots, gap):
    result = run(atomic(mark, stressed, lots, gap))
    # A refused package opens no position row at all.
    assert result.native.position_lots.tolist() == ([lots, lots] if gap >= 0 else [])


def recovery(mark, gap):
    raw = shock_request()
    book = raw.order_bundle
    marks = (price(mark),)
    margin = MarginParameters(.2, .1)
    changed = lambda risk: replace(risk, frame=replace(risk.frame, marks=marks),
                                   profiles=tuple(replace(p, margin=margin) for p in risk.profiles))
    cash = units(Fraction(4, 10) * Fraction(mark) - 2 * (10 - Fraction(mark))) + gap
    package = book.package_bundle
    updates = tuple(replace(u, request=changed(u.request)) for u in package.risk_updates)
    return replace(raw, marks=marks, risk_request=changed(raw.risk_request), opening_balances=((0, 0, (cash, 0, 0, 0, 0, 0, 0)),),
                   order_bundle=replace(book, initial_risk=changed(book.initial_risk),
                                        package_bundle=replace(package, risk_updates=updates)))


@GAPS
@pytest.mark.parametrize("mark", ["9.1", "9.3", "9.7", "10.1", "10.3", "11.3"])
def test_recovery_starts_at_one_missing_unit(mark, gap):
    result = run(recovery(mark, gap))
    assert result.native.position_lots.tolist() == ([-2] if gap >= 0 else [0])
