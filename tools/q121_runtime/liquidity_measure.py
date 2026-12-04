"""Registered bounded public workloads, not a kernel-only speed claim."""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path
import resource
import runpy
import statistics
import time

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-09/attempt-001"
WARMUPS, REPEATS = 1, 9


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", type=int, choices=(1, 2, 3, 4), default=1)
    args = parser.parse_args()
    import _quantbt_native as native
    fixture = runpy.run_path(str(ROOT / "tests/liquidity_q12109/test_public_depth.py"))
    event, place, request, execute = (fixture[name] for name in ("book_event", "place", "request", "run"))
    rows = []
    for sources, orders, depth in ((1, 1, 1), (128, 1, 1), (128, 8, 10)):
        levels = ((1, 99, 100),) + tuple((-1, 100 + k, 2) for k in range(depth))
        events = tuple(event(i, i, levels=levels, previous=None if i == 1 else i - 1) for i in range(1, sources + 1))
        commands = tuple(place(200 + i, 2 + i, lots=2, tif="ioc") for i in range(orders))
        expected_filled = orders * 2
        remaining = expected_filled
        price_cost = 0
        for k in range(depth):
            used = min(remaining, 2)
            price_cost += used * (100 + k)
            remaining -= used
        if remaining: raise AssertionError("registered cell lacks capacity")
        expected_nav = 20000 - price_cost + expected_filled * 100
        for retention in ("score", "compact", "audit"):
            make = lambda: replace(request(events, commands, retention=retention), as_of=max(100, sources + 5))
            prepared = make()
            observations = []
            for shape in ("fresh_cold_request", "reused_immutable_python_request"):
                samples = []
                for repeat in range(WARMUPS + REPEATS):
                    started = time.perf_counter_ns()
                    result = execute(make() if shape == "fresh_cold_request" else prepared)
                    elapsed = time.perf_counter_ns() - started
                    if repeat >= WARMUPS: samples.append(elapsed / 1e6)
                    output = result.native.order_execution
                    if result.nav != expected_nav or output.liquidity.counters[3] != expected_filled:
                        raise AssertionError((sources, orders, depth, retention, result.nav, expected_nav))
                    observations.append((result.nav, output.original_fill_count, tuple(output.liquidity.counters)))
                ordered = sorted(samples)
                rows.append({"source_events": sources, "orders": orders, "levels_per_side_cap": depth,
                    "retention": retention, "preparation": shape, "milliseconds": samples,
                    "p50_ms": statistics.median(samples), "p95_ms": ordered[-1],
                    "p95_policy": "nearest-rank ceil(.95*9), max of nine; small-sample descriptive only",
                    "native_work_counters": dict(zip(output.liquidity.counter_names, output.liquidity.counters, strict=True)),
                    "actual_fills": output.original_fill_count, "filled_lots": expected_filled,
                    "expected_nav": expected_nav, "actual_nav": result.nav,
                    "audit_rows_materialized": output.liquidity.level_values is not None})
            if len(set(observations)) != 1: raise AssertionError("fresh/reused immutable request outcome divergence")
    result = {"schema": "quantbt.q12109.public_cost.v1", "status": "PASS",
        "protocol": {"warmups": WARMUPS, "repeats": REPEATS, "numeric_threads": 1,
            "cases": [[1, 1, 1], [128, 1, 1], [128, 8, 10]], "all_retention": ["score", "compact", "audit"]},
        "scope": "FULL_PUBLIC_ENDPOINT_CONSTRUCTION_SIMULATE_FFI_FINANCE_AND_COLD_RESULT; no optimizer or network",
        "reuse": "Immutable Python request only. Native lowering still packs per run; no public financial reset/prepared-tape speed claim",
        "native_origin": str(native.__file__), "rows": rows,
        "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "performance_claim": "DESCRIPTIVE_LOCAL_COST_NOT_UNIVERSAL_SPEEDUP_OR_REGRESSION_FREE_CERTIFICATE"}
    suffix = "" if args.revision == 1 else f"-v{args.revision}"
    destination = LANE / f"public-cost{suffix}.json"
    with destination.open("x") as stream: json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
    print(json.dumps({"status": result["status"], "cells": len(rows), "peak_rss_bytes": result["process_peak_rss_bytes"]}))


if __name__ == "__main__": main()
