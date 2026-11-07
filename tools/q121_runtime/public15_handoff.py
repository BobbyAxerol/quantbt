"""Publish compact source-only summaries; preserve original local evidence."""

import argparse
from collections import Counter
import json
import os
import sys
from pathlib import Path

try:
    from .owner import runtime_owner
    from .public15_benchmark import allocated
    from .public15_closeout import DOCS, LANE, ROOT, digest, load, reference, save
    from .public15_resources import resource_policy
except ImportError:
    from owner import runtime_owner
    from public15_benchmark import allocated
    from public15_closeout import DOCS, LANE, ROOT, digest, load, reference, save
    from public15_resources import resource_policy


def summarize():
    directory = LANE / "closeout-v1"
    qualification = load(directory / "local_qualification.json")
    if qualification["missing_proofs"] or qualification["missing_benchmarks"]:
        raise ValueError("source qualification coverage incomplete")
    performance = load(directory / "performance_paired_results.json")
    memory = load(directory / "memory_soak_report.json")
    rows, gates = {}, Counter()
    for name, cells in performance["workloads"].items():
        if memory["workloads"][name]["samples"] != 20:
            raise ValueError("per-workload memory sample count differs")
        values = []
        for original, descriptive in zip(cells["warm"]["comparisons"],
                cells["warm"]["descriptive_reanalysis"]["comparisons"], strict=True):
            if original["measured_pairs"] != 20 or original["financial_parity"] != "EQUAL":
                raise ValueError("warm financial/coverage gate failed")
            gates[original["gate"]] += 1
            values.append(dict(comparator=original["comparator"], gate=original["gate"],
                timing=original["timing"], ratios=original["ratios"],
                ratio_intervals=descriptive["ratio_intervals"],
                latency_rss_only_gate=descriptive.get("latency_rss_only_gate", descriptive["gate"])))
        cold = cells["cold"]["comparisons"]
        if any(v["measured_pairs"] != 5 or v["financial_parity"] != "EQUAL" for v in cold):
            raise ValueError("cold financial/coverage gate failed")
        rows[name] = dict(warm=values, cold=[{k: v[k] for k in
            ("comparator", "gate", "timing", "ratios")} for v in cold],
            warm_evidence={k: cells["warm"][k] for k in ("path", "sha256")},
            cold_evidence={k: cells["cold"][k] for k in ("path", "sha256")})
    if len(rows) != 17:
        raise ValueError("primary workload roster incomplete")
    save(DOCS, "performance_summary.json", dict(schema="quantbt.q12115.public_performance_summary.v1",
        status="MEASUREMENTS_COMPLETE_PERFORMANCE_OWNER_REVIEW", workloads=rows, gates=dict(gates),
        scope="Local source; five fresh interpreters are not cold OS caches; no installed/public release claim"))
    save(DOCS, "evidence_index.json", dict(schema="quantbt.q12115.evidence_index.v1",
        qualification_status=qualification["status"], publication="NOT_AUTHORIZED",
        source_artifacts={p.name: reference(p) for p in sorted(directory.glob("*.json"))},
        source_scope=reference(DOCS / "source_authority_changes_v4.json"),
        full_receipts="Local ignored .maturin evidence; not distributed package resources",
        public_summary=reference(DOCS / "performance_summary.json"),
        cleanup="PENDING_TERMINAL_RECEIPT"))
    print(json.dumps(dict(workloads=len(rows), warm_pairs=20, cold_per_arm=5, gates=dict(gates))))


def terminal(cleanup_round=None):
    suffix = "" if cleanup_round is None else "-" + cleanup_round
    cleanup_path = LANE / f"cleanup{suffix}.json"
    pins_path = LANE / f"cleanup-protected-pins{suffix}.json"
    cleanup, pins = load(cleanup_path), load(pins_path)
    if cleanup["status"] != "PASS" or not cleanup["executed"] or cleanup["busy_owners"]:
        raise ValueError("host cleanup did not pass")
    mismatches = [name for name, expected in pins.items()
                  if not (ROOT / name).is_file() or digest(ROOT / name) != expected]
    if mismatches:
        raise ValueError(f"post-cleanup protected files changed: {mismatches}")
    limits, amendment = resource_policy(ROOT)
    retained = allocated(LANE, exclude_scratch=True)
    fs = os.statvfs(ROOT)
    if retained > limits["retained_bytes"] or fs.f_bavail * fs.f_frsize < limits["disk_reserve_bytes"]:
        raise ValueError("terminal resource budget failed")
    save(DOCS, "terminal_receipt.json", dict(schema="quantbt.q12115.terminal.v1",
        status="SOURCE_QUALIFIED_PERFORMANCE_OWNER_REVIEW", phase_exit="HELD_FOR_PERFORMANCE_DISPOSITION",
        source_summary=reference(DOCS / "evidence_index.json"),
        cleanup=reference(cleanup_path), cleanup_pins=reference(pins_path),
        protected_files_reverified=len(pins), protected_mismatches=[],
        observed_cleanup_free_bytes_delta=cleanup["observed_free_bytes_delta"],
        retained_allocated_bytes=retained, approved_retained_bytes=limits["retained_bytes"],
        resource_amendment=amendment, available_bytes=fs.f_bavail * fs.f_frsize,
        owned_scratch_idle_host_verified=True, installed_candidate="Q12116_NOT_RUN_NOT_AUTHORIZED",
        publication="NOT_AUTHORIZED", historical_failures="RETAINED_NOT_RELABELLED"))
    print(json.dumps(dict(retained_bytes=retained, protected_files=len(pins), status="SOURCE_QUALIFIED_PERFORMANCE_OWNER_REVIEW")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--terminal", action="store_true")
    parser.add_argument("--cleanup-round", choices=("terminal-handoff",))
    args = parser.parse_args()
    if args.cleanup_round and not args.terminal:
        parser.error("--cleanup-round requires --terminal")
    if args.terminal:
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q12115-terminal", command=sys.argv):
            terminal(args.cleanup_round)
    else:
        summarize()


if __name__ == "__main__":
    main()
