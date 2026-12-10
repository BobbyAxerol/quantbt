"""Authored cold boundary gates; NOT_RUN until the recorder writer is sealed.

Literal completed results exercise real pure reducers, never accounts, native,
Numba, optimizers, forks or the public package initializer.
"""

from __future__ import annotations

import ast
import builtins
from dataclasses import FrozenInstanceError
import hashlib
import importlib
import inspect
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/quantbt"
REVISION = "a" * 64
# Source preimages captured before any boundary edits in this lane.
PERFORMANCE_SHA256 = "aa6cbbb372f80548a2e87f67dfe4caea82c0c1c94b0fb52cf7c9c782a74d7ea6"
DEFINITION_ID = "f3074c3d24999a70d840105048171270e3e0d117f474d3e20e19f43ab08760e2"
ADOPTED_PERFORMANCE_SHA256 = "1d340aeec1db97daa9524ce2219ab022309d4a82c3360af346d9b99a381a45aa"
ADOPTED_DEFINITION_ID = "aa299a2117d093c72d3cc144c8a15a5d55d292e1d383a29cdeda89e884ff2ff4"
ACTIVITY_ID = "2fe28a583ecf3648dd0f1eb868a8e0650a6831d523ff17bb8d327d98f82a556b"
CANONICAL_SOURCE_SHA256 = "e5ce36a4bd10d6eae120c768e1344f62a581619ab7c42e975c807fdce9a320f8"
RESULTS = (
    ("BacktestResult", "report_request"),
    ("BacktestResultV2", "report_request"),
    ("NativeEventScoreResult", "report_request"),
    ("BacktestScalarScoreResult", "report_read"),
    ("NativeEventScalarScoreResult", "report_read"),
)


@pytest.fixture
def cold_factory(monkeypatch):
    import numpy as np
    import pandas as pd

    original_import = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {
            "quantbt", "_quantbt_native", "numba", "optuna",
        }, name
        assert not any(part in name.split(".") for part in (
            "engine", "endpoint", "native_event", "vectorized",
        )), name
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)

    def build(*, eager_metrics=False):
        package = "_q12116_metric_boundary_" + ("eager" if eager_metrics else "cold")
        prefixes = ["", ".core", ".optimization", ".optimization.meta_selection"]
        if not eager_metrics:
            prefixes += [".metrics", ".metrics.reporting"]
        for suffix in prefixes:
            module = ModuleType(package + suffix)
            path = SOURCE.joinpath(*suffix.strip(".").split(".")) if suffix else SOURCE
            module.__path__ = [str(path)]
            monkeypatch.setitem(sys.modules, module.__name__, module)
        types = importlib.import_module(package + ".core.types")
        results = importlib.import_module(package + ".core.results")
        performance = importlib.import_module(package + ".metrics.performance")
        observer = importlib.import_module(package + ".optimization.meta_selection.observer")
        work = importlib.import_module(package + ".metrics.work_capture")
        return NS(types=types, results=results, performance=performance,
                  observer=observer, work=work, np=np, pd=pd)

    try:
        yield build
    finally:
        # Imports use real source paths, but never retain their cold aliases.
        for name in tuple(sys.modules):
            if name.startswith("_q12116_metric_boundary_"):
                sys.modules.pop(name, None)


@pytest.fixture
def cold(cold_factory):
    return cold_factory()


def literal_result(cold, *, index=None, equity=None, returns=None):
    pd = cold.pd
    if index is None:
        index = pd.date_range("2026-01-01", periods=6, freq="h", tz="UTC")
    if equity is None:
        equity = [100.0, 101.0, 99.0, 103.0, 102.0, 104.0]
    if returns is None:
        returns = [0.0, 0.01, -0.02, 0.04, -0.01, 0.02]
    return cold.types.BacktestResult(
        equity=pd.Series(equity, index=index, dtype=float),
        returns=pd.Series(returns, index=index, dtype=float),
        positions=pd.DataFrame({"Position_X": [0.0, 1.0, 1.0, -1.0, 0.0, 1.0]}, index=index),
        closes=pd.DataFrame({"X": [10.0, 10.1, 9.9, 10.3, 10.2, 10.4]}, index=index),
        symbols=["X"], initial_capital=100.0, leverage=1.0,
    )


