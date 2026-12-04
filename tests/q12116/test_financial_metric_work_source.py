"""Authored source-only dispatch gates; NOT_RUN until Main seals all writers.

Real neutral recorder and extracted boundaries, with literal score/result
doubles only: no SDK, financial scorer, account, native, fork or optimizer.
"""
from __future__ import annotations

import ast
import builtins
from contextlib import nullcontext
from dataclasses import dataclass, replace
import importlib.util
import math
import os
from pathlib import Path
import sys
from types import MappingProxyType, ModuleType, SimpleNamespace as NS
from unittest.mock import Mock

import pytest


SOURCE = Path(__file__).resolve().parents[2] / "src/quantbt"
REVISION, REQUEST, OUTER, PARENT, METRIC, SCORE, ECONOMICS, INPUT, OUTPUT = (
    letter * 64 for letter in "abcdef012"
)
MEASUREMENT = "FinancialWfo.original_daily_nav_measurement"
OBSERVATION = "FinancialMetricAdapterV1.observe"


def tree(path):
    return ast.parse((SOURCE / path).read_bytes())


def named(nodes, name):
    return next(node for node in nodes if getattr(node, "name", None) == name)


def extract(nodes, path, namespace):
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE / path), "exec"), namespace)


@pytest.fixture
def cold(monkeypatch):
    package = "_q12116_financial_metric_source"
    for suffix in ("", ".metrics", ".backends", ".optimization", ".optimization.meta_selection"):
        module = ModuleType(package + suffix)
        module.__path__ = []
        monkeypatch.setitem(sys.modules, module.__name__, module)
    original_import = builtins.__import__

    def guarded(name, globals=None, locals=None, fromlist=(), level=0):
        assert name.split(".")[0] not in {
            "quantbt", "_quantbt_native", "numpy", "pandas", "numba", "optuna",
        }, name
        resolved = (importlib.util.resolve_name("." * level + name, globals["__package__"])
                    if level else name)
        if resolved.startswith(package + "."):
            assert resolved in sys.modules, "unexpected source import: " + resolved
        return original_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", guarded)
    monkeypatch.setattr(os, "register_at_fork", lambda **kwargs: None, raising=False)
    spec = importlib.util.spec_from_file_location(package + ".metrics.work_capture",
        SOURCE / "metrics/work_capture.py")
    work = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, work)
    spec.loader.exec_module(work)
    for name in ("work_capture", "reactive_result_report_work"):
        spec = importlib.util.spec_from_file_location(package + ".optimization." + name,
            SOURCE / "optimization" / (name + ".py"))
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
    path = "backends/financial_wfo_runtime.py"
    runtime = ModuleType(package + ".backends.financial_wfo_runtime")
    runtime.__package__ = package + ".backends"
    runtime.score_financial_wfo = Mock(side_effect=AssertionError("financial scorer must be a spy"))
    monkeypatch.setitem(sys.modules, runtime.__name__, runtime)
    extract([named(tree(path).body, "_measure_original_daily_nav")], path, vars(runtime))
    return NS(package=package, work=work, runtime=runtime)


def capture(cold, **options):
    return cold.work.capture_metric_work(run_id="financial-dispatch-only",
        producer_revision=REVISION, **options)


class Opaque:
    def __getattribute__(self, name):
        raise AssertionError("dispatch inspected an argument: " + name)


