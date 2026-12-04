"""Full generic packet custody for the additive scalar subtree, no native."""
from types import SimpleNamespace as NS
from types import ModuleType
import ast
from contextlib import contextmanager
import json
from pathlib import Path
import sys

import numpy as np
import pytest

from tools.q121_runtime.native_work167_public_oracle import packet, work_snapshot, check_retention


def source():
    values = dict(schema_version=1,account_owner=1,account_generation=0,
        fill_definition="committed_nonzero_execution_fill_events_v1",
        command_definition="submitted_execution_commands_including_rejected_v1",
        scored_bar_definition="actually_executed_scoring_bars_v1",original_nonzero_fills=0,
        order_contract=False,submitted_commands=None,command_status="NOT_APPLICABLE",
        static_external_submissions=0,callback_submissions=0,typed_callback_submissions=0,
        algorithm_submissions=0,package_submissions=0,bar_controller_submissions=0,
        atomic_package_submissions=0,bar_controller_contract=False,scored_bars=None,
        scored_bars_status="NOT_APPLICABLE",
        scored_bars_reason="EVENT_ONLY_FINANCIAL_OWNER_HAS_NO_SCORING_BAR_POPULATION_V1",capture_complete=True)
    array = np.array([0,0],dtype=np.uint32);array.setflags(write=False)
    native = NS(actual_work=NS(**values),balance_keys=array,status="COMPLETE",nav=1000.0)
    return NS(native=native,metadata=dict(synthetic=True),observation_history=None)


@pytest.mark.parametrize("failed", [False,True])
def test_scalar_tree_and_full_error_are_saved_before_cold_checks(tmp_path, failed):
    result=source();error=None
    if failed:
        error=RuntimeError("registered cold-only failure")
        error.quantbt_financial_partial=result.native
    saved,manifest=packet(tmp_path/"case"/"packet",result,binding=dict(case="cold",sha256="a"*64),
        error=error,kind="synthetic_test")
    work=work_snapshot(saved.result.native)
    assert work.original_nonzero_fills==0 and work.command_status=="NOT_APPLICABLE"
    assert manifest["complete_output"] and bool(saved.result.exception)==failed
    assert saved.result.native.balance_keys.tolist()==[0,0]
    result.native.actual_work.account_owner=999
    assert work.account_owner==1


def test_unknown_or_missing_snapshot_field_cannot_be_silently_lost(tmp_path):
    result=source();result.native.actual_work.unknown_field="retained"
    saved,_=packet(tmp_path/"case"/"packet",result,binding=dict(case="cold"),kind="synthetic_test")
    assert saved.result.native.actual_work.unknown_field=="retained"
    with pytest.raises(ValueError,match="full cold scalar"):
        work_snapshot(saved.result.native)


@pytest.mark.parametrize("case", ["FACTS_SCORE","FACTS_COMPACT","FACTS_AUDIT"])
def test_retention_checks_nonzero_authority_and_real_omission(case):
    audit=case=="FACTS_AUDIT"
    native=NS(posting_count=9,accepted_operations=3,duplicate_operations=1,audit_posting_rows=9 if audit else 0,
        posting_metadata=np.zeros(63 if audit else 0,dtype=np.int64),
        posting_counts=np.zeros(18 if audit else 0,dtype=np.int64))
    check_retention(native,case)
    native.audit_posting_rows=0 if audit else 9
    with pytest.raises(ValueError):check_retention(native,case)


def test_source_budget_subtotal_is_enforced_before_launch(tmp_path):
    from tools.q121_runtime.native_work167_public_run import source_allowance
    out=tmp_path/"commands/pure";out.mkdir(parents=True)
    (out/"receipt.json").write_text(json.dumps(dict(wall_seconds=596)))
    with pytest.raises(ValueError,match="source command subtotal"):
        source_allowance(NS(lane=tmp_path),"architecture")
    assert source_allowance(NS(lane=tmp_path),"native-build")==900


@pytest.mark.parametrize("auxiliary", ["result","capture","close"])
def test_raw_rejection_keeps_original_across_auxiliary_failure(monkeypatch,auxiliary):
    path=Path(__file__).resolve().parents[2]/"tools/q121_runtime/native_work167_public_worker.py"
    tree=ast.parse(path.read_bytes());node=next(n for n in tree.body if getattr(n,"name",None)=="raw_rejection")
    namespace=dict(__name__="_native_work_raw_cold",require=lambda value,why:None)
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),"exec"),namespace)
    original=ValueError("registered raw rejection")
    partial=NS(actual_work="literal partial")
    class Owner:
        def advance_orders(self):return NS()
        def financial_actual_work_snapshot(self):raise RuntimeError("active read denied")
        def submit_orders(self,commands):raise original
        def financial_result(self):
            if auxiliary=="result":raise RuntimeError("result failed")
            return partial
        def close(self):
            if auxiliary=="close":raise RuntimeError("close failed")
    class Work:
        def call(self,name,delegate,*args):return delegate(*args)
        def recover(self,owner,error):pass
        def result(self,value):
            if auxiliary=="capture":raise RuntimeError("capture failed")
        def cleanup_failed(self,error):pass
    @contextmanager
    def scope(*args):yield Work()
    for name,attrs in (("quantbt.optimization.financial_work_capture",dict(financial_execution_work=scope)),
        ("quantbt.optimization.work_capture",dict(_safe_note=lambda error,note:None))):
        shim=ModuleType(name);shim.__dict__.update(attrs);monkeypatch.setitem(sys.modules,name,shim)
    module=NS(NativeFeedbackSessionCore=NS(from_financial_request=lambda request:Owner()))
    with pytest.raises(ValueError) as raised:namespace["raw_rejection"](NS(),module)
    assert raised.value is original
    if auxiliary!="result":assert original.quantbt_financial_partial is partial


def test_request_mutation_guard_is_after_packet_and_capture_exit_is_in_exception_scope():
    source=(Path(__file__).resolve().parents[2]/"tools/q121_runtime/native_work167_public_worker.py").read_text()
    tree=ast.parse(source);method=next(n for n in tree.body if getattr(n,"name",None)=="execute")
    calls=[n for n in ast.walk(method) if isinstance(n,ast.Call)]
    packet_line=next(n.lineno for n in calls if isinstance(n.func,ast.Name) and n.func.id=="packet")
    unchanged_guard=next(n.lineno for n in calls if isinstance(n.func,ast.Name) and n.func.id=="require"
        and n.args and isinstance(n.args[0],ast.Name) and n.args[0].id=="unchanged")
    assert unchanged_guard>packet_line
    assert any(isinstance(n,ast.Try) and n.handlers and any(isinstance(c,ast.With)
        and "capture_actual_work" in ast.unparse(c.items[0].context_expr) for c in n.body) for n in ast.walk(method))
