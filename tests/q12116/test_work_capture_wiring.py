"""Exact production method bodies with test doubles, never financial execution."""
import ast
from contextlib import contextmanager
import hashlib
import importlib.util
from pathlib import Path
from types import MethodType, ModuleType, SimpleNamespace
import sys
import time
from typing import Mapping

import numpy as np
import pandas as pd
import pytest

from quantbt.backends._financial_wfo_ownership import claim_financial_wfo_actor
from quantbt.optimization.wfo_work_lineage import generation_cursor, finish_generation
from quantbt.optimization.work_lineage import account_scope

ROOT = Path(__file__).resolve().parents[2]
REVISION = "a" * 64
SPEC = importlib.util.spec_from_file_location("_q12116_work_capture_wiring_cold",
    ROOT / "src/quantbt/optimization/work_capture.py")
capture_module = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = capture_module
SPEC.loader.exec_module(capture_module)
capture_actual_work, current_capture, work_span = (capture_module.capture_actual_work,
    capture_module.current_capture, capture_module.work_span)


def definitions(path, names, namespace):
    tree = ast.parse((ROOT / path).read_bytes())
    selected = [node for node in tree.body if getattr(node, "name", None) in names]
    assert {node.name for node in selected} == set(names)
    namespace.setdefault("__name__", "_q121_actual_work_exact_method_witness")
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(ROOT / path), "exec"), namespace)
    return namespace


def prepared_adapter(strategy, index, *, adapter="w1", closed=False, projection_error=False):
    path = ROOT / "src/quantbt/strategies/wfo_prepared.py"
    tree = ast.parse(path.read_bytes())
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
               and node.name == "PreparedWfoStrategyAdapterV1")
    method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "generate")
    helpers = [node for node in tree.body if getattr(node, "name", None) in {
        "_adapter_stats", "_coerce_w1_signal", "_coerce_w2_signal", "PreparedWfoStrategyUnsupported"}]
    namespace = dict(__name__="_q121_actual_work_prepared_method_witness", np=np, pd=pd, Mapping=Mapping,
        current_capture=current_capture, work_span=work_span)
    exec(compile(ast.Module(body=[*helpers, method], type_ignores=[]), str(path), "exec",
        flags=__import__("__future__").annotations.compiler_flag), namespace)
    def project(**kwargs):
        if projection_error:
            raise ValueError("literal projection failure")
        return "literal output"
    owner = SimpleNamespace(_closed=closed, adapter=adapter, prepared=strategy, full_index=index,
        _stats=namespace["_adapter_stats"](), _project=project)
    owner.generate = MethodType(namespace["generate"], owner)
    return owner


def generation(strategy, *, prepared=False, validation_error=False, warmup=False):
    tree = ast.parse((ROOT / "src/quantbt/walkforward.py").read_bytes())
    engine = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "WalkForwardEngine")
    method = next(node for node in engine.body if isinstance(node, ast.FunctionDef)
                  and node.name == "_call_strategy_for_indices")
    @contextmanager
    def isolated(*args, **kwargs):
        yield strategy, {}
    def validate(output, **kwargs):
        if validation_error:
            raise ValueError("literal validation failure")
        return output
    namespace = dict(__name__="_q121_actual_work_exact_method_witness", time=time, pd=pd, hashlib=hashlib,
        generation_cursor=generation_cursor, finish_generation=finish_generation,
        current_capture=current_capture, work_span=work_span, isolated_strategy_instance=isolated,
        _strategy_candidate_id=lambda params: "b" * 64, _config_hash=lambda *a, **k: "c" * 64,
        strategy_fingerprint=lambda value: "d" * 64, _complete_data_hash=lambda value: "e" * 64,
        derive_strategy_seed=lambda **kwargs: 731, validate_walkforward_strategy_output=validate,
        _slice_strategy_data_for_index=lambda data, index: data)
    exec(compile(ast.Module(body=[method], type_ignores=[]), "<exact-wfo-method>", "exec",
                 flags=__import__("__future__").annotations.compiler_flag), namespace)
    index = pd.date_range("2022-01-01", periods=3, tz="UTC")
    lifecycle, profiles = [], []
    self = SimpleNamespace(config=SimpleNamespace(optimization_schedule="global", random_seed=731,
        strategy_lifecycle_policy="literal", intent_contract=None), strategy=strategy,
        _append_lifecycle_record=lifecycle.append, _profile_add=lambda *a, **k: profiles.append((a, k)))
    if prepared:
        self._prepared_wfo_strategy_adapter = prepared_adapter(strategy, index)
    fold = SimpleNamespace(fold_id=7, train_start=index[0], train_end=index[-1],
        warmup_index=index[:1] if warmup else index[:0])
    invoke = MethodType(namespace[method.name], self)
    return lambda: invoke(object(), {"alpha": 1}, index, index, fold), lifecycle, profiles


