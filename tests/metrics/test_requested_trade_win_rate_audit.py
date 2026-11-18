"""Completed-observation counterexamples, not execution or venue certification."""
from dataclasses import replace
from types import SimpleNamespace

import pandas as pd
import pytest

from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import LedgerObservations, RecordedOutcome
from quantbt.metrics.reporting.public import build_completed_report
from quantbt.metrics.reporting.request import ReportingRequest


DAY = 86_400_000_000_000
END = 3 * DAY


def contract(unit="account_period"):
    return ReportingContractV1(
        scope="full", unit=unit, currency="USDT", baseline_equity=100.,
        baseline_time_ns=0, scope_end_ns=END, sampling="observed_bar",
        annual_periods=365., equity_clock="bar_close",
        **({"matching": "position_episode", "ledger_scope": "closed_in_scope_lifetime"}
           if unit == "closed_trade" else {}),
    )


def ledger(row, *, horizon=END, complete=True):
    return LedgerObservations(
        records=(row,), matching="position_episode", valuation_time_ns=horizon,
        coverage=ReportingCoverageV1(
            result_identity="requested-win-rate-counterexample", producer="recorded-test",
            profile="audit", ledger="complete" if complete else "truncated",
            retained_rows=1, dropped_rows=0 if complete else 1,
            reason=None if complete else "one accepted outcome was not retained",
        ),
    )


def outcome(**changes):
    fields = dict(
        trade_id="accepted-episode", symbol="ETH", side="long", currency="USDT",
        opened_at_ns=0, closed_at_ns=END, close_sequence=1, net_pnl=-1.,
    )
    return RecordedOutcome(**(fields | changes))


def metric(report, group, name):
    return next(row for row in report["groups"][group]["metrics"]
                if row["metric_id"] == "reporting." + name)


def test_positive_bars_do_not_make_a_losing_closed_trade_a_winner():
    # One unit entered at100 and closed at99; intermediate marks101/102.
    result = SimpleNamespace(equity=pd.Series(
        [100., 101., 102., 99.], index=pd.to_datetime([0, DAY, 2 * DAY, END], utc=True)))
    request = ReportingRequest(
        account=contract(), result_identity="requested-win-rate-counterexample",
        partial_mask=(False,) * 4, return_witness="complete recorded daily marks",
        ledger=ledger(outcome()), ledger_contracts=(contract("closed_trade"),),
    )
    report = build_completed_report(result, request).to_metadata()
    assert metric(report, "account_period", "period.win_rate")["value"] == .5
    assert metric(report, "account_period", "period.nonzero_win_rate")["value"] == pytest.approx(2 / 3)
    assert metric(report, "closed_trade", "closed_trade.closed_count")["value"] == 1
    assert metric(report, "closed_trade", "closed_trade.win_rate")["value"] == 0
    assert metric(report, "closed_trade", "closed_trade.net_pnl")["value"] == -1
    assert result.equity.tolist() == [100., 101., 102., 99.]


@pytest.mark.parametrize("fee,funding,expected_win,expected_net", [(2., 0., 0., -1.), (0., -1., 1., 2.)])
def test_win_classification_uses_net_outcome_and_keeps_funding_sign(fee, funding, expected_win, expected_net):
    row = outcome(net_pnl=None, gross_pnl=1., allocated_fee=fee,
                  allocated_funding_cost=funding, allocated_slippage_cost=0.)
    report = reduce_ledger(ledger(row), contract("closed_trade"))
    assert report.metric("closed_trade.win_rate").value == expected_win
    assert report.metric("closed_trade.net_pnl").value == expected_net


def test_partial_realization_does_not_close_an_episode_or_invent_a_win():
    row = outcome(closed_at_ns=None, net_pnl=5., open_unrealized_pnl=-10.)
    opened = reduce_ledger(ledger(row), contract("closed_trade"))
    assert opened.metric("closed_trade.closed_count").value == 0
    assert opened.metric("closed_trade.win_rate").value is None
    assert opened.metric("closed_trade.open_realized_net_pnl").value == 5
    # A later accepted closure records the whole episode, not a new partial-fill trade.
    closed = reduce_ledger(ledger(replace(row, closed_at_ns=END, close_sequence=1,
                                          net_pnl=-5., open_unrealized_pnl=None)), contract("closed_trade"))
    assert closed.metric("closed_trade.closed_count").value == 1
    assert closed.metric("closed_trade.win_rate").value == 0
    assert closed.metric("closed_trade.net_pnl").value == -5


@pytest.mark.parametrize("changes", [{"horizon": END - 1}, {"complete": False}])
def test_incomplete_population_cannot_be_relabelled_as_a_trade_win_rate(changes):
    report = reduce_ledger(ledger(outcome(closed_at_ns=END - 2), **changes), contract("closed_trade"))
    for name in ("closed_count", "win_rate", "net_pnl"):
        value = report.metric("closed_trade." + name)
        assert value.value is None and value.status == "unavailable"
