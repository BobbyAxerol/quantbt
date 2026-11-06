"""Reconcile approved Q121-12 W01 closure; preserve the original partial lane."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

from owner import runtime_owner
from qualify import pins

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-12/attempt-001"
DOC = ROOT / "docs/upgrades/q121-12"


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def main():
    names = ("late-rust-certified-v2", "late-native-build", "late-native-extract",
             "late-final-source", "late-public-evidence", "late-architecture")
    receipts = {name:read(LANE/name/"receipt.json") for name in names}
    if any(v["status"] != "PASS" or not v["source_unchanged"] for v in receipts.values()):
        raise ValueError("missing current passing receipt")
    if read(LANE/"late-final-source/source-pins.json") != pins():
        raise ValueError("source changed after final selected gate")
    if read(LANE/"late-native-build/source-pins.json") != pins(rust_only=True):
        raise ValueError("native artifact does not match current Rust")
    candidate = read(LANE/"native-candidate-v2.json")
    manifest = read(LANE/"family-evidence-v3/manifest.json")
    if sha(ROOT/candidate["wheel"]) != candidate["wheel_sha256"]:
        raise ValueError("exact new native wheel changed")
    with zipfile.ZipFile(ROOT/candidate["wheel"]) as archive:
        for name, digest in candidate["files"].items():
            if hashlib.sha256(archive.read(name)).hexdigest() != digest:
                raise ValueError("native candidate member mismatch")
    extension = next(v for k,v in candidate["files"].items() if k.endswith(".so"))
    if manifest["native_sha256"] != extension or manifest["funding_entitlement_history_schema"] != 1:
        raise ValueError("public packets lack the exact historical funding candidate")
    baseline = read(LANE/"family-evidence-v2/manifest.json")
    old = {v["id"]:v for v in baseline["packets"]}
    comparisons = []
    for entry in manifest["packets"]:
        if sha(ROOT/entry["path"]) != entry["sha256"]:
            raise ValueError("new economic packet changed")
        if entry["id"] in old:
            original = old[entry["id"]]
            if sha(ROOT/original["path"]) != original["sha256"]:
                raise ValueError("historical packet changed")
            a, b = read(ROOT/original["path"]), read(ROOT/entry["path"])
            first = next((key for key in ("actual_nav","balances","positions","carry_trace","orders") if a[key] != b[key]), None)
            if first is not None:
                raise ValueError(f"old contract divergence: {entry['id']}/{first}")
            comparisons.append({"id":entry["id"], "first_divergence":None,
                "compared":"exact NAV/native balance counts/positions/carry/order buffers"})
    if len(comparisons) != 15 or not any(v["id"] == "funding_after_exit" for v in manifest["packets"]):
        raise ValueError("required prior-family/new-late funding coverage missing")
    cases = list(ET.parse(LANE/"late-final-source/junit.xml").getroot().iter("testcase"))
    if any(c.find("failure") is not None or c.find("error") is not None or c.find("skipped") is not None for c in cases):
        raise ValueError("failed/skipped mandatory cases cannot pass")
    rust = [int(v) for v in re.findall(r"test result: ok\. (\d+) passed; 0 failed", (LANE/"late-rust-certified-v2/command.log").read_text())]
    if len(rust) != 4:
        raise ValueError("missing engine lib/carry/history Rust suites")
    cleanup = read(LANE/"cleanup-late-entitlement.json")
    if cleanup["status"] != "PASS" or cleanup["protected_mismatches"]:
        raise ValueError("new operational cleanup not complete")
    contract = DOC/"late_entitlement_contract.md"
    qualification = {"schema":"quantbt.q12112.historical_funding_closure.v1",
        "status":"PASS_DECLARED_GENERIC_MODELED_LOCAL_SCOPE", "mandatory_open":[],
        "tests":{"python_passed":len(cases),"failed":0,"skipped":0,"optional_baseline_nautilus_deselected":2,
                 "rust_suite_counts":rust,"rust_passed":sum(rust)},
        "contract":str(contract.relative_to(ROOT)), "contract_sha256":sha(contract),
        "candidate":candidate,"receipts":{name:str((LANE/name/"receipt.json").relative_to(ROOT)) for name in names},
        "prior_partial_receipt":"docs/upgrades/q121-12/local_qualification.json",
        "historical_packets_preserved":comparisons,
        "new_manifest":str((LANE/"family-evidence-v3/manifest.json").relative_to(ROOT)),
        "cleanup":cleanup,
        "limits":["declared complete opening state and canonical history are caller requirements",
            "ambiguous same-boundary/backdated terminal settlement rights fail closed",
            "inverse valuation/variation settlement only; inverse order matching not qualified",
            "existing explicit timely causal/microstep snapshots unchanged",
            "observed venue/profile calibration, installed/remote/render/release remain Q12115_16"],
        "new_environments":0,"private_alpha_runs":0,"new_market_downloads":0,
        "publication":"NOT_AUTHORIZED", "next_phase_started":False}
    save(DOC/"late_entitlement_qualification.json", qualification)
    matrix = read(DOC/"arb_family_capability_matrix.json")
    matrix["phase_status"] = qualification["status"]
    for row in matrix["rows"]:
        row["status"] = "PASS_ON_DECLARED_SYNTHETIC_PACKETS"
        if row["family"] == "spot_perp_cash_carry":
            row["packets"].append("funding_after_exit")
    matrix["latest_qualification"] = "late_entitlement_qualification.json"
    save(DOC/"arb_family_capability_matrix-current.json", matrix)
    coverage = read(DOC/"acceptance_coverage_matrix.json")
    coverage["status"] = qualification["status"]
    coverage["exact_evidence"] = "late_entitlement_qualification.json"
    row = next(v for v in coverage["work_packages"] if v["id"] == "W01")
    row.update(status="PASS_DECLARED_SYNTHETIC_SCOPE", open=None,
        historical_funding="actual prior lots; same-time fill exclusion; corrections before/after seal; explicit-only funding correction; retention/prefix/old-wheel/error tests")
    save(DOC/"acceptance_coverage_matrix-current.json", coverage)
    save(DOC/"economic_family_fixture_results-current.json", {"schema":"quantbt.q12112.current_family_results.v1",
        "status":qualification["status"],"packets":manifest["packets"],"prior_economics_parity":comparisons})
    save(DOC/"performance-current.json", {"schema":"quantbt.q12112.current_tiny_cost.v1",
        "cells":manifest["cost"],"scope":"SMALL_MATCHED_PUBLIC_WORKLOADS_NOT_WFO_OR_UNIVERSAL_SPEEDUP",
        "measured_receipt":receipts["late-public-evidence"]})
    save(DOC/"latest_receipt.json", {"status":qualification["status"],"current":"late_entitlement_qualification.json",
        "historical_partial":"local_qualification.json","observed_calibration":"NOT_CERTIFIED",
        "installed_remote_release":"NOT_RUN_NOT_AUTHORIZED"})
    save(LANE/"late-closure-index.json", qualification)
    print(json.dumps({"status":qualification["status"],"tests":qualification["tests"],"unchanged_prior_families":len(comparisons)}))


if __name__ == "__main__":
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="q121-12-closeout", command=sys.argv):
        main()
