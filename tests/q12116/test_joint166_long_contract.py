"""Exact immutable long identity/admission tests, not financial evidence."""
from dataclasses import dataclass
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime import joint166_long_contract as contract
from tools.q121_runtime import joint166_long_lane as lane
from tools.q121_runtime.joint166_identity import canonical_identity


def test_authenticate_actual_frozen_evidence_without_account_or_native():
    census = contract.evidence(lane.ROOT)
    assert census["financial_invocations"] == 0 and len(census["cases"]) == 5
    assert tuple(contract.HASHES) == contract.CASES


@pytest.mark.parametrize("name", contract.CASES)
def test_existing_case_root_always_blocks_financial_retry(tmp_path, name):
    root = tmp_path/name
    contract.fresh_case(root, name)
    root.mkdir()
    with pytest.raises(ValueError, match="financial rerun forbidden"):
        contract.fresh_case(root, name)


def test_unknown_case_and_symlink_are_not_fresh(tmp_path):
    with pytest.raises(ValueError, match="fresh registered"):
        contract.fresh_case(tmp_path/"unknown", "OTHER")
    target = tmp_path/"target"
    target.mkdir()
    link = tmp_path/"P0"
    link.symlink_to(target, target_is_directory=True)
    with pytest.raises(ValueError, match="financial rerun forbidden"):
        contract.fresh_case(link, "P0")


def test_request_hash_and_canonical_length_both_required(monkeypatch):
    @dataclass(frozen=True)
    class Request:
        amount: int
    request = Request(20_000)
    identity = canonical_identity(request)
    monkeypatch.setitem(contract.HASHES, "P0", identity["sha256"])
    census = dict(cases=dict(P0=dict(request_identity=identity)))
    assert contract.match_request(request, "P0", census) == identity["sha256"]
    with pytest.raises(ValueError, match="identity changed before account intent"):
        contract.match_request(Request(19_999), "P0", census)
    census["cases"]["P0"]["request_identity"] = dict(identity, canonical_bytes=1)
    with pytest.raises(ValueError, match="identity changed"):
        contract.match_request(request, "P0", census)


@pytest.mark.parametrize("fault", ["complete", "errors", "kind", "root", "binding"])
def test_incomplete_or_unbound_capture_cannot_be_financial_input(fault):
    binding = dict(case="P0", value=1)
    packet = NS(manifest=dict(complete_output=True, capture_complete=True,
        provenance=dict(kind="actual_native"), native_class="_quantbt_native.FinancialReplayOutputCore",
        binding=binding), result=NS(exception=None, capture_errors=[]))
    contract.complete_capture(packet, binding)
    if fault == "complete": packet.manifest["complete_output"] = False
    elif fault == "errors": packet.result.capture_errors = [dict(path="missing")]
    elif fault == "kind": packet.manifest["provenance"]["kind"] = "synthetic_test"
    elif fault == "root": packet.manifest["native_class"] = "types.SimpleNamespace"
    else: packet.manifest["binding"] = dict(case="P0", value=True)
    with pytest.raises(ValueError, match="complete original long native capture"):
        contract.complete_capture(packet, binding)


def test_output_count_bound_is_conditional_and_enforced():
    history = dict(snapshots=122568, cells=1348248, daily_grid_points=730)
    native = NS(order_execution=NS(order_count=4096))
    contract.check_counts("Pnew10", history, native)
    native.order_execution.order_count += 1
    with pytest.raises(ValueError, match="source/count scope"):
        contract.check_counts("Pnew10", history, native)


def test_context_rejects_unregistered_work_and_keeps_one_thread():
    with pytest.raises(ValueError, match="registered long queue mode"):
        lane.Context("optimizer")
    context = lane.Context("runtime")
    with pytest.raises(ValueError, match="unregistered long queue command"):
        context.command("optimizer")
    env = context.environment("Pnew5", {})
    assert all(env[k] == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"))
    assert context.rss_limit("Pnew5") == 2*1024**3
