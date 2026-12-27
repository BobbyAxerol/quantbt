"""Exact backend method body with literal outputs, never a real account/JIT."""
import ast
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from quantbt.backends.linear_package_preflight import _ATOMIC_ADMISSION
from quantbt.backends.numba_unit_observation import observe_numba_units_backend, activate_numba_unit
from quantbt.core.capital_returns import (
    POSITIVE_CAPITAL_PREFIX, capital_prefix_returns, retain_capital_prefix_on_deficit,
)
from quantbt.optimization.work_lineage import task_scope
from tests.metrics.source_guard import committed_blob
from tests.q12116.test_numba_unit_capture import scope, ready


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/quantbt/backends/native_vectorized.py"


def method(text):
    cls = next(n for n in ast.parse(text).body if isinstance(n, ast.ClassDef) and n.name == "NativeVectorizedBackend")
    return next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "_run_target_arrays")


@pytest.fixture
def backend(monkeypatch):
    state = NS(calls=[], reports=[], quantize_error=None, metric_error=None, scalar_ctor_error=None, rust=False,
        capital=20000., owner=None)
    constraints = NS(qty_step=np.array([0.]), min_qty=np.array([0.]), min_notional=np.array([0.]),
        as_dict=lambda: {"BTC": {"qty_step": 0., "min_qty": 0., "min_notional": 0.}})
    outputs = (np.array([20000., 20100., 20200.]), np.array([[0.], [1.], [0.]]),
        np.array([0., .1, .1]), np.array([0., 100., 100.]), np.array([0., .2, 0.]),
        np.array([0., 33., 0.]), np.array([0., .5, 0.]), np.zeros(3, dtype="int64"),
        np.zeros(3, dtype="int64"), False, -1, 0)

    def fake_dispatcher(**kwargs):
        state.calls.append(kwargs)
        if "work" in kwargs:
            ready(kwargs["work"])
        return outputs

    def quantize(target, *args, **kwargs):
        if state.quantize_error is not None: raise state.quantize_error
        return target

    def metrics(**kwargs):
        state.reports.append(kwargs)
        if state.owner is not None:
            row, = state.owner.numba_unit_snapshot().records
            assert row.owner is not None and row.dispatch_outcome == "COMPLETE" and not row.closed
        if state.metric_error is not None: raise state.metric_error
        return dict(sharpe=1.5, max_drawdown_pct=2.)

    def scalar_result(**kwargs):
        if state.scalar_ctor_error is not None: raise state.scalar_ctor_error
        return NS(**kwargs)

    performance = ModuleType("quantbt.metrics.performance")
    performance.compute_performance_metrics = metrics
    monkeypatch.setitem(sys.modules, "quantbt.metrics.performance", performance)
    from quantbt.core.bankruptcy import disclose_funding_floor

    namespace = dict(__name__="_cold_numba_backend", __package__="quantbt.backends", np=np, pd=pd,
        observe_numba_units_backend=observe_numba_units_backend, activate_numba_unit=activate_numba_unit,
        POSITIVE_CAPITAL_PREFIX=POSITIVE_CAPITAL_PREFIX, capital_prefix_returns=capital_prefix_returns,
        retain_capital_prefix_on_deficit=retain_capital_prefix_on_deficit,
        disclose_funding_floor=disclose_funding_floor,
        _ATOMIC_ADMISSION=_ATOMIC_ADMISSION,
        _engine_units_v2=fake_dispatcher, build_quantity_constraints=lambda *a, **kw: constraints,
        quantize_target_units_matrix=quantize, BacktestResultV2=lambda **kw: NS(**kw),
        BacktestScalarScoreResult=scalar_result, capacity_metadata=lambda *a: {})
    isolated = ast.Module(body=[ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0),
        method(SOURCE.read_text())], type_ignores=[])
    exec(compile(ast.fix_missing_locations(isolated), str(SOURCE), "exec"), namespace)

    class Backend:
        _run_target_arrays = namespace["_run_target_arrays"]
        @property
        def config(self):
            return NS(account=NS(initial_capital=state.capital, leverage=3., maintenance_ratio=.005, base_currency="USD"),
                execution=NS(slippage_rate=0., slippage_bps=0.), fee_rate=.0004, use_funding=True)
        def _per_symbol_array(self, value, symbols, default): return np.full(len(symbols), default if value is None else value)
        def _use_rust_target_runtime(self, kind): return state.rust
        def _close_target_metadata(self, **kwargs): return dict(clock="ORIGINAL_LITERAL_SOURCE_FIXTURE")
        def _fee_rate_metadata(self, values, symbols): return float(values[0])
        def _rust_target_payload(self, **kwargs):
            payload = NS(equity=outputs[0], positions=outputs[1], fees=outputs[2], turnover=outputs[3],
                funding=outputs[4], initial_margin=outputs[5], maintenance_margin=outputs[6],
                direct_target_rejected_by_bar=outputs[7], direct_target_reject_code_by_bar=outputs[8],
                liquidated=outputs[9], liquidation_bar=outputs[10], liquidation_reason=outputs[11])
            return payload, {"literal": True}, {"literal": True}

    def run(**options):
        idx = pd.date_range("2020-01-01", periods=3, tz="UTC")
        matrix = np.full((3, 1), 100.)
        return Backend()._run_target_arrays(idx=idx, symbol_list=["BTC"], closes_m=matrix,
            highs_m=matrix, lows_m=matrix, target_m=np.array([[0.], [1.], [0.]]),
            funding_m=np.zeros((3, 1)), is_funding=np.zeros(3, dtype=bool), **options)
    return state, outputs, run


