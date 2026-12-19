"""AG152 extension. Only received spot proceeds fund this test's capital frontier."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.alpha_portfolio._capital import (
    CapitalController,
    CapitalIntent,
    CapitalResources,
)
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_execution_rules import OrderExecutionFeeSchedule
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, run
from tests.q12116.test_fee_tier_working_cash import crossing, tier
from tests.q12116.test_sibling_fee_priority import trade


def _sell(first, mode, available=8):
    raw = crossing("depth", 3, 3, delay=4, cash=0)
    b = raw.order_bundle
    (profile,) = b.fee_profiles
    rebate = OrderExecutionFee(
        currency=0, basis="quote_notional", rate="-0.05", minimum_count=0
    )
    update = OrderExecutionFeeSchedule(
        revision=2,
        effective_at=7,
        available_at=available,
        tiers=(replace(tier(0, 1), maker_fees=(rebate,)),),
    )
    binding = b.instruments[0]
    if mode == "dynamic":
        schedules = (replace(profile, schedules=(*profile.schedules, update)),)
    else:
        schedules = ()
        charge = {"minimum": tier(0, 3).maker_fees, "rebate": (rebate,), "free": ()}[
            mode
        ]
        binding = replace(binding, maker_fees=charge, taker_fees=tier(0, 7).taker_fees)
    # The first buy print also consumes one displayed lot ahead of our offer.
    events = (
        book_event(1, 1, levels=((1, 79, 1), (-1, 80, 1))),
        replace(trade(2, 5, 1 + first), aggressor_side=1, price_ticks=80),
        replace(trade(3, 9, 5 - first), aggressor_side=1, price_ticks=80),
    )
    tape = replace(
        b,
        fee_profiles=schedules,
        instruments=(binding,),
        scheduled_commands=(place(10, 2, side=-1, price=80, lots=5, post_only=True),),
        liquidity_bundle=replace(b.liquidity_bundle, events=events),
        decision_times=(8, 9, 12, 13),
    )
    seen = {}

    class Observer:
        def on_order_event(self, context):
            seen[context.received_at] = context.known_balance_count(0, 0)

    return run(
        replace(
            raw, opening_balances=((0, 1, (5, 0, 0, 0, 0, 0, 0)),), order_bundle=tape
        ),
        Observer(),
    ), seen


@pytest.mark.parametrize("available", [8, 9, 10])
def test_dynamic_sell_fails_before_consuming_base(available):
    out, seen = _sell(2, "dynamic", available)
    assert [r["reason"] for r in reports(out)] == [
        "SELL risk repricing with dynamic fee tiers unsupported"
    ]
    assert fills(out) == []
    assert set(seen.values()) == {0}
    assert balances(out)[0, 1] == (5, 0, 0, 0, 0, 0, 0)
    assert out.nav == 500


def _check(out, seen, first, mode):
    last = 5 - first
    fees = {"minimum": [3, 3], "free": [], "rebate": [-4 * first, -4 * last]}[mode]
    net = 400 - sum(fees)
    assert fills(out) == [(10, 80, first), (10, 80, last)]
    assert [
        (r["economic_at"], r["received_at"])
        for r in reports(out)
        if r["fill_delta_lots"]
    ] == [(5, 9), (9, 13)]
    assert out.native.order_execution.report_fee_counts.tolist() == fees
    assert balances(out)[0, 0] == (net, 0, 0, 0, 0, 0, 0)
    assert balances(out)[0, 1] == (0,) * 7
    assert out.nav == net
    partial = 80 * first - (fees[0] if fees else 0)
    assert [seen[t] for t in (8, 9, 12, 13)] == [0, partial, partial, net]


@pytest.mark.parametrize("first", [1, 2, 3, 4])
@pytest.mark.parametrize("mode", ["minimum", "rebate", "free"])
@pytest.mark.parametrize("cut", [8, 9, 12, 13])
def test_reallocate_only_received_sale_proceeds(first, mode, cut):
    out, seen = _sell(first, mode)
    _check(out, seen, first, mode)
    # Nominal claims stay fixed. A marked base balance is not spendable quote.
    ctrl = CapitalController(("seller", "peer"), 500)
    ctrl.apply(
        (CapitalIntent(1, "grant", "seller", 500),),
        expected_version=0,
        resources=CapitalResources(1, 0, 0, ()),
    )
    count = seen[cut]
    res = CapitalResources(cut, count, count, ())

    def apply(owner, intent):
        (decision,) = owner.apply(
            (intent,), expected_version=owner.view().version, resources=res
        )
        return decision.status, decision.reason

    wait = ("WAIT", "RESOURCE_LIMIT")
    assert apply(ctrl, CapitalIntent(2, "recall", "seller", count + 1)) == wait
    if count:
        assert (
            apply(
                ctrl,
                CapitalIntent(3, "reallocate", "seller", count, target_alpha="peer"),
            )[0]
            == "ACCEPTED"
        )
    packet = ctrl.checkpoint()
    restored = CapitalController.restore(
        packet, expected_sha256=sha256(packet).hexdigest()
    )
    for owner in (ctrl, restored):
        assert apply(owner, CapitalIntent(4, "recall", "seller", 1)) == wait
        assert owner.view().treasury == 0
        assert dict(owner.view().claims) == {"seller": 500 - count, "peer": count}
    assert ctrl.checkpoint() == restored.checkpoint()
