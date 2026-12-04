"""Literal completed-data reporting, not account or venue certification."""

from dataclasses import replace
import json

import pandas as pd
import pytest

from quantbt.core.results import BacktestResultV2
from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.action_lifecycle import ActionCompletionV1, ActionRosterV2
from quantbt.metrics.reporting.cache import ReportingCache
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import ActionRoster, LedgerObservations, RecordedOutcome
from quantbt.metrics.reporting.request import ReportingRequest


def setup(*, status="open", sealed=True, cache=None):
    account = ReportingContractV1(scope="full", unit="account_period", currency="USDT",
        baseline_equity=20000., baseline_time_ns=0, scope_end_ns=30,
        sampling="observed_bar", annual_periods=365., equity_clock="recorded_event")
    contract = replace(account, unit="closed_action", matching="position_episode",
        grouping="authoritative_action_id", ledger_scope="closed_in_scope_lifetime")
    completion = ActionCompletionV1(action_id="campaign", source_identity="recorded-owner",
        request_identity="fixture-only", result_identity="completed-fixture", observed_at_ns=30,
        available_at_ns=25, membership_complete=sealed, status=status,
        pending_obligation_ids=("debt:repayment",) if status == "open" else (),
        terminal_at_ns=24 if status == "closed" else None,
        terminal_sequence=7 if status == "closed" else None,
        completion_witness="committed repayment and membership seal" if status == "closed" else None)
    rows = tuple(RecordedOutcome(trade_id=name, action_id="campaign", symbol=name,
        currency="USDT", side=side, opened_at_ns=0, closed_at_ns=10+index,
        close_sequence=index, net_pnl=value) for index, (name, side, value)
        in enumerate((("leg-a", "long", 100.), ("leg-b", "short", -20.))))
    roster = ActionRosterV2(action_id="campaign", outcome_ids=("leg-a", "leg-b"),
        shared_net_adjustment=-5., allocation_witness="once-only shared fee", completion=completion)
    ledger = LedgerObservations(records=rows, matching="position_episode", valuation_time_ns=30,
        coverage=ReportingCoverageV1(result_identity="completed-fixture", producer="literal recorded observations",
            profile="audit", ledger="complete", retained_rows=2, dropped_rows=0), rosters=(roster,))
    index = pd.to_datetime([0, 10, 20, 30], utc=True)
    result = BacktestResultV2(equity=pd.Series([20000.]*4, index=index),
        returns=pd.Series([0.]*4, index=index), positions=pd.DataFrame({"Position_ETH": [0.]*4}, index=index),
        closes=pd.DataFrame({"Close_ETH": [100.]*4}, index=index), initial_capital=20000., symbols=["ETH"])
    request = ReportingRequest(account=account, result_identity="completed-fixture", ledger=ledger,
        ledger_contracts=(contract,), cache=cache)
    return result, request


def metric(report, name):
    return next(row for row in report["groups"]["closed_action"]["metrics"]
        if row["metric_id"] == "reporting.closed_action." + name)


@pytest.mark.parametrize("status,count,pnl,open_count", [("open", 0, 0., 1), ("closed", 1, 75., 0)])
def test_official_full_report_and_show_metrics_keep_async_completion(status, count, pnl, open_count, capsys):
    result, request = setup(status=status)
    before, identity = result.equity.copy(deep=True), request.ledger.identity
    report = result.full_report(reporting=request)
    assert metric(report, "closed_count")["value"] == count
    assert metric(report, "net_pnl")["value"] == pnl
    assert metric(report, "open_at_observation_end_count")["value"] == open_count
    assert metric(report, "open_realized_net_pnl")["value"] == (75. if open_count else 0.)
    assert result.show_metrics(reporting=request) == report
    text = capsys.readouterr().out
    assert "Closed Action" in text and "closed_action.closed_count" in text
    assert ("100.000%" if count else "N/A") in text
    json.dumps(report, allow_nan=False)
    pd.testing.assert_series_equal(before, result.equity)
    assert request.ledger.identity == identity


def test_unsealed_async_population_is_null_in_json_and_explained_in_official_text(capsys):
    result, request = setup(sealed=False)
    report = result.show_metrics(reporting=request)
    assert all(row["status"] == "unavailable" and row["value"] is None
        for row in report["groups"]["closed_action"]["metrics"])
    assert "membership is not complete" in capsys.readouterr().out
    json.dumps(report, allow_nan=False)


def test_completion_identity_invalidates_only_cached_population_and_report_is_detached():
    with ReportingCache(max_entries=8) as cache:
        result, first = setup(cache=cache)
        open_report = result.full_report(reporting=first)
        _, second = setup(status="closed", cache=cache)
        assert first.ledger.identity != second.ledger.identity
        closed_report = result.full_report(reporting=second)
        assert metric(open_report, "closed_count")["value"] == 0
        assert metric(closed_report, "closed_count")["value"] == 1
        closed_report["groups"]["closed_action"]["provenance"]["action_completion_authority"]["open_actions"] = 99
        assert result.full_report(reporting=second)["groups"]["closed_action"]["provenance"][
            "action_completion_authority"]["open_actions"] == 0
        assert metric(result.full_report(reporting=first), "closed_count")["value"] == 0


def test_legacy_open_action_valuation_keeps_recorded_float_addition_order():
    _, request = setup()
    rows = tuple(RecordedOutcome(trade_id=str(i), action_id=action, symbol="ETH", side="long",
        currency="USDT", closed_at_ns=None, close_sequence=i, net_pnl=0., open_unrealized_pnl=value)
        for i, (action, value) in enumerate((("A", 1e16), ("B", -1e16), ("A", 1.))))
    rosters = tuple(ActionRoster(action_id=action, outcome_ids=members, shared_net_adjustment=0.,
        allocation_witness="all costs already allocated") for action, members in (("A", ("0", "2")), ("B", ("1",))))
    ledger = replace(request.ledger, records=rows, rosters=rosters,
        coverage=replace(request.ledger.coverage, retained_rows=3))
    report = reduce_ledger(ledger, request.ledger_contracts[0])
    assert report.metric("closed_action.open_unrealized_pnl").value == 1.