def result_of_kind(cold, kind):
    result = literal_result(cold)
    if kind == "BacktestResult":
        return result
    if kind == "BacktestResultV2":
        return cold.results.BacktestResultV2.from_legacy(result)
    metrics = {"sharpe": 1.25, "num_trades": 3, "final_equity": 104.0}
    scalar = dict(final_equity=104.0, final_positions=cold.np.array([1.0]),
                  metrics=metrics, metadata={"trading_days": 365})
    if kind == "BacktestScalarScoreResult":
        return cold.results.BacktestScalarScoreResult(**scalar)
    events = dict(fill_count=3, rejection_count=0, cancellation_count=0,
                  liquidated=False, liquidation_bar=-1)
    if kind == "NativeEventScalarScoreResult":
        return cold.results.NativeEventScalarScoreResult(**scalar, **events)
    arrays = cold.results.NativeAccountingArrays(
        timestamps=result.equity.index.as_unit("ns").asi8,
        equity=result.equity.to_numpy(), returns=result.returns.to_numpy(),
        positions=result.positions.to_numpy(), fees=cold.np.zeros(6),
        funding=cold.np.zeros(6), initial_margin=cold.np.zeros(6),
        maintenance_margin=cold.np.zeros(6), symbols=("X",), initial_capital=100.0,
    )
    return cold.results.NativeEventScoreResult(
        accounting=arrays, final_positions=cold.np.array([1.0]),
        metrics={"sharpe": -999.0}, **events,
    )


def capture(cold):
    return cold.work.capture_metric_work(run_id="literal-boundaries", producer_revision=REVISION)


def bound_adapter(cold, result):
    config = dict(account={}, execution={}, sizing={}, funding={"funding_rate": 0.0},
                  fees={"canonical_one_way_fee_rate": 0.0}, mode="single",
                  asset_type="crypto", execution_contract="literal", portfolio_mode=None)
    result.metadata.update(run_config=config, quantity_constraints={})
    economics = cold.observer.digest(cold.observer._economic_payload(config, {}))
    adapter = cold.observer.ResultMetricAdapter(cold.observer.canonical_metric_contract())
    options = dict(expected_index=result.equity.index, economics_id=economics,
                   input_signature="b" * 64)
    return adapter, options


def spy(monkeypatch, owner, name):
    original = getattr(owner, name)
    calls = []

    def counted(*args, **kwargs):
        calls.append((args, kwargs))
        return original(*args, **kwargs)

    monkeypatch.setattr(owner, name, counted)
    return calls


@pytest.mark.parametrize("kind,operation", RESULTS)
def test_real_report_output_is_exact_and_original_reducer_runs_once(cold, monkeypatch, kind, operation):
    result = result_of_kind(cold, kind)
    expected = inspect.unwrap(type(result).full_report)(result)
    report_calls = spy(monkeypatch, cold.performance, "full_report")
    reducer_calls = spy(monkeypatch, cold.performance, "compute_performance_metrics")
    for enabled in (False, True):
        report_calls.clear()
        reducer_calls.clear()
        if enabled:
            with capture(cold) as owner:
                actual = result.full_report()
        else:
            actual = result.full_report()
        assert actual == expected
        assert len(report_calls) == int(kind in {"BacktestResult", "BacktestResultV2"})
        assert len(reducer_calls) == int(operation == "report_request")
    snapshot = owner.snapshot()
    assert len(snapshot.records) == 1
    record = snapshot.records[0]
    assert (record.source, record.operation) == (kind + ".full_report", operation)
    assert record.parent_id is None and record.outcome == "COMPLETE"
    assert record.sample_count is None and record.sample_unit is None
    with pytest.raises(FrozenInstanceError):
        record.source = "changed"
    detached = snapshot.metadata()
    detached["records"][0]["source"] = "changed"
    assert snapshot.records[0].source == kind + ".full_report"


