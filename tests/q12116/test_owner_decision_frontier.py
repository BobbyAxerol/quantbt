"""Competing intent revisions share liquidity and margin, never inventory rights."""

from dataclasses import replace

import pytest
from quantbt.core.portfolio_conditional import PortfolioTargetV1
from .test_owned_amend_trigger_boundary import base
from .test_r3_b_chronology import FLAT, _market, _run
from .test_seeded_owner_priority import (
    amend,
    _command,
    _quote,
    gross,
    restart,
    plan,
    fills,
    wallets,
)
from .test_target_flat_bridge import POLICY, assert_book


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("priority", ["ab", "ba"])
@pytest.mark.parametrize("next_a", [0, 2, 6])
@pytest.mark.parametrize("clip", [1, 3])
def test_two_owners_retarget_while_the_second_has_leaves(
    backend, version, side, priority, next_a, clip
):
    frame = _market(*([FLAT] * 5), (103,) * 4)

    def target(who, bar, n):
        key = f"{who}{bar}"
        return replace(
            base(frame, side),
            order_id=key,
            group_id=key,
            timestamp=frame.index[bar],
            strategy_id=who,
            owned_protection=POLICY,
            portfolio_target=PortfolioTargetV1(n * side),
        )

    desired = {"a": next_a, "b": 3}
    orders = [target("a", 1, 5), target("b", 1, 4)] + [
        target(who, 2, desired[who]) for who in priority
    ]
    out = _run(
        frame, orders, version, backend, fee=1 / 256, capacity=(0, 6, 0, clip, 12, 12)
    )
    inventory = {"a": 5, "b": 1}
    expected = [("a", 5 * side), ("b", side)]
    for depth in (clip, 12):
        for who in priority:
            delta = desired[who] - inventory[who]
            n = min(depth, abs(delta)) * (1 if delta > 0 else -1)
            if n:
                inventory[who] += n
                expected.append((who, side * n))
                depth -= abs(n)
    assert [(f.metadata["strategy_id"], f.signed_qty) for f in out.fills] == expected
    assert_book(out, [(n, 100) for _, n in expected], 103)


def request(side, cash, cut):
    orders = (
        _command(10, 1, 0, side, 5, 100),
        _command(20, 2, 0, side, 2, 100),
        amend(11, 10, 9, 8),
    )
    quotes = tuple(
        _quote(i, t, side, n, 100)
        for i, (t, n) in enumerate(((5, 2), (12, 1), (17, 10)), 1)
        if t <= cut
    )
    req = gross(tuple(o for o in orders if o.available_at <= cut), quotes, horizon=cut)
    return replace(
        req,
        financial=replace(
            req.financial, opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),)
        ),
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("cash", [199, 200, 201])
@pytest.mark.parametrize("cut", [5, 8, 9, 10, 11, 12, 13, 15, 17, 19])
def test_margin_denial_preserves_old_queue_and_total_on_reconnect(side, cash, cut):
    req = request(side, cash, 30)
    shared = plan(req, ((10, "a"), (20, "b"), (11, "a")))
    out = shared.simulate()
    accepted = cash >= 20 * (8 + 2)
    expected = [(5, "a", 2)] + (
        [(12, "b", 1), (17, "b", 1), (17, "a", 6)]
        if accepted
        else [(12, "a", 1), (17, "a", 2), (17, "b", 2)]
    )
    assert [(r.report.economic_at, r.owner, r.signed_lots) for r in fills(out)] == [
        (t, w, n * side) for t, w, n in expected
    ]
    assert [r.report.working for r in out.receipts if r.report.kind == "Amended"] == (
        [6] if accepted else []
    )
    assert wallets(out) == {(0, 1): (cash, 0)}
    for t in range(21):
        assert out.received_lots(t) == {
            (0, 0, "net", who): sum(
                side * n for time, w, n in expected if w == who and time + 3 <= t
            )
            for who in "ab"
        }
    cold = shared.reconcile(
        restart(request(side, cash, cut), req), expected_plan_identity=shared.identity
    )
    assert cold.receipts == out.receipts and wallets(cold) == wallets(out)
