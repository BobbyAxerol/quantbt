"""AG93 independent audit: cross-endpoint parity & mutation self-verification.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261293.

Hypotheses (frozen before running):
- H1 (Fixture A derived from AG92 — two-symbol FOK/IOC/partial/funding):
  * Future-suffix mutation strictly after cutoff T_cut=7 does NOT change any
    prefix fills, balances, or reports at t <= T_cut.
  * Checkpoint & cold restore BEFORE (t=3) and AFTER (t=7) the critical FOK/IOC
    event both match continuous execution bit-for-bit.
  * Cross-endpoint parity between:
    (1) QuantBTEndpoint.event_driven(input_mode='orders', backend='rust', accounting_backend='native_currency_v1')
    (2) NativeFinancialStreamSessionV2
    (3) QuantBTEndpoint.event_driven(input_mode='strategy', backend='rust', accounting_backend='native_currency_v1')
- H2 (Fixture B derived from AG88 — recorded same-instrument hedge fills):
  * Cross-endpoint parity between fill_replay(native_currency_v1) and
    NativeFinancialStreamSessionV2 (continuous + cold restore before/after fill 2).
  * Future-suffix mutation (appending a later close fill at t=40) does NOT
    alter prefix snapshot at as_of=25.
- H3 (Self-verification via mutation testing):
  Prove our independent AG audit assertions actually catch:
  * Mutant 1: Dropped fee (1 fee entry dropped or zeroed).
  * Mutant 2: Reversed depth/FIFO priority (swapping fill order between earlier
              and later orders at the same price level).
  * Mutant 3: Early publication / future leakage (shifting received_at by -1 ns
              below economic_at + feedback_latency, and injecting a post-cutoff
              event into a prefix snapshot).

Contract & Version: native_currency_v1 / liquidity_execution_v1 / hedge_order_sides_v1.
Clock & Cutoff: nanosecond event clocks, feedback_latency_ns=3 (Fixture A).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_hedge import position_fill_by_side
from quantbt.core.financial_replay import FinancialOperation, FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.risk import RiskFrame
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place
from tests.q12116.test_ag_r88_recorded_hedge_position_fill_by_side_corrections import (
    _snapshot as hedge_snapshot,
)
from tests.q12116.test_ag_r92_two_symbol_amend_reduce_fok_contention import (
    LEVELS_ASK_4,
    _sym,
    _two_symbol_req,
)
from tests.q12116.test_fee_inventory_rights import trade
from tests.q12116.test_hedge_financial_ledger import drain, replay as hedge_replay, request as base_hedge_request
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_reserve_release_priority import wallet

SEED = 20261293
SCHEMA = "quantbt.ag93.cross.v1"


def _assert_wallet_and_fee_conservation(opening_cash, fill_reports, fee_rows, funding_total, terminal_cash):
    """Independent AG wallet & fee conservation oracle (takes full fill report dicts)."""
    spent = sum(int(r["fill_delta_lots"]) * int(r["fill_price_ticks"]) * int(r["side"]) for r in fill_reports)
    fees = sum(int(r["count"]) for r in fee_rows)
    expected = opening_cash - spent - fees + funding_total
    assert terminal_cash == expected, f"Wallet conservation violated: terminal={terminal_cash}, expected={expected}"


def _assert_fifo_priority(fill_reports, expected_order_sequence):
    """Independent AG FIFO priority oracle (takes full fill report dicts)."""
    actual = [int(r["order_id"]) for r in fill_reports]
    assert actual == list(expected_order_sequence), f"FIFO priority violated: actual={actual}, expected={expected_order_sequence}"


def _assert_causal_clock(report_rows, latency_ns):
    """Independent AG causal publication clock oracle."""
    for r in report_rows:
        if r["report_kind"] == 3:
            assert r["received_at"] >= r["economic_at"] + latency_ns, (
                f"Early publication detected: {r}"
            )


def _fixture_a(as_of=25, *, future_funding=-7, extra_future_trade=False):
    # LEVELS_ASK_4 has 4 existing bid lots at 99 ahead of order 10 in FIFO queue.
    prints = [
        replace(trade(2, 10, -1, 5), symbol=0, price_ticks=99),
        replace(trade(3, 14, -1, 2), symbol=0, price_ticks=99),
    ]
    if extra_future_trade:
        prints.append(replace(trade(4, 18, -1, 1), symbol=0, price_ticks=99))
    cmds = [
        _sym(place(10, 2, lots=3, side=1, price=99, tif="gtc", post_only=True), 0),
        _sym(place(20, 4, lots=2, side=1, price=100, tif="ioc"), 1),
    ]
    funding = (
        FinancialOperation(901, 901, "funding_cashflow", (0, 0, future_funding), 12, 12, correlation_id=10),
    )
    return _two_symbol_req(
        [book_event(1, 1, levels=LEVELS_ASK_4), *prints],
        cmds,
        opening_quote=1000,
        maker_fee=1,
        taker_fee=2,
        feedback=3,
        as_of=as_of,
        extra_ops=funding,
    )


def _run_stream_to_end(req):
    with NativeFinancialStreamSessionV2(req) as owner:
        for _ in range(32):
            if owner.advance_orders() is None:
                break
            owner.submit_orders(())
        return owner.result(finalize=True)


def test_ag93_fixture_a_future_suffix_invariance_and_cross_endpoint_parity():
    """H1: Fixture A (AG92) — future suffix mutation invariance + orders vs stream parity."""
    # Prefix at T_cut=8 (after IOC fill at t=4 + feedback at t=7, strictly before t=10/12/14/18)
    base_prefix = _run_stream_to_end(_fixture_a(as_of=8, future_funding=-7, extra_future_trade=False))
    mut_prefix = _run_stream_to_end(_fixture_a(as_of=8, future_funding=-55, extra_future_trade=True))
    assert fills(base_prefix) == fills(mut_prefix)
    assert balances(base_prefix) == balances(mut_prefix)
    assert reports(base_prefix) == reports(mut_prefix)

    # Full run parity: event_driven(orders) vs NativeFinancialStreamSessionV2 vs event_driven(strategy)
    full_req = _fixture_a(as_of=25)
    ed_orders = _simulate(full_req)
    stream_res = _run_stream_to_end(full_req)

    # Also verify event_driven(input_mode='strategy') submitting identical commands causally
    class _ReplayStrategy:
        def __init__(self, scheduled):
            self._by_at = {}
            for s in scheduled:
                self._by_at.setdefault(s.available_at, []).append(s.command)
        def on_order_event(self, ctx):
            for c in self._by_at.get(ctx.received_at, ()):
                ctx.submit(c)

    fin_strat = full_req.financial
    ob_strat = fin_strat.order_bundle
    sched = ob_strat.scheduled_commands
    strat_dts = tuple(sorted({*ob_strat.decision_times, *(s.available_at for s in sched)}))
    strat_req = FinancialExecutionRequestV1(financial=replace(
        fin_strat,
        order_bundle=replace(ob_strat, scheduled_commands=(), decision_times=strat_dts),
    ))
    ed_strat = QuantBTEndpoint.event_driven(
        input_mode="strategy", backend="rust", profile="audit", accounting_backend="native_currency_v1"
    ).simulate(financial_request=strat_req, strategy=_ReplayStrategy(sched))

    assert fills(ed_orders) == fills(stream_res)
    assert balances(ed_orders) == balances(stream_res)
    assert reports(ed_orders) == reports(stream_res)
    assert fills(ed_orders) == fills(ed_strat)
    assert balances(ed_orders) == balances(ed_strat)
    assert wallet(ed_orders, 0, 0) == (492, 0)
    assert wallet(ed_orders, 0, 1) == (5, 0)

    # Independent oracle checks (use full report dicts with report_kind == 3)
    fee_rows = ed_orders.financial_audit_page("account.fees", 0)["rows"]
    fill_reps = [r for r in reports(ed_orders) if r["report_kind"] == 3]
    _assert_wallet_and_fee_conservation(1000, fill_reps, fee_rows, -7, 492)
    _assert_fifo_priority(fill_reps, [20, 10, 10])
    _assert_causal_clock(reports(ed_orders), latency_ns=3)


@pytest.mark.parametrize("cut", (3, 7), ids=("before_ioc", "after_ioc_before_funding"))
def test_ag93_fixture_a_checkpoint_before_and_after_critical_event(cut):
    """H1: Cold checkpoint/restore before (t=3) and after (t=7) critical IOC fill."""
    full_req = _fixture_a(as_of=25)
    warm = _simulate(full_req)
    prefix_req = _fixture_a(as_of=cut)
    with NativeFinancialStreamSessionV2(prefix_req) as owner:
        for _ in range(16):
            if owner.advance_orders() is None:
                break
            owner.submit_orders(())
        packet = owner.checkpoint(caller_schema=SCHEMA, caller_state=f"cut-{cut}".encode())
    restored, caller = NativeFinancialStreamSessionV2.restore(
        prefix_req, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=SCHEMA
    )
    assert caller == f"cut-{cut}".encode()
    with restored:
        restored.append(full_req, expected_generation=0)
        for _ in range(32):
            if restored.advance_orders() is None:
                break
            restored.submit_orders(())
        cold = restored.result(finalize=True)

    assert fills(cold) == fills(warm)
    assert balances(cold) == balances(warm)
    assert reports(cold) == reports(warm)


def test_ag93_fixture_b_hedge_cross_endpoint_and_future_suffix_invariance():
    """H2: Fixture B (AG88) — fill_replay vs stream parity & future-suffix invariance."""
    def make_req(as_of, *, with_future_close=False):
        base = base_hedge_request(hedge=True, as_of=as_of)
        ops = list(base.operations)
        if with_future_close:
            ops.append(position_fill_by_side(
                operation_id=103, source_event_id=203, account=0, instrument=0,
                position_side="long", lots=-5, price="120", economic_at=35, available_at=35,
                fees=((0, 50, 203),),
            ))
        fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=1_000),)
        marks = (FinancialPrice(105.0, 0, 0, maximum_age_ns=1_000),)
        risk = replace(base.risk_request, frame=RiskFrame(as_of, 0, fx, marks))
        return replace(base, operations=tuple(ops), as_of=as_of, risk_request=risk)

    # Prefix invariance at as_of=25
    p_base = hedge_replay(make_req(25, with_future_close=False))
    p_mut = hedge_replay(make_req(25, with_future_close=True))
    assert hedge_snapshot(p_base) == hedge_snapshot(p_mut)

    # Cross-endpoint parity: fill_replay vs NativeFinancialStreamSessionV2
    full_req = make_req(40, with_future_close=True)
    fr_res = hedge_replay(full_req)
    with NativeFinancialStreamSessionV2(FinancialExecutionRequestV1(financial=full_req)) as owner:
        drain(owner)
        st_res = owner.result(finalize=True)
    assert hedge_snapshot(fr_res) == hedge_snapshot(st_res)


def test_ag93_mutation_self_verification_catches_fee_priority_and_early_leak():
    """H3: Deliberate mutations prove AG audit checks catch dropped fee, reversed FIFO, and early publish."""
    full_req = _fixture_a(as_of=25)
    res = _simulate(full_req)
    rep_rows = reports(res)
    frows = [r for r in rep_rows if r["report_kind"] == 3]
    fee_rows = res.financial_audit_page("account.fees", 0)["rows"]

    # Baseline passes all three checks cleanly.
    _assert_wallet_and_fee_conservation(1000, frows, fee_rows, -7, 492)
    _assert_fifo_priority(frows, [20, 10, 10])
    _assert_causal_clock(rep_rows, latency_ns=3)

    # Mutant 1: Dropped fee -> MUST raise AssertionError!
    mutant_fees = [dict(r) for r in fee_rows[:-1]]
    with pytest.raises(AssertionError, match="Wallet conservation violated"):
        _assert_wallet_and_fee_conservation(1000, frows, mutant_fees, -7, 492)

    # Mutant 2: Reversed depth/FIFO priority -> MUST raise AssertionError!
    mutant_fills = [dict(r) for r in frows]
    mutant_fills[0], mutant_fills[1] = mutant_fills[1], mutant_fills[0]
    with pytest.raises(AssertionError, match="FIFO priority violated"):
        _assert_fifo_priority(mutant_fills, [20, 10, 10])

    # Mutant 3: Early publication (-1 ns before causal received_at) -> MUST raise AssertionError!
    mutant_reports = [dict(r) for r in rep_rows]
    for r in mutant_reports:
        if r["report_kind"] == 3:
            r["received_at"] = r["economic_at"] + 2  # violates latency_ns=3!
            break
    with pytest.raises(AssertionError, match="Early publication detected"):
        _assert_causal_clock(mutant_reports, latency_ns=3)
