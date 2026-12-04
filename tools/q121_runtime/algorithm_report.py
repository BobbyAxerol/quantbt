"""Reconcile exact Q121-10 source, artifact, public traces and local gate receipts."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

from .owner import runtime_owner
from .qualify import pins

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-10/attempt-001"
DOCS = ROOT / "docs/upgrades/q121-10"
GATES = {
    "rust": "rust-oracles-007", "native": "native-wheel-003",
    "public": "final-public-regression-002", "observed": "observed-policies-002",
    "cost": "policy-cost-002", "architecture": "architecture-002",
}
POLICIES = ("bbo", "chase", "iceberg", "twap", "bracket", "trailing")


def load(path):
    return json.loads(path.read_text())


def ref(path):
    return {"path": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def gates():
    receipts = {}
    for name, directory in GATES.items():
        path = LANE / directory / "receipt.json"
        receipt = load(path)
        if receipt["status"] != "PASS" or not receipt["source_unchanged"] or receipt["exit_code"] != 0:
            raise ValueError(f"not a successful exact-source gate: {name}")
        if ref(path.parent / "command.log")["sha256"] != receipt["log_sha256"]:
            raise ValueError(f"gate log changed: {name}")
        manifest = path.parent / "source-pins.json"
        if ref(manifest)["sha256"] != receipt["source_pins_sha256"]:
            raise ValueError(f"gate manifest changed: {name}")
        receipts[name] = {"receipt": ref(path), "result": receipt}
    production = pins()
    for gate in ("public", "observed", "cost", "architecture"):
        registered = load(LANE / GATES[gate] / "source-pins.json")
        if registered != production:
            raise ValueError(f"final core/test/tool source differs: {gate}")
    rust = pins(rust_only=True)
    for gate in ("rust", "native"):
        if load(LANE / GATES[gate] / "source-pins.json") != rust:
            raise ValueError(f"final Rust source differs: {gate}")
    return receipts


def artifact():
    candidate = load(LANE / "native-candidate-v3.json")
    wheel = ROOT / candidate["wheel"]
    if ref(wheel)["sha256"] != candidate["wheel_sha256"]:
        raise ValueError("native wheel changed")
    with zipfile.ZipFile(wheel) as archive:
        for name, expected in candidate["files"].items():
            if hashlib.sha256(archive.read(name)).hexdigest() != expected:
                raise ValueError("candidate extension does not match retained wheel")
    return candidate


def counts():
    xml = ET.parse(LANE / GATES["public"] / "junit.xml").getroot()
    suites = [xml] if xml.tag == "testsuite" else list(xml.iter("testsuite"))
    total = {key: sum(int(suite.get(key, "0")) for suite in suites)
             for key in ("tests", "failures", "errors", "skipped")}
    if total["tests"] == 0 or any(total[key] for key in ("failures", "errors", "skipped")):
        raise ValueError("mandatory public suite contains missing/failed tests")
    rows = re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;",
                      (LANE / GATES["rust"] / "command.log").read_text())
    if not rows or any(int(failed) or int(ignored) for _, failed, ignored in rows):
        raise ValueError("missing or failed Rust suite")
    return {"public": total, "rust_passed": sum(int(passed) for passed, _, _ in rows),
            "rust_ignored": 0, "distinct_test_count_not_inherited_requirement_count": True}


def prepare(receipts, native, tests):
    cost = load(LANE / "policy-cost-v2.json")
    observed = load(LANE / "observed-policy-proof-v2.json")
    views = load(LANE / "policy-cost-v2-traces.json")
    if cost["status"] != "PASS" or len(cost["cells"]) != 36 or observed["status"] != "PASS":
        raise ValueError("missing bounded public evidence")
    if {row["policy"] for row in views["policies"]} != set(POLICIES):
        raise ValueError("missing executable policy trace")
    binding = {"gates": receipts, "artifact": native, "tests": tests,
               "scope": "LOCAL_SOURCE_PLUS_UNPACKED_CPYTHON312_CANDIDATE_NOT_INSTALLED_RELEASE"}
    save(DOCS / "execution_policy_catalog.json", {
        "schema": "quantbt.q12110.policy_catalog.v1", "binding": binding,
        "policies": [{"policy": name, "status": "EXECUTABLE_GENERIC_MODELED",
            "authority": "CarrySessionV1/FinancialAccountV1", "loci": ["client_received", "native_modeled_local"],
            "venue_native_mapping": "NOT_CLAIMED", "implicit_market_escalation": False} for name in POLICIES]})
    save(DOCS / "algorithm_completion_report.json", {"schema": "quantbt.q12110.completion.v1",
        "binding": binding, "denominator": "IMMUTABLE_ORIGINAL_ENTRY_TASK_DEMAND",
        "not_equivalent_to": ["protection_flat", "package_complete", "account_closed", "net_spendable_assets"],
        "scenarios": [{"policy": row["policy"], "financial": row["financial"], "summary": row["summary"]}
                      for row in views["policies"]]})
    save(DOCS / "algorithm_actor_views.json", {"schema": "quantbt.q12110.actor_views.v1",
        "trace_artifact": ref(LANE / "policy-cost-v2-traces.json"),
        "actors": {"client": "received quantity-complete source facts only",
                   "native": "eligible physical facts at modeled local frontier"},
        "late_quantity_gap_closure": "current frontier, original observation timestamp retained",
        "canonical_fields": "view-data-spec.md", "audit_omissions": "EXPLICIT_MASKS_AND_TRACE_DROPPED",
        "renderer": "NOT_RUN_Q12115_16_SCOPE"})
    save(DOCS / "native_venue_mapping_matrix.json", {"schema": "quantbt.q12110.venue_profiles.v1",
        "generic_native_locus": "EXECUTABLE_MODELED_NOT_VENUE_NATIVE_API",
        "verified_effective_dated_native_attached_profiles": [],
        "missing_evidence": "No new source acquisition authorized; no native venue payload is advertised",
        "mapping_status": "NOT_CLAIMED", "profile_reference": "oco_bracket_profiles.md"})
    for directory, subset in (("parent_child_quantity_traces", POLICIES),
                              ("parent_budget_race_traces", ("bracket", "iceberg", "twap"))):
        save(DOCS / directory / "index.json", {"schema": "quantbt.q12110.trace_index.v1",
            "canonical_buffer_artifact": ref(LANE / "policy-cost-v2-traces.json"),
            "policies": list(subset), "independent_scenarios": False,
            "race_oracles": "tests/algorithms_q12110/test_q12110_public.py and test_q12110_boundaries.py",
            "test_receipt": receipts["public"]["receipt"]})
    save(DOCS / "acceptance_data_manifest.json", {"schema": "quantbt.q12110.acceptance_data.v1",
        "packs": [{"id": "ADP-CORE-TINY-POLICIES", "classification": "SYNTHETIC_HAND_ORACLES",
                   "identity": receipts["public"]["receipt"], "units": "explicit integer ticks/lots/native currency counts/ns"},
                  {"id": "ADP-L2-PRIOR-SLICE", "classification": observed["classification"],
                   "identity": ref(LANE / "observed-policy-proof-v2.json"), "source_events": observed["source_events"],
                   "raw_parser_rerun": False, "new_download": False}],
        "private_alphas_or_data": False, "allowed_claim": "BOUNDED_POLICY_CONFORMANCE_AND_REUSED_OBSERVED_INTEGRATION"})
    save(DOCS / "acceptance_coverage_matrix.json", {"schema": "quantbt.q12110.coverage.v1",
        "route": "QuantBTEndpoint.event_driven(accounting_backend=native_currency_v1).simulate(financial_request)",
        "binding": binding, "work_packages": [{"id": f"Q121-10-W{i:02d}", "local_status": "PASS",
            "scope": name, "evidence": receipts["public"]["receipt"]} for i, name in enumerate((
                "BBO resolve/rank/staleness/rounding", "actual-fill protection and OCO budgets",
                "ordered trailing observations/gaps", "bounded chase/rejected amendments",
                "slicing/TWAP/late cancel/explicit RNG", "public outputs/costs/guarded venue claims"), 1)],
        "inherited_records": {"T33-T40/T66": "LOCAL_POLICY_SCOPED_PASS",
            "E121-32/33/34/35/36": "LOCAL_POLICY_SCOPED_PASS", "R121-03/05/12": "LOCAL_POLICY_SCOPED_PASS",
            "HDA-09": "BOUNDED_REUSED_OBSERVED_SLICE_NOT_NEW_PARSER_OR_CALIBRATION",
            "LEG-03/10/11": "ORDER_AND_PARENT_ONLY_PACKAGE_INTEGRATION_Q12111_PENDING",
            "ATM-10": "LOCAL_PRECOMMIT_CAPACITY_AND_COMMITTED_FACT_SAFETY",
            "CAU-04": "ACTOR_FRONTIER_AND_FUTURE_MUTATION_PASS",
            "ECO-03": "PUBLIC_SOURCE_PASS_INSTALLED_Q12115_16_NOT_RUN"},
        "guide_record_total_is_not_test_total": True})
    save(DOCS / "real_strategy_pilot_registry.json", {"schema": "quantbt.q12110.pilot_registry.v1",
        "public_policy_pilots": list(POLICIES), "private_strategy_runs": 0,
        "source": ref(ROOT / "tools/q121_runtime/algorithm_measure.py"),
        "budget": "1 warmup + 9 repeats x 6 policies x 3 retention x 2 input-preparation = 36 cells",
        "required_branches": "actual fills except deliberate incomplete post-only chase with actual commands",
        "receipt": receipts["cost"]["receipt"], "not_alpha_economics": True})
    save(DOCS / "certification_scope_matrix.json", {"schema": "quantbt.q12110.three_axes.v1",
        "contract_conformance": "LOCAL_GENERIC_POLICY_PASS",
        "observed_data_integration": "ONE_PRIOR_SLICE_BBO_AND_VISIBLE_SLICING_PASS",
        "empirical_model_calibration": "NOT_CERTIFIED",
        "venue_native_api": "NOT_CLAIMED", "package_family_integration": "Q12111_12_NOT_RUN",
        "installed_remote_release": "Q12115_16_NOT_RUN_NOT_AUTHORIZED",
        "cost": ref(LANE / "policy-cost-v2.json"), "artifact": native})
    save(LANE / "closeout-prepared-v2.json", {"status": "LOCAL_GATES_RECONCILED_CLEANUP_PENDING", **binding})


def finalize(receipts, native, tests):
    cleanup = load(LANE / "cleanup.json")
    if cleanup["status"] != "PASS" or not cleanup["executed"] or cleanup["protected_mismatches"]:
        raise ValueError("host cleanup not complete")
    if any(row["status"] != "CLOSED" for row in load(DOCS / "delegate_registry.json")["delegates"]):
        raise ValueError("delegates still active")
    retained = sum(path.stat().st_size for path in LANE.rglob("*") if path.is_file())
    if retained > 64*1024**2:
        raise ValueError("retained artifact cap exceeded")
    failed = [{"receipt": ref(path), "disposition": "FAIL_RETAINED_NOT_REWRITTEN"}
              for path in sorted(LANE.glob("*/receipt.json")) if load(path)["status"] != "PASS"]
    cost = load(LANE / "policy-cost-v2.json")
    value = {"schema": "quantbt.q12110.final_report.v1", "status": "LOCAL_SCOPED_PHASE_PASS",
        "gates": receipts, "artifact": native, "tests": tests, "failed_history": failed,
        "cleanup": {"receipt": ref(LANE / "cleanup.json"), "result": cleanup, "retained_bytes": retained},
        "cost": {"receipt": ref(LANE / "policy-cost-v2.json"), "cells": len(cost["cells"]),
            "p50_ms_range": [min(row["p50_ms"] for row in cost["cells"]), max(row["p50_ms"] for row in cost["cells"])]},
        "reviewed_implementation_commit": subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
        "versions": {"core": "1.2.0", "native": "0.4.3", "future_approved_pair_not_activated": "1.2.1/0.4.4"},
        "source_identity": "EXACT_HASHED_GATE_MANIFESTS_NOT_ASSUMED_HEAD_EQUIVALENCE",
        "known_in_scope_correctness_debt": [], "publication": "NOT_AUTHORIZED",
        "boundaries": ["generic modeled profiles not verified venue-native payloads",
            "spot protection long-only and nonzero base fees guarded; position-short protection tested",
            "virtual fill-OCO protection may wait behind existing TP commitments",
            "bounded audit truncation explicit", "per-run lowering and bounded controller clones remain optimization opportunities",
            "no package/account completion inference", "installed/remote/render/release not certified here"]}
    text = f"""# Q121-10 Phase Report

