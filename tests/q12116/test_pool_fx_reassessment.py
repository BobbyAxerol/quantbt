"""Independent cash and maintenance oracle at two successive mandate arrivals."""

from dataclasses import replace
from decimal import Decimal as D

import pytest

from . import test_bar1m_pooled_composition as pool
from .test_oma_bar1m_cross_pool_delayed_maintenance import ARRIVAL_AT
from .test_oma_bar1m_cross_pool_funding import PAYMENT, funded_case


def pooled_breach(eligible: D, maintenance: D) -> bool:
    """Generic pool only. The mandates use a positive deficit beyond tolerance."""
    tolerance = D("1e-8") + D("1e-12") * max(abs(eligible), abs(maintenance))
    return maintenance - eligible > tolerance


def setup(capital, fx, rate, *, delay=-10):
    request, market = pool.two_settlements_two_latches()
    f = request.financial
    first, *rest = f.opening_balances
    first = (*first[:2], (capital, *first[2][1:]))
    request = replace(request, financial=replace(f, opening_balances=(first, *rest)))
    cross = market.cross_market
    points = cross.mark_points
    groups = []
    for kind in ["mark", "fx"]:
        group = [r.to_dict() for r in points.source.rows if r.to_dict()["kind"] == kind]
        groups.append(group)
    last = groups[1][-1]
    at = pool.START + ARRIVAL_AT + delay
    last.update(available_ns=at, received_ns=at + 3)
    last["payload"]["value"] = fx
    source = pool.bundle("r23-fx", tuple(groups))
    points = replace(
        points,
        source=source,
        bindings=tuple(
            replace(b, requirement=req)
            for b, req in zip(points.bindings, source.request.requirements, strict=True)
        ),
    )
    a = market.active_maintenance
    _, funded = funded_case(rate=rate)
    detection, *arrivals = a.additional_checks
    a = replace(
        a,
        funding=funded.active_maintenance.funding,
        additional_checks=(
            detection,
            *(replace(x, causes=(*x.causes, PAYMENT)) for x in arrivals),
        ),
    )
    return request, replace(
        market, cross_market=replace(cross, mark_points=points), active_maintenance=a
    )


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("capital", [195, 214])
@pytest.mark.parametrize("fx", ["2", "2.5", "3", "3.5"])
@pytest.mark.parametrize("rate", ["-0.01", "0.01"])
def test_arrival_revalues_whole_pool_before_each_reduction(feedback, capital, fx, rate):
    request, market = setup(capital, fx, rate)
    prepared = pool.prepare_bar1m_close(request, market, feedback_policy=feedback)
    result = pool.cold_result(prepared, pool.CrossActor, pool.C4 + 20, pool.CROSS_END)
    fx = D(fx)
    amount = int(-900 * D(rate))
    cash = capital - 2 + amount
    lots = 10
    sold = []
    for order, depth in ((pool.ARRIVAL_ORDER, 4), (302, 3), (None, 0)):
        nav = 2 * (cash + 10 - 10 * lots) + fx * (23 - 100)
        mm = (2 * 90 * lots + fx * 1100) / 100
        if not depth or not pooled_breach(nav, mm):
            break
        sold.append((order, depth, 95))
        cash -= 5 * depth + 2
        lots -= depth
    assert [
        (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in pool.fills(result)
        if r["order_id"] in (pool.ARRIVAL_ORDER, 302)
    ] == sold
    assert [r["amount"] for r in pool._rows(result, "carry.funding_payments")] == [
        amount
    ]
    assert {
        (r["account"], r["currency"]): r["available"]
        for r in pool._rows(result, "account.terminal_balances")
    } == {(0, 1): cash, (0, 2): 23, (1, 1): 10}
    (risk,) = result.native.risk_summary()["actual"]["margin_pools"]
    assert (
        risk["nav"],
        risk["maintenance_margin"],
        risk["maintenance_shortfall"],
    ) == pytest.approx((float(nav), float(mm), float(max(0, mm - nav))))


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("kind", ["fx", "mark"])
@pytest.mark.parametrize("delay", [1, 4])
def test_future_hedge_revision_cannot_authorize_the_first_arrival(
    feedback, kind, delay
):
    request, market = setup(195, "3", "0.01", delay=delay if kind == "fx" else -10)
    if kind == "mark":
        cross = market.cross_market
        points = cross.mark_points
        groups = tuple(
            [r.to_dict() for r in points.source.rows if r.to_dict()["kind"] == k]
            for k in ("mark", "fx")
        )
        at = pool.START + ARRIVAL_AT + delay
        groups[0][-1].update(available_ns=at, received_ns=at + 3)
        source = pool.bundle("late-hedge", groups)
        market = replace(
            market,
            cross_market=replace(cross, mark_points=replace(points, source=source)),
        )
    with pytest.raises(ValueError, match="BAR1M_RISK_CAUSAL_ORDER"):
        pool.prepare_bar1m_close(request, market, feedback_policy=feedback)