@pytest.mark.parametrize("kind,operation", RESULTS)
def test_reporting_branch_keeps_api_population_not_reducer_claim(cold, monkeypatch, kind, operation):
    public = importlib.import_module(cold.types.__package__.rsplit(".", 1)[0] + ".metrics.reporting.public")
    request_module = importlib.import_module(public.__package__ + ".request")
    contracts = importlib.import_module(public.__package__.rsplit(".", 1)[0] + ".report_contracts")
    result = result_of_kind(cold, kind)
    index = literal_result(cold).equity.index.as_unit("ns").asi8
    request = request_module.ReportingRequest(
        account=contracts.ReportingContractV1(
            scope="full", unit="account_period", currency="USD", baseline_equity=100.0,
            baseline_time_ns=int(index[0]), scope_end_ns=int(index[-1]),
            sampling="observed_bar", annual_periods=365.0, equity_clock="bar_close",
        ), result_identity="literal-completed-result", backend="python",
    )
    expected = result.full_report(trading_days=252, scope="full", reporting=request)
    calls = spy(monkeypatch, public, "reporting_metadata")
    legacy_calls = spy(monkeypatch, cold.performance, "compute_performance_metrics")
    with capture(cold) as owner:
        actual = result.full_report(trading_days=252, scope="full", reporting=request)
    assert actual == expected and len(calls) == 1 and not legacy_calls
    records = owner.snapshot().records
    assert [(r.source, r.operation) for r in records] == [(kind + ".full_report", operation)]
    assert records[0].sample_count is None


@pytest.mark.parametrize("supplied_report", [False, True])
def test_observation_parent_report_and_sample_are_each_called_once(cold, monkeypatch, supplied_report):
    result = literal_result(cold)
    adapter, options = bound_adapter(cold, result)
    if supplied_report:
        options["report"] = {"sharpe": 2.0, "num_trades": 3}
    expected = adapter.observe(result, **options)
    selector_calls = spy(monkeypatch, cold.performance, "_array_returns_for_stats")
    report_calls = spy(monkeypatch, cold.performance, "full_report")
    with capture(cold) as owner:
        actual = adapter.observe(result, **options)
    assert actual == expected
    assert len(selector_calls) == 1 and len(report_calls) == int(not supplied_report)
    records = owner.snapshot().records
    assert len(records) == (2 if supplied_report else 3)
    parent = records[0]
    assert (parent.source, parent.operation) == ("ResultMetricAdapter.observe", "observation")
    assert parent.parent_id is None
    sample = records[-1]
    assert (sample.source, sample.operation) == ("ResultMetricAdapter.return_sample", "return_sample_support")
    assert sample.parent_id == parent.id
    assert (sample.sample_count, sample.sample_unit) == (actual.sample_count, "canonical_returns_v1")
    assert all(record.outcome == "COMPLETE" for record in records)
    if not supplied_report:
        assert (records[1].source, records[1].operation) == ("BacktestResult.full_report", "report_request")
        assert records[1].parent_id == parent.id


@pytest.mark.parametrize("case", ["daily", "filtered_bar", "equity_fallback"])
def test_sample_count_comes_from_original_canonical_helper(cold, monkeypatch, case):
    np, pd = cold.np, cold.pd
    index = pd.date_range("2026-01-01", periods=6, freq="12h" if case == "daily" else "h", tz="UTC")
    returns = [0.0, 0.01, np.nan, np.inf, -0.01, 0.02]
    if case == "equity_fallback":
        returns = [np.nan, np.inf, -np.inf, np.nan, np.inf, np.nan]
    result = literal_result(cold, index=index, returns=returns)
    adapter, options = bound_adapter(cold, result)
    options["report"] = {"sharpe": 2.0, "num_trades": 3}
    original = cold.performance._array_returns_for_stats
    expected_sample = original(index, result.equity.to_numpy(dtype=float), result.returns.to_numpy(dtype=float))
    returned = []

    def selected(*args, **kwargs):
        sample = original(*args, **kwargs)
        returned.append(sample)
        return sample

    monkeypatch.setattr(cold.performance, "_array_returns_for_stats", selected)
    with capture(cold) as owner:
        observation = adapter.observe(result, **options)
    assert len(returned) == 1
    np.testing.assert_array_equal(returned[0], expected_sample)
    sample_record = owner.snapshot().records[-1]
    assert sample_record.sample_count == observation.sample_count == len(returned[0])
    assert sample_record.sample_count != len(index)
    assert sample_record.sample_unit == "canonical_returns_v1"