Status: **LOCAL_SCOPED_PHASE_PASS**, conditional on the accompanying terminal
documentation receipt being PASS. No capability/version/publication promotion.
Exact source/artifact hashes and all receipts are in `phase-report.json`.

## Delivered

- Six executable generic policies: level-k BBO, chase, visible slicing, TWAP,
  bracket/OCO and ordered-observation trailing, on the existing Rust financial
  order session. No policy-owned account, fill generator or Python per-quote loop.
- Client received and modeled native-local frontiers stay distinct. Entry demand,
  gross fill lots, exit budgets, pending cancels and actual task completion are
  separate. No implicit market remainder or child-terminal package completion.
- Readonly typed SoA outputs, validity masks and JSON-safe cold summary;
  [view-data specification](view-data-spec.md) and [public examples](policy_examples.md).

## Verification

| Gate | Actual result |
| --- | --- |
| Rust oracle/affected unit integration | {tests['rust_passed']} passed, zero ignored |
| Public policy/affected Python regression | {tests['public']['tests']} passed, zero skipped/errors/failures |
| Source-to-wheel binding | Exact pinned source and retained local CPython3.12 native candidate |
| Retention/input-preparation pilot | 36 matched public cells; actual accounting/task counters agree |
| Observed facts | One retained Q121-09 public slice; BBO and visible slicing only |
| Architecture | Ownership/import boundary gate PASS, no threshold increase |

