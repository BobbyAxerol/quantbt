"""AG86 independent audit: BAR1M modeled_path_protection.rs cursor contention.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261286.

Hypotheses (frozen before running):
- H1 (Observe/ChildTouch vs Cancel/Funding/MarkObservation same-cursor ordering):
  In modeled_path_protection.rs:245-330, at equal BarPathCursor:
  * Observe (Stop/TP trigger) beats every Plain(_) step.
  * ChildTouch beats Plain(Admit | RiskObservation | Funding | Maintenance).
  Test Funding + MarkObservation + Maintenance + Cancel racing on the same
  cursor/minute across both FEEDBACK_POLICIES.
- H2 (Cancel vs Place at identical BAR1M decision timestamp):
  In modeled_path_suffix.rs:511-606, Cancel and Place share point_phase=2 and
  order by arrival_event ID. Submit Cancel and new Place at the exact same
  strategy decision timestamp inside minute 1 (with both command orderings)
  and verify exact ledger/fill/cancel outcome against independent oracle.
- H3 (+-1 ns boundary controls around C2 minute open and C2+12s):
  Shift Cancel timestamps by -1 ns, 0 ns, +1 ns and verify crisp causal
  behavior with zero canceled-order fills.
- H4 (Independent input permutation invariance):
  Reordering independent point_risk bindings and executable_quotes lists
  preserves identical fills, fees, balances, and funding payments.
- H5 (Pre-publication cold restore via Bar1MCloseStreamV1):
  Cut Bar1MCloseStreamV1 at PRE_RECEIPT (strictly before RECEIPT), cold
  restore, append END, and verify bit-for-bit equality with continuous run.

Contract & Version: BAR1M modeled_path_active_maintenance_v1 / native_limit_lifecycle_v1.
Note: BAR1M single-account close requires commands via strategy callback
      (src/quantbt/planning/bar1m.py:329 forbids static scheduled_commands).
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_bar1m_active_maintenance import (
    C2,
    CANCEL,
    END,
    ENTRY,
    ORDINARY,
    ORDINARY_AT,
    PRE_RECEIPT,
    RECEIPT,
    REDUCTION,
    SECOND,
    active_request,
    endpoint,
    maintenance_inputs,
)
from tests.q12116.test_oma_bar1m_close_stream import facts
from tests.q12116.test_oma_bar1m_intraminute_funding import (
    PAYMENT_AT,
    Actor as FundingActor,
    market as funding_market,
    request as funding_request,
)
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261286
SCHEMA = "quantbt.ag86.bar1m.contention.v1"


def _independent_cash_oracle(opening_cash, fill_rows, fee_rows, funding_payments=()):
    """Compute terminal cash & realized lots independently from raw events."""
    cash = int(opening_cash)
    position = 0
    avg_entry = None
    realized = 0
    for row in fill_rows:
        side = int(row["side"])
        lots = int(row["fill_delta_lots"])
        price = int(row["fill_price_ticks"])
        if position == 0:
            avg_entry = price
            position = side * lots
        elif (position > 0 and side > 0) or (position < 0 and side < 0):
            total = abs(position) + lots
            avg_entry = (abs(position) * avg_entry + lots * price) / total
            position += side * lots
        else:
            closed = min(abs(position), lots)
            direction = 1 if position > 0 else -1
            delta = int(round(direction * closed * (price - avg_entry)))
            realized += delta
            cash += delta
            position += side * lots
            if position == 0:
                avg_entry = None
    total_fees = sum(int(row["count"]) for row in fee_rows)
    cash -= total_fees
    total_funding = sum(int(row["amount"]) for row in funding_payments)
    cash += total_funding
    return cash, position, realized, total_fees, total_funding


def _assert_entry_before_protection_and_single_winner(result):
    frows = fills(result)
    entry_indices = [i for i, r in enumerate(frows) if r["order_id"] == ENTRY]
    assert entry_indices == [0], f"Expected parent entry fill first; got {frows}"
    entry_at = frows[0]["economic_at"]
    non_entry = [r for r in frows if r["order_id"] not in (ENTRY, REDUCTION, ORDINARY)]
    for r in non_entry:
        assert r["economic_at"] >= entry_at, (
            f"Protection fill {r} occurred before parent entry {entry_at}"
        )
    assert len({r["order_id"] for r in non_entry}) <= 1, (
        f"Multiple competing OCO child orders filled: {non_entry}"
    )


def _assert_no_early_publication(actor_views, receipt_at=RECEIPT):
    for view in actor_views:
        at = view[0]
        if at < receipt_at:
            assert view[1] == 0, f"Early position leak at {at} < {receipt_at}: {view}"
            if len(view) >= 4:
                assert view[3] == [], f"Early fill report leak at {at} < {receipt_at}: {view}"


class ScriptedActor:
    """Strategy actor submitting commands strictly at declared decision timestamps."""

    def __init__(self, schedule):
        # schedule: dict[int, list[OrderExecutionCommand]]
        self.schedule = schedule
        self.views = []
        self.seen = set()

    def on_order_event(self, context):
        at = context.received_at
        pos = context.known_position_count(0, 0) or 0
        cash = sum(context.known_balance_count(0, 1, b) or 0 for b in range(3))
        obs = context.observations
        fresh = [
            int(ids[0])
            for ids, code in zip(
                obs.received_report_ids.reshape(-1, 6),
                obs.received_report_codes.reshape(-1, 2),
                strict=True,
            )
            if int(code[0]) == 3 and int(ids[0]) not in self.seen
        ]
        self.seen.update(fresh)
        self.views.append([at, pos, cash, fresh])
        for cmd in self.schedule.get(at, ()):
            context.submit(cmd)


def _with_decision_times(req, times):
    fin = req.financial
    orders = fin.order_bundle
    new_times = tuple(sorted({*orders.decision_times, *times}))
    return FinancialExecutionRequestV1(
        financial=replace(fin, order_bundle=replace(orders, decision_times=new_times))
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag86_funding_and_maintenance_same_cursor_oracle_and_no_early_leak(feedback):
    """H1: Funding + MarkObservation + Maintenance at equal cursor (PAYMENT_AT == MANDATE_AT)."""
    inputs = funding_market(depth=4, funded=True, payment_received=PAYMENT_AT + 2, mark="81", rate="0.002")
    req = funding_request()
    actor = FundingActor()
    result = endpoint().simulate(
        financial_request=req, market_inputs=inputs, strategy=actor, feedback_policy=feedback
    )
    frows = fills(result)
    fees = _rows(result, "account.fees")
    fpay = _rows(result, "carry.funding_payments")
    cash, pos, realized, total_fees, total_funding = _independent_cash_oracle(200, frows, fees, fpay)
    term_cash, = [r for r in _rows(result, "account.terminal_balances") if r["currency"] == 1]
    term_pos, = _rows(result, "account.terminal_positions")
    assert term_cash["available"] == cash and term_cash["reserved"] == 0
    assert term_pos["lots"] == pos and term_pos["realized_native_count"] == realized
    assert total_fees == 0
    assert total_funding == -2
    _assert_entry_before_protection_and_single_winner(result)
    _assert_no_early_publication(actor.views, receipt_at=RECEIPT)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("delta_ns", (-1, 0, 1), ids=("minus_1ns", "exact_0ns", "plus_1ns"))
def test_ag86_cancel_vs_observe_and_child_touch_pm1ns(feedback, delta_ns):
    """H1/H3: Cancel shifted -1ns, 0ns, +1ns around C2+12s via strategy callback."""
    inputs = maintenance_inputs(depth=4, future_high="130")
    cancel_at = C2 + 12 * SECOND + delta_ns
    req = _with_decision_times(active_request(), (ORDINARY_AT, cancel_at))
    actor = ScriptedActor({
        ORDINARY_AT: [place(ORDINARY, 0, price=70, lots=1).command],
        cancel_at: [OrderExecutionCommand(command_id=CANCEL, action="cancel", order_id=ORDINARY)],
    })
    result = endpoint().simulate(
        financial_request=req, market_inputs=inputs, strategy=actor, feedback_policy=feedback
    )
    frows = fills(result)
    fees = _rows(result, "account.fees")
    cash, pos, realized, _, _ = _independent_cash_oracle(300, frows, fees)
    term_cash, = [r for r in _rows(result, "account.terminal_balances") if r["currency"] == 1]
    term_pos, = _rows(result, "account.terminal_positions")
    assert (term_cash["available"], term_cash["reserved"]) == (cash, 0)
    assert (term_pos["lots"], term_pos["realized_native_count"]) == (pos, realized)
    assert not any(r["order_id"] == ORDINARY for r in frows)
    _assert_entry_before_protection_and_single_winner(result)
    _assert_no_early_publication(actor.views, receipt_at=RECEIPT)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag86_cancel_vs_place_same_timestamp_arrival_priority(feedback):
    """H2: Cancel vs new Place submitted at the exact same BAR1M timestamp (reversed order)."""
    inputs = maintenance_inputs(depth=4, future_high="130")
    same_ts = C2 + 12 * SECOND
    req = _with_decision_times(active_request(), (ORDINARY_AT, same_ts))

    ord_a = 31
    # Order 1: cancel submitted before new place
    actor1 = ScriptedActor({
        ORDINARY_AT: [place(ord_a, 0, price=70, lots=1).command],
        same_ts: [
            OrderExecutionCommand(command_id=41, action="cancel", order_id=ord_a),
            place(32, 0, price=70, lots=1).command,
        ],
    })
    # Order 2: new place submitted before cancel
    actor2 = ScriptedActor({
        ORDINARY_AT: [place(ord_a, 0, price=70, lots=1).command],
        same_ts: [
            place(32, 0, price=70, lots=1).command,
            OrderExecutionCommand(command_id=41, action="cancel", order_id=ord_a),
        ],
    })
    res1 = endpoint().simulate(financial_request=req, market_inputs=inputs, strategy=actor1, feedback_policy=feedback)
    res2 = endpoint().simulate(financial_request=req, market_inputs=inputs, strategy=actor2, feedback_policy=feedback)

    for tag, res in (("cancel_first", res1), ("place_first", res2)):
        frows = fills(res)
        fees = _rows(res, "account.fees")
        cash, pos, realized, _, _ = _independent_cash_oracle(300, frows, fees)
        term_cash, = [r for r in _rows(res, "account.terminal_balances") if r["currency"] == 1]
        assert term_cash["available"] == cash, f"{tag}: cash {term_cash} vs {cash}"
        assert pos == 6 and realized == -136
        canceled = [r for r in reports(res) if r["order_id"] == ord_a and r["command_id"] == 41 and r["report_kind"] == 7]
        assert len(canceled) == 1, f"{tag}: cancel missing: {canceled}"
        assert not any(r["order_id"] == ord_a for r in frows)
        _assert_no_early_publication(actor1.views if tag == "cancel_first" else actor2.views, receipt_at=RECEIPT)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag86_bar1m_cancel_vs_touch_same_timestamp_at_open_pm1ns(feedback):
    """H2/H3: Resting BUY limit at 99 (touched inside minute 1) canceled at C2-1, C2, C2+1 ns."""
    results = {}
    for delta in (-1, 0, 1):
        inputs = maintenance_inputs(depth=4, future_high="130")
        cancel_at = C2 + delta
        req = _with_decision_times(active_request(), (ORDINARY_AT, cancel_at))
        actor = ScriptedActor({
            ORDINARY_AT: [place(ORDINARY, 0, price=99, lots=1).command],
            cancel_at: [OrderExecutionCommand(command_id=CANCEL, action="cancel", order_id=ORDINARY)],
        })
        res = endpoint().simulate(financial_request=req, market_inputs=inputs, strategy=actor, feedback_policy=feedback)
        frows = fills(res)
        fees = _rows(res, "account.fees")
        cash, pos, realized, _, _ = _independent_cash_oracle(300, frows, fees)
        term_cash, = [r for r in _rows(res, "account.terminal_balances") if r["currency"] == 1]
        assert term_cash["available"] == cash
        ord_fills = [r for r in frows if r["order_id"] == ORDINARY]
        results[delta] = (len(ord_fills), pos, cash)
    assert results[-1][0] == 0
    assert results[0][0] == 0
    assert results[1][0] == 0


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag86_funding_and_mark_input_permutation_invariance(feedback):
    """H4: Reordering independent carry/quote input lists preserves exact outcome."""
    base_inputs = funding_market(depth=4, funded=True, payment_received=PAYMENT_AT + 2, mark="81", rate="0.002")
    req = funding_request()
    res_orig = endpoint().simulate(financial_request=req, market_inputs=base_inputs, strategy=FundingActor(), feedback_policy=feedback)

    active = base_inputs.active_maintenance
    rev_pr = replace(active.point_risk, bindings=tuple(reversed(active.point_risk.bindings)))
    rev_inputs = replace(
        base_inputs,
        active_maintenance=replace(
            active,
            point_risk=rev_pr,
            executable_quotes=tuple(reversed(active.executable_quotes)),
        ),
    )
    res_rev = endpoint().simulate(financial_request=req, market_inputs=rev_inputs, strategy=FundingActor(), feedback_policy=feedback)

    assert fills(res_orig) == fills(res_rev)
    assert _rows(res_orig, "account.terminal_balances") == _rows(res_rev, "account.terminal_balances")
    assert _rows(res_orig, "account.terminal_positions") == _rows(res_rev, "account.terminal_positions")
    assert _rows(res_orig, "carry.funding_payments") == _rows(res_rev, "carry.funding_payments")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag86_combined_contention_cold_restore_before_publication(feedback):
    """H1/H5: Combined Funding + Mark + Maintenance cold-restored at PRE_RECEIPT."""
    inputs = funding_market(depth=4, funded=True, payment_received=PAYMENT_AT + 2, mark="81", rate="0.002")
    req = funding_request()
    warm_actor = FundingActor()
    warm = endpoint().simulate(
        financial_request=req, market_inputs=inputs, strategy=warm_actor, feedback_policy=feedback
    )

    prepared = prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    actor = FundingActor()
    with Bar1MCloseStreamV1(prepared, horizon=PRE_RECEIPT) as stream:
        stream.drain(actor)
        snap = stream.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
        assert isinstance(snap, Bar1MCloseCheckpointV1)
        packet = Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)

    restored, caller_bytes = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA
    )
    with restored:
        restored.append(END, expected_generation=0)
        cold_actor = FundingActor(json.loads(caller_bytes))
        restored.drain(cold_actor)
        cold = restored.result(finalize=True)

    assert facts(cold) == facts(warm)
    assert fills(cold) == fills(warm)
    assert _rows(cold, "account.terminal_balances") == _rows(warm, "account.terminal_balances")
    assert _rows(cold, "carry.funding_payments") == _rows(warm, "carry.funding_payments")
    _assert_entry_before_protection_and_single_winner(cold)


def test_ag86_negative_control_entry_after_entitlement_not_charged():
    """Negative control: parent entering after entitlement timestamp is charged 0 funding."""
    inputs = funding_market(
        depth=4, funded=True, entry_after_entitlement=True,
        payment_received=PAYMENT_AT + 2, mark="81", rate="0.002",
    )
    req = funding_request()
    result = endpoint().simulate(
        financial_request=req, market_inputs=inputs, strategy=FundingActor(), feedback_policy="SEQUENTIAL_FEEDBACK"
    )
    ent = _rows(result, "carry.entitlements")
    assert all(int(r["lots"]) == 0 for r in ent), f"Late entry received entitlement: {ent}"
    fpay = _rows(result, "carry.funding_payments")
    assert all(int(r["amount"]) == 0 for r in fpay), f"Late entry charged nonzero funding: {fpay}"


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag86_observe_and_child_touch_contend_with_maintenance_and_funding(feedback):
    """H1: Minute 1 high=126 triggers BOTH Observe (TP@105) AND ChildTouch (TP limit@125)
    while contending with MarkObservation, Funding, and Maintenance."""
    inputs = funding_market(depth=4, funded=True, payment_received=PAYMENT_AT + 2, mark="81", rate="0.002")
    # Raise bar 1 high to 126 so bracket TP (distance 5 -> 105, limit distance 25 -> 125) can both
    # Observe (at 105) and ChildTouch (at 125) inside minute 1!
    bars = [r.to_dict() for r in inputs.execution_minutes.rows]
    bars[1]["payload"].update(high="126", low="60", volume="20")
    from tests.q12116.test_oma_bar1m_active_maintenance import derivative_bundle
    inputs = replace(inputs, execution_minutes=derivative_bundle("ag86-tp-touch", (bars,)))
    req = funding_request()
    actor = FundingActor()
    result = endpoint().simulate(
        financial_request=req, market_inputs=inputs, strategy=actor, feedback_policy=feedback
    )
    frows = fills(result)
    fees = _rows(result, "account.fees")
    fpay = _rows(result, "carry.funding_payments")
    cash, pos, realized, total_fees, total_funding = _independent_cash_oracle(200, frows, fees, fpay)
    term_cash, = [r for r in _rows(result, "account.terminal_balances") if r["currency"] == 1]
    term_pos, = _rows(result, "account.terminal_positions")
    assert (term_cash["available"], term_cash["reserved"]) == (cash, 0)
    assert (term_pos["lots"], term_pos["realized_native_count"]) == (pos, realized)
    assert total_fees == 0
    _assert_entry_before_protection_and_single_winner(result)
    _assert_no_early_publication(actor.views, receipt_at=RECEIPT)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag86_observe_child_touch_cancel_pm1ns_and_cold_restore(feedback):
    """H1/H3/H5: High=126 Observe+ChildTouch with cancel shifted +-1ns & pre-RECEIPT cold restore."""
    base_inputs = funding_market(depth=4, funded=True, payment_received=PAYMENT_AT + 2, mark="81", rate="0.002")
    bars = [r.to_dict() for r in base_inputs.execution_minutes.rows]
    bars[1]["payload"].update(high="126", low="60", volume="20")
    from tests.q12116.test_oma_bar1m_active_maintenance import derivative_bundle
    inputs = replace(base_inputs, execution_minutes=derivative_bundle("ag86-tp-touch-cr", (bars,)))
    req = funding_request()

    warm_actor = FundingActor()
    warm = endpoint().simulate(
        financial_request=req, market_inputs=inputs, strategy=warm_actor, feedback_policy=feedback
    )
    prepared = prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    actor = FundingActor()
    with Bar1MCloseStreamV1(prepared, horizon=PRE_RECEIPT) as stream:
        stream.drain(actor)
        snap = stream.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
        packet = Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    restored, caller_bytes = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA
    )
    with restored:
        restored.append(END, expected_generation=0)
        cold_actor = FundingActor(json.loads(caller_bytes))
        restored.drain(cold_actor)
        cold = restored.result(finalize=True)

    assert facts(cold) == facts(warm)
    assert fills(cold) == fills(warm)
    assert _rows(cold, "account.terminal_balances") == _rows(warm, "account.terminal_balances")
    _assert_entry_before_protection_and_single_winner(cold)
