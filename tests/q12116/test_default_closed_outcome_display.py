"""Completed-report display contracts using synthetic facts, never execution."""

from copy import deepcopy
import json
import re
from types import SimpleNamespace

import pandas as pd
import pytest

from quantbt.endpoint import _format_metrics_report_legacy_v1, format_metrics_report
from quantbt.metrics import performance
from quantbt.metrics.report_contracts import (
    ReportingContractV1,
    ReportingCoverageV1,
    ReportingMetricV1,
)
from quantbt.metrics.reporting import completed_outcomes


def _legacy_report():
    return dict(initial_capital=1000., final_equity=900., total_return_pct=-10.,
                cagr_pct=-10., sharpe=1., sortino=2., calmar=3., omega=4.,
                max_drawdown_pct=10., avg_drawdown_pct=5., max_dd_duration_days=2,
                profit_factor=8., long_hitrate_pct=99., short_hitrate_pct=88.,
                avg_win_pct=1., avg_loss_pct=-1., expectancy_pct=.1,
                num_trades=42, liquidated=False)


def _group(currency="EUR"):
    contract = ReportingContractV1(scope="full", unit="closed_trade", currency=currency,
        baseline_equity=1000., baseline_time_ns=10, scope_end_ns=50,
        sampling="observed_bar", annual_periods=365., equity_clock="recorded_event",
        matching="position_episode", ledger_scope="closed_in_scope_lifetime")
    coverage = ReportingCoverageV1(result_identity="synthetic-completed-result",
        producer="synthetic-outcomes", profile="audit", ledger="complete",
        retained_rows=3, dropped_rows=0)
    values = (("closed_count", 3., "count"), ("win_count", 1., "count"),
              ("win_rate", 1 / 3, "ratio"), ("net_pnl", -6., currency),
              ("profit_factor", .5, "ratio"), ("expected_payoff", -2., currency))
    metrics = [ReportingMetricV1(metric_id="reporting.closed_trade." + name,
        contract_identity=contract.identity, value=value, unit=unit, status="valid",
        sample_count=3, coverage=coverage).to_metadata() for name, value, unit in values]
    return dict(status="available", contract=contract.to_metadata(), metrics=metrics)


def _metric(group, name):
    return next(row for row in group["metrics"]
                if row["metric_id"] == "reporting.closed_trade." + name)


def _closed_fields(text):
    section = text.split("  Closed Position Episodes (Net)\n", 1)[1]
    return dict(re.split(r"\s{2,}", line.strip(), maxsplit=1)
                for line in section.strip().splitlines())


def test_legacy_version_reproduces_prior_text_exactly():
    report = _legacy_report()
    rows = (
        ("Initial Capital", "$ " + f"{'1,000':>13}"),
        ("Final Equity", "$ " + f"{'900.00':>13}"),
        ("Total Return", f"{'-10.00%':>14}"),
        ("CAGR", f"{'-10.00%':>14}"),
        ("Sharpe Ratio", f"{'1.000':>14}"),
        ("Sortino Ratio", f"{'2.000':>14}"),
        ("Calmar Ratio", f"{'3.000':>14}"),
        ("Omega Ratio", f"{'4.000':>14}"),
        ("Max Drawdown", f"{'10.00%':>14}"),
        ("Avg Drawdown", f"{'5.00%':>14}"),
        ("Max DD Duration", f"{'2':>11} days"),
        ("Profit Factor", f"{'8.000':>14}"),
        ("Long Hit Rate", f"{'99.00%':>14}"),
        ("Short Hit Rate", f"{'88.00%':>14}"),
        ("Avg Win", f"{'+1.000%':>14}"),
        ("Avg Loss", f"{'-1.000%':>14}"),
        ("Expectancy", f"{'+0.100%':>14}"),
        ("Number of Trades", f"{'42':>14}"),
        ("Liquidated", f"{'No':>14}"),
    )
    expected = "\n" + "\n".join(f"  {label:<16}  {value}" for label, value in rows) + "\n"
    assert format_metrics_report(report, display_version="legacy_v1") == expected
    report["closed_outcomes_v1"] = _group()
    assert format_metrics_report(report, display_version="legacy_v1") == expected
    assert _format_metrics_report_legacy_v1(report) == expected


