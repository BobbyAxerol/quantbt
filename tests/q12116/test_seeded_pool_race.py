"""Explicit joint stress mandates versus a concurrent manual owner."""

from dataclasses import replace
from random import Random
import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import maintenance_check
from tests.risk_q12107.test_joint_portfolio_margin import order_root, pool
from .test_modeled_immediate_match_frontier import _command, _quote
from .test_oma_risk_recovery import cancel
from .test_order_funding_collisions import restart
from .test_seeded_owner_priority import amend
from .test_shared_owned_orders import fills, wallets
from .test_shared_reduction_authority import split_plan


def race(action, offset, depth, retry, horizon=30):
    root = order_root(horizon=horizon, orders=False).financial
    b = root.order_bundle
    at = 5 + offset
    update = cancel(78, 70, at - 2) if action == "cancel" else amend(78, 70, at, 2)
    commands = (_command(70, 1, 0, -1, 1, 101, reduce_only=True), update)
    checks = [(50, 5)] + ([(51, 12)] if retry else [])
    events = tuple(
        maintenance_check(
            event_id=n + 400,
            source_id=n + 400,
            source_sequence=0,
            at=t,
            account=0,
            symbol=0,
            order_id=n,
            task_id=n,
            command_id=n,
            maximum_lots=2,
            limit_ticks=100,
        )
        for n, t in checks
        if t <= horizon
    )
    quotes = (
        _quote(1, 5, -1, depth, 100),
        _quote(2, 10, -1, 4, 100),
        _quote(3, 12, -1, 2, 100),
    )
    return FinancialExecutionRequestV1(
        financial=replace(
            root,
            carry_bundle=CarryBundle(events),
            order_bundle=replace(
                b,
                scheduled_commands=tuple(
                    c for c in commands if c.available_at <= horizon
                ),
                opportunities=tuple(q for q in quotes if q.available_at <= horizon),
            ),
        )
    )


@pytest.mark.parametrize("action", ["cancel", "amend"])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("depth", [1, 3])
@pytest.mark.parametrize("retry", [False, True])
def test_effective_update_blocks_or_releases_the_exact_mandate(
    action, offset, depth, retry
):
    seed = 1000 * (action == "cancel") + 100 * (offset + 1) + depth * 10 + int(retry)
    rng = Random(seed)
    a = rng.randint(6, 9)
    split = ((0, 0, "a", a), (0, 0, "b", 10 - a))
    req = race(action, offset, depth, retry)
    plan = split_plan(
        req, ((70, "a"), (78, "a")), split, (50, 51) if retry else (50,), ((1, 1, "c"),)
    )
    out = plan.simulate()
    # A still-live GTC blocks ordinary same-side maintenance. A skipped
    # mandate cannot consume a subsequent quote without new authority.
    if action == "cancel":
        expected = (
            [(5, 50, min(2, depth))]
            if offset <= 0
            else ([(12, 51, 2)] if retry else [])
        )
    elif offset > 0:
        expected = [(10, 70, 2)]
    else:
        expected = [(5, 70, min(2, depth))] + ([(10, 70, 1)] if depth == 1 else [])
    assert [
        (f.report.economic_at, f.order_id, -f.signed_lots) for f in fills(out)
    ] == expected
    assert wallets(out) == {(0, 1): (50, 0), (1, 1): (10, 0)}
    for t in range(16):
        closed = sum(n for clock, _, n in expected if clock + 3 <= t)
        own = closed if action == "amend" else a * closed // 10
        assert out.received_lots(t) == {
            (0, 0, "net", "a"): a - own,
            (0, 0, "net", "b"): 10 - a - (closed - own),
            (1, 1, "net", "c"): -6,
        }
    risk = pool(out.physical.native.risk_summary()["actual"])
    assert risk["maintenance_shortfall"] == (0 if expected else 20)
    cut = rng.choice([4, 5, 6, 7, 8, 10, 11, 12, 13])
    restored = restart(race(action, offset, depth, retry, cut), req)
    cold = plan.reconcile(restored, expected_plan_identity=plan.identity)
    assert out.receipts == cold.receipts and wallets(out) == wallets(cold)
    assert restored.native.risk_summary() == out.physical.native.risk_summary()