Historical failures are retained, not rewritten. Review found and closed external
cancel report identity, Definition wakes, catch-up frontiers, canonical rejection
lineage and mandatory wake/match capacity. Rejections before financial commit
preserve account and operation counts. Corrected fixture mistakes are explicitly
identified in the [work journal](work-journal.md).

## Local Cost

One warm-up plus nine samples per cell; six policies x three retention levels x
fresh/reused immutable Python requests. Public p50 spans
**{value['cost']['p50_ms_range'][0]:.3f}–{value['cost']['p50_ms_range'][1]:.3f} ms** on tiny fixtures.
This is descriptive, not a historical speedup/no-regression claim. Per-run cold
lowering still occurs; input reuse is not native prepared-session reuse. Parent
loops require one native batch call/run and no user callback on these static
fixtures. Arbitrary reactive user callbacks remain Python and unchanged.

## Boundaries

Generic native locus is **not** an effective-dated venue-native order API.
No empirical queue/impact/latency calibration or live execution claim. Visible
slicing is not hidden reserve. Spot protection is long-only and nonzero base-fee
protection is guarded; position-short protection has actual-account controls.
Fill-OCO stop protection can wait behind working TP commitments; this gap is
reported, not hidden. Bounded audit truncation is explicit. Entry completion is
not protection flatness, settled assets or package/account lifecycle completion.