def test_default_does_not_rename_old_state_statistics_as_closed_trades_without_population_metadata():
    rendered = format_metrics_report(_legacy_report())
    assert "Position State Count" in rendered and "Long State Hit Rate" in rendered
    assert "Number of Trades" not in rendered and "Expectancy" not in rendered
    assert "Net Win Rate" in rendered and "N/A" in rendered


def test_default_appends_closed_facts_without_promoting_state_or_period_values():
    report = _legacy_report()
    report["metric_population"] = {
        "long_hitrate_pct": dict(label="Long State Hit Rate"),
        "short_hitrate_pct": dict(label="Short State Hit Rate"),
        "profit_factor": dict(label="Period Profit Factor"),
        "num_trades": dict(label="Position State Count"),
    }
    report["closed_outcomes_v1"] = _group()
    before = deepcopy(report)
    rendered = format_metrics_report(report)
    assert rendered == format_metrics_report(report, display_version="closed_outcomes_v1")
    legacy = format_metrics_report(report, display_version="legacy_v1")
    assert rendered.startswith(legacy + "\n")
    assert "Long State Hit Rate" in legacy and "Short State Hit Rate" in legacy
    assert "Period Profit Factor" in legacy and "Position State Count" in legacy
    fields = _closed_fields(rendered)
    assert fields["Support"] == "Available"
    assert fields["Closed Count"] == "3 [valid; n=3]"
    assert fields["Net Win Count"] == "1 [valid; n=3]"
    assert fields["Net Win Rate"] == "33.33% [valid; n=3]"
    assert fields["Net Profit Factor"] == "0.500 [valid; n=3]"
    assert "99.00%" not in rendered[len(legacy):]
    assert "88.00%" not in rendered[len(legacy):]
    assert report == before


@pytest.mark.parametrize("currency", ("EUR", "JPY", "USDT"))
def test_typed_group_preserves_metric_currency_and_json_display(currency):
    report = dict(_legacy_report(), closed_outcomes_v1=_group(currency))
    rendered = format_metrics_report(report)
    fields = _closed_fields(rendered)
    assert fields["Net PnL"] == f"-6.0000 {currency} [valid; n=3]"
    assert fields["Expected Payoff"] == f"-2.0000 {currency} [valid; n=3]"
    assert "$" not in rendered.split("  Closed Position Episodes (Net)", 1)[1]
    assert format_metrics_report(json.loads(json.dumps(report, allow_nan=False))) == rendered


@pytest.mark.parametrize("present", (False, True))
def test_absent_group_is_unavailable_not_an_empty_or_bar_win_population(present):
    report = _legacy_report()
    if present:
        report["closed_outcomes_v1"] = None
    fields = _closed_fields(format_metrics_report(report))
    assert fields["Support"] == "N/A [unavailable: executed-outcome metrics not provided]"
    assert all(value == "N/A" for key, value in fields.items() if key != "Support")


@pytest.mark.parametrize("status", ("unavailable", "invalid"))
def test_group_failure_displays_reason_even_if_stale_valid_metrics_are_present(status):
    group = _group()
    group.update(status=status, reason="source scope digest mismatch")
    fields = _closed_fields(format_metrics_report(dict(_legacy_report(), closed_outcomes_v1=group)))
    assert fields["Support"] == f"N/A [{status}: source scope digest mismatch]"
    assert fields["Closed Count"] == fields["Net Win Rate"] == "N/A"
    assert fields["Net Profit Factor"] == fields["Expected Payoff"] == "N/A"


def test_zero_closed_episodes_has_valid_zero_counts_and_undefined_win_rate():
    group = _group()
    for metric in group["metrics"]:
        metric["sample_count"] = 0
        if metric["unit"] == "count" or metric["metric_id"].endswith(".net_pnl"):
            metric["value"] = 0.
        else:
            metric.update(value=None, status="undefined", reason="empty closed population")
    fields = _closed_fields(format_metrics_report(dict(_legacy_report(), closed_outcomes_v1=group)))
    assert fields["Closed Count"] == fields["Net Win Count"] == "0 [valid; n=0]"
    assert fields["Net Win Rate"] == "N/A [undefined; n=0: empty closed population]"
    assert fields["Expected Payoff"] == "N/A [undefined; n=0: empty closed population]"


