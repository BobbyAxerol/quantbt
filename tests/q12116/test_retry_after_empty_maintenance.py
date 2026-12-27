"""A maintenance IOC without an executable quote cannot borrow a later quote."""

from dataclasses import replace

import pytest

from . import test_oma_bar1m_active_maintenance as m
from .test_protection_maintenance_race import scenario


def empty_first(minute, depth=2, mark="65"):
    inputs = m.maintenance_inputs(depth=0, future_mark=mark)
    repeated = m.repeated_inputs(
        minute_offset=minute, depth=depth, future_mark=mark
    ).active_maintenance
    after = replace(
        inputs.active_maintenance,
        additional_checks=repeated.additional_checks,
        executable_quotes=repeated.executable_quotes[1:],
    )
    assert len(after.executable_quotes) == int(depth > 0)
    if depth:
        (quote,) = after.executable_quotes
        (retry,) = after.additional_checks
        assert quote.event.event_id not in after.maintenance.causes
        assert quote.event.event_id in retry.causes
        assert (
            after.maintenance.economic_at < quote.event.economic_at < retry.economic_at
        )
    return replace(inputs, active_maintenance=after)


def check(result, actor, feedback, minute, depth=2, recovered=False):
    messages = m.reports(result)
    (empty,) = [
        r
        for r in messages
        if r["order_id"] == m.REDUCTION and r["reason"] == "NO_TRADABLE_REMAINDER"
    ]
    assert (empty["filled_count"], empty["terminal_unfilled_count"]) == (0, 10)
    assert m._clock(empty) == (m.C3, m.C3, m.RECEIPT)
    retry = [r for r in messages if r["order_id"] == m.RETRY]
    if recovered:
        assert not retry
    else:
        (terminal,) = [r for r in retry if r["reason"] is not None]
        assert terminal["reason"] == (
            "IMMEDIATE_REMAINDER_CANCELED" if depth else "NO_TRADABLE_REMAINDER"
        )
        assert (terminal["filled_count"], terminal["terminal_unfilled_count"]) == (
            depth,
            10 - depth,
        )
        assert terminal["report_id"] > empty["report_id"]
    traded = 0 if recovered else depth
    realized = traded * (67 - 100)
    cash = 300 + realized - 2 * (1 + int(traded > 0))
    (position,) = m._rows(result, "account.terminal_positions")
    (wallet,) = [
        r for r in m._rows(result, "account.terminal_balances") if r["currency"] == 1
    ]
    assert (position["lots"], position["realized_native_count"]) == (
        10 - traded,
        realized,
    )
    assert (wallet["available"], wallet["reserved"]) == (cash, 0)
    assert [r["count"] for r in m._rows(result, "account.fees")] == [2] * (
        1 + int(traded > 0)
    )
    material = m.fills(result)
    expected = [(m.ENTRY, 100, 10)]
    if traded:
        expected.append((m.RETRY, 67, traded))
    assert [
        (r["order_id"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in material
    ] == expected
    ids = [r["report_id"] for r in material]
    expected_views = [[m.RECEIPT, 10, 298, ids[:1]]]
    if traded:
        close = m.C3 + minute * m.MINUTE
        received = m.RECEIPT + minute * m.MINUTE
        assert m._clock(material[-1]) == (close, close, received)
        if minute == 0 and feedback == "SEALED_BATCH_FEEDBACK":
            expected_views = [[received, 10 - traded, cash, ids]]
        else:
            expected_views.append([received, 10 - traded, cash, ids[1:]])
    assert actor.fill_views == expected_views


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("action", ["amend", "cancel"])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("minute", [0, 1])
def test_gtc_command_cannot_revive_or_duplicate_an_empty_ioc(
    feedback, action, offset, minute
):
    request, actor_type = scenario(action, offset)
    actor = actor_type()
    out = m.endpoint().simulate(
        financial_request=request,
        market_inputs=empty_first(minute),
        strategy=actor,
        feedback_policy=feedback,
    )
    check(out, actor, feedback, minute)
    edits = [r for r in m.reports(out) if r["order_id"] == m.ORDINARY]
    (reply,) = [r for r in edits if r["command_id"] == m.CANCEL]
    forced = [r for r in edits if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    assert len(forced) == int(action == "amend" or offset > 0)
    if forced:
        assert (reply["report_id"] > forced[0]["report_id"]) == (offset > 0)
    if action == "amend" and offset > 0:
        assert reply["reason"] == "ORDER_ALREADY_TERMINAL"


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth,mark", [(0, "65"), (2, "95")])
def test_retry_requires_both_quote_and_breach(feedback, depth, mark):
    request, actor_type = scenario("cancel", 0)
    actor = actor_type()
    out = m.endpoint().simulate(
        financial_request=request,
        market_inputs=empty_first(1, depth, mark),
        strategy=actor,
        feedback_policy=feedback,
    )
    check(out, actor, feedback, 1, depth, recovered=mark == "95")


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("before_execution", [True, False])
def test_retry_checkpoint_on_either_side_of_second_execution(
    feedback, before_execution
):
    request, actor_type = scenario("amend", 1)
    inputs = empty_first(1)
    cutoff = (m.QUOTE_AT + 3 if before_execution else m.PRE_RECEIPT) + m.MINUTE
    prepared = m.prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    actor = actor_type()
    with m.Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(actor)
        assert len(m.fills(warm.result())) == (1 if before_execution else 2)
        assert len(actor.fill_views) == 1 and actor.fill_views[0][:3] == [
            m.RECEIPT,
            10,
            298,
        ]
        cp = warm.checkpoint(caller_schema=m.CALLER, caller_state=actor.caller())
        warm.append(m.END, expected_generation=0)
        warm.drain(actor)
        expected = warm.result(finalize=True)
        check(expected, actor, feedback, 1)
    packet = m.Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    cold, caller = m.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=m.CALLER
    )
    with cold:
        restored = actor_type.restore(caller)
        cold.append(m.END, expected_generation=0)
        cold.drain(restored)
        result = cold.result(finalize=True)
        check(result, restored, feedback, 1)
        assert m.facts(result) == m.facts(expected)
        assert m.reports(result) == m.reports(expected)
        assert actor.caller() == restored.caller()
