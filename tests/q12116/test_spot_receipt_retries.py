"""Multiple callbacks at the same clock can carry a single business intent."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.orders_q12108.test_public_financial_orders import endpoint
from tests.q12116.test_oma_feedback_publication import SEALED, SEQUENTIAL
from tests.q12116.test_spot_proceeds_rotation import _other, _rotation


@pytest.mark.parametrize("policy", [None, SEQUENTIAL, SEALED])
@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("timer", [False, True])
@pytest.mark.parametrize("retry", [False, True])
def test_same_tick_sale_feedback_and_timer(policy, split, timer, retry):
    raw = _rotation(6, "fok", split, 3, 2, 1, decisions=(9,) if timer else ())
    b = raw.order_bundle
    raw = replace(
        raw, order_bundle=replace(b, scheduled_commands=b.scheduled_commands[:2])
    )
    snapshots = []
    submitted = []

    class Buyer:
        def on_order_event(self, ctx):
            if ctx.received_at != 9:
                return
            snapshots.append(
                (ctx.known_balance_count(0, 0), ctx.known_balance_count(0, 1, 1))
            )
            if retry or not submitted:
                # Even the first one-lot sale funds one lot of B. A retry
                # has the same command and order IDs and identical terms.
                assert snapshots[-1][0] >= 101
                ctx.submit(_other(place(20, 9, price=100, tif="fok", lots=1)).command)
                submitted.append(ctx.decision_id)

    out = endpoint().simulate(
        financial_request=raw, strategy=Buyer(), feedback_policy=policy
    )
    sales = [1, 1] if split else [2]
    net = 202 - len(sales)
    final = (2 + net, 3)
    visits = 1 if policy == SEALED else len(sales) + int(timer)
    expected = [final] * visits
    if policy == SEQUENTIAL and split:
        expected[0] = (102, 4)
    assert snapshots == expected
    assert len(submitted) == (visits if retry else 1)
    assert fills(out) == [(10, 101, n) for n in sales] + [(20, 100, 1)]
    assert out.native.order_execution.report_fee_counts.tolist() == [1] * (
        len(sales) + 1
    )
    assert [
        (r["economic_at"], r["received_at"])
        for r in reports(out)
        if r["order_id"] == 20 and r["fill_delta_lots"]
    ] == [(9, 13)]
    assert sorted(row["order_id"] for row in orders(out)) == [10, 11, 20]
    assert balances(out)[0, 0] == (2 + net - 101, 99, 0, 0, 0, 0, 0)
    assert balances(out)[0, 1] == (0, 3, 0, 0, 0, 0, 0)
    assert balances(out)[0, 2] == (1, 0, 0, 0, 0, 0, 0)
    assert out.nav == 601 + 2 - len(sales) - 1


@pytest.mark.parametrize("policy", [None, SEQUENTIAL, SEALED])
@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("action", ["retry", "second", "conflict"])
def test_before_buy_receipt_identity_owns_one_execution(policy, split, action):
    raw = _rotation(6, "fok", split, 3, 2, 1, decisions=(9, 10))
    raw = replace(
        raw,
        order_bundle=replace(
            raw.order_bundle, scheduled_commands=raw.order_bundle.scheduled_commands[:2]
        ),
    )
    sent = set()

    class Buyer:
        def on_order_event(self, ctx):
            now = ctx.received_at
            if now not in (9, 10) or now in sent:
                return
            # At t10 the submitted command is local knowledge. Its actual
            # t9 fill becomes visible to the strategy only at t13.
            assert ctx.known_balance_count(0, 2) == 0
            if now == 10:
                assert ctx.known_balance_count(0, 0) == 203 - int(split)
            oid = 21 if action == "second" and now == 10 else 20
            lots = 2 if action == "conflict" and now == 10 else 1
            ctx.submit(_other(place(oid, now, price=100, tif="fok", lots=lots)).command)
            sent.add(now)

    args = dict(financial_request=raw, strategy=Buyer(), feedback_policy=policy)
    if action == "conflict":
        with pytest.raises(ValueError, match="DuplicateConflict") as exc:
            endpoint().simulate(**args)
        out = SimpleNamespace(native=exc.value.quantbt_financial_partial)
    else:
        out = endpoint().simulate(**args)
    assert sent == {9, 10}
    sizes = [1, 1] if split else [2]
    purchases = [20, 21] if action == "second" else [20]
    assert fills(out) == [(10, 101, n) for n in sizes] + [
        (oid, 100, 1) for oid in purchases
    ]
    assert out.native.order_execution.report_fee_counts.tolist() == [1] * (
        len(sizes) + len(purchases)
    )
    assert balances(out)[0, 0] == (
        203 - int(split) - 101 * len(purchases),
        99,
        0,
        0,
        0,
        0,
        0,
    )
    assert balances(out)[0, 1] == (0, 3, 0, 0, 0, 0, 0)
    assert balances(out)[0, 2] == (len(purchases),) + (0,) * 6
