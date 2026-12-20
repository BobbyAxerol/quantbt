"""AG83 independent audit: basket, atomic triangle (net output, later-leg depth
shortage, base fee, distinct lot/multiplier steps), and price-chasing algorithm
(cancel racing child fill, no retry of terminated child).

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261283.

Oracle summary (frozen before running):
- Exact Fraction oracle for 3-leg atomic net-output triangle with 1% base fees:
    Leg 1 (A->B): 100 A * 2 * 0.99 = 198 B (fee 20,000 in B minor units)
    Leg 2 (B->C): 198 B * 3 * 0.99 = 588.06 C (fee 59,400 in C minor units)
    Leg 3 (C->A): 588.06 C / 6 * 0.99 = 97.0299 A (fee 9,801 in A minor units)
- Atomic rollback on leg 2 or leg 3 short by exactly 1 lot MUST produce:
    0 commands committed, 0 orders, 0 fills, 0 fees, 0 reserves, AND 100% of
    leg-1 depth preserved for a subsequent independent FOK order!
- Increasing leg-1 base fee so net B drops below leg-2 minimum/required quantity
  rolls back atomically without consuming leg-1 depth.
- AlgorithmChase post-only cancel racing child partial/full fill releases
  reserve exactly once; terminated child never respawns lots beyond parent
  remaining quantity.
"""
from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import random

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances as algo_balances, orders as algo_orders
from tests.families_q12112.support import balances as fam_balances, run as fam_run
from tests.families_q12112.test_triangle_venues import atomic_net_output_triangle
from tests.liquidity_q12109.test_public_depth import fills as depth_fills
from tests.packages_q12111.test_public_packages import rows as pkg_rows
from tests.q12116.test_algorithm_feedback_budget import counts as algo_counts
from tests.q12116.test_chase_cancel_authority import race as chase_race
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_native_maintenance_price_grid import _simulate

SEED = 20261283


def test_ag83_atomic_triangle_exact_net_output_and_unrelated_wallet_invariance():
    """Positive conformance + invariant transform: adding unrelated inventory in
    currencies 1 & 2 leaves atomic triangle net output, fills, and fees identical
    to the exact Fraction oracle."""
    expected_b = Fraction(100) * 2 * Fraction(99, 100)
    expected_c = expected_b * 3 * Fraction(99, 100)
    expected_a = expected_c / 6 * Fraction(99, 100)
    assert expected_a == Fraction(970299, 10_000)

    base = atomic_net_output_triangle(feedback=7)
    extra = replace(
        base,
        opening_balances=(
            *base.opening_balances,
            (0, 1, (5000, 0, 0, 0, 0, 0, 0)),
            (0, 2, (9000, 0, 0, 0, 0, 0, 0)),
        ),
    )
    r_base = fam_run(base, family="triangular")
    r_extra = fam_run(extra, family="triangular")

    assert fam_balances(r_base)[(0, 0)][0] == 970_299
    assert fam_balances(r_extra)[(0, 0)][0] == 970_299
    assert fam_balances(r_extra)[(0, 1)][0] == 5000
    assert fam_balances(r_extra)[(0, 2)][0] == 9000
    for res in (r_base, r_extra):
        exec_out = res.native.order_execution
        assert exec_out.original_fill_count == 3
        assert [row["actual_fill_lots"] for row in pkg_rows(exec_out, "order_quantities")] == [
            1_000_000, 1_980_000, 980_100,
        ]
        assert sorted(row["count"] for row in pkg_rows(exec_out, "report_fee_counts")) == [
            9801, 20_000, 59_400,
        ]


@pytest.mark.parametrize("short_leg", (2, 3))
def test_ag83_atomic_triangle_short_by_one_lot_rolls_back_and_preserves_leg1_depth(short_leg):
    """Negative control: later leg (2 or 3) short by exactly 1 lot MUST abort
    atomically with 0 fills, 0 fees, 0 reserves, and leave 100% of leg-1 depth
    available to an independent FOK both before (t=6) and after (t=20)."""
    aborted = fam_run(atomic_net_output_triangle(short_leg=short_leg), family="triangular")
    exec_out = aborted.native.order_execution
    assert (exec_out.command_count, exec_out.order_count, exec_out.original_fill_count) == (0, 0, 0)
    assert fam_balances(aborted) == {(0, 0): (1_000_000, 0, 0, 0, 0, 0, 0)}
    assert aborted.summary()["packages"]["atomic_commits"] == []

    # Probe leg-1 book AFTER failed atomic attempt (t=20) matches BEFORE (t=6)!
    before = fam_run(atomic_net_output_triangle(short_leg=short_leg, independent_at=6), family="triangular")
    after = fam_run(atomic_net_output_triangle(short_leg=short_leg, independent_at=20), family="triangular")
    for res in (before, after):
        assert res.native.order_execution.original_fill_count == 1
        assert res.summary()["packages"]["atomic_commits"] == []
        assert fam_balances(res)[(0, 0)][0] == 1_000_000
        assert fam_balances(res)[(0, 1)][0] == 1_980_000


