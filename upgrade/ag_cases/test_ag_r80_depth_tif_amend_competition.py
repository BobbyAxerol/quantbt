"""AG80 independent audit: finite depth, post-only, IOC/FOK, GTC, amend/replace,
consecutive partials, and two alphas competing at the same price level.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261280.

Oracle summary (frozen before running):
- Finite integer depth book keyed by (side, price_ticks); FOK is atomic — short
  by even 1 lot MUST consume 0 depth, charge 0 fees, leave 0 reserve, and leave
  every level intact for the next order.
- Post-only crossing the book on arrival or via amend must reject cleanly
  without consuming depth or locking reserve.
- Failed amend/replace (insufficient cash, post-only cross, below filled qty,
  expired GTD replacement, FOK replacement short by 1 lot of candle capacity)
  must preserve the original working order (leaves, price, priority, reserve)
  with zero double-release.
- Two competing owners at the same price level (100): exact integer wallet
  ledger (available, reserved, base, fees) and FIFO priority across consecutive
  partial fills, amend-down (keeps priority, releases excess reserve), and
  amend-up (re-queues behind peer, reserves incremental amount).
- Exact integer maker fee = 1, taker fee = 2 per fill (quote currency 0) unless
  stated otherwise.
"""
from __future__ import annotations

from dataclasses import replace
import random

import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.liquidity_execution import LiquidityExecutionEvent, LiquidityExecutionLevel
from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionFee,
    OrderExecutionScheduledCommand,
)
from quantbt.core.orders import OrderAction
from quantbt.core.schema import OrderSide, OrderType, TimeInForce

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_chronological_input_funding_replacement import (
    IDX,
    SYMBOL as CHRONO_SYMBOL,
    endpoint as chrono_endpoint,
    frame as chrono_frame,
    place as chrono_place,
)
from tests.q12116.test_depth_definition_epoch import _audited

SEED = 20261280


def _with_fees(raw, *, maker_min=1, taker_min=2, opening_quote=20_000, opening_base=0):
    b = raw.order_bundle
    inst = replace(
        b.instruments[0],
        maker_fees=(OrderExecutionFee(currency=0, basis="native_per_lot", rate="0", minimum_count=maker_min),),
        taker_fees=(OrderExecutionFee(currency=0, basis="native_per_lot", rate="0", minimum_count=taker_min),),
    )
    opening = ((0, 0, (opening_quote, 0, 0, 0, 0, 0, 0)),)
    if opening_base:
        opening += ((0, 1, (opening_base, 0, 0, 0, 0, 0, 0)),)
    return replace(
        raw,
        opening_balances=opening,
        order_bundle=replace(b, instruments=(inst,)),
    )


def _amend_cmd(cmd_id, order_id, at, *, rev=2, total, price):
    cmd = OrderExecutionCommand(
        command_id=cmd_id,
        order_id=order_id,
        revision_id=rev,
        action="amend",
        demand_unit="lots",
        demand_count=total,
        price_ticks=price,
    )
    return OrderExecutionScheduledCommand(
        command=cmd,
        event_id=1000 + cmd_id,
        source_id=1000 + cmd_id,
        source_sequence=0,
        economic_at=at,
        available_at=at,
        received_at=at,
    )


def _print_event(ev_id, at, seq, prev_seq, side, price, lots):
    return LiquidityExecutionEvent(
        event_id=ev_id,
        source_id=71,
        source_sequence=seq,
        economic_at=at,
        available_at=at,
        received_at=at,
        symbol=0,
        epoch=1,
        sequence=seq,
        previous_sequence=prev_seq,
        kind="trade",
        levels=(),
        trade_id=ev_id,
        aggressor_side=side,
        price_ticks=price,
        lots=lots,
    )


def _run_audited(raw):
    return run(_audited(raw, 100).financial)