@pytest.mark.parametrize("boundary", ["report", "sample"])
def test_original_error_identity_survives_without_retry(cold, monkeypatch, boundary):
    result = literal_result(cold)
    adapter, options = bound_adapter(cold, result)
    original = ArithmeticError("literal original failure")
    calls = []

    def fail(*args, **kwargs):
        calls.append(None)
        raise original

    name = "compute_performance_metrics" if boundary == "report" else "_array_returns_for_stats"
    monkeypatch.setattr(cold.performance, name, fail)
    if boundary == "sample":
        options["report"] = {"sharpe": 2.0, "num_trades": 3}
    with pytest.raises(ArithmeticError) as disabled:
        adapter.observe(result, **options)
    assert disabled.value is original and len(calls) == 1
    calls.clear()
    with capture(cold) as owner:
        with pytest.raises(ArithmeticError) as caught:
            adapter.observe(result, **options)
    assert caught.value is original and len(calls) == 1
    records = owner.snapshot().records
    assert len(records) == 2 and records[1].parent_id == records[0].id
    assert all(record.outcome == "FAILED" for record in records)
    assert all(record.exception_type == "builtins.ArithmeticError" for record in records)
    assert all(record.sample_count is None for record in records)


def test_validation_failure_does_not_dispatch_report_or_selector(cold, monkeypatch):
    result = literal_result(cold)
    adapter, options = bound_adapter(cold, result)
    report_calls = spy(monkeypatch, cold.performance, "full_report")
    selector_calls = spy(monkeypatch, cold.performance, "_array_returns_for_stats")
    with capture(cold) as owner:
        with pytest.raises(cold.observer.MetaRecordError, match="original financial result required"):
            adapter.observe(object(), **options)
    assert not report_calls and not selector_calls
    record, = owner.snapshot().records
    assert record.operation == "observation" and record.outcome == "FAILED"


def test_eager_metrics_initializer_can_import_the_legacy_result(cold_factory):
    cold = cold_factory(eager_metrics=True)
    result = literal_result(cold)
    with capture(cold) as owner:
        report = result.full_report()
    assert report["final_equity"] == 104.0
    assert owner.snapshot().records[0].source == "BacktestResult.full_report"


def test_canonical_sources_and_digests_match_pre_edit_preimages(cold):
    from tests.metrics.source_guard import committed_blob

    original = committed_blob(
        "4009ee45ffebfcc90952dd705268312a5bc62b93", "src/quantbt/metrics/performance.py",
        PERFORMANCE_SHA256,
    ).decode()
    reducers = (
        "full_report", "compute_performance_metrics", "_array_sharpe",
        "_array_returns_for_stats", "_array_daily_equity", "_array_finite_returns",
        "_array_annualization_periods",
    )
    definitions = {node.name: ast.get_source_segment(original, node) + "\n"
                   for node in ast.parse(original).body if isinstance(node, ast.FunctionDef)}
    assert hashlib.sha256("\n".join(definitions[name] for name in reducers).encode()).hexdigest() == DEFINITION_ID
    reviewed = "beac6c842b68b1bca331ee96ef6cbc0a7aaf3eba"
    adopted = committed_blob(reviewed, "src/quantbt/metrics/performance.py", ADOPTED_PERFORMANCE_SHA256).decode()
    adopted_defs = {node.name: ast.get_source_segment(adopted, node) + "\n"
                    for node in ast.parse(adopted).body if isinstance(node, ast.FunctionDef)}
    assert hashlib.sha256("\n".join(adopted_defs[name] for name in reducers).encode()).hexdigest() == ADOPTED_DEFINITION_ID
    source = committed_blob(
        reviewed, "src/quantbt/optimization/meta_selection/observer.py",
        "2e65e3d3d807e487653413fb3cee67c2ef9f080fb1a34e6b7e904c33f4e1b19c",
    ).decode()
    function = next(node for node in ast.parse(source).body
                    if isinstance(node, ast.FunctionDef) and node.name == "canonical_metric_contract")
    preimage = ast.get_source_segment(source, function) + "\n"
    assert hashlib.sha256(preimage.encode()).hexdigest() == CANONICAL_SOURCE_SHA256
    before = cold.observer.canonical_metric_contract()
    with capture(cold) as owner:
        literal_result(cold).full_report()
        after = cold.observer.canonical_metric_contract()
    assert before == after
    reducers = (*reducers[:4], "_array_return_sample", *reducers[4:])
    current = [inspect.getsource(getattr(cold.performance, name)) for name in reducers]
    current.append(inspect.getsource(cold.observer.capital_return_sample_end))
    assert after.definition_id == hashlib.sha256("\n".join(current).encode()).hexdigest()
    assert after.activity_definition_id == ACTIVITY_ID
    assert len(owner.snapshot().records) == 1
