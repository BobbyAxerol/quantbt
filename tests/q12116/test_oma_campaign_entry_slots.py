"""Actual native admission, receipts and money for the campaign slot policy."""
from dataclasses import fields, replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    CAMPAIGN_ENTRY_SLOTS_CAPABILITY,
    CampaignEntryOrderBundleV1,
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import orders as native_orders, reports

from .test_modeled_immediate_match_frontier import _command, _fills, _quote
from .test_native_maintenance_price_grid import _simulate
from .test_oma_ordinary_margin import gross
from .test_physical_action_durable_receipts import _advance
from .test_physical_action_partial_cancel import _order_state


def place(identity, at, campaign, lots=10, price=100, *, reduce_only=False):
    row = _command(identity, at, 0, -1 if reduce_only else 1, lots, price, reduce_only=reduce_only)
    return replace(row, command=replace(row.command, task_id=campaign))


def cancel(identity, target, at):
    return OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(action="cancel", command_id=identity, order_id=target),
        event_id=10000 + identity, source_id=20000 + identity, source_sequence=0,
        economic_at=at, available_at=at, received_at=at,
    )


def tape(commands, quotes=(), *, maximum=None, horizon=25, **latency):
    data = gross(tuple(row for row in commands if row.available_at <= horizon),
                 tuple(row for row in quotes if row.available_at <= horizon), horizon=horizon).financial
    bundle = replace(data.order_bundle, profile=replace(data.order_bundle.profile, **latency))
    if maximum is not None:
        kwargs = {field.name: getattr(bundle, field.name) for field in fields(bundle) if field.init}
        bundle = CampaignEntryOrderBundleV1(maximum_entry_slots=maximum, entry_side=1, **kwargs)
    return FinancialExecutionRequestV1(financial=replace(data, order_bundle=bundle))


def denials(result, reason="CAMPAIGN_SLOT_LIMIT"):
    return [row["order_id"] for row in reports(result) if row["reason"] == reason]


def test_two_slot_policy_keeps_third_of_fifteen_campaigns_out_of_actual_admission():
    commands = [place(i, 2, i) for i in range(1, 16)]
    quotes = [_quote(100, 6, 1, 30, 100)]
    capped = tape(commands, quotes, maximum=2)
    assert CAMPAIGN_ENTRY_SLOTS_CAPABILITY in capped.handshake.required_capabilities
    result = _simulate(capped)
    assert [row[0] for row in _fills(result)] == [1, 2]
    assert sum(row[3] for row in _fills(result)) == 20
    assert {row["order_id"] for row in native_orders(result)} == {1, 2}
    assert set(denials(result)) == set(range(3, 16))

    uncontrolled = _simulate(tape(commands, quotes))
    assert [row[0] for row in _fills(uncontrolled)] == [1, 2, 3]
    assert sum(row[3] for row in _fills(uncontrolled)) == 30


def test_one_callback_batch_reserves_two_slots_before_scheduling_the_third():
    root = tape((), (_quote(100, 6, 1, 30, 100),), maximum=2)
    value = root.financial
    root = FinancialExecutionRequestV1(financial=replace(
        value, order_bundle=replace(value.order_bundle, decision_times=(2,))))
    proposed = tuple(place(i, 2, i).command for i in range(1, 4))

    class Strategy:
        def __init__(self):
            self.sent = False

        def on_order_event(self, context):
            if not self.sent and context.received_at == 2:
                self.sent = True
                return proposed
            return None

    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", backend="rust", profile="audit",
                                           accounting_backend="native_currency_v1")
    result = endpoint.simulate(financial_request=root, strategy=Strategy())
    assert [row[0] for row in _fills(result)] == [1, 2]
    assert denials(result) == [3]
    assert {row["order_id"] for row in native_orders(result)} == {1, 2}


def test_filled_and_working_children_are_one_campaign_during_competing_signals():
    commands = [
        place(10, 1, 101, lots=25), place(20, 1, 202, price=90),
        place(11, 9, 101, lots=5), place(30, 9, 303, lots=5),
    ]
    result = _simulate(tape(commands, (_quote(100, 5, 1, 10, 100),), maximum=2))
    assert _order_state(result, 10)[:2] == (10, 15)
    assert _order_state(result, 20)[:2] == (0, 10)
    assert _order_state(result, 11)[:2] == (0, 5)
    assert denials(result) == [30]


def cancellation_tape(horizon=25, *, maximum=2):
    commands = [
        place(10, 1, 101), place(20, 2, 202), cancel(50, 10, 6),
        place(30, 7, 303), place(31, 10, 303), place(32, 13, 303),
    ]
    return tape(commands, maximum=maximum, horizon=horizon,
                cancel_latency_ns=3, feedback_latency_ns=3)