@pytest.mark.parametrize("enabled", [False, True])
def test_original_measurement_is_delegated_once_with_exact_objects(cold, monkeypatch, enabled):
    args, result, calls = tuple(Opaque() for _ in range(4)), Opaque(), []

    def original(*received):
        assert all(actual is expected for actual, expected in zip(received, args))
        assert len(received) == len(args)
        calls.append(received)
        if enabled:
            record, = owner.snapshot().records
            assert (record.source, record.operation, record.outcome) == (
                MEASUREMENT, "observation", "PARTIAL")
        return result

    cold.runtime.score_financial_wfo = original
    start = Mock(side_effect=AssertionError("disabled recorder was entered"))
    if not enabled:
        monkeypatch.setattr(cold.work._Capture, "_start", start)
    with capture(cold) if enabled else nullcontext(None) as owner:
        assert cold.runtime._measure_original_daily_nav(*args,
            binding=REQUEST if enabled else Opaque()) is result
    assert len(calls) == 1 and cold.work.current_metric_capture() is None
    if enabled:
        record, = owner.snapshot().records
        assert record.binding == REQUEST and record.outcome == "COMPLETE"
        assert record.parent_id is record.sample_count is record.sample_unit is None
        metadata = owner.snapshot().metadata()
        assert metadata["scored_bars"] is None
        assert metadata["six_counter_complete"] is metadata["whole_study_qualified"] is False
    else:
        start.assert_not_called()


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("error_type", [ArithmeticError, KeyboardInterrupt])
def test_measurement_failure_preserves_exception_identity_without_retry(cold, enabled, error_type):
    error = error_type("literal original failure")
    original = cold.runtime.score_financial_wfo = Mock(side_effect=error)
    args = tuple(object() for _ in range(4))
    with capture(cold) if enabled else nullcontext(None) as owner:
        with pytest.raises(error_type) as caught:
            cold.runtime._measure_original_daily_nav(*args, binding=REQUEST)
    assert caught.value is error and original.call_count == 1
    assert original.call_args.args == args and original.call_args.kwargs == {}
    assert cold.work.current_metric_capture() is None
    if enabled:
        record, = owner.snapshot().records
        assert record.outcome == ("FAILED" if issubclass(error_type, Exception) else "CANCELLED")
        assert record.exception_type == "builtins." + error_type.__name__
        assert record.binding == REQUEST and record.sample_count is None


@pytest.mark.parametrize("parent", [None, PARENT])
@pytest.mark.parametrize("binding", [None, REQUEST])
def test_measurement_binding_is_existing_request_or_inherited_context(cold, parent, binding):
    cold.runtime.score_financial_wfo = Mock(return_value=object())
    with capture(cold, binding=OUTER) as owner:
        with (cold.work.metric_work_scope("literal.parent", "observation", binding=parent)
              if parent else nullcontext()):
            cold.runtime._measure_original_daily_nav(*(object() for _ in range(4)), binding=binding)
    records = owner.snapshot().records
    assert len(records) == 1 + int(parent is not None)
    assert records[-1].binding == (binding or parent or OUTER)
    assert records[-1].parent_id == (1 if parent else None)
    assert cold.runtime.score_financial_wfo.call_count == 1


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("failed", [False, True])
def test_exact_full_report_is_a_single_precomputed_read(cold, enabled, failed):
    path = "backends/financial_wfo_runtime.py"
    parsed = tree(path)
    recorder_imports = [node for node in parsed.body if isinstance(node, ast.ImportFrom)
                       and node.module in {"metrics.work_capture", "optimization.reactive_result_report_work"}]
    method = named(named(parsed.body, "FinancialWfoResultV1").body, "full_report")
    extract([*recorder_imports, method], path, vars(cold.runtime))
    summary = Mock(return_value={"literal_parent": 17})

    class Parent:
        def summary(self):
            return summary(self)

    result_type = type("FinancialWfoResultV1", (Parent,), dict(full_report=cold.runtime.full_report))
    cold.runtime.FinancialWfoResultV1 = result_type
    result = result_type()
    error = LookupError("literal snapshot failure")
    validation = Mock(side_effect=error if failed else None)
    result.score = NS(validate_snapshot=validation, status=NS(value="VALID"), reason=None,
        metric_identity=METRIC, identity=SCORE, raw_sharpe=1.25, total_return=0.1,
        max_drawdown=0.02, mean_return=0.01, sample_count=2, opening_nav=100.0,
        opening_at_ns=0, original_fill_count=3, activity_status="ACTIVE")
    with capture(cold, binding=REQUEST) if enabled else nullcontext(None) as owner:
        if failed:
            with pytest.raises(LookupError) as caught:
                result.full_report(scope="oos")
            assert caught.value is error
        else:
            assert result.full_report(scope="oos") == dict(literal_parent=17,
                performance_status="VALID", performance_reason=None, metric_contract=METRIC,
                metric_identity=SCORE, raw_sharpe=1.25, total_return=0.1, max_drawdown=0.02,
                daily_mean_return=0.01, daily_observations=2, opening_nav=100.0,
                opening_at_ns=0, original_fill_count=3, activity_status="ACTIVE",
                terminal_policy="MARK_AND_RETAIN_OBLIGATIONS_NO_IMPLICIT_FLATTEN")
    validation.assert_called_once_with()
    if failed:
        summary.assert_not_called()
    else:
        summary.assert_called_once_with(result)
    cold.runtime.score_financial_wfo.assert_not_called()
    assert cold.work.current_metric_capture() is None
    if enabled:
        record, = owner.snapshot().records
        assert (record.source, record.operation, record.binding, record.outcome) == (
            "FinancialWfoResultV1.full_report", "report_read", REQUEST, "FAILED" if failed else "COMPLETE")
        assert record.exception_type == ("builtins.LookupError" if failed else None)
        assert record.parent_id is record.sample_count is record.sample_unit is None