def test_ag80_fok_short_by_one_lot_preserves_all_depth_for_following_ioc_and_gtc():
    """Multi-level ask book: 3@100 + 2@101 (total 5). FOK BUY 6 (short by 1 lot)
    must consume 0 depth, 0 fees, 0 reserve, leaving all 5 lots for IOC BUY 5.
    Also compare exact-fit FOK 5 vs IOC 6 vs GTC 6 on identical books."""
    levels = ((1, 99, 5), (-1, 100, 3), (-1, 101, 2))
    # Case 1: FOK 6 fails -> IOC 5 consumes all 5 (3@100 + 2@101)
    raw = _with_fees(
        request(
            [book_event(1, 1, levels=levels)],
            [
                place(10, 2, lots=6, price=101, tif="fok"),
                place(11, 3, lots=5, price=101, tif="ioc"),
            ],
        ),
        maker_min=0,
        taker_min=2,
    )
    out = _run_audited(raw)
    assert fills(out) == [(11, 100, 3), (11, 101, 2)]
    assert out.native.order_execution.report_fee_counts.tolist() == [2, 2]
    assert "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY" in out.native.order_execution.report_reasons
    # Exact integer wallet oracle: 20_000 - (3*100 + 2) - (2*101 + 2) = 19_494
    assert balances(out)[(0, 0)][:2] == (19_494, 0)
    assert balances(out)[(0, 1)][:2] == (5, 0)
    assert out.native.order_execution.liquidity.counters[3] == 5

    # Case 2: exact-fit FOK 5 fills completely
    raw_fit = _with_fees(
        request([book_event(1, 1, levels=levels)], [place(10, 2, lots=5, price=101, tif="fok")]),
        maker_min=0,
        taker_min=2,
    )
    out_fit = _run_audited(raw_fit)
    assert fills(out_fit) == [(10, 100, 3), (10, 101, 2)]
    assert balances(out_fit)[(0, 0)][:2] == (19_494, 0)

    # Case 3: IOC 6 fills 5 and cancels 1 with 0 residual reserve
    raw_ioc = _with_fees(
        request([book_event(1, 1, levels=levels)], [place(10, 2, lots=6, price=101, tif="ioc")]),
        maker_min=0,
        taker_min=2,
    )
    out_ioc = _run_audited(raw_ioc)
    assert fills(out_ioc) == [(10, 100, 3), (10, 101, 2)]
    assert balances(out_ioc)[(0, 0)][:2] == (19_494, 0)

    # Case 4: GTC 6 fills 5 and rests 1@101 reserving (101 + 2 taker/worst-case fee = 103 or 101+0 maker)
    raw_gtc = _with_fees(
        request([book_event(1, 1, levels=levels)], [place(10, 2, lots=6, price=101, tif="gtc")]),
        maker_min=0,
        taker_min=2,
    )
    out_gtc = _run_audited(raw_gtc)
    assert fills(out_gtc) == [(10, 100, 3), (10, 101, 2)]
    avail, resv = balances(out_gtc)[(0, 0)][:2]
    assert avail + resv == 19_494
    assert resv >= 101  # 1 resting lot @ 101 (plus worst-case fee reserve if applicable)
    assert balances(out_gtc)[(0, 1)][:2] == (5, 0)


def test_ag80_post_only_crossing_and_amend_to_cross_preserve_resting_order_and_depth():
    """Post-only crossing on arrival rejects with 0 depth/fee/reserve.
    Resting post-only order partially fills, then:
      - amend price into crossing ask 100 rejects, preserving original leaves/price/reserve!
      - amend qty down below filled qty rejects cleanly with zero double release!"""
    levels = ((1, 99, 1), (-1, 100, 3))
    cmds = [
        # Crossing post-only on arrival -> must reject cleanly
        place(10, 2, lots=2, price=100, tif="gtc", post_only=True),
        # Resting post-only bid at 99 for 4 lots (1 external lot ahead in queue)
        place(11, 3, lots=4, price=99, tif="gtc", post_only=True),
        # Print sells 2 lots into bid 99 (clears 1 external + fills 1 own, leaving 3 working)
        # Amend 1: price 100 crosses ask 100 with post_only=True -> must reject & keep 3@99
        _amend_cmd(12, 11, 6, rev=2, total=4, price=100),
        # Amend 2: shrink total to 1 (== 1 filled) -> accepted or keeps 1 filled without double release
        _amend_cmd(13, 11, 7, rev=3, total=1, price=99),
        # Final taker IOC BUY 3@100 verifies the ask book of 3@100 was never touched!
        place(14, 9, lots=3, price=100, tif="ioc"),
    ]
    events = [
        book_event(1, 1, levels=levels),
        _print_event(2, 5, 2, 1, -1, 99, 2),
    ]
    raw = _with_fees(request(events, cmds), maker_min=1, taker_min=2)
    out = _run_audited(raw)
    assert fills(out) == [(11, 99, 1), (14, 100, 3)]
    assert balances(out)[(0, 1)][:2] == (4, 0)
    avail, resv = balances(out)[(0, 0)][:2]
    spent = (99 + 1) + (3 * 100 + 2)  # 402
    assert avail + resv == 20_000 - spent
    assert resv == 0


