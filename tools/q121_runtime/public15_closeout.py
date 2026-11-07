"""Reconcile retained Q12115 evidence; never a release or profitability gate."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-15/attempt-001"
DOCS = ROOT / "docs/upgrades/q121-15"
PRIMARY = (
    "generic_callback", "generic_high_churn", "numeric_every_bar", "numeric_high_churn",
    "static_commands", "target_units", "pct_transition", "shared_portfolio", "intrabar",
    "bounded_package", "options", "wfo_mode1", "wfo_mode2", "wfo_mode3", "wfo_mode4",
    "wfo_mode5", "plot_report",
)
PROOFS = (
    "public-final-source-v5", "benchmark-interrupt-regression", "closeout-evidence-tests",
    "native-regression-final",
    "producer-review-and-safe-process", "diagnostics-regression-current",
    "metrics-regression-scoped", "mature-event-meta-current", "mature-v3-meta-current",
    "mature-scalar-meta-current", "mature-package-meta-current", "mature-intrabar-meta-current",
    "current-financial-boundaries", "core-public-gallery-v2", "architecture-gate",
    "public-api-inventory", "domain-public-gallery-v2",
    "retention-amendment-tests", "acceptance-composition-current",
    "acceptance-final-reconciliation", "q121-data-handshake-current", "collector-final-tests",
)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    def reject(value):
        raise ValueError(f"nonfinite JSON in {path}: {value}")
    return json.loads(Path(path).read_text(), parse_constant=reject)


def reference(path):
    path = Path(path)
    return {"path": str(path.relative_to(ROOT)), "sha256": digest(path)}


def junit_counts(path):
    cases = list(ET.parse(path).getroot().iter("testcase"))
    result = dict(passed=0, failed=0, errors=0, skipped=0)
    for case in cases:
        key = ("failed" if case.find("failure") is not None else
               "errors" if case.find("error") is not None else
               "skipped" if case.find("skipped") is not None else "passed")
        result[key] += 1
    return result


def receipt(path):
    value = load(path)
    directory = Path(path).parent
    if value["status"] == "PASS" and (value["exit_code"] != 0 or
            not value["source_unchanged"] or value["stop_reason"] is not None):
        raise ValueError("passing receipt contradicts execution facts")
    for key, name in (("log_sha256", "command.log"), ("source_pins_sha256", "source-pins.json")):
        if value[key] != digest(directory / name):
            raise ValueError(f"receipt dependency changed: {directory}/{name}")
    row = {**reference(path), **value}
    junit = directory / "junit.xml"
    if junit.exists():
        row["junit"] = {**reference(junit), **junit_counts(junit)}
        row["unexecuted"] = [dict(name=case.attrib.get("name"),
                                  reason=case.find("skipped").attrib.get("message", ""))
                             for case in ET.parse(junit).getroot().iter("testcase")
                             if case.find("skipped") is not None]
        if value["status"] == "PASS" and (row["junit"]["failed"] or row["junit"]["errors"]):
            raise ValueError("passing receipt contradicts JUnit")
    return row


def proof_inventory():
    return {name: receipt(LANE / name / "receipt.json")
            if (LANE / name / "receipt.json").exists() else {"status": "NOT_RUN"}
            for name in PROOFS}


def benchmark_inventory():
    """Keep each self-contained harness/contract identity; never average studies."""
    candidates = {name: [] for name in PRIMARY}
    cold = {name: [] for name in PRIMARY}
    for directory in sorted((LANE / "public15-benchmarks").iterdir()):
        aggregation = directory / "aggregation.json"
        summary = directory / "summary.json"
        if aggregation.exists():
            value = load(aggregation)
            if value.get("status") != "AGGREGATED_MEASUREMENTS_NOT_A_PHASE_CERTIFICATE":
                raise ValueError("unrecognized aggregation status")
            for source in value["sources"]:
                parent = Path(source["directory"]).resolve()
                if not parent.is_relative_to((LANE / "public15-benchmarks").resolve()):
                    raise ValueError("aggregation references outside its evidence lane")
                for name, expected in source["file_sha256"].items():
                    if digest(parent / name) != expected:
                        raise ValueError("aggregated source changed")
            identity = value["arm_identities"]
            ref = aggregation
        elif summary.exists():
            value = load(summary)
            registration = load(directory / "registration.json")
            if value.get("errors") or not value.get("harness_unchanged") or value.get("admission_only"):
                continue
            if value["raw_samples_sha256"] != digest(directory / "samples.jsonl"):
                raise ValueError("benchmark raw samples changed")
            identity = {arm: next(iter(value["identities"].values()))[arm][0]["identity"]
                        for arm in ("B0", "B1", "B2")}
            ref = summary
            if registration["measurement"] == "cold_fresh_process":
                for name, comparisons in value["comparisons"].items():
                    if name in cold and all(v["measured_pairs"] == 5 for v in comparisons):
                        cold[name].append({**reference(ref), "comparisons": comparisons,
                                           "arm_identities": identity})
                continue
        else:
            continue
        for name, comparisons in value["comparisons"].items():
            if name in candidates and all(v["measured_pairs"] == 20 for v in comparisons):
                candidates[name].append({**reference(ref), "comparisons": comparisons,
                                          "arm_identities": identity})
    # One final core tree is required; older rows remain retained but cannot
    # silently replace a final-source measurement.
    from public15_worker import tree_identity
    final_core = tree_identity(ROOT / "src/quantbt")
    rows = {}
    for name in PRIMARY:
        warm = [v for v in candidates[name] if v["arm_identities"]["B2"]["core_tree_sha256"] == final_core]
        fresh = [v for v in cold[name] if v["arm_identities"]["B2"]["core_tree_sha256"] == final_core]
        if len(warm) > 1 or len(fresh) > 1:
            raise ValueError(f"multiple final-source studies require explicit disposition: {name}")
        rows[name] = dict(warm=warm[0] if warm else {"status": "NOT_RUN"},
                          cold=fresh[0] if fresh else {"status": "NOT_RUN"})
    return rows


def warm_rows(source, workload):
    source = Path(source)
    data = load(source)
    paths = ([Path(v["directory"]) / "samples.jsonl" for v in data["sources"]]
             if "sources" in data else [source.parent / "samples.jsonl"])
    return [row for path in paths for line in path.read_text().splitlines()
            if (row := json.loads(line)).get("type") == "sample" and not row.get("warmup")
            and row["workload"] == workload]


def disclose_latency(benchmarks):
    if __package__:
        from .public15_benchmark import compare
    else:
        from public15_benchmark import compare
    for name, cells in benchmarks.items():
        warm = cells["warm"]
        if "path" not in warm:
            continue
        samples = warm_rows(ROOT / warm["path"], name)
        warm["descriptive_reanalysis"] = dict(
            original_comparisons_preserved=True,
            scope="Same registered bootstrap on retained raw rows; no execution or replacement of original gates",
            analysis_harness=reference(Path(__file__).with_name("public15_benchmark.py")),
            comparisons=[compare(samples, arm, 20, False, False) for arm in ("B0", "B1")])


def memory_samples(benchmarks):
    rows = {}
    for name, cells in benchmarks.items():
        if "path" not in cells["warm"]:
            continue
        samples = [v for v in warm_rows(ROOT / cells["warm"]["path"], name) if v.get("arm") == "B2"]
        samples.sort(key=lambda v: v["repetition"])
        rows[name] = dict(samples=len(samples), first_rss_after_bytes=samples[0]["rss_after_bytes"],
            last_rss_after_bytes=samples[-1]["rss_after_bytes"],
            max_process_peak_rss_bytes=max(v["peak_rss_bytes"] for v in samples),
            max_retained_output_bytes=max(v["retained_output_bytes"] for v in samples),
            scope="descriptive repeated-process observations; not GC-normalized leak proof")
    return rows


def save(directory, name, value):
    path = directory / name
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    path.chmod(0o444)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(LANE.resolve()) or output.exists():
        raise ValueError("new output directory inside the registered retained lane required")
    from public15_source import verify
    authority = verify()
    proofs, benchmarks = proof_inventory(), benchmark_inventory()
    disclose_latency(benchmarks)
    commands = {p.parent.name: receipt(p) for p in sorted(LANE.glob("*/receipt.json"))}
    missing = [name for name, value in proofs.items() if value["status"] != "PASS"]
    missing_benchmarks = [name + ":" + kind for name, cells in benchmarks.items()
                          for kind in ("warm", "cold") if "path" not in cells[kind]]
    gates = {name: [v["gate"] for v in cell["warm"].get("comparisons", ())]
             for name, cell in benchmarks.items()}
    unresolved = {name: values for name, values in gates.items()
                  if any(value != "PASS_SAME_CONTRACT_REGISTERED_WARM_BUDGET" for value in values)}
    common = dict(schema="quantbt.q12115.evidence_reconciliation.v1",
        captured_utc=datetime.now(timezone.utc).isoformat(), publication="NOT_AUTHORIZED",
        authority=reference(DOCS / "source_authority_changes_v4.json"),
        source_scope_members=len(authority["members"]),
        installed_release="Q12116_NOT_RUN_NOT_AUTHORIZED")
    output.mkdir()
    save(output, "performance_paired_results.json", {**common, "workloads": benchmarks,
         "missing": missing_benchmarks, "nonpassing_warm_gates": unresolved})
    save(output, "bounded_test_resource_receipts.json", {**common, "commands": commands,
         "max_observed_tree_rss_bytes": max(v["observed_tree_peak_rss_bytes"] for v in commands.values()),
         "max_observed_scratch_bytes": max(v["observed_scratch_peak_bytes"] for v in commands.values()),
         "retained_failures": [name for name, v in commands.items() if v["status"] != "PASS"],
         "cleanup": "PENDING_TERMINAL_HOST_VERIFIED_RECEIPT"})
    save(output, "wfo_methodology_regression.json", {**common, "proofs": proofs,
         "test_totals": "OVERLAPPING_GROUPS_NOT_SUMMED", "missing": missing,
         "native_currency_wfo": "OWNER_APPROVED_NOT_SUPPORTED_WITH_PREWORK_GUARD",
         "mode5_scope": "full-development calibration is not historical causal deployment"})
    save(output, "memory_soak_report.json", {**common, "workloads": memory_samples(benchmarks),
         "native_repeated_reset_and_allocation_tests": proofs["native-regression-final"],
         "limits": "tracemalloc tests bound Python allocations; process RSS is separate; not an unlimited-duration soak"})
    save(output, "local_qualification.json", {**common,
         "status": "INCOMPLETE" if missing or missing_benchmarks else
                   "SOURCE_CHECKS_PASS_PERFORMANCE_OWNER_REVIEW" if unresolved else
                   "SOURCE_AND_MEASUREMENT_CHECKS_PASS_CLEANUP_PENDING",
         "missing_proofs": missing, "missing_benchmarks": missing_benchmarks,
         "performance_nonpassing": unresolved,
         "cleanup": "PENDING_TERMINAL_HOST_VERIFIED_RECEIPT", "zero_release_actions": True})
    print(json.dumps(dict(output=str(output), missing_proofs=missing,
        missing_benchmarks=missing_benchmarks, performance_nonpassing=unresolved), sort_keys=True))


if __name__ == "__main__":
    main()
