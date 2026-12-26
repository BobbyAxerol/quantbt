"""A1. Distinguish an in-flight cancel from a callback at the closing tick."""

from dataclasses import replace

import pytest

from quantbt.backends.bar1m_stream_adapter import (
    Bar1MCloseCheckpointV1,
    Bar1MCloseStreamV1,
)
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, reports
from .test_oma_bar1m_close_stream import CALLER, actor_bytes, facts, resume_actor
from .test_oma_bar1m_multi_close import (
    C4,
    END,
    CompetingActor,
    fill_facts,
    financial_request,
    inputs,
)
from .test_oma_bar1m_public_close import C2, C3, endpoint


class CancelFirst(CompetingActor):
    def __init__(self, decision):
        super().__init__()
        self.decision = decision
        self.sent = False

    def on_order_event(self, context):
        super().on_order_event(context)
        if context.received_at == self.decision and not self.sent:
            context.submit(
                OrderExecutionCommand(command_id=40, action="cancel", order_id=30)
            )
            self.sent = True


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize(
    "offset,latency", [(-2, 0), (-1, 0), (0, 0), (1, 0), (-1, 1), (-2, 2)]
)
def test_partial_remainder_at_seal(feedback, offset, latency):
    at = C4 + offset
    request = financial_request()
    financial = request.financial
    orders = financial.order_bundle
    orders = replace(
        orders,
        decision_times=tuple(sorted((*orders.decision_times, at))),
        profile=replace(orders.profile, cancel_latency_ns=latency),
    )
    request = replace(request, financial=replace(financial, order_bundle=orders))
    market = inputs()
    actor = CancelFirst(at)
    result = endpoint().simulate(
        financial_request=request,
        market_inputs=market,
        strategy=actor,
        feedback_policy=feedback,
    )
    # The sealed callback cannot rewind a private close already processed.
    # A previously dispatched command arriving at the close keeps its priority.
    early = offset < 0 or (offset == 0 and feedback == "SEQUENTIAL_FEEDBACK")
    expected = [(30, 3, C3)]
    if not early:
        expected.append((30, 1, C4))
    expected.append((31, 4 if early else 3, C4))
    assert fill_facts(result) == [
        (order, t, t, t + 20, 101, n) for order, n, t in expected
    ]
    (ack,) = [
        r for r in reports(result) if r["order_id"] == 30 and r["report_kind"] in (2, 7)
    ]
    assert ack["economic_at"] == at + latency
    assert ack["report_kind"] == (7 if early else 2)
    if not early:
        assert ack["reason"] == "ORDER_NOT_WORKING"
    reserved = 0 if early else 101
    assert balances(result)[0, 0][:2] == (20000 - 7 * 101 - reserved, reserved)
    assert balances(result)[0, 1][:2] == (7, 0)
    assert result.nav == 19993
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    prefix = CancelFirst(at)
    with Bar1MCloseStreamV1(prepared, horizon=C2 + 20) as stream:
        stream.drain(prefix)
        stream.append(C3 + 19, expected_generation=0)
        stream.drain(prefix)
        assert not prefix.sent
        cp = stream.checkpoint(caller_schema=CALLER, caller_state=actor_bytes(prefix))
    detached = Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, detached, expected_sha256=cp.fingerprint, caller_schema=CALLER
    )
    with cold:
        resumed = CancelFirst(at)
        prev = resume_actor(state)
        resumed.trace, resumed.submitted = prev.trace, prev.submitted
        cold.append(END, expected_generation=1)
        cold.drain(resumed)
        assert facts(cold.result(finalize=True)) == facts(result)
        assert resumed.trace == actor.trace


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("delta", [-1, 0, 1, 19, 20, 21])
@pytest.mark.parametrize("cut", [-2, 0, 19])
def test_cancel_in_transit_across_checkpoint(feedback, delta, cut):
    import json

    at = C4 - 3
    req = financial_request()
    book = req.financial.order_bundle
    book = replace(book, decision_times=tuple(sorted((*book.decision_times, at))),
                   profile=replace(book.profile, cancel_latency_ns=3 + delta))
    req = replace(req, financial=replace(req.financial, order_bundle=book))
    market = inputs()
    actor = CancelFirst(at)
    result = endpoint().simulate(financial_request=req, market_inputs=market, strategy=actor, feedback_policy=feedback)
    early = delta <= 0
    expected = [(30, C3, 3)] + ([] if early else [(30, C4, 1)]) + [(31, C4, 4 if early else 3)]
    assert fill_facts(result) == [(o,t,t,t+20,101,n) for o,t,n in expected]
    ack, = [r for r in reports(result) if r["order_id"] == 30 and r["report_kind"] in (2,7)]
    assert (ack["economic_at"], ack["report_kind"]) == (C4 + delta, 7)
    # Cancel was submitted while the order was still live. If overtaken,
    # the acknowledgement has no remaining inventory to release.
    assert (ack["filled_count"], ack["terminal_unfilled_count"]) == ((3, 1) if early else (4, 0))
    # Before seal the action has its own 1 ns feedback latency. At or
    # after seal, the minute publication barrier also applies.
    due = delta + 1 if delta < 0 else max(20, delta + 1)
    assert ack["received_at"] == C4 + due
    held = 0 if early else 101
    assert balances(result)[0,0][:2] == (19293 - held, held)
    assert balances(result)[0,1][:2] == (7,0)
    assert result.nav == 19993
    prep = prepare_bar1m_close(req, market, feedback_policy=feedback)
    prefix = CancelFirst(at)
    with Bar1MCloseStreamV1(prep, horizon=C4 + cut) as stream:
        stream.drain(prefix)
        assert prefix.sent
        saved = dict(json.loads(actor_bytes(prefix)), sent=prefix.sent)
        cp = stream.checkpoint(caller_schema=CALLER, caller_state=json.dumps(saved).encode())
    detached = Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    cold, state = Bar1MCloseStreamV1.restore(prep, detached, expected_sha256=cp.fingerprint, caller_schema=CALLER)
    with cold:
        resumed = CancelFirst(at)
        prev = resume_actor(state)
        resumed.trace, resumed.submitted, resumed.sent = prev.trace, prev.submitted, json.loads(state)["sent"]
        cold.append(END, expected_generation=0)
        cold.drain(resumed)
        assert facts(cold.result(finalize=True)) == facts(result)
        assert resumed.trace == actor.trace
