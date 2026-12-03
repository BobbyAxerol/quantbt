from functools import partial
from pathlib import Path
import subprocess
import sys
import traceback

import pytest

from tools.q121_runtime.packet_public import qualification_v2 as p


def test_complete_source_domains_and_retained_forecast(tmp_path, monkeypatch):
    from tools.q121_runtime.packet_public import (
        custody_proof as c, error_catalog_v2 as errors, error_provenance_v2 as provenance,
        report_contract, requests, source_traceback_plan as trace, successor_bounds as b,
    )

    # The final Packet A V2 report binds the reviewed source to this commit.
    source_commit = "9f7655f31ffd4aae3f5c0a1a101b0081f0768625"
    repo = p.ROOT
    rust_paths = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", source_commit, "--",
         *provenance.SOURCE_ROOTS, *provenance.BUILD_SCRIPT_PATHS],
        cwd=repo, text=True,
    ).splitlines()
    rust_sources = {name for name in rust_paths
                    if provenance.roster_candidate(name) or name in provenance.BUILD_SCRIPT_PATHS}
    names = set(b.SOURCE_FILES) | set(c.SOURCES) | {name for name, _ in trace.FUNCTIONS}
    inputs = names | rust_sources | set(dict(provenance.EXPECTED_METADATA)) | {
        report_contract.AMENDMENT, "docs/upgrades/q121-16-5/parent_package_expected_traces.json",
    }
    for name in sorted(inputs):
        source = tmp_path / name
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_bytes(subprocess.check_output(["git", "show", f"{source_commit}:{name}"], cwd=repo))
    pins = {name: p.q.digest(tmp_path / name) for name in names}
    for module in (p, c, trace, requests):
        monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(b, "certificate", partial(b.certificate, root=tmp_path))
    monkeypatch.setattr(report_contract, "approval", partial(report_contract.approval, root=tmp_path))

    assert provenance.qualify(tmp_path)["source_closed"] is True
    formatter = p.q.digest(Path(traceback.__file__))
    if sys.version_info[:2] != (3, 12) or formatter != errors.FORMATTER_SHA256:
        reason = "CPYTHON_312_UNBOUND" if sys.version_info[:2] != (3, 12) else "CPYTHON_FORMATTER_PIN_UNBOUND"
        proof = trace.report(pins, message_bytes=168)
        assert proof["status"] == "HOLD_TRACEBACK_BOUND" and proof["unproved"] == [reason]
        with pytest.raises(ValueError, match="canonical traceback bound"):
            p.compose(pins)
        return

    row = p.compose(pins)
    assert row["all_required_gates_pass"] and row["financial_calls"] == 0
    assert len(row["requests"]) == len(row["rows"]) == 15
    assert row["forecast"]["total_bytes"] == 81*1024**2
    assert row["forecast"]["total_bytes"] < row["forecast"]["allocation_bytes"]


def test_actual_pytest_subtest_report_type_is_marked_not_the_parent():
    from _pytest.subtests import SubtestReport
    from _pytest.reports import TestReport
    from tools.q121_runtime.packet_public.night_worker import is_subtest_report
    assert is_subtest_report(SubtestReport.__new__(SubtestReport))
    assert not is_subtest_report(TestReport.__new__(TestReport))


def test_cross_role_publisher_must_admit_destination_before_any_write(monkeypatch):
    monkeypatch.setattr(p, "stage_retained", lambda stage: p.ALLOCATIONS[stage][1]*1024**2)
    with pytest.raises(ValueError, match="destination role retained admission N07"):
        p.admit_publication("N07", dict(data="complete"))


def test_unqualified_source_cannot_produce_permission():
    with pytest.raises(ValueError, match="constructor source census"):
        p.compose({})


def test_failed_or_missing_witness_is_not_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "HOME", tmp_path)
    target = tmp_path/"N06/round-01/commands/pure"
    p.save(target/"receipt.json", dict(status="FAIL_RETAINED", kind="source"))
    with pytest.raises(ValueError, match="executed source receipt"):
        p.evidence("N06/round-01/commands/pure", pins={}, tests=p.N06_TESTS)


def test_new_helpers_and_selected_node_invocations_cannot_authorize(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "HOME", tmp_path)
    monkeypatch.setattr(p, "ROOT", tmp_path)
    lane = tmp_path/"N06/round-01"
    target = lane/"commands/pure"
    p.save(target/"receipt.json", dict(status="PASS", kind="source"))
    p.save(lane/"seal.json", dict(pins={}))
    with pytest.raises(ValueError, match="complete tested helper"):
        p.evidence("N06/round-01/commands/pure", pins={"tools/q121_runtime/new.py": "0"}, tests=p.N06_TESTS)
    p.save(target/"intent.json", dict(argv=["python", "-B", "-m", "worker", "pytest", "tests/file.py::one"]))
    with pytest.raises(ValueError, match="unfiltered whole-file"):
        p.evidence("N06/round-01/commands/pure", pins={}, tests=frozenset({"tests/file.py"}))