@pytest.fixture
def adapter(cold):
    status = NS(VALID=object())
    validation = Mock()

    @dataclass(frozen=True)
    class ScoreDouble:
        identity: str = SCORE
        schema_version: int = 1
        metric_identity: str = METRIC
        opening_at_ns: int = 0
        end_times_ns: tuple = (24, 48)
        opening_nav: float = 100.0
        original_fill_count: int = 3
        physical_times_ns: tuple = ()
        sample_count: int = 2
        raw_sharpe: float = 1.25
        source_identity: str = REQUEST
        status: object = None
        valid: object = None
        sample_status: tuple = ()
        reporting: object = None
        returns: object = None

        def validate_snapshot(self):
            validation()

    class ResultDouble:
        def full_report(self, *args, **kwargs):
            raise AssertionError("precomputed adapter dispatched a report")

    cold.runtime.FinancialWfoResultV1 = ResultDouble
    metric = NS(sample_count=2, coverage=NS(result_identity=REQUEST, producer=METRIC))
    score = ScoreDouble(status=status.VALID, valid=NS(all=lambda: True),
        sample_status=(status.VALID, status.VALID), returns=Opaque(),
        reporting=NS(metric=Mock(return_value=metric)))
    result = ResultDouble()
    result.score = score
    result.metadata = MappingProxyType(dict(financial_wfo_request_identity=REQUEST,
        financial_wfo_source_signature=INPUT, financial_contract="native_currency_v1",
        backend="rust", financial_wfo_economics_id=ECONOMICS, valuation_asof_ns=48,
        wfo_execution_window=dict(schema="financial-wfo-window-v1", route="event_driven",
            account_role="independent_diagnostic", opening_at_ns=0, closing_at_ns=48,
            first_permitted_action_at_ns=1)))
    result.native = NS(order_execution=NS(original_fill_count=3))
    result.observation_history = Opaque()
    period = NS(opening_at_ns=0, closing_at_ns=48, first_action_at_ns=1, daily_grid=(24, 48))
    observation = object()
    path = "optimization/meta_selection/financial_metrics.py"
    parsed = tree(path)
    recorder_import = next(node for node in parsed.body if isinstance(node, ast.ImportFrom)
                           and node.module == "metrics.work_capture")
    namespace = dict(__name__=cold.package + ".optimization.meta_selection.financial_metrics",
        __package__=cold.package + ".optimization.meta_selection", replace=replace, math=math,
        MappingProxyType=MappingProxyType, FinancialWfoScore=ScoreDouble, FinancialWfoStatus=status,
        FINANCIAL_METRIC_CONTRACT_V1=NS(metric_id=METRIC), METRIC_IDENTITY=METRIC,
        MetaRecordError=ValueError, require_digest=Mock(), digest=Mock(return_value=OUTPUT),
        financial_period_for_index=Mock(return_value=period),
        np=NS(array_equal=Mock(side_effect=lambda a, b: a == b), std=Mock(return_value=0.25)),
        MetricObservation=Mock(return_value=observation), _STATUSES={status.VALID: "VALID"})
    extract([recorder_import, named(parsed.body, "FinancialMetricAdapterV1")], path, namespace)
    return NS(cold=cold, adapter=namespace["FinancialMetricAdapterV1"](), result=result,
        namespace=namespace, validation=validation, observation=observation,
        options=dict(expected_index=(1, 48), economics_id=ECONOMICS, input_signature=INPUT))


