"""Two funding periods can be observed and settled in opposite orders."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from tests.q12116.test_ag_funding_cutoff import (
    _funding_case,
    _rows,
    _run_native,
    _run_fill_replay,
)
from tests.q12116.test_physical_action_durable_receipts import _advance


def _windows(economic, available, received, *, reverse=True, anchor=True):
    # 5 lots at t100. The second execution adds 10 lots at a variable clock.
    # The first rate charges one minor per lot, the next credits two.
    req = _funding_case(available, anchor)
    book = req.order_bundle
    trade, opening = book.recorded_reports
    trade = replace(
        trade,
        economic_at=economic,
        received_at=received,
        operation=replace(trade.operation, economic_at=economic),
    )
    a, debit = req.carry_bundle.events
    b = replace(
        a,
        event_id=601,
        source_id=901,
        causes=(),
        economic_at=150,
        available_at=170,
    )
    credit = replace(
        debit,
        event_id=602,
        source_id=901,
        causes=(601,),
        payload=(601,),
        rate="-0.02",
        economic_at=180,
        available_at=180,
    )
    if not reverse:
        a = replace(a, available_at=110)
        debit = replace(debit, economic_at=115, available_at=115)
    return replace(
        req,
        order_bundle=replace(book, recorded_reports=(trade, opening)),
        carry_bundle=replace(req.carry_bundle, events=(a, debit, b, credit)),
    )


def _observed(out):
    facts = _rows(out, "carry.entitlements")
    bills = _rows(out, "carry.funding_payments")
    return (
        sorted((r["entitlement_id"], r["lots"], r["paid"]) for r in facts),
        sorted((r["payment_id"], r["entitlement"], r["amount"]) for r in bills),
        out.native.position_lots.tolist(),
        int(out.native.balance_counts[0]),
    )


def _check(actual, first, second):
    assert actual == (
        [(501, first, True), (601, second, True)],
        [(502, 501, -first), (602, 601, 2 * second)],
        [15],
        10_000 - first + 2 * second,
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("anchor", [False, True])
@pytest.mark.parametrize("economic", [120, 149, 150, 151])
@pytest.mark.parametrize("received", [165, 235])
def test_exchange_clock_and_client_delivery(reverse, anchor, economic, received):
    request = _windows(economic, 160, received, reverse=reverse, anchor=anchor)
    result = _run_native(request)
    times = result.native.order_execution.report_times.reshape(-1, 3)
    assert [economic, 160, received] in times.tolist()
    _check(_observed(result), 5 if anchor else 0, 15 if economic < 150 else 5)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("available", [170, 179, 180, 181, 211])
def test_only_later_fixing_conflicts_with_late_trade(reverse, available):
    request = _windows(149, available, available + 5, reverse=reverse)
    with pytest.raises(ValueError, match="late prior fill conflicts") as error:
        _run_native(request)
    part = error.value.quantbt_financial_partial
    assert part.position_lots.tolist() == [5]
    assert part.balance_counts[0] == (
        10_000
        + (10 if available >= 180 else 0)
        - (5 if not reverse or available >= 210 else 0)
    )


@pytest.mark.parametrize("cut", [175, 185, 205])
def test_later_period_first_restored_without_double_charge(cut):
    req = _windows(120, 130, 135)
    full = FinancialExecutionRequestV1(financial=req)
    risk = req.risk_request
    earlier = replace(
        req,
        as_of=cut,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=cut)),
        carry_bundle=replace(
            req.carry_bundle,
            events=tuple(
                event for event in req.carry_bundle.events if event.available_at <= cut
            ),
        ),
    )
    prefix = FinancialExecutionRequestV1(financial=earlier)
    schema = "test.ag81.two.windows"
    with NativeFinancialStreamSessionV2(
        prefix, execution_source="recorded_reports"
    ) as live:
        _advance(live)
        assert live.result().native.balance_counts[0] == (
            10_030 if cut >= 180 else 10_000
        )
        packet = live.checkpoint(caller_schema=schema, caller_state=b"two")
        live.append(full, expected_generation=0)
        _advance(live)
        _check(_observed(live.result()), 5, 15)
    restored, state = NativeFinancialStreamSessionV2.restore(
        prefix,
        packet,
        execution_source="recorded_reports",
        expected_sha256=sha256(packet).hexdigest(),
        caller_schema=schema,
    )
    with restored:
        assert state == b"two"
        restored.append(full, expected_generation=0)
        _advance(restored)
        _check(_observed(restored.result()), 5, 15)


def test_detect_swapped_bills_even_with_identical_final_cash():
    actual = _observed(_run_native(_windows(120, 130, 135)))
    _check(actual, 5, 15)
    facts, bills, lots, cash = actual
    left, right = bills
    swapped = [(*left[:2], right[2]), (*right[:2], left[2])]
    with pytest.raises(AssertionError):
        _check((facts, swapped, lots, cash), 5, 15)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("economic", [120, 149, 150, 151])
@pytest.mark.parametrize("received", [165, 235])
def test_funding_on_either_side_of_close_reconciles_to_episode(
    economic, received, reverse
):
    req = _windows(economic, 160, received, reverse=reverse)
    book = req.order_bundle
    exit_order, entry_order = book.scheduled_commands
    exit_report, entry_report = book.recorded_reports
    exit_order = replace(
        exit_order, command=replace(exit_order.command, side=-1, demand_count=5)
    )
    exit_report = replace(
        exit_report,
        quantity_lots=5,
        price_ticks=110,
        operation=replace(exit_report.operation, payload=(0, 0, -5), price="110"),
    )
    recorded = _run_native(
        replace(
            req,
            order_bundle=replace(
                book,
                scheduled_commands=(exit_order, entry_order),
                recorded_reports=(exit_report, entry_report),
            ),
        )
    )
    report = recorded.closed_outcomes()
    assert (
        report["status"] == "unavailable" and "separate authority" in report["reason"]
    )
    # Replay the same economics with local fill clocks. This profile can
    # attribute PnL but does not give the recorded risk route that capability.
    a, debit, b, credit_bill = req.carry_bundle.events
    replay = _run_fill_replay(
        replace(
            req,
            order_bundle=None,
            risk_request=None,
            operations=(
                entry_report.operation,
                replace(exit_report.operation, available_at=economic),
            ),
            carry_bundle=replace(
                req.carry_bundle,
                events=(
                    replace(a, causes=(entry_report.operation.operation_id,)),
                    debit,
                    b,
                    credit_bill,
                ),
            ),
        )
    )
    credit = 0 if economic < 150 else 10
    for result in (recorded, replay):
        bills = _rows(result, "carry.funding_payments")
        assert sorted((r["entitlement"], r["amount"]) for r in bills) == [
            (501, -5),
            (601, credit),
        ]
        assert result.native.balance_counts[0] == 10_045 + credit
        assert not any(result.native.position_lots)
    assert replay.closed_outcomes()["status"] == "available"
    source = build_financial_outcome_source(replay)
    (row,) = produce_financial_outcomes(replay, source).ledger.records
    assert (row.gross_pnl, row.allocated_funding_cost, row.net_pnl) == (
        50,
        5 - credit,
        45 + credit,
    )
