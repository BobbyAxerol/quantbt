"""Reconcile one order closed in two executions across the second fixing."""

from dataclasses import replace

import pytest

from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from tests.q12116.test_ag_funding_cutoff import _rows, _run_fill_replay, _run_native
from tests.q12116.test_funding_windows import _windows


def _partial_sale(at, fee, receipt, reverse):
    req = _windows(at, 160, receipt, reverse=reverse)
    book = req.order_bundle
    sell, buy = book.scheduled_commands
    sell = replace(
        sell, command=replace(sell.command, side=-1, demand_count=5, price_ticks=90)
    )
    first, entry = book.recorded_reports
    entry = replace(entry, operation=replace(entry.operation, fees=((0, 2, 701),)))
    first = replace(
        first,
        quantity_lots=2,
        price_ticks=110,
        operation=replace(
            first.operation, payload=(0, 0, -2), price="110", fees=((0, fee, 702),)
        ),
    )
    last = replace(
        first,
        event_id=303,
        source_id=303,
        report_id=103,
        fill_id=103,
        quantity_lots=3,
        economic_at=190,
        available_at=191,
        received_at=max(receipt + 1, 196),
        price_ticks=95,
        operation=replace(
            first.operation,
            operation_id=23,
            source_event_id=23,
            economic_at=190,
            available_at=191,
            payload=(0, 0, -3),
            price="95",
            fees=((0, 1, 703),),
        ),
    )
    return replace(
        req,
        order_bundle=replace(
            book, scheduled_commands=(sell, buy), recorded_reports=(entry, first, last)
        ),
    )


@pytest.mark.parametrize("at", [149, 150, 151])
@pytest.mark.parametrize("fee", [-1, 1])
@pytest.mark.parametrize("receipt", [165, 230])
@pytest.mark.parametrize("reverse", [False, True])
def test_partial_close_across_fixing(at, fee, receipt, reverse):
    req = _partial_sale(at, fee, receipt, reverse)
    a, debit, b, credit = req.carry_bundle.events
    ops = tuple(
        replace(r.operation, available_at=r.economic_at)
        for r in req.order_bundle.recorded_reports
    )
    replay_req = replace(
        req,
        order_bundle=None,
        risk_request=None,
        operations=ops,
        carry_bundle=replace(
            req.carry_bundle,
            events=(replace(a, causes=(ops[0].operation_id,)), debit, b, credit),
        ),
    )
    recorded = _run_native(req)
    # Keep the same initial order risk and exchange reports. Only the
    # request for the terminal risk snapshot changes.
    initial = _run_native(replace(req, risk_request=None))
    local = _run_fill_replay(replay_req)
    # Sell two at 110 and three at 95 against a 100 basis. Gross is +5.
    # For a same-tick exit the second fixing precedes the reduction.
    credited = 6 if at < 150 else 10
    net = 5 - (2 + fee + 1) - 5 + credited
    for out in (recorded, initial, local):
        assert out.native.balance_counts[0] == 10000 + net
        assert not any(out.native.position_lots)
        assert sorted(
            (r["entitlement"], r["amount"])
            for r in _rows(out, "carry.funding_payments")
        ) == [(501, -5), (601, credited)]
        assert sorted(r["count"] for r in _rows(out, "account.fees")) == sorted(
            [2, fee, 1]
        )
    report = recorded.closed_outcomes()
    assert (
        report["status"] == "unavailable" and "separate authority" in report["reason"]
    )
    for result in (initial, local):
        assert result.closed_outcomes()["status"] == "available"
        (row,) = produce_financial_outcomes(
            result, build_financial_outcome_source(result)
        ).ledger.records
        assert (
            row.gross_pnl,
            row.allocated_funding_cost,
            row.allocated_fee,
            row.net_pnl,
        ) == (5, 5 - credited, 3 + fee, net)
