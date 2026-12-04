"""Reconcile retained Q121-08 facts after terminal host cleanup, without replay."""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-08/attempt-001"
DOCS = ROOT / "docs/upgrades/q121-08"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def ref(path):
    return {"path": str(path.relative_to(ROOT)), "sha256": digest(path)}


def checked(name):
    directory = LANE / name
    receipt = read(directory / "receipt.json")
    assert receipt["status"] == "PASS" and receipt["source_unchanged"], name
    assert receipt["log_sha256"] == digest(directory / "command.log"), name
    assert receipt["source_pins_sha256"] == digest(directory / "source-pins.json"), name
    return receipt


def main():
    names = ("native-model-clock-wheel-007", "rust-model-clock-closure-001",
        "final-public-regression-008", "final-order-evidence-001",
        "matched-public-cost-008", "final-architecture-001", "final-doc-links-001")
    receipts = {name: checked(name) for name in names}
    for name, prefixes in ((names[0], ("rust/",)),
            ("final-public-regression-008", ("rust/", "src/", "tests/"))):
        for path, expected in read(LANE / name / "source-pins.json").items():
            if path.startswith(prefixes):
                assert digest(ROOT / path) == expected, path
    cleanup = read(LANE / "cleanup.json")
    assert cleanup["status"] == "PASS" and cleanup["source_unchanged"]
    for path, expected in read(LANE / "cleanup-protected-pins.json").items():
        assert digest(ROOT / path) == expected, path
    artifact = read(LANE / "native-candidate-v7.json")
    assert digest(ROOT / artifact["wheel"]) == artifact["wheel_sha256"]
    cases = ET.parse(LANE / "final-public-regression-008.xml").findall(".//testcase")
    assert len(cases) == 672
    assert not any(c.find(tag) is not None for c in cases for tag in ("failure", "error", "skipped"))
    rust_log = (LANE / "rust-model-clock-closure-001/command.log").read_text()
    rust_count = sum(map(int, re.findall(r"test result: ok\. (\d+) passed", rust_log)))
    assert rust_count == 268
    tests = {"python": {"run": len(cases), "passed": len(cases), "failed": 0, "skipped": 0,
        "manifest": ref(LANE / "final-public-regression-008.xml")},
        "rust": {"run": rust_count, "passed": rust_count, "failed": 0, "ignored": 0,
            "manifest": ref(LANE / "rust-model-clock-closure-001/command.log")},
        "policy": "Latest scoped sets only; historical overlapping suites are not added"}
    files = ("actual_feedback_golden_traces/partial-hedge.json",
        "actual_feedback_golden_traces/definition-cancel.json",
        "leg_fill_feedback_traces/partial-hedge-reference.json",
        "fee_liquidity_role_tests.json", "order_atomicity_scope_tests.json",
        "order-public-cost-values.json", "order-public-cost-analysis.json")
    artifacts = [ref(LANE / name) for name in files]
    for name in files[:5]:
        save(DOCS / name, read(LANE / name))
    failure_refs, zero_test_refs = [], []
    for path in sorted(LANE.glob("*/receipt.json")):
        receipt = read(path)
        if receipt["status"] != "PASS":
            failure_refs.append({**ref(path), "status": receipt["status"]})
        log = path.parent / "command.log"
        if log.exists():
            text = log.read_text()
            totals = list(map(int, re.findall(r"running (\d+) tests?", text)))
            if re.search(r"no tests ran", text) or (totals and sum(totals) == 0):
                zero_test_refs.append({**ref(path), "test_evidence_status": "EXCLUDED_ZERO_SELECTED_TESTS"})
    cost = read(LANE / "order-public-cost-analysis.json")
    bindings = {"schema": "quantbt.q12108.public_bindings.v1", "status": "LOCAL_SCOPED_PASS",
        "receipt": ref(LANE / "final-public-regression-008/receipt.json"),
        "financial_static": "Actual one-batch partial orders in score/compact/audit",
        "financial_callback": "Actual receive-driven Python strategy, staged failure and account/order receipts",
        "legacy": "Explicit Python/Rust static and callback original-demand FOK/parent activation",
        "reactive_intrabar": "Existing R1/sparse/intent/session same-contract overlap only",
        "not_claimed": ["every new financial-request combination on old bar routes", "venue queue realism", "installed or release certification"]}
    save(DOCS / "public_order_binding_report.json", bindings)
    report = {"schema": "quantbt.phase_report.v1_3", "phase_id": "Q121-08",
        "status": "PHASE_REVIEW_READY", "local_gate": "LOCAL_SCOPED_PASS",
        "captured_at": datetime.now(ZoneInfo("Asia/Saigon")).isoformat(),
        "source": {"approved_base_sha": "0a05b27",
            "candidate_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "dirty_tree_recorded": True, "core_version": "1.2.0", "native_version": "0.4.3",
            "candidate_only": True, "native_artifact": artifact,
            "state": subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True).splitlines(),
            "unrelated_owner_hunk_preserved": "implement.md historical documentation-link line, excluded from commits"},
        "execution": {"repository_modified": True, "market_backtest_run": "TINY_PUBLIC_SYNTHETIC_ONLY",
            "private_api_called": False, "live_actions_authorized": False,
            "optimizer_runs": 0, "new_environments": 0},
        "work_packages": [{"id": f"Q121-08-W{i:02d}", "status": "IMPLEMENTED_AND_SCOPED_VERIFIED"}
            for i in range(1, 7)],
        "contracts_changed": ["Explicit native-currency order bundle/received callback v1",
            "Total-size amend, original-demand FOK, native fee/budget/split reservation bounds",
            "Effective fee schedules and cancel-all definitions; canonical encodings stable"],
        "issue_refs": [30, 41], "tests": tests, "commands": receipts,
        "validity": {"financial": "PASS_DECLARED_CONTRACT", "causality": "PASS_RECEIVED_PREFIX",
            "numeric": "EXACT_NATIVE_COUNTS_AND_DECLARED_ANALYTIC_TOLERANCE",
            "data_coverage": "PUBLIC_SYNTHETIC_NOT_OBSERVED_HISTORY", "public_route": "SCOPED_PASS"},
        "evidence_axes": {"contract_conformance": "LOCAL_SCOPED_PASS",
            "observed_data_integration": "NOT_EVALUATED", "empirical_model_calibration": "NOT_EVALUATED"},
        "performance": cost, "cleanup": cleanup,
        "claims": {"allowed": ["Actual partial/cancel/late-fill/received facts through declared public routes",
            "One shared native financial owner; no Python money book or implicit replay"],
            "not_allowed": ["venue exact execution", "all route/profile Cartesian support", "universal Rust speedup",
                "whole WFO performance", "public/native release certification"], "evidence_class": "LOCAL_ACTUAL_PUBLIC_SYNTHETIC"},
        "open_defects": [], "declared_limitations": ["Q12103 cost NOT_MET remains assigned to13",
            "Depth/queue09, parent algorithms10, package/family11/12, charts/installed/release15/16",
            "Historical QMS source certificate and two optional Nautilus validators remain non-PASS",
            "Recorded corrections limited to qualified terminal/latest/lots; unsupported requests reject"],
        "failed_receipts_retained": failure_refs, "zero_test_receipts_excluded": zero_test_refs,
        "review": {"reviewer": "Main source/evidence reconciliation after closed read-only delegates",
            "reviewed_sha": "Exact build/regression source-pin manifests, no assumed HEAD equivalence",
            "merge_state": "NOT_AUTHORIZED", "release_state": "NOT_AUTHORIZED"},
        "artifacts": artifacts, "next_phase": "Q12109_AFTER_OWNER_MODEL_CONTRACT_FREEZE"}
    save(DOCS / "phase-report.json", report)
    print(json.dumps({"status": report["local_gate"], "python_passed": len(cases),
        "rust_passed": rust_count, "failed_receipts_retained": len(failure_refs),
        "zero_test_receipts_excluded": len(zero_test_refs), "cleanup": cleanup["status"]}))


if __name__ == "__main__":
    main()