@pytest.mark.parametrize("scalar,attribution", [(False, False), (False, True), (True, False), (True, True)])
def test_literal_scalar_full_attribution_outputs_keep_original_order_and_freeze_before_report(backend, scalar, attribution):
    state, outputs, run = backend
    with scope() as owner:
        state.owner = owner if scalar else None
        with task_scope("candidate_is"):
            result = run(_scalar_score_trading_days=365 if scalar else None, _retain_account_attribution=attribution)
    row, = owner.numba_unit_snapshot().records
    assert row.closed and row.dispatches == 1 and row.adapter_exception_type is None
    assert len(state.calls) == 1 and (state.calls[0]["attribution"] is not None) == attribution
    assert row.request_sha256 is not None and row.owner is not None
    if scalar:
        assert result.final_equity == outputs[0][-1] and result.metrics == dict(sharpe=1.5, max_drawdown_pct=2.)
        assert len(state.reports) == 1
    else:
        assert result.equity.to_numpy().tobytes() == outputs[0].tobytes()
        assert result.positions.to_numpy().tobytes() == outputs[1].tobytes()
        assert ("_executed_account_attribution" in result.metadata) == attribution


def test_actual_integer_capital_is_not_cast_in_the_original_dispatcher(backend):
    state, outputs, run = backend
    state.capital = 20000
    with scope() as owner:
        with task_scope("deployment"): run()
    assert type(state.calls[0]["init_capital"]) is int and state.calls[0]["init_capital"] == state.capital
    assert owner.numba_unit_snapshot().records[0].owner is not None


def test_quantization_failure_keeps_pre_dispatch_intent_and_no_kernel(backend):
    state, outputs, run = backend
    error = ValueError("literal quantization error"); state.quantize_error = error
    with scope() as owner:
        with pytest.raises(ValueError) as caught:
            with task_scope("candidate_is"): run()
    row, = owner.numba_unit_snapshot().records
    assert caught.value is error and state.calls == [] and row.dispatches == 0
    assert row.request_sha256 is None and row.preparation_exception_type == "builtins.ValueError"


@pytest.mark.parametrize("where", ["metric_error", "scalar_ctor_error"])
def test_post_dispatch_failure_preserves_original_tuple_without_rerun(backend, where):
    state, outputs, run = backend
    error = RuntimeError("literal post-dispatch failure"); setattr(state, where, error)
    with scope() as owner:
        state.owner = owner
        with pytest.raises(RuntimeError) as caught:
            with task_scope("candidate_is"): run(_scalar_score_trading_days=365)
    row, = owner.numba_unit_snapshot().records
    assert caught.value is error and len(state.calls) == 1
    assert row.dispatch_outcome == "COMPLETE" and row.adapter_exception_type == "builtins.RuntimeError"
    assert row.owner is not None and error.quantbt_numba_unit_original_return is outputs


def test_rust_branch_is_not_a_numba_invocation(backend):
    state, outputs, run = backend; state.rust = True
    with scope() as owner:
        with task_scope("deployment"): result = run()
    assert owner.numba_unit_snapshot().records == () and state.calls == []
    assert result.metadata["target_runtime"] == "rust_direct_target_v1"


def test_disabled_backend_keeps_original_keyword_call_without_work_buffer(backend):
    state, outputs, run = backend
    run()
    assert len(state.calls) == 1 and "work" not in state.calls[0]


def test_rust_body_and_original_financial_adaptation_ast_unchanged():
    import json
    import hashlib
    pre = ROOT / "tests/q12116/fixtures/actual_work_source_baselines.json"
    raw = pre.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "ec38acd789bf8b8ead3f05868bf4892c826aaf5be392820aceb03e5f8af2c98f"
    baseline = json.loads(raw)["files"]["src/quantbt/backends/native_vectorized.py"]
    assert baseline["original_source_sha256"] == "b327a75a1d5ffe4246de6d6915d2b982f8c5110d021f11dfc17557eab4fcd7ad"
    original = ast.parse(baseline["definition"]).body[0]
    integrated = committed_blob(
        "9fe2ac0c6b75cbdb868ccb75564cd9a0f9a30782", "src/quantbt/backends/native_vectorized.py",
        "2a5c454cc9dc6c8589cf7a1d093589af4918bb4fb997b3858705346d7c3cda94",
    )
    current = method(integrated)
    dump = lambda value: ast.dump(value, include_attributes=False)
    old_branch = next(n for n in original.body if isinstance(n, ast.If) and isinstance(n.test, ast.Name) and n.test.id == "use_rust_target")
    new_branch = next(n for n in current.body if isinstance(n, ast.If) and isinstance(n.test, ast.Name) and n.test.id == "use_rust_target")
    assert [dump(n) for n in old_branch.body] == [dump(n) for n in new_branch.body]
    assert ast.unparse(current.decorator_list[0]) == "observe_numba_units_backend"
    current.decorator_list = []
    new_branch.orelse = [n for n in new_branch.orelse if not (
        isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in {"numba_unit", "kernel"}
        or isinstance(n, ast.If) and ast.unparse(n.test) == "numba_unit is not None")]
    call = next(n for n in ast.walk(new_branch) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "kernel")
    call.func.id = "_engine_units_v2"
    assert dump(current) == dump(original)
