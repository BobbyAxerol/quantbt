"""Bounded public modeled-package cost samples, not a speedup benchmark."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import resource
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-11/attempt-001"


def main():
    sys.path.insert(0, str(ROOT / "tests/packages_q12111"))
    import _quantbt_native as native
    from test_public_packages import triangle, run, balances
    from test_public_hedge import hedge_request
    from test_public_atomic import atomic_request

    samples = []
    workloads = {"sequential_triangle": triangle(), "partial_hedge": hedge_request(),
                 "modeled_atomic_quote": atomic_request()}
    for name, request in workloads.items():
        previous = None
        for repetition in range(18):
            start = time.perf_counter_ns()
            result = run(request)
            executed = time.perf_counter_ns()
            summary = result.summary()
            reported = time.perf_counter_ns()
            actual = balances(result)
            identity = hashlib.sha256(json.dumps(sorted(actual.items())).encode()).hexdigest()
            if previous is not None and identity != previous:
                raise ValueError("fresh-account repetition changed canonical balances")
            previous = identity
            samples.append({"workload": name, "repetition": repetition,
                "warmup": repetition < 3, "execution_ns": executed-start,
                "cold_summary_ns": reported-executed, "financial_sha256": identity,
                "original_fills": result.native.order_execution.original_fill_count,
                "report_count": result.native.order_execution.report_count,
                "native_visited": result.native.carry_visited,
                "packages": len(summary["packages"]["packages"]),
                "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024})
    def percentile(values, fraction):
        ordered = sorted(values)
        return ordered[round((len(ordered)-1)*fraction)]
    summaries = {}
    for name in workloads:
        selected = [s for s in samples if s["workload"] == name and not s["warmup"]]
        summaries[name] = {"samples": len(selected), "execution_p50_ns": statistics.median(s["execution_ns"] for s in selected),
            "execution_p95_ns": percentile([s["execution_ns"] for s in selected], .95),
            "summary_p50_ns": statistics.median(s["cold_summary_ns"] for s in selected),
            "max_process_rss_bytes": max(s["peak_rss_bytes"] for s in selected)}
    extensions=list(Path(native.__file__).parent.glob("*.so"))
    if len(extensions)!=1:
        raise ValueError("one loaded candidate extension required")
    output = {"schema": "quantbt.q12111.package_cost.v1", "warmups": 3,
        "measured_repetitions": 15, "samples": samples, "summary": summaries,
        "native_import": native.__file__,
        "native_extension": str(extensions[0]),
        "native_sha256": hashlib.sha256(extensions[0].read_bytes()).hexdigest(),
        "classification": "CANDIDATE_PUBLIC_COST_NOT_MATCHED_BASELINE_SPEEDUP",
        "callbacks": 0, "numeric_threads": 1, "venue_calibration": "NOT_CERTIFIED"}
    with (LANE / "package-cost-v5.json").open("x") as stream:
        json.dump(output, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(summaries, sort_keys=True))


if __name__ == "__main__":
    main()
