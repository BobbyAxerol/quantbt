"""Reconcile Q121-03 immutable command evidence into the public phase dossier."""
from __future__ import annotations
import argparse
from datetime import datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-03/attempt-001"
DOCS = ROOT / "docs/upgrades/q121-03"


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path): return json.loads(path.read_text())
def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def counts(path):
    cases = ET.parse(path).findall(".//testcase")
    return {"cases": len(cases), "passed": sum(not any(case.find(tag) is not None for tag in ("failure","error","skipped")) for case in cases),
        "failed": sum(case.find("failure") is not None for case in cases),
        "errors": sum(case.find("error") is not None for case in cases),
        "skipped": [{"case": case.attrib["name"], "reason": case.find("skipped").attrib.get("message", "")} for case in cases if case.find("skipped") is not None]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cost-run", required=True)
    args = parser.parse_args()
    if not args.cost_run.isalnum(): raise ValueError("bounded cost receipt name required")
    required = ("rust-final", "nativebuild-003", "regression-004", "final-targeted", "snapshot-final", "witness-final", "cost-final")
    receipts = {}
    for name in required:
        path = LANE/name/"receipt.json"
        value = read(path)
        if value["status"] != "PASS" or not value["source_unchanged"]:
            raise ValueError(f"unqualified source command: {name}")
        if digest(LANE/name/"command.log") != value["log_sha256"]:
            raise ValueError("command evidence changed")
        if digest(LANE/name/"source-pins.json") != value["source_pins_sha256"]:
            raise ValueError("source manifest changed")
        receipts[name] = value
    # The native and Python state machines must be the exact qualified source.
    # Later documentation/tool additions do not pretend to be financial code.
    for name, prefix in (("nativebuild-003", "rust/"), ("snapshot-final", "src/")):
        for path, expected in read(LANE/name/"source-pins.json").items():
            if path.startswith(prefix) and digest(ROOT/path) != expected:
                raise ValueError(f"production source changed after qualification: {path}")
    for path, expected in read(LANE/"cleanup-protected-pins.json").items():
        if digest(ROOT/path) != expected: raise ValueError("cleanup custody changed")
    cleanup = read(LANE/"cleanup.json")
    if cleanup["status"] != "PASS": raise ValueError("cleanup is not complete")
    cost = read(LANE/args.cost_run/"fixed-control-cost.json")
    if (cost["paired_repetitions"] != 20 or cost["warmups"] != 3 or cost["bars"] != 100000
            or cost["kernel_mode"] != "single_pass" or cost["audit_mode"] != "native_trace" or cost["admission_only"]):
        raise ValueError("fixed-control methodology differs")
    if not all(row["financial_equal"] and row["callbacks_equal"] for row in cost["summary"].values()):
        raise ValueError("fixed-control financial/callback parity failed")
    witness_line = next(line for line in (LANE/"witness-final/command.log").read_text().splitlines() if line.startswith("Q121_WITNESS="))
    witness = json.loads(witness_line.split("=",1)[1])
    if witness["boundary_ids"] != [20,21,22,1] or witness["hedge_ids"] != [1,2,3,4,5]:
        raise ValueError("independent ordering oracle differs")
    account = witness["account"]
    expected_equity = Decimal("20000")-Decimal("2")*Decimal("100")*Decimal("0.0004")-Decimal("2")*Decimal("100")*Decimal("0.001")
    if abs(Decimal(str(account["final_equity_quote"]))-expected_equity) > Decimal("1e-10"):
        raise ValueError("independent fixed-account arithmetic differs")
    if account["final_equity_quote"] != account["resumed_equity_quote"]:
        raise ValueError("one-shot/resumed accounting differs")
    native = read(LANE/"native-candidate-v3.json")
    if digest(ROOT/native["wheel"]) != native["wheel_sha256"]: raise ValueError("native artifact changed")
    test_counts = {name: counts(LANE/f"{name}.xml") for name in ("regression-004","final-targeted","snapshot-final")}
    rust_cases = sum(map(int, re.findall(r"test result: ok\. (\d+) passed", (LANE/"rust-final/command.log").read_text())))
    evidence = DOCS/"evidence"
    for name, value in receipts.items(): save(evidence/f"{name}.json", value)
    save(evidence/"cleanup.json", cleanup)
    save(evidence/"native-candidate.json", native)
    save(evidence/"fixed-control-cost.json", cost)
    save(DOCS/"event_order_golden_traces/runtime-witness.json", witness)
    save(DOCS/"causal_prefix_results.json", {"schema":"quantbt.q12103.causal_prefix_results.v1",
        "source_receipt":"evidence/rust-final.json", "status":"PASS_FOUNDATION_SCOPE",
        "cases":"23 causal-clock cases plus exact session/FFI tests; generated permutations share a test case, not independent studies",
        "claims":["source/cause ordering", "actor availability and logical watermark", "unseen suffix invariance", "late correction vintage", "no forced close at prefix"],
        "not_claimed":["full financial correction postings", "observed intrabar causality", "arbitrary full-WFO resume"]})
    failed = {}
    for path in sorted(LANE.glob("*/receipt.json")):
        value = read(path)
        if value["status"] != "PASS": failed[path.parent.name] = {"receipt":str(path.relative_to(ROOT)), "status":value["status"], "exit_code":value["exit_code"]}
    budget_misses = [name for name,row in cost["summary"].items() if row["default_budget"] != "PASS"]
    report = {"schema":"quantbt.phase_report.q12103.v1", "phase":"Q121-03",
        "status":"PHASE_REVIEW_READY" if not budget_misses else "CORRECTNESS_QUALIFIED_COST_REVIEW_REQUIRED",
        "captured_at":datetime.now(ZoneInfo("Asia/Saigon")).isoformat(),
        "branch":subprocess.check_output(["git","branch","--show-current"],cwd=ROOT,text=True).strip(),
        "source_commit_at_report":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
        "approved_pair":{"core":"1.2.1","native":"0.4.4"}, "artifact_scope":"isolated local0.4.3 filename candidate by exact hash; no release qualification",
        "work_packages":[{"id":f"Q121-03-W{i:02d}","status":"COMPLETE_FOR_FOUNDATION_SCOPE"} for i in range(1,7)],
        "tests":test_counts, "rust_unique_cases":rust_cases,
        "test_count_policy":"Python sets overlap; do not sum them as independent experiments",
        "performance":cost["summary"], "performance_budget_misses":budget_misses,
        "open_review_items":[{"id":"Q12103-COST-01", "status":"OWNER_REVIEW_REQUIRED",
            "workloads":budget_misses, "policy":"Keep original p50+5%/p95+10%/RSS+10% targets and all outcomes. Do not infer causes from endpoint timing alone or promote a universal no-regression claim."}] if budget_misses else [],
        "performance_scope":"End-to-end public fixed controls; process RSS is a cumulative high-water mark across workloads. This is not isolated kernel timing or full-WFO qualification.",
        "native_candidate":native, "commands":receipts, "failed_receipts_retained":failed,
        "independent_account_oracle":{"expected_final_equity_quote":str(expected_equity),"absolute_tolerance_quote":"1e-10","actual":account},
        "cleanup":cleanup,
        "known_unresolved_in_scope_correctness_findings":[],
        "closed_findings":["generic writable/shared row views and copy/pickle", "batch context mutable arrays", "late cancellation and poison diagnostics", "staged command partial ingest/discard", "reset token lifetime", "capacity release erasing scheduled commands", "postcommit reducer/provider errors", "final ordinary and explicit-transaction interrupt checks", "target checkpoint reset/deadline metadata", "nonfinite account seed parameters", "legacy FFI committed/uncertain status", "stale public API inventory"],
        "limitations":["opaque in-process checkpoint only; arbitrary Python/driver and durable whole-run serialization refused", "clock metadata is not a new financial posting engine", "existing OHLC execution is bar-conditional, not observed tick causal", "Hypothesis6.168.3 is retained within pyproject bounds, not the exact6.164.0 lock; final locked release tests remain16", "no new venue profile, economic edge, remote CI or public release claim"],
        "push_status":"NOT_AUTHORIZED_NOT_RUN", "remote_status":"NOT_RUN", "publication_status":"NOT_AUTHORIZED_NOT_RUN", "next_decision":"OWNER_REVIEW_THEN_SEPARATE_Q121_04_APPROVAL"}
    save(DOCS/"runtime_safety_report.json", report)
    save(DOCS/"phase-report.json", report)
    print(json.dumps({"status":report["status"],"tests":test_counts,"rust_cases":rust_cases,"budget_misses":budget_misses,"cleanup":cleanup},sort_keys=True))


if __name__ == "__main__": main()