@pytest.mark.parametrize("method", ["build_signal", "generate_signal", "__call__", "prepared"])
@pytest.mark.parametrize("outcome", ["COMPLETE", "FAILED", "CANCELLED"])
def test_actual_generation_delegates_are_counted_before_success_or_failure(method, outcome):
    calls = []
    def delegated(self, **kwargs):
        calls.append(kwargs)
        if outcome == "FAILED":
            raise ValueError("private strategy details must not enter telemetry")
        if outcome == "CANCELLED":
            raise KeyboardInterrupt("literal cancellation")
        return np.zeros(3) if method == "prepared" else "literal output"
    cls = type("Strategy", (), {"generate" if method == "prepared" else method: delegated})
    invoke, _, _ = generation(cls(), prepared=method == "prepared")
    with capture_actual_work(run_id="generation", producer_revision=REVISION) as capture:
        if outcome == "COMPLETE":
            assert invoke() == "literal output"
        else:
            with pytest.raises(KeyboardInterrupt if outcome == "CANCELLED" else RuntimeError):
                invoke()
    rows = capture.snapshot().metadata()["records"]
    assert len(calls) == len(rows) == 1
    assert rows[0]["kind"] == "strategy_evaluation" and rows[0]["outcome"] == outcome
    assert rows[0]["request_contract"] is None


def test_failed_warmup_is_not_a_generation_dispatch():
    class Strategy:
        def warmup(self, **kwargs): raise ValueError("literal warmup failure")
        def build_signal(self, **kwargs): raise AssertionError("must not run")
    invoke, _, _ = generation(Strategy(), warmup=True)
    with capture_actual_work(run_id="warmup", producer_revision=REVISION) as capture:
        with pytest.raises(RuntimeError, match="warmup failure"):
            invoke()
    assert capture.snapshot().metadata()["records"] == []


def test_validation_failure_does_not_erase_the_actual_successful_dispatch():
    strategy = SimpleNamespace(generate=lambda **kwargs: np.zeros(3))
    invoke, _, _ = generation(strategy, prepared=True, validation_error=True)
    with capture_actual_work(run_id="validation", producer_revision=REVISION) as capture:
        with pytest.raises(RuntimeError, match="validation failure"):
            invoke()
    assert capture.snapshot().metadata()["records"][0]["outcome"] == "COMPLETE"


@pytest.mark.parametrize("adapter", ["w1", "w2"])
@pytest.mark.parametrize("failure", ["closed", "shape", "projection", None])
def test_real_prepared_adapter_checks_do_not_become_user_dispatch_failures(adapter, failure):
    index = pd.date_range("2022-01-01", periods=3, tz="UTC")
    calls = []
    def generate(**kwargs):
        calls.append(kwargs)
        return np.zeros(2 if failure == "shape" else 3)
    user = SimpleNamespace(generate=generate, generate_batch=lambda **kwargs: np.asarray([generate(**kwargs)]))
    owner = prepared_adapter(user, index, adapter=adapter, closed=failure == "closed",
        projection_error=failure == "projection")
    with capture_actual_work(run_id="prepared", producer_revision=REVISION) as capture:
        if failure:
            with pytest.raises((RuntimeError, ValueError, NotImplementedError)):
                owner.generate(params={"x": 1}, fold_id=7, expected_index=index, context="literal")
        else:
            assert owner.generate(params={"x": 1}, fold_id=7, expected_index=index, context="literal") == "literal output"
    rows = capture.metadata()["records"]
    assert len(rows) == len(calls) == (0 if failure == "closed" else 1)
    assert all(row["outcome"] == "COMPLETE" for row in rows)
    if calls:
        assert calls[0] == ({"params": {"x": 1}, "fold_id": 7} if adapter == "w1" else
                            {"params_matrix": ({"x": 1},), "fold_id": 7})


def test_prepared_argument_failure_precedes_user_dispatch():
    index = pd.date_range("2022-01-01", periods=3, tz="UTC")
    owner = prepared_adapter(SimpleNamespace(generate=lambda **kwargs: pytest.fail("must not dispatch")), index)
    with capture_actual_work(run_id="arguments", producer_revision=REVISION) as capture:
        with pytest.raises(TypeError):
            owner.generate(params=None, fold_id=7, expected_index=index, context="literal")
    assert capture.snapshot().records == ()


def test_disabled_generation_preserves_output_lifecycle_and_profile():
    class Strategy:
        def build_signal(self, **kwargs): return "literal output"
    invoke, lifecycle, profiles = generation(Strategy())
    assert invoke() == "literal output" and len(lifecycle) == len(profiles) == 1
    assert current_capture() is None


def callback_class():
    policy = definitions("src/quantbt/backends/_financial_callback.py", {"FinancialCallbackPolicy"}, {})
    return definitions("src/quantbt/backends/financial_wfo_runtime.py", {"_PermittedFinancialCallbacks"},
        dict(work_span=work_span, current_capture=current_capture,
             FinancialCallbackPolicy=policy["FinancialCallbackPolicy"]))["_PermittedFinancialCallbacks"]


