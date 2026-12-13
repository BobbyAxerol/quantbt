"""The maintenance IOC and a delayed GTC edit compete at the same cursor."""
from dataclasses import replace

import pytest

from . import test_oma_bar1m_active_maintenance as m
from .test_oma_bar1m_lifecycle import amend


def scenario(action, offset):
    req = m.active_request()
    body = req.financial
    b = body.order_bundle
    latency = m.MANDATE_AT - m.CANCEL_AT + offset
    profile = replace(b.profile, cancel_latency_ns=latency, amend_latency_ns=latency)

    class Actor(m.RiskActor):
        def on_order_event(self, context):
            if context.received_at == m.ORDINARY_AT:
                context.submit(m.place(m.ORDINARY, 0, price=59, lots=1).command)
            elif context.received_at == m.CANCEL_AT and action == "amend":
                context.submit(replace(amend(price=58), order_id=m.ORDINARY, command_id=m.CANCEL))
            else:
                super().on_order_event(context)

    return replace(req, financial=replace(body, order_bundle=replace(b, profile=profile))), Actor


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("action", ["amend", "cancel"])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("depth", [0, 4])
@pytest.mark.parametrize("cut", [m.C3 - 1, m.PRE_RECEIPT])
def test_maintenance_and_gtc_edit(feedback, action, offset, depth, cut):
    req, actor_type = scenario(action, offset)
    inputs = m.maintenance_inputs(depth=depth)
    actor = actor_type()
    out = m.endpoint().simulate(financial_request=req, market_inputs=inputs, strategy=actor, feedback_policy=feedback)
    m.assert_literal_reduction(out, actor, feedback, depth=depth)
    ordinary = [r for r in m.reports(out) if r["order_id"] == m.ORDINARY]
    reply, = [r for r in ordinary if r["command_id"] == m.CANCEL]
    forced = [r for r in ordinary if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    assert len(forced) == int(action == "amend" or offset > 0)
    assert reply["report_kind"] == (7 if action == "cancel" else 2)
    assert reply["revision_id"] == 1
    assert m._clock(reply) == (m.C3, m.C3, m.RECEIPT)
    if forced:
        assert forced[0]["terminal_unfilled_count"] == 1
        assert (reply["report_id"] > forced[0]["report_id"]) == (offset > 0)
    if offset > 0:
        assert reply["working_count"] == 0
        assert reply["terminal_unfilled_count"] == 1
        if action == "amend":
            assert reply["reason"] == "ORDER_ALREADY_TERMINAL"
        if depth:
            assert forced[0]["report_id"] < m.fills(out)[-1]["report_id"] < reply["report_id"]
    prepared = m.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    warm_actor = actor_type()
    with m.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(warm_actor)
        assert not warm_actor.fill_views
        cp = warm.checkpoint(caller_schema=m.CALLER, caller_state=warm_actor.caller())
    packet = m.Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    cold, caller = m.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=m.CALLER,
    )
    with cold:
        restored = actor_type.restore(caller)
        cold.append(m.END, expected_generation=0)
        cold.drain(restored)
        result = cold.result(finalize=True)
        assert m.facts(result) == m.facts(out)
        assert m.reports(result) == m.reports(out)
        assert restored.caller() == actor.caller()
