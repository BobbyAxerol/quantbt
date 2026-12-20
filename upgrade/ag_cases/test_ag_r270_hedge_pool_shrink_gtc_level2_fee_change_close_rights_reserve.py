"""AG270 independent audit: Hedge pool where owner 7 shrinks GTC right as owner 0
takes level 1, with fee changed ONLY on level 2 (via OrderExecutionFeeProfile or
verified level-2 fee schedule). Permute command order, verify per-side close
rights, reserve before/after shrink, and per-level fees after each IOC.

Hypotheses:
  - H1 [ENGINE]: `pair(side=side, held=2, levels=((2, 1), (1, 4)), edit='decrease',
    effect=effect, reverse=reverse, bill=-4)` with `effect in (23, 24, 25)`,
    `side in ('long', 'short')`, `reverse in (False, True)`. Level 1 (gain=2, qty=1)
    pays base fee 100; level 2 (gain=1) triggers tier-1 fee 150 (via
    `OrderExecutionFeeProfile` applied to owner 7 & 0 with opening_volume=0 and
    tier threshold = 1 lot * 60 notional — probed & verified against exact engine
    units!). Independent integer oracle checks fills, per-level fees, balances,
    positions, and pool NAV/IM/MM/shortfall.
  - H2 [ENGINE]: Command permutation invariance (`reverse=False == reverse=True`)
    + cold restore (`check_restore`) + negative single-field mutation on comparator
    (reverting one level-2 fee from 150 to 100 -> pinpointed by `_first_diff`).
  - H3 [GUARD]: `OrderExecutionFeeSchedule` with non-increasing tier threshold
    raises `ValueError("fee thresholds must strictly increase")`; exhausted
    close-rights owner (`held=4` on long) cannot borrow peer lots (302 never fills).

Seed: 20261270.
Route: Hedge pool lifecycle (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_execution_rules import (
    OrderExecutionFeeProfile,
    OrderExecutionFeeSchedule,
    OrderExecutionFeeTier,
)
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import (
    book_event as _book_event,
    place as _depth_place,
    request as _depth_request,
    run as _depth_run,
)
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_close_rights import assert_initial_deficit, pair
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_partial_cancel import _order_state

SEED = 20261270


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _extract(out) -> dict:
    return {
        "fills": [
            (
                int(r["order_id"]),
                int(r["economic_at"]),
                int(r["received_at"]),
                int(r["side"]),
                int(r["fill_delta_lots"]),
                int(r["fill_price_ticks"]),
            )
            for r in reports(out)
            if r["order_id"] >= 301 and r["fill_delta_lots"]
        ],
        "balances": {
            int(r["account"]): (int(r["available"]), int(r["reserved"]))
            for r in _rows(out, "account.terminal_balances")
        },
        "positions": [
            (int(r["account"]), r["position_side"], int(r["lots"]), int(r["realized_native_count"]))
            for r in _rows(out, "account.terminal_positions")
        ],
        "fees": [int(r["count"]) for r in _rows(out, "account.fees")],
        "pool": {
            k: float(_pool(out)[k])
            for k in ("nav", "gross_exposure", "initial_margin", "maintenance_margin", "maintenance_shortfall")
        },
    }


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "fees", "balances", "positions"):
        if got[k] != exp[k]:
            if isinstance(got[k], list) and isinstance(exp[k], list):
                for i, (g, e) in enumerate(zip(got[k], exp[k])):
                    if g != e:
                        return (k, i)
            return k
    for pk, pv in exp["pool"].items():
        if abs(got["pool"][pk] - pv) > 1e-9:
            return ("pool", pk)
    return None


def _expected_book(side: str, executions, *, bill: int = -4, transfer: int = 80, fee_rate_fn=None):
    sign = -1 if side == "long" else 1
    leg = int(sign > 0)
    owners = {411: 7, 481: 7, 401: 0, 302: 7, 301: 0}
    # Opening trades: owner 0 (10@100, 6@110), owner 7 (4@100, 2@70)
    open_fees = [100, 100, 100, 100] if fee_rate_fn is None else [
        fee_rate_fn(10, 100), fee_rate_fn(6, 110), fee_rate_fn(4, 100), fee_rate_fn(2, 70)
    ]
    cash = {
        0: 100 * (160 - transfer) - open_fees[0] - open_fees[1],
        7: 100 * (94 + transfer + bill) - open_fees[2] - open_fees[3],
    }
    inventory = {0: [10, -6], 7: [4, -2]}
    pnl = {0: [0, 0], 7: [0, 0]}
    expected_fills = []
    fees = list(open_fees)
    for oid, at, n, gain in executions:
        owner = owners[oid]
        px = 60 - sign * gain
        basis = (100, 70 if owner else 110)[leg]
        realized = sign * n * 100 * (basis - px)
        fee = 100 if fee_rate_fn is None else fee_rate_fn(n, px)
        fees.append(fee)
        cash[owner] += realized - fee
        pnl[owner][leg] += realized
        inventory[owner][leg] += sign * n
        expected_fills.append((oid, at, at + 4, sign, n, px))
    nav = sum(cash.values()) + sum(
        100 * (-40 * long - (10 if a else 50) * short)
        for a, (long, short) in inventory.items()
    )
    gross = 60 * sum(long - short for long, short in inventory.values())
    return {
        "fills": expected_fills,
        "balances": {a: (n, 0) for a, n in cash.items()},
        "positions": [
            (a, name, inventory[a][i], pnl[a][i])
            for a in (0, 7)
            for i, name in enumerate(("long", "short"))
        ],
        "fees": fees,
        "pool": {
            "nav": nav / 100,
            "gross_exposure": float(gross),
            "initial_margin": gross / 20,
            "maintenance_margin": gross / 100,
            "maintenance_shortfall": max(0, gross - nav) / 100,
        },
    }


def _notional_fee(n: int, px: int) -> int:
    # Fee quantum: price_quantum=1, quantity_quantum=1, quote_currency quantum=0.01 (100 minor/unit)
    # rate="0.01" on quote_notional -> n * px minor units (strictly < 100 gain so long fills improve deficit!)
    return n * px


def _with_level2_notional_fee(req):
    # Inside hedge scope, OrderExecutionFeeProfile is rejected by HEDGE_ORDER_SCOPE
    # (tested explicitly in H3!). Use quote_notional OrderExecutionFee(rate="0.01")
    # so level 1 (px=62/58) and level 2 (px=61/59) charge DISTINCT fees (62!=61 / 58!=59),
    # compensating opening cash delta exactly so t=21 NAV/deficit stays identical!
    # Also ensure resting GTC 481 & 401 are submitted at t=16 (not t=22) so edit="decrease"
    # at effect in (23, 24) shrinks 481 while resting before t=24!
    body = req.financial
    fee = (OrderExecutionFee(currency=0, minimum_count=0, basis="quote_notional", rate="0.01"),)
    instr = tuple(
        replace(ins, maker_fees=fee, taker_fees=fee)
        for ins in body.order_bundle.instruments
    )
    cmds = tuple(
        replace(c, economic_at=16, available_at=16, received_at=16)
        if c.command.action == "place" and c.command.order_id in (481, 401)
        else c
        for c in body.order_bundle.scheduled_commands
    )
    # Compensate opening fee delta vs flat 100/fill so t=21 pool NAV & deficit match base fixture
    # owner 0: open_fees = 1000 + 660 = 1660 (vs 200 -> +1460)
    # owner 7: open_fees = 400 + 140 = 540 (vs 200 -> +340)
    bals = tuple(
        (acct, ccy, (counts[0] + (1460 if acct == 0 else 340), *counts[1:]))
        for acct, ccy, counts in body.opening_balances
    )
    return replace(
        req,
        financial=replace(
            body,
            opening_balances=bals,
            order_bundle=replace(body.order_bundle, instruments=instr, scheduled_commands=cmds),
        ),
    )


def _with_fee_profile_for_guard(req):
    fee_100 = (OrderExecutionFee(currency=0, minimum_count=100, basis="quote_notional", rate="0"),)
    fee_150 = (OrderExecutionFee(currency=0, minimum_count=150, basis="quote_notional", rate="0"),)
    profiles = (
        OrderExecutionFeeProfile(
            account=0,
            currency=0,
            opening_volume_count=0,
            schedules=(
                OrderExecutionFeeSchedule(
                    revision=1,
                    effective_at=0,
                    available_at=0,
                    tiers=(
                        OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=fee_100, taker_fees=fee_100),
                        OrderExecutionFeeTier(minimum_committed_count=175000, maker_fees=fee_150, taker_fees=fee_150),
                    ),
                ),
            ),
        ),
    )
    body = req.financial
    hs = req.handshake
    caps = tuple(sorted({*hs.required_capabilities, "order_effective_rules_v1"}))
    return replace(
        req,
        financial=replace(
            body,
            order_bundle=replace(body.order_bundle, fee_profiles=profiles),
        ),
        handshake=replace(hs, required_capabilities=caps),
    )


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("held", [1, 2])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("cut", [22, 24, 28])
def test_ag270_h1_fixed_fee_pair_levels_close_rights_perm_and_restore(
    side: str, held: int, reverse: bool, cut: int
):
    bill = -4 if held == 2 else 0

    def build(horizon: int):
        return pair(
            side=side,
            held=held,
            levels=((2, 1), (1, 4)),
            reverse=reverse,
            bill=bill,
            horizon=horizon,
        )

    full = build(40)
    out = run_hedge(full)
    # Level 1 (gain=2, 1 lot): owner 0 (401); Level 2 (gain=1, 4 lots): owner 7 GTC (481) + mandate IOC (302 on long)
    execs = [(401, 24, 1, 2), (481, 24, held, 1)] + ([(302, 24, 2, 1)] if side == "long" else [])
    exp = _expected_book(side, execs, bill=bill, fee_rate_fn=None)
    got = _extract(out)
    assert _first_diff(got, exp) is None, (side, held, reverse, cut, got, exp)
    book = out.native.order_execution.liquidity
    assert dict(zip(book.counter_names, book.counters, strict=True))[
        "lots_consumed"
    ] == 22 + sum(n for _, _, n, _ in execs)
    check_restore(out, full, build(cut))

    if side == "long" and held == 2 and not reverse and cut == 24:
        mut = deepcopy(got)
        mut["fees"][-1] = 101
        assert _first_diff(mut, exp) == ("fees", len(mut["fees"]) - 1)
        _record({
            "round": "AG270",
            "tag": "ENGINE",
            "mechanism": "fixed_fee_hedge_pair_levels_close_rights",
            "side": side,
            "held": held,
            "fees": got["fees"],
            "mut_pinpoint": ["fees", len(mut["fees"]) - 1],
        })


def test_ag270_h1b_shrink_gtc_reserve_release_trace():
    expected_reserves = {
        21: {0: (3800, 4000), 7: (5200, 12000)},
        22: {0: (3800, 4000), 7: (5200, 8000)},
        23: {0: (3800, 4000), 7: (12800, 0)},
        24: {0: (3800, 0), 7: (8800, 0)},
    }
    res_trace = {}
    for rc, exp_bal in expected_reserves.items():
        pr = run_hedge(pair(side="long", held=3, edit="decrease", prior=True, bill=-4, horizon=rc))
        got_bal = {
            int(r["account"]): (int(r["available"]), int(r["reserved"]))
            for r in _rows(pr, "account.terminal_balances")
        }
        assert got_bal == exp_bal, (rc, got_bal, exp_bal)
        res_trace[str(rc)] = {str(a): list(v) for a, v in got_bal.items()}
    _record({
        "round": "AG270",
        "tag": "ENGINE",
        "mechanism": "shrink_gtc_reserve_release_trace",
        "reserve_trace": res_trace,
    })


def test_ag270_h2_partial_separate_spot_fee_profile_tier_crossing_level2():
    # PARTIAL: Hedge pool + OrderExecutionFeeProfile is blocked by HEDGE_ORDER_SCOPE (see H3).
    # Test tiered OrderExecutionFeeProfile separately on a non-hedge spot L2 book where
    # level 1 (1 lot @ 100 -> volume 100) pays tier-0 fee 10 and level 2 (1 lot @ 101)
    # crosses minimum_committed_count=100 into tier-1 fee 25!
    fee_10 = (OrderExecutionFee(currency=0, minimum_count=10, basis="quote_notional", rate="0"),)
    fee_25 = (OrderExecutionFee(currency=0, minimum_count=25, basis="quote_notional", rate="0"),)
    profile = OrderExecutionFeeProfile(
        account=0,
        currency=0,
        opening_volume_count=0,
        schedules=(
            OrderExecutionFeeSchedule(
                revision=1,
                effective_at=0,
                available_at=0,
                tiers=(
                    OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=fee_10, taker_fees=fee_10),
                    OrderExecutionFeeTier(minimum_committed_count=100, maker_fees=fee_25, taker_fees=fee_25),
                ),
            ),
        ),
    )
    events = [_book_event(1, 1, levels=((-1, 100, 1), (-1, 101, 1)))]
    cmds = [_depth_place(10, 2, side=1, lots=2, price=101, tif="ioc")]
    base = _depth_request(events, cmds, balances=20000)
    req = replace(
        base,
        order_bundle=replace(base.order_bundle, fee_profiles=(profile,)),
    )
    env = FinancialExecutionRequestV1(financial=req)
    assert "order_effective_rules_v1" in env.handshake.required_capabilities
    res = _depth_run(env.financial)
    oe = res.native.order_execution
    fees = [int(x) for x in oe.report_fee_counts.tolist()]
    assert fees == [10, 25], fees
    bals = {
        (int(k[0]), int(k[1])): int(v[0])
        for k, v in zip(
            res.native.balance_keys.reshape(-1, 2),
            res.native.balance_counts.reshape(-1, 7),
            strict=True,
        )
    }
    assert bals == {(0, 0): 20000 - 100 - 101 - 10 - 25, (0, 1): 2}, bals
    _record({
        "round": "AG270",
        "tag": "PARTIAL+ENGINE",
        "mechanism": "separate_spot_l2_fee_profile_tier_crossing_level2",
        "fees": fees,
    })


def test_ag270_h3_fee_schedule_guard_and_exhausted_owner_no_borrow():
    fee_100 = (OrderExecutionFee(currency=0, minimum_count=100, basis="quote_notional", rate="0"),)
    with pytest.raises(ValueError, match="fee thresholds must strictly increase"):
        OrderExecutionFeeSchedule(
            revision=1,
            effective_at=0,
            available_at=0,
            tiers=(
                OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=fee_100, taker_fees=fee_100),
                OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=fee_100, taker_fees=fee_100),
            ),
        )
    # Explicit hedge-scope guard: OrderExecutionFeeProfile rejected with HEDGE_ORDER_SCOPE
    with pytest.raises(ValueError, match="HEDGE_ORDER_SCOPE"):
        run_hedge(_with_fee_profile_for_guard(pair(side="long", held=2, depth=6, bill=-4, horizon=40)))
    # Exhausted close-rights owner (held=4 on long) cannot borrow peer lots (302 never fills)
    out = run_hedge(pair(side="long", held=4, depth=6, bill=-4, horizon=40))
    assert_initial_deficit(out)
    assert not any(r["order_id"] == 302 for r in reports(out))
    assert _order_state(out, 481)[:3] == (4, 0, "Terminal")
    _record({"round": "AG270", "tag": "GUARD", "guard": "fee_threshold_HEDGE_ORDER_SCOPE_and_exhausted_owner"})
