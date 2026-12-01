"""Native known-position publication on one fixed economic fill tape."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from tests.orders_q12108.test_public_financial_orders import endpoint

from .test_modeled_immediate_match_frontier import _command, _fills, _quote
from .test_oma_ordinary_margin import gross

SEQUENTIAL = "SEQUENTIAL_FEEDBACK"
SEALED = "SEALED_BATCH_FEEDBACK"
CALLER_SCHEMA = "oma.feedback-test.v1"
CALLER_STATE = b"fixed-fill-tape"


def recorded_tape(*, receives=(18, 18, 18), horizon=25):
    fills = ((10, 1, 5, 10), (20, 6, 10, -4), (30, 11, 15, -6))
    commands = tuple(_command(order_id, submit_at, 0, 1 if lots > 0 else -1,
                              abs(lots), 100, reduce_only=lots < 0)
                     for order_id, submit_at, _, lots in fills if submit_at <= horizon)
    reports = []
    for (order_id, _, fill_at, lots), received_at in zip(fills, receives, strict=True):
        if fill_at > horizon:
            continue
        operation = FinancialOperation(1_000 + order_id, 2_000 + order_id, "position_fill",
                                       (0, 0, lots), fill_at, fill_at, price="100",
                                       correlation_id=order_id, definition_revision=1)
        reports.append(OrderExecutionRecordedReport(event_id=3_000 + order_id,
            source_id=4_000 + order_id, source_sequence=0, economic_at=fill_at,
            available_at=fill_at, received_at=received_at, order_id=order_id,
            order_revision_id=1, report_id=5_000 + order_id, mode="incremental",
            quantity_lots=abs(lots), fill_id=5_000 + order_id, price_ticks=100, operation=operation))
    request = gross(commands, horizon=horizon).financial
    orders = replace(request.order_bundle, recorded_reports=tuple(reports), risk_observation_plan=None)
    return FinancialExecutionRequestV1(financial=replace(request, order_bundle=orders))


class ReceivedFills:
    def __init__(self):
        self.seen = set()
        self.snapshots = []
        self.visits = []

    def on_order_event(self, context):
        self.visits.append(context.received_at)
        ids = context.observations.received_report_ids.reshape(-1, 6)
        codes = context.observations.received_report_codes.reshape(-1, 2)
        new_fills = []
        for record, code in zip(ids, codes, strict=True):
            report_id, order_id = map(int, record[:2])
            if int(code[0]) == 3 and report_id not in self.seen:
                self.seen.add(report_id)
                new_fills.append(order_id)
        if new_fills:
            self.snapshots.append((context.received_at, tuple(new_fills), context.known_position_count(0, 0)))


@pytest.mark.parametrize("policy,expected,visits", [
    (None, [(18, (10, 20, 30), 0)], 3),
    (SEQUENTIAL, [(18, (10,), 10), (18, (20,), 6), (18, (30,), 0)], 3),
    (SEALED, [(18, (10, 20, 30), 0)], 1),
])
def test_same_publication_clock_selects_delivery_without_changing_economic_tape(policy, expected, visits):
    strategy = ReceivedFills()
    result = endpoint().simulate(financial_request=recorded_tape(), strategy=strategy, feedback_policy=policy)
    rows = result.financial_audit_page("account.position_postings", 0)["rows"]
    assert [(row["before_lots"], row["after_lots"]) for row in rows] == [(0, 10), (10, 6), (6, 0)]
    assert result.native.order_execution.original_fill_count == 3
    assert strategy.snapshots == expected
    assert strategy.visits.count(18) == visits
    assert result.metadata.get("financial_feedback_delivery_v1") == policy


def test_sealed_publication_keeps_the_next_receive_clock_inside_the_inbox():
    strategy = ReceivedFills()
    endpoint().simulate(financial_request=recorded_tape(receives=(18, 18, 19)), strategy=strategy,
                        feedback_policy=SEALED)
    assert strategy.snapshots == [(18, (10, 20), 6), (19, (30,), 0)]


@pytest.mark.parametrize("policy", (SEQUENTIAL, SEALED))
@pytest.mark.parametrize("later_quote", (False, True))
def test_feedback_command_cannot_fill_from_the_already_dispatched_market_phase(policy, later_quote):
    class ReduceAfterEntry(ReceivedFills):
        def on_order_event(self, context):
            super().on_order_event(context)
            if self.snapshots == [(8, (10,), 1)] and self.visits.count(8) == 1:
                order = _command(20, 8, 0, -1, 1, 104, reduce_only=True).command
                assert context.submit(order) is None
                assert context.known_position_count(0, 0) == 1

    commands = (_command(10, 1, 0, 1, 1, 100),)
    quotes = (_quote(1, 5, 1, 1, 100), _quote(2, 8, -1, 1, 105))
    if later_quote:
        quotes += (_quote(3, 11, -1, 1, 104),)
    strategy = ReduceAfterEntry()
    result = endpoint().simulate(financial_request=gross(commands, quotes), strategy=strategy,
                                 feedback_policy=policy)
    expected = [(10, 0, 5, 1, "100")]
    if later_quote:
        expected.append((20, 0, 11, -1, "104"))
    assert _fills(result) == expected
    assert strategy.snapshots[0] == (8, (10,), 1)


def test_sealed_publication_checkpoint_keeps_pending_reports_and_binds_policy():
    root = recorded_tape(horizon=16)
    full = recorded_tape()
    config = dict(execution_source="recorded_reports", feedback_policy=SEALED)
    probe = ReceivedFills()
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        while (view := owner.advance_orders()) is not None:
            probe.on_order_event(FinancialOrderContext(view, 8))
            owner.submit_orders(())
        assert probe.snapshots == []
        before = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_STATE)

    before_seal = dict(expected_sha256=sha256(before).hexdigest(), caller_schema=CALLER_SCHEMA)
    with pytest.raises(ValueError, match="restored driver/root provenance"):
        NativeFinancialStreamSessionV2.restore(root, before, **before_seal,
            execution_source="recorded_reports", feedback_policy=SEQUENTIAL)
    owner, caller = NativeFinancialStreamSessionV2.restore(root, before, **before_seal, **config)
    with owner:
        assert caller == CALLER_STATE
        owner.append(full, expected_generation=0)
        view = owner.advance_orders()
        probe.on_order_event(FinancialOrderContext(view, 8))
        assert probe.snapshots == [(18, (10, 20, 30), 0)]
        assert probe.visits.count(18) == 1
        pending = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_STATE)

    owner, caller = NativeFinancialStreamSessionV2.restore(root, pending,
        expected_sha256=sha256(pending).hexdigest(), caller_schema=CALLER_SCHEMA, **config)
    with owner:
        assert caller == CALLER_STATE
        assert owner.pending_decision().event_id == view.event_id
        owner.submit_orders(())
        assert owner.advance_orders() is None
        result = owner.result(finalize=True)
        assert result.native.order_execution.original_fill_count == 3
        assert result.metadata["financial_feedback_delivery_v1"] == SEALED


def test_explicit_feedback_requires_the_strategy_route_and_a_named_policy():
    with pytest.raises(ValueError, match="requires isolated native-currency strategy callbacks"):
        endpoint(mode="orders").simulate(financial_request=recorded_tape(), feedback_policy=SEALED)
    with pytest.raises(ValueError, match="feedback_policy must be"):
        endpoint().simulate(financial_request=recorded_tape(), strategy=ReceivedFills(), feedback_policy="auto")
