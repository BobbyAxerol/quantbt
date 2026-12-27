"""Replayable contention between four strategies on one native position."""

from dataclasses import replace
from random import Random

import pytest

from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee
from .test_modeled_immediate_match_frontier import _command, _quote
from .test_oma_ordinary_margin import gross
from .test_oma_risk_recovery import cancel
from .test_order_funding_collisions import restart
from .test_shared_owned_orders import fills, plan, wallets


def amend(identity, order, at, total, price=100):
    return replace(
        cancel(identity, order, at),
        command=OrderExecutionCommand(
            command_id=identity,
            order_id=order,
            revision_id=2,
            action="amend",
            demand_unit="lots",
            demand_count=total,
            price_ticks=price,
        ),
    )


def contention(seed, side, mode, *, until=50, last=30):
    rng = Random(seed)
    ids = rng.sample(range(10, 90), 4)
    names = rng.sample(list("abcd"), 4)
    size = [rng.randint(5, 9) for _ in ids]
    first = rng.randint(1, 3)
    smaller = rng.randint(first, size[0] - 1)
    larger = size[2] + rng.randint(1, 3)
    orders = tuple(
        _command(n, t, 0, side, qty, 100)
        for t, (n, qty) in enumerate(zip(ids, size, strict=True), 1)
    ) + (
        amend(101, ids[0], 11, smaller),
        amend(102, ids[2], 13, larger),
        cancel(103, ids[1], 19),
    )
    owners = dict(zip(ids, names, strict=True))
    owners.update({101: names[0], 102: names[2], 103: names[1]})
    depth = [
        (8, first),
        (15, smaller - first + rng.randint(1, 2)),
        (20, 1),
        (22, rng.randint(1, 4)),
        (25, rng.randint(1, 6)),
        (35, last),
    ]
    # The first amendment shrinks TOTAL and retains priority. The increase
    # goes behind the fourth order. Cancellation is effective at t21.
    remaining = [smaller, size[1], larger, size[3]]
    expected = []
    for t, qty in depth:
        for i in [0, 1, 3, 2] if t < 21 else [0, 3, 2]:
            done = min(qty, remaining[i])
            if done:
                expected.append((t, ids[i], names[i], side * done))
                remaining[i] -= done
                qty -= done
    fee = OrderExecutionFee(
        currency=1,
        minimum_count=0,
        basis="quote_notional",
        rate="0.01" if seed % 2 else "-0.01",
    )
    request = gross(
        tuple(o for o in orders if o.available_at <= until),
        tuple(
            _quote(i, t, side, q, 100)
            for i, (t, q) in enumerate(depth, 1)
            if t <= until
        ),
        horizon=until,
        fees=(fee,),
    )
    f = request.financial
    book = f.order_bundle
    book = replace(book, profile=replace(book.profile, report_mode=mode))
    return (
        replace(request, financial=replace(f, order_bundle=book)),
        tuple(owners.items()),
        expected,
    )


@pytest.mark.parametrize("seed", range(100, 112))
@pytest.mark.parametrize("side", [1, -1])
def test_owner_fifo_survives_amend_cancel_latency_and_cold_restart(seed, side):
    mode = "incremental" if seed % 4 < 2 else "cumulative"
    req, owners, expected = contention(seed, side, mode)
    shared = plan(req, owners)
    out = shared.simulate()
    rows = fills(out)
    assert [
        (r.report.economic_at, r.order_id, r.owner, r.signed_lots) for r in rows
    ] == expected
    fee_sign = 1 if seed % 2 else -1
    assert [r.report.fees for r in rows] == [
        ((1, fee_sign * abs(n)),) for _, _, _, n in expected
    ]
    assert wallets(out) == {
        (0, 1): (20000 - fee_sign * sum(abs(n) for _, _, _, n in expected), 0)
    }
    for t in range(39):
        assert out.received_lots(t) == {
            (0, 0, "net", name): sum(
                n for at, _, who, n in expected if t >= at + 3 and who == name
            )
            for name in "abcd"
        }
    cut = (8, 10, 11, 13, 15, 18, 19, 20, 21, 22, 25, 35)[seed - 100]
    restored = restart(contention(seed, side, mode, until=cut)[0], req)
    cold = shared.reconcile(restored, expected_plan_identity=shared.identity)
    assert cold.receipts == out.receipts and wallets(cold) == wallets(out)
    assert plan(req, owners[::-1]).identity == shared.identity
    changed = plan(contention(seed, side, mode, last=1)[0], owners[::-1]).simulate()
    assert [r for r in out.receipts if r.report.economic_at < 35] == [
        r for r in changed.receipts if r.report.economic_at < 35
    ]