@pytest.mark.parametrize("raises", [False, True])
def test_callback_gate_counts_actual_user_not_suppressed_boundaries(raises):
    calls = []
    def callback(context):
        calls.append(context.received_at)
        if raises:
            raise LookupError("literal callback failure")
        return (context.received_at,)
    guarded = callback_class()(SimpleNamespace(on_order_event=callback),
        (SimpleNamespace(first_action_at_ns=10, closing_at_ns=20),))
    with capture_actual_work(run_id="callback", producer_revision=REVISION) as capture:
        for at in (0, 9, 20, 21):
            assert guarded.on_order_event(SimpleNamespace(received_at=at)) == ()
        if raises:
            with pytest.raises(LookupError): guarded.on_order_event(SimpleNamespace(received_at=10))
        else:
            assert guarded.on_order_event(SimpleNamespace(received_at=10)) == (10,)
    rows = capture.snapshot().metadata()["records"]
    assert calls == [10] and len(rows) == 1 and rows[0]["kind"] == "user_callback"
    assert rows[0]["outcome"] == ("FAILED" if raises else "COMPLETE")


def financial_method(monkeypatch, *, fails=None, callback=False):
    endpoint = ModuleType("quantbt.endpoint")
    endpoint.QuantBTEndpoint = lambda config: "literal endpoint, not an account"
    economics = ModuleType("quantbt.core.financial_wfo_economics")
    economics.financial_wfo_economics_identity = lambda request: "e" * 64
    metric = ModuleType("quantbt.metrics.financial_wfo")
    metric.financial_wfo_request_identity = lambda request: "f" * 64
    for name, module in ((endpoint.__name__, endpoint), (economics.__name__, economics), (metric.__name__, metric)):
        monkeypatch.setitem(sys.modules, name, module)
    calls = []
    def action(phase):
        calls.append(phase)
        if fails == phase:
            raise ValueError("literal " + phase + " failure")
    request = SimpleNamespace(observation_plan=SimpleNamespace(grid_times=(2, 3), opening_at=1), as_of=3)

    class Actor:
        def on_order_event(self, context):
            return ()

    def prepare(retention):
        action("prepare")
        def factory():
            action("factory")
            return Actor()
        return SimpleNamespace(request=request, strategy_factory=factory if callback else None, portfolio=None)
    def execute(endpoint, request, *, strategy):
        action("execution")
        return SimpleNamespace(metadata={}, native="native witness, not an owner", observation_history="history")
    def score(*args):
        action("measurement")
        return "literal score"
    def register(result, identity):
        assert result[0] == "native witness, not an owner" and result[-1] == "literal score"
        assert identity in (None, "f" * 64)
    namespace = definitions("src/quantbt/backends/financial_wfo_runtime.py",
        {"_PermittedFinancialCallbacks", "_measure_original_daily_nav", "execute_financial_window"},
        dict(__package__="quantbt.backends", current_capture=current_capture, work_span=work_span,
             account_scope=account_scope, financial_component=lambda request: request,
             FinancialCallbackPolicy=definitions("src/quantbt/backends/_financial_callback.py", {"FinancialCallbackPolicy"}, {})["FinancialCallbackPolicy"],
             execute_financial_wfo_account=execute, score_financial_wfo=score,
             register_financial_result=register, claim_financial_wfo_actor=claim_financial_wfo_actor,
             FinancialWfoResultV1=lambda *args: args, MappingProxyType=__import__("types").MappingProxyType))
    window = SimpleNamespace(prepare=prepare, parts=(), route="event_driven", source_signature="b" * 64,
        schema="literal_window", period=SimpleNamespace(opening_at_ns=1, closing_at_ns=3, first_action_at_ns=2))
    return lambda: namespace["execute_financial_window"](SimpleNamespace(report_level="score"), window), calls


@pytest.mark.parametrize("fails,phase,bound", [("prepare", "prepare", False), ("factory", "prepare", True),
    ("execution", "execution", True), ("measurement", "measurement", True), (None, "measurement", True)])
def test_financial_intent_retained_before_preparation_and_distinct_failure_phases(monkeypatch, fails, phase, bound):
    invoke, calls = financial_method(monkeypatch, fails=fails, callback=True)
    with capture_actual_work(run_id="financial", producer_revision=REVISION) as capture:
        if fails:
            with pytest.raises(ValueError, match="literal .* failure"): invoke()
        else:
            result = invoke()
            assert result[0] == "native witness, not an owner" and result[-1] == "literal score"
    rows = capture.snapshot().metadata()["records"]
    assert len(rows) == 1 and rows[0]["phase"] == phase
    assert rows[0]["request_contract"] == ("f" * 64 if bound else None)
    assert rows[0]["outcome"] == ("FAILED" if fails else "COMPLETE")
    assert calls[0] == "prepare"


def test_financial_disabled_path_never_computes_a_new_capture_identity(monkeypatch):
    invoke, calls = financial_method(monkeypatch)
    sys.modules["quantbt.metrics.financial_wfo"].financial_wfo_request_identity = lambda request: pytest.fail(
        "capture-disabled path must not fingerprint for telemetry")
    assert invoke()[-1] == "literal score"
    assert calls == ["prepare", "execution", "measurement"]