@pytest.mark.parametrize("status", ("no_loss", "undefined", "invalid", "insufficient", "unavailable"))
def test_metric_status_support_and_reason_are_not_recomputed(status):
    group = _group()
    metric = _metric(group, "profit_factor")
    metric.update(status=status, value=None, sample_count=7, reason="declared denominator policy")
    fields = _closed_fields(format_metrics_report(dict(_legacy_report(), closed_outcomes_v1=group)))
    value = "No Loss" if status == "no_loss" else "N/A"
    assert fields["Net Profit Factor"] == f"{value} [{status}; n=7: declared denominator policy]"
    assert fields["Net Win Rate"] == "33.33% [valid; n=3]"


def test_missing_closed_metric_cannot_be_filled_by_another_population_or_legacy_key():
    group = _group()
    _metric(group, "win_rate")["metric_id"] = "reporting.closed_action.win_rate"
    fields = _closed_fields(format_metrics_report(dict(_legacy_report(), closed_outcomes_v1=group)))
    assert fields["Net Win Rate"] == "N/A [unavailable: metric not provided]"


@pytest.mark.parametrize("value", (None, float("nan"), float("inf"), True))
def test_malformed_valid_numeric_metric_is_not_displayed_as_a_fact(value):
    group = _group()
    _metric(group, "expected_payoff")["value"] = value
    fields = _closed_fields(format_metrics_report(dict(_legacy_report(), closed_outcomes_v1=group)))
    assert fields["Expected Payoff"] == "N/A [invalid; n=3: non-finite or missing metric value]"


def test_formatting_never_calls_completed_outcome_production_or_reduction(monkeypatch):
    from quantbt.core import executed_outcomes
    from quantbt.metrics.reporting import ledger

    def forbidden(*args, **kwargs):
        pytest.fail("formatting must use only provided metric metadata")

    monkeypatch.setattr(completed_outcomes, "completed_outcome_metrics", forbidden)
    monkeypatch.setattr(executed_outcomes, "produce_completed_outcomes", forbidden)
    monkeypatch.setattr(ledger, "reduce_ledger", forbidden)
    report = dict(_legacy_report(), closed_outcomes_v1=_group())
    assert "33.33%" in format_metrics_report(report)
    assert "Closed Position Episodes" not in format_metrics_report(report, display_version="legacy_v1")


@pytest.mark.parametrize("version", ("", "closed_outcomes_v2", "legacy", None))
def test_unknown_display_version_is_rejected_before_reading_the_report(version):
    with pytest.raises(ValueError, match="display_version"):
        format_metrics_report(None, display_version=version)


class _CompletedArrays(SimpleNamespace):
    @property
    def fills(self):
        raise AssertionError("report display must not inspect mutable fills")


@pytest.mark.parametrize("status", ("available", "unavailable", "invalid"))
def test_full_report_appends_shared_group_and_keeps_every_legacy_key_value(monkeypatch, status):
    index = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
    equity = pd.Series([100., 110., 99., 108.], index=index)
    result = _CompletedArrays(equity=equity, returns=equity.pct_change().fillna(0.),
        positions=pd.DataFrame({"Position_A": [0., 1., 1., 0.]}, index=index),
        symbols=["A"], initial_capital=100., liquidated=False, metadata={})
    expected = performance.compute_performance_metrics(timestamps=index,
        equity=equity.to_numpy(), returns=result.returns.to_numpy(),
        positions=result.positions.to_numpy(), symbols=result.symbols,
        initial_capital=100., liquidated=False, trading_days=252)
    group = _group() if status == "available" else dict(status=status, reason="not admitted", metrics=[])
    calls = []

    def completed_metrics(completed):
        assert completed is result
        calls.append(completed)
        return group

    monkeypatch.setattr(completed_outcomes, "completed_outcome_metrics", completed_metrics)
    actual = performance.full_report(result, trading_days=252)
    assert list(actual) == [*expected, "closed_outcomes_v1"]
    assert actual.pop("closed_outcomes_v1") is group
    assert actual == expected
    assert calls == [result]
    assert "closed_outcomes_v1" not in expected