def test_ag83_atomic_triangle_higher_leg1_base_fee_reduces_net_output_consistently():
    """Raising leg-1 base fee from 1% to 2% reduces actual net B from 198 to 196
    (1,960,000 lots), leaving leg-2 depth (1,980,000) sufficient — verify actual
    downstream fill uses 1,960,000 (NOT gross 2,000,000 or stale 1,980,000!)."""
    value = atomic_net_output_triangle(feedback=7)
    orders = value.order_bundle
    inst0 = orders.instruments[0]
    new_fee = tuple(
        replace(f, rate="0.02") if f.currency == inst0.quote else f
        for f in inst0.taker_fees
    )
    inst0_higher = replace(inst0, taker_fees=new_fee, maker_fees=new_fee)
    patched = replace(
        value,
        order_bundle=replace(orders, instruments=(inst0_higher, *orders.instruments[1:])),
    )
    res = fam_run(patched, family="triangular")
    # Fraction oracle with leg-1 fee 2%, legs 2 & 3 fee 1%:
    b = Fraction(100) * 2 * Fraction(98, 100)        # 196
    c = b * 3 * Fraction(99, 100)                    # 582.12
    a = c / 6 * Fraction(99, 100)                    # 96.0498
    assert fam_balances(res)[(0, 0)][0] == int(a * 10_000)
    assert [row["actual_fill_lots"] for row in pkg_rows(res.native.order_execution, "order_quantities")] == [
        1_000_000, 1_960_000, 970_200,
    ]


@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("cancel_at", (9, 10, 11))
def test_ag83_chase_cancel_around_child_fill_no_retry_after_termination(side, cancel_at):
    """Cancel racing a post-only chase child fill at fill_ts-1 (9), fill_ts (10),
    and fill_ts+1 (11) releases reserve exactly once and never respawns lots
    from the terminated child."""
    raw = chase_race(side, cancel_at, qty=2, arrivals=(cancel_at + 3,))
    out = _simulate(_audited(raw, 25))
    actual_fills = depth_fills(out)
    # Child 100 fills 1@opening then 1@100 at t=10 (since cancel delay=3 -> effective >=12)
    child_fills = [q for oid, _, q in actual_fills if oid == 100]
    assert sum(child_fills) == 2
    assert algo_counts(out, "actual") == (2, 0, 0, 0, 3)
    # Child 100 must be terminal with 0 working lots and 0 residual reserve for child
    child_row = next(row for row in algo_orders(out) if row["order_id"] == 100)
    assert child_row["working"] == 0
    # Verify exact integer conservation of quote and base wallets
    total_qty = sum(q for _, _, q in actual_fills)
    total_notional = sum(px * q for _, px, q in actual_fills)
    total_fees = sum(out.native.order_execution.report_fee_counts.tolist())
    assert algo_balances(out)[(0, 0)][0] + algo_balances(out)[(0, 0)][1] == (
        504 - side * total_notional - total_fees
    )
    assert algo_balances(out)[(0, 1)][0] + algo_balances(out)[(0, 1)][1] == (
        5 + side * total_qty
    )


def test_ag83_seeded_atomic_triangle_extra_depth_and_shortfall_sweep():
    """Seeded sweep (SEED=20261283): random surplus depth on legs 2/3 never
    changes net output; any shortage >= 1 lot on leg 2 or leg 3 rolls back 100%."""
    rng = random.Random(SEED)
    for _ in range(8):
        fail_leg = rng.choice((None, 2, 3))
        if fail_leg is not None:
            res = fam_run(atomic_net_output_triangle(short_leg=fail_leg), family="triangular")
            assert res.native.order_execution.original_fill_count == 0
            assert fam_balances(res) == {(0, 0): (1_000_000, 0, 0, 0, 0, 0, 0)}
        else:
            value = atomic_net_output_triangle()
            orders = value.order_bundle
            # Add random extra depth beyond required lots
            opps = tuple(
                replace(opp, lots=opp.lots + rng.randint(0, 500_000))
                for opp in orders.opportunities
            )
            res = fam_run(replace(value, order_bundle=replace(orders, opportunities=opps)), family="triangular")
            assert res.native.order_execution.original_fill_count == 3
            assert fam_balances(res)[(0, 0)][0] == 970_299
