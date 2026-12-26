"""A4 (P0-AG-NEXT): Positive latency 1 and 2 ns for cancel and amend arriving at C4+1 after full fill.

Verifies on BOTH SEQUENTIAL_FEEDBACK and SEALED_BATCH_FEEDBACK:
- Order 30 fills all 4 lots (3 @ C3, 1 @ C4); order 31 fills 3 @ C4 (1 working).
- Late cancel/amend dispatched at C4 (latency=1) or C4-1 (latency=2) arrives at C4+1 (after full fill).
- Exact report_kind, reason, economic_at=C4+1, received_at=C4+20, ZERO phantom release
  (cash=(19192, 101), base=7, nav=19993.0).
- Warm-vs-cold checkpoint/restore parity at C3+19.
"""

from dataclasses import replace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.q12116.test_oma_bar1m_close_stream import CALLER, actor_bytes, facts, resume_actor
from tests.q12116.test_oma_bar1m_multi_close import (
    C4,
    END,
    CompetingActor,
    fill_facts,
    financial_request,
    inputs,
)
from tests.q12116.test_oma_bar1m_public_close import C2, C3, endpoint


class LateActionActor(CompetingActor):
    def __init__(self, decision_at, action):
        super().__init__()
        self.decision_at = decision_at
        self.action = action
        self.sent = False

    def on_order_event(self, context):
        super().on_order_event(context)
        if context.received_at == self.decision_at and not self.sent:
            if self.action == "cancel":
                cmd = OrderExecutionCommand(command_id=40, action="cancel", order_id=30)
            else:
                cmd = OrderExecutionCommand(
                    command_id=40,
                    action="amend",
                    order_id=30,
                    revision_id=2,
                    price_ticks=101,
                    demand_unit="lots",
                    demand_count=5,
                )
            context.submit(cmd)
            self.sent = True


def _resume_late_actor(caller, decision_at, action):
    prev = resume_actor(caller)
    actor = LateActionActor(decision_at, action)
    actor.trace, actor.submitted = prev.trace, prev.submitted
    return actor


def _make_req(decision_at, action, latency):
    base = financial_request()
    fin = base.financial
    orders = fin.order_bundle
    prof_kw = {"cancel_latency_ns": latency} if action == "cancel" else {"amend_latency_ns": latency}
    orders = replace(
        orders,
        decision_times=tuple(sorted(set(orders.decision_times) | {decision_at})),
        profile=replace(orders.profile, **prof_kw),
    )
    return replace(base, financial=replace(fin, order_bundle=orders))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("action", ["cancel", "amend"])
@pytest.mark.parametrize("latency", [1, 2])
def test_a4_late_cancel_or_amend_arriving_c4_plus_1_no_phantom_release(feedback, action, latency):
    decision_at = C4 + 1 - latency  # Arrives at exchange strictly at C4+1 (after full fill at C4)
    request = _make_req(decision_at, action, latency)
    market = inputs()
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)

    whole_actor = LateActionActor(decision_at, action)
    whole = endpoint().simulate(
        financial_request=request, market_inputs=market, strategy=whole_actor, feedback_policy=feedback
    )
    # Order 30 filled 3 @ C3 + 1 @ C4 = 4 (full). Order 31 filled 3 @ C4 (1 working).
    assert fill_facts(whole) == [
        (30, C3, C3, C3 + 20, 101, 3),
        (30, C4, C4, C4 + 20, 101, 1),
        (31, C4, C4, C4 + 20, 101, 3),
    ]
    # Zero phantom release: cash available=19192, reserved=101 (for order 31's 1 lot), base=7, nav=19993.
    assert balances(whole) == {
        (0, 0): (19_192, 101, 0, 0, 0, 0, 0),
        (0, 1): (7, 0, 0, 0, 0, 0, 0),
    }
    assert whole.nav == 19_993
    late_reps = [r for r in reports(whole) if r["command_id"] == 40]
    assert len(late_reps) == 1, f"expected 1 command 40 report, got {late_reps}"
    rep = late_reps[0]
    assert rep["economic_at"] == C4 + 1
    assert rep["received_at"] == C4 + 20
    # Dispatch after seal has no working target. An in-flight cancel on a
    # terminal order is idempotent. It does not unwind its completed fills.
    if latency == 1 and feedback == "SEALED_BATCH_FEEDBACK":
        expected = (2, "ORDER_NOT_WORKING")
    elif action == "cancel":
        expected = (7, None)
    else:
        expected = (2, "ORDER_ALREADY_TERMINAL")
    assert (rep["report_kind"], rep["reason"]) == expected
    assert rep["fill_delta_lots"] == 0

    # Verify checkpoint/restore parity strictly before C4 at C3+19.
    warm_actor = LateActionActor(decision_at, action)
    with Bar1MCloseStreamV1(prepared, horizon=C2 + 20) as warm:
        warm.drain(warm_actor)
        warm.append(C3 + 19, expected_generation=0)
        warm.drain(warm_actor)
        caller = actor_bytes(warm_actor)
        ckpt = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
        state = warm.state()
        warm.append(END, expected_generation=1)
        warm.drain(warm_actor)
        assert facts(warm.result(finalize=True)) == facts(whole)

    detached = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, restored = Bar1MCloseStreamV1.restore(
        prepared, detached, expected_sha256=ckpt.fingerprint, caller_schema=CALLER
    )
    with cold:
        assert restored == caller and cold.state() == state
        cold_actor = _resume_late_actor(restored, decision_at, action)
        cold.append(END, expected_generation=1)
        cold.drain(cold_actor)
        assert facts(cold.result(finalize=True)) == facts(whole)
        assert balances(cold.result(finalize=True)) == balances(whole)
        assert cold_actor.trace == whole_actor.trace
