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
