"""Declared market status, received outcomes, and retained order resources."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_business import OrderBusinessResponse, OrderBusinessResponsePlan
from quantbt.core.order_execution import OrderExecutionFee
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run

from .test_physical_action_durable_receipts import _advance
from .test_physical_action_partial_cancel import _order_state


def halted_request(horizon=13, *, halt_received=8):
    events = (
        book_event(1, 1, levels=((1, 100, 1), (-1, 101, 3))),
        book_event(2, 4, kind="market_halt", previous=1, received=halt_received),
        book_event(3, 6, kind="trade", trade_id=90, aggressor_side=-1,
                   price_ticks=100, lots=12, previous=2),
        book_event(4, 9, levels=((-1, 101, 3),), previous=3),
        book_event(5, 10, levels=((-1, 102, 2),), epoch=2, reset=True),
    )
    commands = (
        place(10, 2, price=100, lots=2, tif="gtd", expires_at=7),
        place(20, 5, price=101, lots=2, tif="ioc"),
        place(30, 9, price=101, lots=2, tif="fok"),
        place(40, 11, price=102, lots=2, tif="fok"),
    )
    return replace(request(
        [event for event in events if event.available_at <= horizon],
        [command for command in commands if command.available_at <= horizon],
    ), as_of=horizon)


def assert_halt_outcomes(result):
    assert fills(result) == [(40, 102, 2)]
    assert balances(result)[(0, 0)][:2] == (19796, 0)
    assert balances(result)[(0, 1)][:2] == (2, 0)
    assert [(row["order_id"], row["reason"], row["economic_at"])
            for row in reports(result) if row["reason"] in ("ORDER_MARKET_HALTED", "GTD_EXPIRED")] == [
        (20, "ORDER_MARKET_HALTED", 5),
        (10, "GTD_EXPIRED", 7),
        (30, "ORDER_MARKET_HALTED", 9),
    ]


def test_halt_blocks_new_orders_and_stale_market_without_releasing_existing_hold():
    result = run(halted_request(6))
    assert _order_state(result, 10)[:2] == (0, 2)
    assert balances(result)[(0, 0)][:2] == (19800, 200)
    assert fills(result) == []
    assert_halt_outcomes(run(halted_request()))


def test_synthetic_halt_survives_cold_restore_until_explicit_new_epoch():
    root = FinancialExecutionRequestV1(financial=audited(
        replace(halted_request(6), carry_bundle=CarryBundle(()))))
    suffix = FinancialExecutionRequestV1(financial=audited(
        replace(halted_request(), carry_bundle=CarryBundle(()))))
    schema = "oma.market-state.test.v1"
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        checkpoint = owner.checkpoint(caller_schema=schema, caller_state=b"halted")
    restored, caller = NativeFinancialStreamSessionV2.restore(
        root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=schema)
    with restored:
        assert caller == b"halted"
        restored.append(suffix, expected_generation=0)
        _advance(restored)
        assert_halt_outcomes(restored.result(finalize=True))


def test_halt_received_after_reopen_cannot_roll_back_the_client_book_epoch():
    class Strategy:
        def __init__(self):
            self.levels = {}

        def on_order_event(self, context):
            values = context.observations.known_liquidity_values.reshape(-1, 3).tolist()
            self.levels[context.received_at] = {tuple(row) for row in values}

    strategy = Strategy()
    value = halted_request(halt_received=12)
    value = replace(value, order_bundle=replace(value.order_bundle, decision_times=(2, 5, 11, 13)))
    assert_halt_outcomes(run(value, strategy))
    assert strategy.levels[2] == strategy.levels[5] == {(100, 1, 1), (101, 3, 1)}
    assert strategy.levels[11] == strategy.levels[13] == {(102, 2, 10)}


def test_modeled_halt_cannot_be_declared_as_observed_depth():
    liquidity = halted_request().order_bundle.liquidity_bundle
    with pytest.raises(ValueError, match="market_halt requires declared synthetic depth"):
        replace(liquidity, profile=replace(liquidity.profile, fidelity="observed_l2"))


def rate_limited_request():
    rejection = OrderBusinessResponse(
        event_id=60, source_id=60, source_sequence=0, economic_at=4, effective_at=5,
        available_at=5, received_at=8, command_id=10, order_id=10, revision_id=1,
        outcome="place_rate_limited",
    )
    value = request(
        (book_event(1, 1, levels=((-1, 100, 2),)),),
        (place(10, 2, price=100, lots=2, tif="fok"), place(20, 9, price=100, lots=2, tif="fok")),
        decisions=(3, 7, 9),
    )
    return replace(value, order_bundle=replace(
        value.order_bundle, business_response_plan=OrderBusinessResponsePlan(responses=(rejection,))))


def test_declared_rate_limit_is_counted_at_effective_clock_and_delivered_only_at_receipt():
    class Strategy:
        def __init__(self):
            self.seen = []

        def on_order_event(self, context):
            ids = context.observations.received_report_ids.reshape(-1, 6)
            codes = context.observations.received_report_codes.reshape(-1, 2)
            rejected = any(int(ids_row[1]) == 10 and int(codes_row[0]) == 2
                           for ids_row, codes_row in zip(ids, codes, strict=True))
            self.seen.append((context.received_at, rejected))

    strategy = Strategy()
    result = run(rate_limited_request(), strategy)
    assert (3, False) in strategy.seen and (7, False) in strategy.seen
    assert next(at for at, rejected in strategy.seen if rejected) == 8
    trace = [row for row in reports(result) if row["order_id"] == 10]
    assert [(row["report_kind"], row["reason"], row["economic_at"],
             row["available_at"], row["received_at"]) for row in trace] == [
        (2, "DECLARED_MODELED_PLACE_RATE_LIMITED", 5, 5, 8),
    ]
    assert fills(result) == [(20, 100, 2)]
    assert balances(result)[(0, 0)][:2] == (19800, 0)


def test_rejected_amend_after_partial_keeps_working_revision_queue_and_cash():
    first = book_event(2, 3, kind="trade", trade_id=90, aggressor_side=-1,
                       price_ticks=100, lots=3, previous=1)
    next_print = book_event(3, 6, kind="trade", trade_id=91, aggressor_side=-1,
                            price_ticks=100, lots=2, previous=2)
    snapshot = book_event(1, 1, levels=((1, 100, 1), (-1, 101, 3)))
    entry = place(10, 2, price=100, lots=4, post_only=True)
    rejected_amend = place(20, 4, action="amend", order_id=10, revision_id=2,
                           demand_unit="lots", demand_count=4, price_ticks=101)
    value = request((snapshot, first), (entry, rejected_amend))
    instrument, = value.order_bundle.instruments
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1)
    bundle = replace(value.order_bundle, instruments=(replace(instrument, maker_fees=(fee,)),))
    prefix = run(replace(value, as_of=5, order_bundle=bundle))
    control = run(replace(value, as_of=5, order_bundle=replace(bundle, scheduled_commands=(entry,))))
    assert fills(prefix) == [(10, 100, 2)]
    revision, = orders(prefix)
    assert (revision["revision_id"], revision["price_ticks"]) == (1, 100)
    assert _order_state(prefix, 10)[:2] == (2, 2)
    assert balances(prefix) == balances(control)
    assert [(row["reason"], row["economic_at"]) for row in reports(prefix)
            if row["command_id"] == 20 and row["report_kind"] == 2] == [("POST_ONLY_WOULD_TAKE", 4)]

    with_suffix = replace(bundle, liquidity_bundle=replace(
        bundle.liquidity_bundle, events=(snapshot, first, next_print)))
    final = run(replace(value, order_bundle=with_suffix))
    assert fills(final) == [(10, 100, 2), (10, 100, 2)]
    assert [row["economic_at"] for row in reports(final) if row["report_kind"] == 3] == [3, 6]
    assert final.native.order_execution.report_fee_counts.tolist() == [1, 1]
    assert balances(final)[(0, 0)][:2] == (19598, 0)
