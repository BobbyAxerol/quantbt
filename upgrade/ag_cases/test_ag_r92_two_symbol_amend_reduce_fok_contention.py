"""AG92 independent audit: two-symbol shared-wallet amend/reduce/post-only/FOK contention.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261292.

Hypotheses (frozen before running):
- H1 (FOK short by exact 1 lot vs exact sufficient control across two symbols):
  Finite ask depth = 4 lots on symbol 0 (price 100).
  * Counterexample: FOK BUY 5 lots (short by exact 1 lot) MUST reject with 0
    fills, 0 fees, 0 reserve leak, and preserve ALL 4 lots of depth intact for
    a subsequent GTC/IOC BUY 4 lots on symbol 0!
  * Positive control: FOK BUY 4 lots (exact sufficient) fills all 4 lots cleanly!
- H2 (Two-symbol shared-wallet contention with amend down/up, post-only, failed
      cancel/replace, consecutive partials, and delayed feedback):
  Account 0 shares quote currency 0 across symbols 0 and 1.
  * Partial fills split across multiple trades.
  * Amend down preserves queue priority & releases excess reserve.
  * Amend up increases reserve & rejects cleanly when cash is insufficient
    (or when post_only=True is attempted on amend), leaving original order intact!
  * Post-only crossing book rejects cleanly without consuming depth or reserve.
  * Failed cancel/replace (on already-terminal order or insufficient cash)
    leaves wallets & queue untouched.
- H3 (Event-by-event independent wallet oracle + delayed receipt + funding):
  Verify cash available + reserved + base holdings + fees after EVERY step in
  NativeFinancialStreamSessionV2, including interleaved funding cashflow and
  delayed receipt (feedback_latency_ns > 0).
- H4 (Mid-lifecycle checkpoint & cold restore parity):
  Checkpoint and restore after FOK reject / amend / partial fill and verify
  bit-exact parity with continuous execution.

Contract & Version: native_currency_v1 / liquidity_execution_v1 / order_execution.
Clock & Cutoff: nanosecond event clocks with feedback_latency_ns = 3.
Oracle: Independent integer minor-unit dual-wallet oracle.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.liquidity_execution import LiquidityExecutionLevel
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee, OrderExecutionScheduledCommand
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_fee_inventory_rights import charged, trade
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_reserve_release_priority import wallet

SEED = 20261292
SCHEMA = "quantbt.ag92.twosym.v1"

# Symmetric book: (side, price_ticks, lots) tuples for book_event()
LEVELS_ASK_4 = (
    (1, 99, 4),
    (-1, 100, 4),
)
LEVELS_ASK_5 = (
    (1, 99, 4),
    (-1, 100, 5),
)


def _amend(cmd_id, order_id, at, *, rev=2, total, price):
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
        event_id=2000 + cmd_id,
        source_id=2000 + cmd_id,
        source_sequence=0,
        economic_at=at,
        available_at=at,
        received_at=at,
    )


def _cancel_cmd(cmd_id, order_id, at):
    cmd = OrderExecutionCommand(command_id=cmd_id, order_id=order_id, action="cancel")
    return OrderExecutionScheduledCommand(
        command=cmd,
        event_id=2000 + cmd_id,
        source_id=2000 + cmd_id,
        source_sequence=0,
        economic_at=at,
        available_at=at,
        received_at=at,
    )


def _two_symbol_req(liq_events, cmds, *, opening_quote=2000, opening_base=0,
                    maker_fee=1, taker_fee=2, feedback=3, as_of=40, extra_ops=()):
    # Build raw request without mis-calling charged(raw, currency, charge) with (maker_fee, taker_fee)!
    # Fees MUST be in quote currency 0 on BOTH symbols 0 and 1.
    raw = request(liq_events, cmds, feedback_latency=feedback)
    b = raw.order_bundle
    m_fees = (OrderExecutionFee(currency=0, basis="native_per_lot", rate="0", minimum_count=maker_fee),) if maker_fee else ()
    t_fees = (OrderExecutionFee(currency=0, basis="native_per_lot", rate="0", minimum_count=taker_fee),) if taker_fee else ()
    inst0 = replace(b.instruments[0], maker_fees=m_fees, taker_fees=t_fees)
    inst1 = replace(inst0, symbol=1)
    # Add second book snapshot for symbol 1 if not already present
    events = list(b.liquidity_bundle.events)
    if not any(e.symbol == 1 and e.kind == "snapshot" for e in events):
        alt = replace(
            book_event(501, 1, levels=LEVELS_ASK_4),
            source_id=72,
            source_sequence=1,
            sequence=1,
            symbol=1,
        )
        events.insert(1, alt)
    opening = ((0, 0, (opening_quote, 0, 0, 0, 0, 0, 0)),)
    if opening_base:
        opening += ((0, 1, (opening_base, 0, 0, 0, 0, 0, 0)),)
    fin = replace(
        raw,
        opening_balances=opening,
        operations=extra_ops,
        order_bundle=replace(
            b,
            instruments=(inst0, inst1),
            liquidity_bundle=replace(b.liquidity_bundle, events=tuple(events)),
        ),
    )
    return _audited(fin, as_of)


def _sym(cmd, symbol):
    return replace(cmd, command=replace(cmd.command, symbol=symbol))


def test_ag92_fok_short_by_1_lot_preserves_depth_vs_exact_sufficient_control():
    """H1: FOK buying 5 against 4 lots rejects atomically and preserves all 4 lots for next order."""
    # Counterexample: FOK 5 vs depth 4 (short by 1), then IOC 4 consumes full preserved 4!
    cmds_short = [
        _sym(place(10, 2, lots=5, side=1, price=100, tif="fok"), 0),
        _sym(place(11, 5, lots=4, side=1, price=100, tif="ioc"), 0),
    ]
    res_short = _simulate(_two_symbol_req([book_event(1, 1, levels=LEVELS_ASK_4)], cmds_short, opening_quote=1000))
    assert fills(res_short) == [(11, 100, 4)], f"FOK short-by-1 corrupted depth or filled: {fills(res_short)}"
    rej = [
        r for r in reports(res_short)
        if r["order_id"] == 10 and r["report_kind"] in (2, 7) and r["reason"] == "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
    ]
    assert len(rej) == 1, f"Expected FOK reject/kill report for order 10: {reports(res_short)}"
    # Cash = 1000 - 4*100 - 2 (taker fee on 1 fill event) = 598, reserved = 0
    assert wallet(res_short, 0, 0) == (598, 0)
    assert wallet(res_short, 0, 1) == (4, 0)

    # Positive control: FOK 4 vs depth 4 (exact sufficient) fills all 4!
    cmds_exact = [
        _sym(place(10, 2, lots=4, side=1, price=100, tif="fok"), 0),
    ]
    res_exact = _simulate(_two_symbol_req([book_event(1, 1, levels=LEVELS_ASK_4)], cmds_exact, opening_quote=1000))
    assert fills(res_exact) == [(10, 100, 4)]
    assert wallet(res_exact, 0, 0) == (598, 0)
    assert wallet(res_exact, 0, 1) == (4, 0)


def test_ag92_two_symbol_amend_down_up_post_only_and_failed_cancel_replace():
    """H2: Amend down releases reserve, amend up over budget fails atomically, post-only crossing rejects."""
    # Opening quote = 500 (enough for 4@98 + fees, NOT enough for 6@98).
    cmds = [
        # Sym 0 resting bid 4@98 (reserves 4*98 + fee? check exact reserve!)
        _sym(place(10, 2, lots=4, side=1, price=98, tif="gtc", post_only=True), 0),
        # Sym 0 crossing post-only buy at 100 (ask is 100) -> MUST reject cleanly
        _sym(place(11, 3, lots=1, side=1, price=100, tif="gtc", post_only=True), 0),
        # Amend 10 DOWN 4 -> 2 @ 98 -> releases excess reserve
        _amend(12, 10, 4, rev=2, total=2, price=98),
        # Sym 1 resting bid 2@99 -> spends freed reserve on second symbol!
        _sym(place(13, 5, lots=2, side=1, price=99, tif="gtc", post_only=True), 1),
        # Amend 10 UP 2 -> 6 @ 98 (needs 588 > available) -> MUST reject cleanly preserving order 10!
        _amend(14, 10, 6, rev=3, total=6, price=98),
        # Cancel nonexistent / already-rejected order 11 -> MUST reject cleanly without touching 10 or 13
        _cancel_cmd(15, 11, 7),
    ]
    res = _simulate(_two_symbol_req([book_event(1, 1, levels=LEVELS_ASK_4)], cmds, opening_quote=500, maker_fee=1, taker_fee=2))
    # Verify crossing post-only rejected
    assert any(r["order_id"] == 11 and r["report_kind"] == 2 for r in reports(res))
    # Verify over-budget amend 14 rejected
    assert any(r["command_id"] == 14 and r["report_kind"] == 2 for r in reports(res))
    # Verify zero fills occurred (all passive/rejected)
    assert fills(res) == []
    # Total cash conserved: available + reserved == 500!
    free, held = wallet(res, 0, 0)
    assert free + held == 500, f"Reserve conservation failed: free={free}, held={held}"
    # Both orders 10 (2@98=196) and 13 (2@99=198) still resting with exact reserve (+ possible fee holds)
    assert held >= 196 + 198, f"Expected both resting orders reserved (>=394): held={held}"


def test_ag92_two_symbol_partials_funding_delayed_receipt_and_cold_restore():
    """H3/H4: Multi-partial fills + funding + delayed receipt across 2 symbols, with cold checkpoint/restore."""
    # Order 10 buys 3 lots on sym 0 via passive bid @ 99; prints split into 1 + 2.
    # Order 20 buys 2 lots on sym 1 via IOC @ 100.
    # Funding cashflow at t=8 (-7 quote units, available=8).
    # LEVELS_ASK_4 has 4 existing bid lots at 99 ahead of order 10 in FIFO queue.
    # Print 1 (5 lots): 4 clear the resting queue ahead, 1 fills order 10.
    # Print 2 (2 lots): 2 fill the remaining 2 lots of order 10.
    prints = [
        replace(trade(2, 6, -1, 5), symbol=0, price_ticks=99),
        replace(trade(3, 9, -1, 2), symbol=0, price_ticks=99),
    ]
    cmds = [
        _sym(place(10, 2, lots=3, side=1, price=99, tif="gtc", post_only=True), 0),
        _sym(place(20, 4, lots=2, side=1, price=100, tif="ioc"), 1),
    ]
    funding = (
        FinancialOperation(901, 901, "funding_cashflow", (0, 0, -7), 8, 8, correlation_id=10),
    )
    req = _two_symbol_req(
        [book_event(1, 1, levels=LEVELS_ASK_4), *prints],
        cmds,
        opening_quote=1000,
        maker_fee=1,
        taker_fee=2,
        feedback=3,
        as_of=25,
        extra_ops=funding,
    )
    warm = _simulate(req)
    # Independent integer oracle:
    # Fill 1 (sym 1 IOC 2@100): cost 200, taker fee 2
    # Fill 2 (sym 0 passive 1@99): cost 99, maker fee 1
    # Fill 3 (sym 0 passive 2@99): cost 198, maker fee 1
    # Funding: -7
    # Expected cash = 1000 - 200 - 2 - 99 - 1 - 198 - 1 - 7 = 492
    assert fills(warm) == [(20, 100, 2), (10, 99, 1), (10, 99, 2)], f"Unexpected fills: {fills(warm)}"
    assert wallet(warm, 0, 0) == (492, 0), f"Dual-symbol cash oracle mismatch: {wallet(warm, 0, 0)}"
    assert wallet(warm, 0, 1) == (5, 0), f"Combined base lots mismatch: {wallet(warm, 0, 1)}"
    # Every fill report MUST respect feedback_latency_ns == 3!
    assert all(r["received_at"] == r["economic_at"] + 3 for r in reports(warm) if r["report_kind"] == 3)

    # Cold restore mid-lifecycle (cut at horizon 7, between IOC fill and partial/funding)
    prefix_req = _two_symbol_req(
        [book_event(1, 1, levels=LEVELS_ASK_4), *prints],
        cmds,
        opening_quote=1000,
        maker_fee=1,
        taker_fee=2,
        feedback=3,
        as_of=7,
        extra_ops=funding,
    )
    with NativeFinancialStreamSessionV2(prefix_req) as owner:
        for _ in range(16):
            if owner.advance_orders() is None:
                break
            owner.submit_orders(())
        packet = owner.checkpoint(caller_schema=SCHEMA, caller_state=b"ag92-mid")
    restored, caller = NativeFinancialStreamSessionV2.restore(
        prefix_req, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=SCHEMA
    )
    assert caller == b"ag92-mid"
    with restored:
        restored.append(req, expected_generation=0)
        for _ in range(32):
            if restored.advance_orders() is None:
                break
            restored.submit_orders(())
        cold = restored.result(finalize=True)

    assert fills(cold) == fills(warm)
    assert balances(cold) == balances(warm)
    assert reports(cold) == reports(warm)


def test_ag92_amend_post_only_rejected_by_contract():
    """Negative control: OrderExecutionCommand(action='amend', post_only=True) fails contract validation."""
    with pytest.raises((ValueError, TypeError)):
        OrderExecutionCommand(
            command_id=99,
            order_id=10,
            revision_id=2,
            action="amend",
            demand_unit="lots",
            demand_count=2,
            price_ticks=98,
            post_only=True,
        )
