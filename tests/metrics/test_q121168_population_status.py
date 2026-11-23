"""Q121-16.8: exact reporting statuses for declared observation populations."""

import json

import pytest

from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.account import reduce_account
from quantbt.metrics.reporting.inputs import AccountObservations, ReturnObservations
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import ActionRoster, LedgerObservations, RecordedOutcome


DAY_NS = 86_400_000_000_000
UNDEFINED_REASON = "undefined for the declared observation population"


def _account_report(values, *, variance_ddof=1):
    sample = [] if values is None else list(values)
    times = [index * DAY_NS for index in range(len(sample) + 1)]
    equity = [100.]
    for value in sample:
        equity.append(equity[-1] * (1. + value))
    contract = ReportingContractV1(scope="full", unit="account_period", currency="USD",
        baseline_equity=100., baseline_time_ns=0, scope_end_ns=times[-1],
        sampling="explicit_period_returns", annual_periods=1., equity_clock="bar_close",
        variance_ddof=variance_ddof)
    coverage = ReportingCoverageV1(result_identity="q121168-account", producer="finite fixture",
        profile="compact", ledger="omitted", retained_rows=0, dropped_rows=0,
        reason="account marks do not certify a ledger")
    returns = None if values is None else ReturnObservations(values=sample,
        end_times_ns=times[1:], partial_mask=[False] * len(sample),
        sampling="explicit_period_returns", witness="explicit finite test population")
    observations = AccountObservations(times_ns=times, equity=equity,
        coverage=coverage, returns=returns)
    return reduce_account(observations, contract, backend="python")


def _ledger_report(values, unit):
    records = tuple(RecordedOutcome(trade_id=f"trade-{index}", action_id=f"action-{index}",
        symbol="X", side="long", currency="USD", opened_at_ns=0,
        closed_at_ns=(index + 1) * DAY_NS, close_sequence=index, net_pnl=value,
        initial_risk=5., return_denominator=100.) for index, value in enumerate(values))
    rosters = tuple(ActionRoster(action_id=row.action_id, outcome_ids=(row.trade_id,),
        shared_net_adjustment=0., allocation_witness="all costs included in recorded net")
        for row in records)
    end = max(1, len(records)) * DAY_NS
    coverage = ReportingCoverageV1(result_identity="q121168-ledger", producer="finite fixture",
        profile="audit", ledger="complete", retained_rows=len(records), dropped_rows=0)
    observations = LedgerObservations(records=records, coverage=coverage,
        matching="recorded_lot", rosters=rosters, valuation_time_ns=end)
    contract = ReportingContractV1(scope="full", unit=unit, currency="USD",
        baseline_equity=100., baseline_time_ns=0, scope_end_ns=end,
        sampling="observed_bar", annual_periods=1., equity_clock="bar_close",
        matching="recorded_lot", ledger_scope="closed_in_scope_lifetime",
        grouping="authoritative_action_id" if unit == "closed_action" else "none")
    return reduce_ledger(observations, contract, backend="python")


def _assert_metric(report, name, *, status, count, reason, value=None, unit="ratio"):
    metric = report.metric(name)
    assert metric.metric_id == "reporting." + name
    assert metric.unit == unit
    assert metric.status == status
    if value is None:
        assert metric.value is None
    else:
        assert metric.value == value
    assert metric.sample_count == count
    assert metric.reason == reason
    payload = json.loads(json.dumps(report.to_metadata(), allow_nan=False))
    serialized = next(item for item in payload["metrics"]
                      if item["metric_id"] == metric.metric_id)
    assert serialized == metric.to_metadata()


@pytest.mark.parametrize("sample", [[0., 0.], [.1, .1], [-.1, -.1]],
                         ids=["flat", "constant-gain", "constant-loss"])
def test_constant_return_sharpe_is_undefined_with_exact_population(sample):
    report = _account_report(sample)
    _assert_metric(report, "period.sharpe", status="undefined", count=2,
                   reason=UNDEFINED_REASON)
    _assert_metric(report, "period.count", status="valid", value=2., unit="count",
                   count=2, reason=None)


def test_positive_period_profit_factor_is_no_loss_not_infinity():
    report = _account_report([.01, .02])
    _assert_metric(report, "period.profit_factor", status="no_loss", count=2,
                   reason="zero loss/downside denominator")


def test_empty_return_population_is_insufficient_not_missing():
    report = _account_report([])
    for name in ("period.sharpe", "period.profit_factor"):
        _assert_metric(report, name, status="insufficient", count=0,
                       reason="no retained observed periods")
    _assert_metric(report, "period.count", status="valid", value=0., unit="count",
                   count=0, reason=None)


def test_one_return_with_sample_variance_ddof_one_is_undefined():
    report = _account_report([.01], variance_ddof=1)
    _assert_metric(report, "period.sharpe", status="undefined", count=1,
                   reason=UNDEFINED_REASON)
    _assert_metric(report, "period.count", status="valid", value=1., unit="count",
                   count=1, reason=None)


def test_zero_gains_and_losses_period_profit_factor_is_undefined_not_no_loss():
    report = _account_report([0., 0.])
    _assert_metric(report, "period.profit_factor", status="undefined", count=2,
                   reason=UNDEFINED_REASON)


def test_missing_return_witness_is_unavailable_not_an_empty_population():
    report = _account_report(None)
    for name in ("period.sharpe", "period.profit_factor"):
        _assert_metric(report, name, status="unavailable", count=0,
                       reason="explicit return/partial-period witness missing")


def test_finite_nondegenerate_returns_keep_valid_zero_sharpe_and_finite_pf():
    report = _account_report([.01, -.01])
    _assert_metric(report, "period.sharpe", status="valid", value=0., count=2,
                   reason=None)
    _assert_metric(report, "period.profit_factor", status="valid", value=1., count=2,
                   reason=None)


@pytest.mark.parametrize("unit", ["closed_trade", "closed_action"])
@pytest.mark.parametrize("sample,status,reason", [
    ([10., 20.], "no_loss", "zero loss/downside denominator"),
    ([0., 0.], "undefined", "zero denominator"),
    ([], "undefined", "zero denominator"),
], ids=["gains-without-loss", "zero-gains-and-losses", "empty"])
def test_recorded_closed_population_profit_factor_status(sample, status, reason, unit):
    report = _ledger_report(sample, unit)
    _assert_metric(report, unit + ".profit_factor", status=status, count=len(sample),
                   reason=reason)
    _assert_metric(report, unit + ".closed_count", status="valid", value=float(len(sample)),
                   unit="count", count=len(sample), reason=None)
