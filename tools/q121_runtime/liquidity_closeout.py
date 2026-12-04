"""Cold source-bound Q121-09 receipt reconciliation. Never replays execution."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-09/attempt-001"
DOCS = ROOT / "docs/upgrades/q121-09"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def ref(path):
    return {"path": str(path.relative_to(ROOT)), "sha256": digest(path)}


def checked(name, prefixes=()):
    directory = LANE / name
    value = read(directory / "receipt.json")
    if value["status"] != "PASS" or not value["source_unchanged"]:
        raise ValueError(f"required gate not passing: {name}")
    if value["log_sha256"] != digest(directory / "command.log") or value["source_pins_sha256"] != digest(directory / "source-pins.json"):
        raise ValueError(f"receipt custody failed: {name}")
    for path, expected in read(directory / "source-pins.json").items():
        if path.startswith(prefixes) and digest(ROOT / path) != expected:
            raise ValueError(f"qualified source changed: {name}: {path}")
    return {"receipt": ref(directory / "receipt.json"), "result": value}


def main():
    financial = ("rust/", "src/", "tests/")
    gates = {
        "native": checked("native-wheel-002", ("rust/",)),
        "rust": checked("rust-final-006", ("rust/",)),
        "public": checked("final-public-regression-003", financial),
        "observed": checked("observed-finance-002", ("rust/", "src/", "tools/q121_runtime/liquidity_observed_proof.py", "tools/q121_runtime/observed_")),
        "observed_boundaries": checked("observed-boundaries-002", ("rust/", "src/", "tools/q121_runtime/liquidity_observed_proof.py")),
        "cost": checked("public-cost-002", financial + ("tools/q121_runtime/liquidity_measure.py",)),
        "architecture": checked("architecture-final-001", ("src/",)),
        "docs": checked("doc-links-final-001"),
    }
    cleanup = read(LANE / "cleanup.json")
    if cleanup["status"] != "PASS" or not cleanup["source_unchanged"]:
        raise ValueError("terminal host cleanup not certified")
    for path, expected in read(LANE / "cleanup-protected-pins.json").items():
        if digest(ROOT / path) != expected: raise ValueError(f"cleanup custody changed: {path}")
    cases = ET.parse(LANE / "final-public-regression-003/junit.xml").findall(".//testcase")
    if len(cases) != 1119 or any(case.find(tag) is not None for case in cases for tag in ("skipped", "error", "failure")):
        raise ValueError("public test coverage incomplete")
    rust_log = (LANE / "rust-final-006/command.log").read_text()
    groups = re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored", rust_log)
    if sum(int(row[0]) for row in groups) != 329 or any(int(row[1]) or int(row[2]) for row in groups):
        raise ValueError("Rust coverage incomplete")
    artifact = read(LANE / "native-candidate-v2.json")
    if digest(ROOT / artifact["wheel"]) != artifact["wheel_sha256"]: raise ValueError("wheel changed")
    observed = [read(LANE / f"observed-slice/{name}-v2.json") for name in ("financial-proof", "financial-depth-boundaries")]
    if any(row["status"] != "PASS" for row in observed): raise ValueError("observed financial proof failed")
    snapshots = [row["reproducible_public_facts"] for row in observed]
    if snapshots[0] != snapshots[1]: raise ValueError("observed size arms do not share exact source/profile")
    if (LANE / "scratch/observed-raw").exists(): raise ValueError("owner-requested raw cleanup incomplete")
    retained = sum(path.stat().st_size for path in LANE.rglob("*") if path.is_file())
    if retained > 64 * 1024**2: raise ValueError("retained artifact/evidence budget exceeded")
    output = {
        "schema": "quantbt.q12109.phase_closeout.v1", "status": "PHASE_REVIEW_READY_LOCAL_SCOPED_PASS",
        "scope": "Approved sequential07->08->09 only; current public source plus exact unpacked local CPython3.12 native candidate",
        "reviewed_code_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "versions": {"core": "1.2.0", "native": "0.4.3", "candidate_only": True, "future_approved_pair": "1.2.1/0.4.4; not activated/published"},
        "axes": read(DOCS / "synthetic_vs_observed_claim_matrix.json")["axes"],
        "artifact": artifact, "gates": gates,
        "counts": {"python_passed": len(cases), "python_skipped": 0, "rust_passed": 329, "rust_ignored": 0, "observed_source_events": observed[0]["events"], "observed_size_scenarios": sum(len(row["sizes"]) for row in observed)},
        "observed": {"qualification": ref(DOCS / "observed_mini_slice_qualification.json"),
            "ordinary": ref(LANE / "observed-slice/financial-proof-v2.json"),
            "depth_boundaries": ref(LANE / "observed-slice/financial-depth-boundaries-v2.json"),
            "raw_deleted_by_owner_request": True, "normalized_exact_execution_facts_retained": True,
            "same_slice_not_independent_market_experiments": True},
        "cost": {"receipt": ref(LANE / "public-cost-v2.json"), "result": read(LANE / "public-cost-v2.json")},
        "cleanup": {"receipt": ref(LANE / "cleanup.json"), "result": cleanup, "retained_bytes": retained},
        "correctness_fixes": ["same-journal sequential basis/effects", "FOK multi-level all-or-nothing", "stale amended queue", "no later taker conversion of resting limits", "phase-correct qualified prints", "no late own/external credit", "pre-close bar eligibility", "partial reset unknown queue support", "precommit N+1 generation/operation headroom"],
        "limitations": ["modeled FIFO not venue priority", "displayed bounded depth only", "no empirical live queue/impact/latency calibration", "additional impact off", "fixed financial packet at most64operations", "preview/reconstruction clones remain a performance optimization opportunity", "immutable Python-request reuse still lowers per run; no new native reset/prepared-cache claim", "no downstream10/11/12/15/16 certification"],
        "failures_retained": [str(path.relative_to(ROOT)) for path in LANE.rglob("receipt.json") if read(path).get("status") == "FAIL_RETAINED"],
        "remote_installed_release": "NOT_RUN_NOT_AUTHORIZED", "publication": "NOT_AUTHORIZED",
    }
    for destination in (LANE / "phase-report.json", DOCS / "phase-report.json"):
        with destination.open("x") as stream: json.dump(output, stream, sort_keys=True, indent=2, allow_nan=False)
    print(json.dumps({"status": output["status"], "counts": output["counts"], "retained_bytes": retained}, sort_keys=True))


if __name__ == "__main__": main()