def assert_cancel_frontiers(result):
    cancellation, = [row for row in reports(result) if row["order_id"] == 10 and row["report_kind"] == 7]
    assert (cancellation["economic_at"], cancellation["received_at"]) == (9, 12)
    assert denials(result) == [30, 31]
    assert _order_state(result, 10)[:2] == (0, 0)
    assert _order_state(result, 20)[:2] == (0, 10)
    assert _order_state(result, 32)[:2] == (0, 10)


def test_close_of_empty_campaign_waits_for_effective_cancel_and_received_terminal():
    assert_cancel_frontiers(_simulate(cancellation_tape()))


def test_slot_policy_and_unreceived_cancel_survive_durable_restore():
    prefix = cancellation_tape(10)
    suffix = cancellation_tape()
    schema = "oma.campaign-slots.test.v1"
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        checkpoint = owner.checkpoint(caller_schema=schema, caller_state=b"slot-scope")
    restored, caller = NativeFinancialStreamSessionV2.restore(
        prefix, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=schema)
    with restored:
        assert caller == b"slot-scope"
        restored.append(suffix, expected_generation=0)
        _advance(restored)
        assert_cancel_frontiers(restored.result(finalize=True))


def test_partial_entry_keeps_slot_after_cancel_until_close_receipt():
    commands = [
        place(10, 1, 101), place(20, 2, 202, price=90), cancel(50, 10, 7),
        place(30, 11, 303), place(51, 12, 101, lots=5, price=100, reduce_only=True),
        place(31, 16, 303), place(32, 19, 303),
    ]
    quotes = [_quote(100, 4, 1, 5, 100), _quote(101, 15, -1, 5, 100)]
    result = _simulate(tape(commands, quotes, maximum=2, feedback_latency_ns=3, submit_latency_ns=0))
    assert [(row[0], row[2], row[3]) for row in _fills(result)] == [(10, 4, 5), (51, 15, -5)]
    assert denials(result) == [30, 31]
    assert _order_state(result, 32)[:2] == (0, 10)


def test_physical_reduce_only_can_displace_another_campaign_and_parent_budget_refuses_it():
    commands = [
        place(10, 1, 101), place(20, 4, 202),
        place(11, 7, 101, price=90, reduce_only=True),
        place(12, 8, 101, price=89, reduce_only=True),
    ]
    quotes = [
        _quote(100, 3, 1, 10, 100), _quote(101, 6, 1, 10, 100),
        _quote(102, 10, -1, 10, 90), _quote(103, 11, -1, 10, 89),
    ]
    legacy = _simulate(tape(commands, quotes, submit_latency_ns=0, feedback_latency_ns=0))
    assert [(row[2], row[3], row[4]) for row in _fills(legacy)] == [
        (3, 10, "100"), (6, 10, "100"), (10, -10, "90"), (11, -10, "89"),
    ]
    terminal, = legacy.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert (terminal["lots"], terminal["realized_native_count"]) == (0, -210)
    assert legacy.financial_audit_page("account.fees", 0)["rows"] == []

    bounded = _simulate(tape(commands, quotes, maximum=2, submit_latency_ns=0, feedback_latency_ns=0))
    assert denials(bounded, "CAMPAIGN_CLOSE_BUDGET") == [12]
    terminal, = bounded.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert (terminal["lots"], terminal["realized_native_count"]) == (10, -100)
    assert [(row[0], row[3]) for row in _fills(bounded)] == [(10, 10), (20, 10), (11, -10)]


def test_slot_route_refuses_unattributed_opening_inventory():
    root = tape((), maximum=2)
    occupied = replace(root.financial, opening_positions=((0, 0, 10, 100., 0),))
    with pytest.raises(ValueError, match="initially flat modeled account"):
        _simulate(FinancialExecutionRequestV1(financial=occupied))


def test_short_campaign_preserves_its_side_and_refuses_close_quantity_amendment():
    opening = place(10, 1, 101)
    closing = place(11, 6, 101, price=90, reduce_only=True)
    amend = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(action="amend", command_id=99, order_id=11, revision_id=2,
                                      demand_unit="lots", demand_count=11, price_ticks=90),
        event_id=10099, source_id=20099, source_sequence=0,
        economic_at=7, available_at=7, received_at=7,
    )
    rows = (replace(opening, command=replace(opening.command, side=-1)),
            replace(closing, command=replace(closing.command, side=1)), amend)
    market = (_quote(100, 3, -1, 10, 100), _quote(101, 9, 1, 10, 90))
    raw = tape(rows, market, maximum=1, submit_latency_ns=0, feedback_latency_ns=0).financial
    result = _simulate(FinancialExecutionRequestV1(financial=replace(
        raw, order_bundle=replace(raw.order_bundle, entry_side=-1))))
    assert denials(result, "CAMPAIGN_CLOSE_QUANTITY_AMEND") == [11]
    assert [(row[0], row[3], row[4]) for row in _fills(result)] == [(10, -10, "100"), (11, 10, "90")]
    position, = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert (position["lots"], position["realized_native_count"]) == (0, 100)
