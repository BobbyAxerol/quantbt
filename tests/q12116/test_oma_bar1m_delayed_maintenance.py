"""A delayed BAR1M maintenance action needs an earlier native breach."""

from dataclasses import replace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from quantbt.core.order_maintenance import BAR1M_DELAYED_CAPABILITY
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports

from .test_oma_bar1m_active_maintenance import (
    C2, CANCEL, CANCEL_AT, END, ENTRY, FX_ID, MARK_ID, ORDINARY, PRE_RECEIPT, SECOND,
    RiskActor, active_request, endpoint, maintenance_inputs,
)
from .test_oma_bar1m_close_stream import facts
from .test_oma_bar1m_intraminute_funding import (
    execute as execute_funded, market as funded_market,
)
from .test_oma_joint_funding_risk import _clock, _clock_events, _rows


DETECTION_AT = C2 + 22 * SECOND
BETWEEN_AT = C2 + 23 * SECOND
ARRIVAL_QUOTE_AT = C2 + 26 * SECOND
ARRIVAL_AT = C2 + 28 * SECOND
ARRIVAL_EVENT = 601
ARRIVAL_ORDER = 301
CALLER = "test.bar1m.delayed-maintenance.v1"


def delayed_inputs(inputs, *, quote_at=ARRIVAL_QUOTE_AT):
    active = inputs.active_maintenance
    quotes = tuple(replace(row, known_at=quote_at + 1, event=replace(
        row.event, economic_at=quote_at, available_at=quote_at + 2, received_at=quote_at + 3,
    )) for row in active.executable_quotes)
    first = active.maintenance
    detection = replace(first, economic_at=DETECTION_AT, available_at=DETECTION_AT,
                        received_at=DETECTION_AT, causes=(MARK_ID, FX_ID))
    account, symbol, _, _, _, lots, limit = first.payload
    arrival = replace(first, event_id=ARRIVAL_EVENT, source_sequence=1,
                      economic_at=ARRIVAL_AT, available_at=ARRIVAL_AT, received_at=ARRIVAL_AT,
                      payload=(account, symbol, ARRIVAL_ORDER, ARRIVAL_ORDER, ARRIVAL_ORDER, lots, limit),
                      causes=(*first.causes, detection.event_id))
    return replace(inputs, active_maintenance=replace(
        active, maintenance=detection, additional_checks=(arrival,), executable_quotes=quotes,
    ))


class DelayedActor(RiskActor):
    def on_order_event(self, context):
        if context.received_at == BETWEEN_AT:
            context.submit(OrderExecutionCommand(command_id=CANCEL, action="cancel", order_id=ORDINARY))
        return super().on_order_event(context)


def request_with_intervening_cancel():
    request = active_request()
    orders = request.financial.order_bundle
    clocks = tuple(BETWEEN_AT if at == CANCEL_AT else at for at in orders.decision_times)
    return replace(request, financial=replace(request.financial, order_bundle=replace(orders, decision_times=clocks)))


def execute(request, inputs, feedback):
    actor = DelayedActor()
    result = endpoint().simulate(financial_request=request, market_inputs=inputs,
                                 strategy=actor, feedback_policy=feedback)
    return result, actor


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", (0, 4))
def test_delayed_maintenance_waits_for_cancel_and_fresh_depth(feedback, depth):
    request = request_with_intervening_cancel()
    inputs = delayed_inputs(maintenance_inputs(depth=depth))
    plan = prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    assert BAR1M_DELAYED_CAPABILITY in plan.request.handshake.required_capabilities
    result, actor = execute(request, inputs, feedback)
    first, *reduction = fills(result)
    assert first["order_id"] == ENTRY
    assert [row["order_id"] for row in reduction] == ([ARRIVAL_ORDER] if depth else [])
    assert [row["count"] for row in _rows(result, "account.fees")] == [2, 2][:1 + bool(depth)]
    position, = _rows(result, "account.terminal_positions")
    cash, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 1]
    assert (position["lots"], cash["available"], cash["reserved"]) == (
        (6, 160, 0) if depth else (10, 298, 0)
    )
    canceled, = [row for row in reports(result) if row["command_id"] == CANCEL and row["report_kind"] == 7]
    terminal, = [row for row in reports(result) if row["order_id"] == ARRIVAL_ORDER
                 and row["reason"] in ("IMMEDIATE_REMAINDER_CANCELED", "NO_TRADABLE_REMAINDER")]
    assert (terminal["filled_count"], terminal["terminal_unfilled_count"]) == (depth, 10 - depth)
    assert canceled["report_id"] < terminal["report_id"]
    assert not any(row["order_id"] == inputs.active_maintenance.maintenance.payload[2] for row in reports(result))
    clocks = _clock_events(result)
    assert _clock(clocks[inputs.active_maintenance.maintenance.event_id]) == (DETECTION_AT,) * 3
    assert _clock(clocks[ARRIVAL_EVENT]) == (ARRIVAL_AT,) * 3
    if depth:
        quote, = inputs.active_maintenance.executable_quotes
        matched, = [row["maintenance"] for row in result.native.modeled_bar_path_fills_v1()["rows"]
                    if "maintenance" in row]
        assert (matched["mandate_event_id"], matched["quote_event_id"], matched["quote_received_at"]) == (
            ARRIVAL_EVENT, quote.event.event_id, ARRIVAL_QUOTE_AT + 3
        )
    assert actor.prefix[-1] == [PRE_RECEIPT, 0, 300, []]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("mark,rate,cash,paid", (("80", "-0.010", 210, 10), ("81", "0.002", 198, -2)),
                         ids=("recovers-after-detection", "breaches-only-after-healthy-detection"))
def test_delayed_maintenance_requires_breach_at_both_clocks(feedback, mark, rate, cash, paid):
    inputs = delayed_inputs(funded_market(mark=mark, rate=rate))
    result, _ = execute_funded(inputs, feedback)
    assert [row["order_id"] for row in fills(result)] == [ENTRY]
    assert not any(row["order_id"] == ARRIVAL_ORDER for row in reports(result))
    assert not any(row["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL" for row in reports(result))
    payment, = _rows(result, "carry.funding_payments")
    wallet, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 1]
    assert (payment["amount"], wallet["available"]) == (paid, cash)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff,committed", ((DETECTION_AT + 1, 0), (PRE_RECEIPT, 2)),
                         ids=("detection-source-admitted", "liquidation-receipt-held"))
def test_delayed_maintenance_restores_sources_and_pending_receipt(feedback, cutoff, committed):
    request = request_with_intervening_cancel()
    inputs = delayed_inputs(maintenance_inputs())
    prepared = prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    expected, actor = execute(request, inputs, feedback)
    expected_state = actor.caller()
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = DelayedActor()
        warm.drain(actor)
        assert len(fills(warm.result())) == committed
        assert not actor.fill_views
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=actor.caller())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(expected)
        assert actor.caller() == expected_state

    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=CALLER,
    )
    with cold:
        actor = DelayedActor.restore(caller)
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        assert facts(cold.result(finalize=True)) == facts(expected)
        assert actor.caller() == expected_state


def test_delayed_maintenance_rejects_quote_from_before_detection():
    inputs = delayed_inputs(maintenance_inputs(), quote_at=DETECTION_AT - SECOND)
    with pytest.raises(ValueError, match="BAR1M_RISK_DELAY.*quote must follow detection"):
        prepare_bar1m_close(active_request(), inputs, feedback_policy="SEALED_BATCH_FEEDBACK")