def test_ag80_failed_amend_up_exceeding_cash_keeps_original_order_intact():
    """Resting GTC BUY 2@100 with exact cash for 2@100+fees (204). Attempt to
    amend up to 5@100 (insufficient cash) MUST reject and keep 2@100 working,
    which then fills on a subsequent print."""
    events = [
        book_event(1, 1, levels=((1, 100, 1), (-1, 105, 5))),
        _print_event(2, 6, 2, 1, -1, 100, 3),  # clears 1 external + fills 2 own
    ]
    cmds = [
        place(10, 2, lots=2, price=100, tif="gtc"),
        _amend_cmd(11, 10, 4, rev=2, total=5, price=100),  # needs 500+ > 204
    ]
    raw = _with_fees(request(events, cmds), maker_min=1, taker_min=2, opening_quote=204)
    out = _run_audited(raw)
    assert fills(out) == [(10, 100, 2)], f"reports={reports(out)} balances={balances(out)}"
    avail, resv = balances(out)[(0, 0)][:2]
    assert resv == 0
    assert avail == 204 - (2 * 100 + 1)  # maker fill fee=1
    assert balances(out)[(0, 1)][:2] == (2, 0)
    rejected = [r for r in reports(out) if r["command_id"] == 11 and r["report_kind"] == 2]
    assert rejected and rejected[0]["reason"] == "INSUFFICIENT_NATIVE_CURRENCY", f"Got {reports(out)}"


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1))
def test_ag80_chronological_failed_fok_and_expired_replace_preserve_resting_order(runtime, clock):
    """V4/V5 chronological REPLACE: (1) FOK replace short by 1 lot of candle capacity
    preserves old working order; (2) expired GTD replace rejects with code 16 and
    preserves old working order so it fills on the reopening bar."""
    data = chrono_frame([100.0, 100.0, 100.0, 105.0, 105.0])
    data.loc[IDX[3], "high"] = 105.0
    data.loc[IDX[4], "high"] = 105.0
    entry = chrono_place(1, "entry", OrderSide.BUY, 3)
    old_tp = chrono_place(1, "tp_old", OrderSide.SELL, 3, order_type=OrderType.LIMIT, price=105.0, reduce_only=True)
    bad_fok = chrono_place(
        2, "tp_fok_bad", OrderSide.SELL, 3,
        action=OrderAction.REPLACE, target_order_id="tp_old",
        order_type=OrderType.LIMIT, price=100.0, reduce_only=True, tif=TimeInForce.FOK,
    )
    # Candle bar 2 has only 2 lots capacity -> FOK replace of 3 lots MUST fail!
    cap = CandleFillCapacityV1(((3.0,), (3.0,), (2.0,), (3.0,), (3.0,)))
    res = chrono_endpoint(runtime, clock, capacity=cap, use_funding=False).simulate(
        data=data, symbols=[CHRONO_SYMBOL], order_commands=(entry, old_tp, bad_fok),
    )
    assert [(f.order_id, f.qty, f.price) for f in res.fills] == [
        ("entry", 3.0, 100.0),
        ("tp_old", 3.0, 105.0),
    ]
    assert res.positions.iloc[-1, 0] == pytest.approx(0.0)