@pytest.mark.parametrize("enabled", [False, True])
def test_precomputed_adapter_reads_once_and_never_dispatches_financial_scoring(adapter, enabled):
    cold, ns = adapter.cold, adapter.namespace
    with capture(cold, binding=REQUEST) if enabled else nullcontext(None) as owner:
        actual = adapter.adapter.observe(adapter.result, **adapter.options)
    assert actual is adapter.observation
    adapter.validation.assert_called_once_with()
    ns["financial_period_for_index"].assert_called_once_with(adapter.options["expected_index"])
    ns["np"].std.assert_called_once_with(adapter.result.score.returns, ddof=1)
    adapter.result.score.reporting.metric.assert_called_once_with("period.sharpe")
    ns["digest"].assert_called_once_with(dict(metric=METRIC, score=SCORE, source=INPUT,
        request=REQUEST, economics=ECONOMICS, input=INPUT, opening_at_ns=0))
    ns["MetricObservation"].assert_called_once()
    values = ns["MetricObservation"].call_args.kwargs
    assert (values["raw_sharpe"], values["sample_count"], values["metric_contract_id"],
            values["output_ref"], values["verification"]) == (1.25, 2, METRIC, OUTPUT, "original_result")
    cold.runtime.score_financial_wfo.assert_not_called()
    if enabled:
        record, = owner.snapshot().records
        assert (record.source, record.operation, record.binding, record.outcome) == (
            OBSERVATION, "observation", REQUEST, "COMPLETE")
        assert record.sample_count is record.sample_unit is None


@pytest.mark.parametrize("enabled", [False, True])
def test_adapter_exception_identity_and_single_entry_are_preserved(adapter, enabled):
    cold, ns = adapter.cold, adapter.namespace
    error = LookupError("literal precomputed-read failure")
    ns["financial_period_for_index"].side_effect = error
    with capture(cold, binding=REQUEST) if enabled else nullcontext(None) as owner:
        with pytest.raises(LookupError) as caught:
            adapter.adapter.observe(adapter.result, **adapter.options)
    assert caught.value is error
    ns["financial_period_for_index"].assert_called_once_with(adapter.options["expected_index"])
    adapter.validation.assert_not_called()
    ns["MetricObservation"].assert_not_called()
    cold.runtime.score_financial_wfo.assert_not_called()
    if enabled:
        record, = owner.snapshot().records
        assert (record.source, record.operation, record.binding, record.outcome,
                record.exception_type) == (OBSERVATION, "observation", REQUEST, "FAILED", "builtins.LookupError")


def test_runtime_wiring_reuses_identity_and_preserves_original_scorer_arguments():
    runtime = tree("backends/financial_wfo_runtime.py")
    execute = named(runtime.body, "execute_financial_window")
    calls = [node for node in ast.walk(execute) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Name)]
    wrapped, = [node for node in calls if node.func.id == "_measure_original_daily_nav"]
    assert [ast.unparse(arg) for arg in wrapped.args] == [
        "result", "request", "plan.grid_times", "plan.opening_at"]
    assert [(kw.arg, ast.unparse(kw.value)) for kw in wrapped.keywords] == [("binding", "identity")]
    assert not any(node.func.id == "score_financial_wfo" for node in calls)
    identities = [node for node in ast.walk(execute) if isinstance(node, ast.Assign)
                  and any(isinstance(target, ast.Name) and target.id == "identity" for target in node.targets)]
    assert len(identities) == 2
    assert any(isinstance(node.value, ast.Constant) and node.value.value is None for node in identities)
    bound = next(node for node in execute.body if isinstance(node, ast.With))
    work_only = next(node for node in bound.body if isinstance(node, ast.If)
                     and ast.unparse(node.test) == "work is not None")
    assert any(isinstance(node, ast.Assign)
               and ast.unparse(node.value) == "financial_wfo_request_identity(request)" for node in work_only.body)
    assert sum(node.func.id == "financial_wfo_request_identity" for node in calls) == 1
    helper = named(runtime.body, "_measure_original_daily_nav")
    originals = [node for node in ast.walk(helper) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name) and node.func.id == "score_financial_wfo"]
    assert len(originals) == 2  # Mutually exclusive disabled and captured branches.
    assert all([ast.unparse(arg) for arg in node.args] == [
        "result", "request", "grid_times", "opening_at"] and not node.keywords for node in originals)
