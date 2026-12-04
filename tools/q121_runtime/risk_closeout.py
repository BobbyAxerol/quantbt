"""Read-only reconciliation of Q121-07 receipts; never runs financial logic."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-07/attempt-001"
DOCS = ROOT / "docs/upgrades/q121-07"


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert read(path) == value, f"refuse evidence overwrite: {path}"
        return
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def junit(name):
    cases = ET.parse(LANE / f"{name}.xml").findall(".//testcase")
    assert cases and not any(c.find(tag) is not None for c in cases for tag in ("skipped", "failure", "error"))
    return {"passed": len(cases), "failed": 0, "skipped": 0,
            "case_ids": [f'{c.attrib.get("classname", "")}::{c.attrib["name"]}' for c in cases]}


def main():
    names = ("nativebuild-final", "rust-final", "native-final", "regression-final", "risk-cost", "architecture")
    selection = read(DOCS / "qualification_selection.json")
    commands = {}
    for name in names:
        selected = selection["commands"][name]
        assert selected.replace("-", "").isalnum()
        folder = LANE / selected
        receipt = read(folder / "receipt.json")
        assert receipt["status"] == "PASS" and receipt["source_unchanged"] and receipt["single_owner_lock"]
        assert digest(folder / "command.log") == receipt["log_sha256"]
        assert digest(folder / "source-pins.json") == receipt["source_pins_sha256"]
        for relative, expected in read(folder / "source-pins.json").items():
            assert digest(ROOT / relative) == expected, relative
        commands[name] = receipt
        save(DOCS / "evidence" / f"{name}.json", receipt)
    cleanup = read(LANE / "cleanup.json")
    assert cleanup["status"] == "PASS" and cleanup["host_pid1"] == "systemd"
    for relative, expected in read(LANE / "cleanup-protected-pins.json").items():
        assert digest(ROOT / relative) == expected, relative
    save(DOCS / "evidence/cleanup.json", cleanup)
    candidate_name = selection["candidate_receipt"]
    assert candidate_name in {"native-candidate.json", "native-candidate-v2.json", "native-candidate-v3.json", "native-candidate-v4.json"}
    candidate = read(LANE / candidate_name)
    assert digest(ROOT / candidate["wheel"]) == candidate["wheel_sha256"]
    save(DOCS / "evidence/native-candidate.json", candidate)
    cost = read(LANE / "risk-cost-values.json")
    save(DOCS / "evidence/risk-cost-values.json", cost)
    traces = read(LANE / "risk-traces-values.json")
    save(DOCS / "margin_breakdown_fixtures/public-snapshot.json", traces)
    native_cases, affected_cases = junit(selection["junit"]["native"]), junit(selection["junit"]["regression"])
    rust_log = (LANE / selection["commands"]["rust-final"] / "command.log").read_text()
    rust_passed = sum(map(int, re.findall(r"test result: ok\. (\d+) passed", rust_log)))
    assert rust_passed > 0
    failures = {p.parent.name: read(p) for p in sorted(LANE.glob("*/receipt.json")) if read(p)["status"] != "PASS"}
    retained = sum(p.stat().st_size for p in LANE.rglob("*") if p.is_file())
    assert retained <= read(DOCS / "test_execution_plan.json")["limits"]["retained_bytes"]
    report = {"schema": "quantbt.phase_report.v1_3", "phase_id": "Q121-07",
        "captured_at": datetime.now(ZoneInfo("Asia/Saigon")).isoformat(),
        "status": "SOURCE_READY_FIXED_SNAPSHOT_RISK_LOCALLY_QUALIFIED",
        "source": {"baseline_commit": "f636efa", "candidate_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                   "native_candidate": candidate, "version_changed": False},
        "tests": {"native_python": native_cases, "affected_python": affected_cases, "rust_passed": rust_passed,
                  "inherited_deselections_non_pass": ["historical QMS source certificate", "two unchanged legacy optional Nautilus surrogate validators"]},
        "commands": commands, "failed_receipts_retained": failures,
        "resource_telemetry_amendment": read(DOCS / "resource_telemetry_amendment.json"),
        "resource_telemetry_reconciliation": read(DOCS / "resource_telemetry_reconciliation.json"),
        "independent_review": read(DOCS / "independent_review.json"),
        "independent_review_reconciliation": read(DOCS / "independent_review_reconciliation.json"),
        "work_packages": [{"id": f"Q121-07-W{i:02d}", "status": "QUALIFIED_DECLARED_SNAPSHOT_SLICE"} for i in range(1, 7)],
        "evidence_axes": {"financial": "DECLARED_GROSS_AND_JOINT_SCENARIO", "execution": "PLANNING_ONLY_PENDING_08_11_12", "data": "PUBLIC_SYNTHETIC_NO_VENUE_HISTORY"},
        "open_in_scope_correctness_defects": [], "benchmark": cost, "cleanup": cleanup,
        "resources": {"retained_bytes": retained, "numeric_threads": 1, "build_test_owners": 1, "new_environments": 0, "optimizer_private_runs": 0},
        "next_phase": "Q121-08_ALREADY_OWNER_APPROVED_SUBJECT_TO_07_EXIT_REVIEW",
        "not_claimed": ["observed or venue-exact portfolio margin", "isolated/hedge inventory", "actual liquidation or conversion execution", "whole WFO promotion", "remote or public artifact qualification"],
        "publication": "NOT_AUTHORIZED_NOT_RUN"}
    save(DOCS / "phase-report.json", report)
    print(json.dumps({"status": report["status"], "rust_passed": rust_passed,
                      "native_python_passed": native_cases["passed"], "affected_python_passed": affected_cases["passed"], "retained_bytes": retained}, sort_keys=True))


if __name__ == "__main__":
    main()