Q121-11/12 package/family work, Q121-15/16 installed/render/remote certification
and release are not run or promoted here. Published versions remain untouched.

## Cleanup

Host PID1 `{cleanup['host_pid1']}`; {cleanup['host_pids_checked']} processes checked,
zero busy owners, {cleanup['protected_files']} protected files, zero hash mismatches.
Registered inactive scratch removed; observed free-space delta
**{cleanup['observed_free_bytes_delta']/1024**2:.2f} MiB**. Available disk afterward
**{cleanup['after_available_bytes']/1024**3:.2f} GiB**; retained lane
**{retained/1024**2:.2f} MiB** before these small terminal reports, below64MiB.
Wheels, failed receipts, source, offline dependencies, primary environment,
private data and unrelated services preserved. Candidate reload requires fresh
extraction from the exact retained wheel; no installed-consumer claim.
"""
    with (DOCS / "phase-report.md").open("x") as stream:
        stream.write(text)
    with (DOCS / "terminal-journal.md").open("x") as stream:
        stream.write("# Q121-10 Terminal Journal\n\n"
            "The [phase report](phase-report.md) supersedes admission/intermediate "
            "status headers without rewriting their historical receipts. Final gates "
            "use matching exact source-pin manifests and candidate003. Both delegates "
            "are closed; host cleanup is terminal and preserves every failed receipt. "
            "No downstream phase, network, push, CI, version activation or release occurred.\n")
    maintenance = ROOT / "docs/maintenance/Q121_10_CLEANUP.md"
    with maintenance.open("x") as stream:
        stream.write("# Q121-10 Cleanup\n\n"
            f"Host-verified receipt: `.maturin/q121-10/attempt-001/cleanup.json` "
            f"SHA256 `{ref(LANE/'cleanup.json')['sha256']}`.\n\n"
            f"Removed {len(cleanup['removed_paths'])} exact registered inactive roots; "
            f"observed free-space change {cleanup['observed_free_bytes_delta']} bytes. "
            f"Protected {cleanup['protected_files']} files; zero mismatches. "
            f"Free disk afterward {cleanup['after_available_bytes']} bytes; "
            f"free inodes {cleanup['after_free_inodes']}. No active environment, "
            "offline dependency, private alpha/data, receipt or wheel was removed. "
            "No global cache purge. Candidate extension scratch requires re-extraction "
            "before a later test. Early global pytest temporary paths are not assumed "
            "phase-owned and were not recursively purged.\n\n"
            "See the [terminal phase report](../upgrades/q121-10/phase-report.md).\n")
    command = [sys.executable, "tools/check_docs_links.py", "--check-anchors"]
    documents = [ROOT / "upgrade/implement.md", maintenance, *sorted(DOCS.glob("*.md"))]
    for path in documents:
        command.extend(["--file", str(path.relative_to(ROOT))])
    checked = subprocess.run(command, cwd=ROOT, env={**os.environ, "PYTHONDONTWRITEBYTECODE":"1"},
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    log = LANE / "terminal-documentation.log"
    with log.open("x") as stream:
        stream.write(checked.stdout)
    doc_receipt = {"status":"PASS" if checked.returncode==0 else "FAIL_RETAINED", "command":command,
        "exit_code":checked.returncode, "log":ref(log), "documents":[ref(path) for path in documents],
        "scope":"SCOPED_LOCAL_LINKS_AND_ANCHORS_NOT_GLOBAL_HISTORICAL_DOC_CERTIFICATE"}
    save(LANE / "terminal-documentation.json", doc_receipt)
    if checked.returncode:
        raise ValueError("terminal documentation gate failed; retained without phase PASS")
    value["documentation"] = ref(LANE / "terminal-documentation.json")
    save(DOCS / "phase-report.json", value)
    print(json.dumps({"status": value["status"], "tests": tests, "retained_bytes": retained}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--finalize", action="store_true")
    args = parser.parse_args()
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q12110-report", command=sys.argv):
        receipts, native, tests = gates(), artifact(), counts()
        (finalize if args.finalize else prepare)(receipts, native, tests)


if __name__ == "__main__":
    main()