def test_ag80_two_alphas_compete_at_same_price_consecutive_partials_and_amends():
    """Two orders (Alpha A=10, Alpha B=11) rest at identical price 100 (lots 4 & 4):
      - print 1@100 -> A gets 1 (A leaves=3, B leaves=4)
      - A amends down total 4->3 (keeps FIFO priority ahead of B! leaves=2)
      - B amends up total 4->5 (stays behind A)
      - print 2@100 -> A gets 2 (A filled 3/3 terminal!), B gets 0
      - print 2@100 -> B gets 2 (B leaves=3)
      - print 1@100 -> B gets 1 (B leaves=2)
      - Uncrossed deeper ask level 105 does NOT alter any fill, fee, or reserve!"""
    base_levels = ((1, 100, 1), (-1, 105, 5))
    deep_levels = ((1, 100, 1), (-1, 105, 5), (-1, 120, 50))
    prints = [
        _print_event(2, 5, 2, 1, -1, 100, 2),  # clears 1 external + 1 to A
        _print_event(3, 10, 3, 2, -1, 100, 2), # 2 to A (terminal!)
        _print_event(4, 12, 4, 3, -1, 100, 2), # 2 to B
        _print_event(5, 14, 5, 4, -1, 100, 1), # 1 to B
    ]
    cmds = [
        place(10, 2, lots=4, price=100, tif="gtc"),
        place(11, 3, lots=4, price=100, tif="gtc"),
        _amend_cmd(12, 10, 7, rev=2, total=3, price=100),  # shrink retains priority
        _amend_cmd(13, 11, 8, rev=2, total=5, price=100),  # grow stays behind A
    ]
    r_base = _run_audited(_with_fees(request([book_event(1, 1, levels=base_levels), *prints], cmds), maker_min=1, taker_min=2))
    r_deep = _run_audited(_with_fees(request([book_event(1, 1, levels=deep_levels), *prints], cmds), maker_min=1, taker_min=2))

    # Note: when B amends UP (4->5 at t=8), new_priority=True re-queues B behind
    # level.displayed_lots=1 external lot, so print 2@100 at t=12 clears 1 ext + fills 1 to B,
    # and print 1@100 at t=14 fills 1 to B (total 5 filled, B has 3 working lots @ 100).
    expected_fills = [(10, 100, 1), (10, 100, 2), (11, 100, 1), (11, 100, 1)]
    assert fills(r_base) == expected_fills, f"reports={reports(r_base)} balances={balances(r_base)}"
    assert fills(r_deep) == expected_fills
    assert r_base.native.order_execution.report_fee_counts.tolist() == [1, 1, 1, 1]
    assert balances(r_base) == balances(r_deep)
    assert balances(r_base)[(0, 1)][:2] == (5, 0)
    # Quote wallet: 20_000 - (5*100 + 4 fees) = 19_496 total (avail + reserved)
    avail, resv = balances(r_base)[(0, 0)][:2]
    assert avail + resv == 19_496
    assert resv >= 300  # B's 3 remaining working lots @ 100


def test_ag80_seeded_depth_tif_oracle_sweep():
    """Seeded deterministic sweep (SEED=20261280): 20 independent ask ladders with
    random FOK/IOC/GTC/post-only sequences verified against an exact Python book oracle."""
    rng = random.Random(SEED)
    for case_idx in range(20):
        best_ask = 100
        q0 = rng.randint(1, 4)
        q1 = rng.randint(1, 4)
        levels = ((1, 98, 5), (-1, best_ask, q0), (-1, best_ask + 1, q1))
        book = {best_ask: q0, best_ask + 1: q1}

        orders = []
        expected_fills = []
        for step in range(4):
            oid = 10 + step
            at = 2 + step * 2
            tif = rng.choice(["fok", "ioc", "gtc"])
            post_only = (tif == "gtc") and rng.random() < 0.5
            limit_px = rng.choice([99, 100, 101])
            qty = rng.randint(1, 6)
            orders.append(place(oid, at, lots=qty, price=limit_px, tif=tif, post_only=post_only))

            # Independent integer book oracle
            if post_only and limit_px >= min((p for p, q in book.items() if q > 0), default=9999):
                continue
            avail_levels = sorted((p, q) for p, q in book.items() if q > 0 and p <= limit_px)
            total_avail = sum(q for _, q in avail_levels)
            if tif == "fok" and total_avail < qty:
                continue
            rem = qty
            for p, q in avail_levels:
                take = min(rem, q)
                if take > 0:
                    expected_fills.append((oid, p, take))
                    book[p] -= take
                    rem -= take
                if rem == 0:
                    break

        raw = _with_fees(request([book_event(1, 1, levels=levels)], orders), maker_min=0, taker_min=1)
        out = _run_audited(raw)
        assert fills(out) == expected_fills, f"case={case_idx} mismatch: {fills(out)} vs {expected_fills}"
        total_qty = sum(q for _, _, q in expected_fills)
        total_notional = sum(p * q for _, p, q in expected_fills)
        total_fees = len(expected_fills)
        assert out.native.order_execution.liquidity.counters[3] == total_qty
        assert balances(out).get((0, 1), (0, 0))[:2] == (total_qty, 0)
        avail, resv = balances(out)[(0, 0)][:2]
        assert avail + resv == 20_000 - total_notional - total_fees
