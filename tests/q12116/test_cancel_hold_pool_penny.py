"""One cent of pooled collateral can withdraw a dispatched IOC after manual fills."""

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_close_rights import pair
from tests.q12116.test_hedge_pool_manual_frontier import with_committed_marks
from tests.q12116.test_oma_joint_funding_risk import _rows


def _case(horizon, owner, delta, effect, depth):
    request = pair(
        held=2,
        prior=True,
        edit="cancel",
        effect=effect,
        bill=-4,
        depth=depth,
        improve=5,
        horizon=horizon,
    )
    balances = tuple(
        (a, c, (cash + (200 + delta if owner == a else 0), *rest))
        for a, c, (cash, *rest) in request.financial.opening_balances
    )
    return with_committed_marks(request, opening_balances=balances)


@pytest.mark.parametrize("owner", [0, 7])
@pytest.mark.parametrize("delta", [-1, 0, 1])
@pytest.mark.parametrize("effect", [23, 24])
@pytest.mark.parametrize("depth", [2, 3, 4])
def test_manual_execution_preempts_forced_sale_by_one_cent(owner, delta, effect, depth):
    def build(at):
        return _case(at, owner, delta, effect, depth)

    full = build(40)
    out = run_hedge(full)
    # Mark 60. At t22 owner 7 sells one at 61 (one fee). At t23
    # owner 7 pays funding on the original four longs. Owner 0 sells
    # one at 65 at t24. NAV in cents = 1000+200+delta-400+400.
    # The remaining 20 lots require exactly 1200 cents of maintenance.
    forced = min(2, depth - 1) if delta < 0 else 0
    expected = [(481, 22, 1, 61), (401, 24, 1, 65)]
    if forced:
        expected.append((302, 24, forced, 65))
    assert [
        (r["order_id"], r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in reports(out)
        if r["order_id"] >= 301 and r["fill_delta_lots"]
    ] == expected
    cash = {0: 7800 - 3600, 7: 17200 - 4000 - 400 - forced * 3500 - 100 * bool(forced)}
    cash[owner] += 200 + delta
    assert {
        x["account"]: (x["available"], x["reserved"])
        for x in _rows(out, "account.terminal_balances")
    } == {a: (n, 0) for a, n in cash.items()}
    assert {
        (x["account"], x["position_side"]): x["lots"]
        for x in _rows(out, "account.terminal_positions")
    } == {(0, "long"): 9, (0, "short"): -6, (7, "long"): 3 - forced, (7, "short"): -2}
    assert [x["count"] for x in _rows(out, "account.fees")] == [100] * (
        6 + bool(forced)
    )
    pool = _pool(out)
    assert pool["nav"] == pytest.approx(
        (1200 + delta + 500 * forced - 100 * bool(forced)) / 100
    )
    assert pool["maintenance_margin"] == pytest.approx(0.6 * (20 - forced))
    assert pool["maintenance_shortfall"] == 0
    check_restore(out, full, build(23 if effect == 24 else 22))
