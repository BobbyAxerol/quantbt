"""Exact scalar endpoint branch with authored delegates, no account execution."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS

import pandas as pd
import pytest

from quantbt.optimization.work_capture import capture_actual_work, work_span
from quantbt.optimization.work_lineage import active_task_ids
from quantbt.optimization.wfo_work_lineage import scalar_deployment_scope

ROOT = Path(__file__).resolve().parents[2]
SHA = "a" * 64


def exact_scalar_branch():
    path = ROOT / "src/quantbt/endpoint.py"
    tree = ast.parse(path.read_bytes())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "QuantBTEndpoint")
    method = next(n for n in cls.body if getattr(n, "name", None) == "_run_walk_forward_with_scorer")
    branch = next(n for n in method.body if isinstance(n, ast.If)
        and isinstance(n.test, ast.Compare) and isinstance(n.test.left, ast.Name)
        and n.test.left.id == "target_mode" and any(isinstance(c, ast.Name)
            and c.id == "EXECUTION_ROUTES" for c in n.test.comparators))
    while len(branch.orelse) == 1 and isinstance(branch.orelse[0], ast.If):
        branch = branch.orelse[0]
    namespace = dict(__name__="_authored_scalar_deployment", __package__="quantbt", pd=pd)
    return path, branch.orelse, namespace


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("native_pct", [False, True])
@pytest.mark.parametrize("fails", [False, True])
def test_scalar_branch_binds_one_deployment_and_preserves_delegate(enabled, native_pct, fails):
    path, nodes, namespace = exact_scalar_branch()
    seen = []
    result = NS(metadata={})
    def delegate(**kwargs):
        seen.append((active_task_ids(), kwargs))
        if fails: raise LookupError("authored final delegate failure")
        return result
    owner = NS(config=NS(target_runtime="rust", symbols=["A"]),
        _run_single=delegate, _run_pct_equity_transition_native=delegate)
    index = pd.date_range("2022", periods=3, tz="UTC")
    signal = pd.Series([0., 1., 0.], index=index)
    data = object()
    namespace.update(self=owner, target_mode="pct_equity" if native_pct else "signal_notional",
        stitched=signal, data=data, datetime_index=index, symbols=["A"], account_policy="carry_position",
        wf_config=NS(optimization_schedule="global", metadata={"native_prepared_wfo": "require"}),
        _normalize_single_data=lambda **kw:(data, index, signal))
    with capture_actual_work(run_id="scalar-final", producer_revision=SHA, lineage=enabled) as capture:
        with work_span("strategy_evaluation", "authored.selected_generation") as generation:
            generation_id = generation.id
        namespace["engine"] = NS(_work_deployment_generation_ids=(generation_id,))
        code = compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])), str(path), "exec")
        if fails:
            with pytest.raises(LookupError, match="authored final delegate failure"):
                exec(code, namespace)
        else:
            exec(code, namespace)
            assert namespace["result"] is result
    assert len(seen) == 1 and seen[0][0] == ((1,) if enabled else ())
    if enabled:
        plan = capture.source_plan_snapshot()
        assert len(plan.logical_tasks) == 1
        task = plan.logical_tasks[0]
        assert task.role == "deployment" and task.generation_ids == (1,)
        assert task.outcome == ("FAILED" if fails else "COMPLETE")
    else:
        assert capture.source_plan_snapshot() is None
    kwargs = seen[0][1]
    if native_pct:
        assert kwargs == dict(frame=data, idx=index, signal=signal, symbols=["A"])
    else:
        assert kwargs == dict(data=data, signal=signal, signal_col=None, datetime_index=index, symbols=["A"])


def test_disabled_scope_never_reads_engine_state():
    class Forbidden:
        @property
        def _work_deployment_generation_ids(self):
            raise AssertionError("disabled scope accessed generation state")
    with scalar_deployment_scope(Forbidden(), schedule=object(), target_mode=object(), account_policy=object()):
        assert active_task_ids() == ()
