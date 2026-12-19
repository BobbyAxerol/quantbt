"""AG152. Keep execution fees, received cash and ownership transfers separate."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.alpha_portfolio._capital import (
    CapitalController,
    CapitalIntent,
    CapitalResources,
)
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, request, run
from tests.q12116.test_fee_inventory_rights import charged, sale, trade


def _seller(first, upper, available):
    events = [
        book_event(1, 1, levels=((1, 99, 1), (-1, 101, 1))),
        trade(2, 5, 1, first + 1),
        trade(3, 9, 1, 5 - first),
    ]
    raw = request(
        events,
        [sale(10, 2, 5, reduce=False)],
        balances=0,
        decisions=(8, 9, 12, 13),
        feedback_latency=4,
    )
    raw = charged(raw, 0, 3, opening=5, next_charge=-1)
    b = raw.order_bundle
    (profile,) = b.fee_profiles
    (old,) = profile.schedules
    low, high = old.tiers
    new = replace(
        old,
        revision=2,
        effective_at=7,
        available_at=available,
        tiers=(replace(high, minimum_committed_count=0),),
    )
    schedules = (replace(old, tiers=(low,)), new)
    return replace(
        raw,
        order_bundle=replace(
            b,
            fee_profiles=(replace(profile, schedules=schedules),),
            instruments=(replace(b.instruments[0], upper_price_ticks=upper),),
        ),
    )


@pytest.mark.parametrize("first", [1, 2, 3, 4])
@pytest.mark.parametrize("available", [8, 9, 10])
@pytest.mark.parametrize("upper", [101, 102])
def test_two_sale_receipts_share_one_wallet(first, available, upper):
    seen = {}

    class Observer:
        def on_order_event(self, ctx):
            seen[ctx.received_at] = ctx.known_balance_count(0, 0)

    out = run(_seller(first, upper, available), Observer())
    if upper == 102:
        assert [r["reason"] for r in reports(out)] == [
            "SELL risk repricing with dynamic fee tiers unsupported"
        ]
        assert fills(out) == []
        assert balances(out)[0, 1] == (5, 0, 0, 0, 0, 0, 0)
        assert out.nav == 500
        assert set(seen.values()) == {0}
        return

    # One eligible execution price. Revisions are selected at the fill,
    # not at the time its report reaches the client.
    last = 5 - first
    cost = -last if available <= 9 else 3
    partial = 101 * first - 3
    total = 505 - 3 - cost
    assert fills(out) == [(10, 101, first), (10, 101, last)]
    assert [
        (r["economic_at"], r["received_at"])
        for r in reports(out)
        if r["fill_delta_lots"]
    ] == [(5, 9), (9, 13)]
    assert out.native.order_execution.report_fee_counts.tolist() == [3, cost]
    assert out.native.order_execution.fee_volume_counts.tolist() == [505]
    assert balances(out)[0, 0] == (total, 0, 0, 0, 0, 0, 0)
    assert balances(out)[0, 1] == (0,) * 7
    assert out.nav == total
    assert [seen[t] for t in (8, 9, 12, 13)] == [0, partial, partial, total]

    ctrl = CapitalController(("seller", "peer"), 500)
    ctrl.apply(
        (CapitalIntent(1, "grant", "seller", 500),),
        expected_version=0,
        resources=CapitalResources(1, 0, 0, ()),
    )
    # The first recall remains in treasury across the checkpoint. Its cash
    # is still in the native wallet, so withhold it from the next frontier.
    first_res = CapitalResources(9, seen[9], seen[9], ())
    ctrl.apply(
        (CapitalIntent(2, "recall", "seller", partial),),
        expected_version=1,
        resources=first_res,
    )
    assert ctrl.view().treasury == partial
    packet = ctrl.checkpoint()
    cold = CapitalController.restore(packet, expected_sha256=sha256(packet).hexdigest())
    for owner in (ctrl, cold):
        remaining = seen[13] - owner.view().treasury
        (result,) = owner.apply(
            (
                CapitalIntent(
                    3,
                    "reallocate",
                    "seller",
                    500 - partial,
                    allow_partial=True,
                    target_alpha="peer",
                ),
            ),
            expected_version=2,
            resources=CapitalResources(13, seen[13], remaining, ()),
        )
        assert result.status == ("PARTIAL" if total < 500 else "ACCEPTED")
        assert owner.view().treasury == partial
        assert dict(owner.view().claims) == {
            "seller": max(500 - total, 0),
            "peer": min(total, 500) - partial,
        }
    assert cold.checkpoint() == ctrl.checkpoint()
