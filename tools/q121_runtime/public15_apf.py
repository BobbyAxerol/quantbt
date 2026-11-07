"""Isolated matched APF request costs; read-only, no financial execution."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import statistics
import time

from public15_worker import LANE, ROOT, assert_origins, isolate, tree_identity


def samples(call, *, label=None, journal=None):
    result, elapsed, witnesses = None, [], []
    for _ in range(5):
        start = time.perf_counter_ns()
        result = call()
        elapsed.append(time.perf_counter_ns() - start)
        text = result if isinstance(result, str) else result.to_json()
        witnesses.append(dict(result_id=getattr(result, "identity", None),
                              canonical_sha256=hashlib.sha256(text.encode()).hexdigest()))
        if journal is not None:
            journal.write(json.dumps(dict(section=label, index=len(elapsed)-1,
                wall_ns=elapsed[-1], **witnesses[-1]), sort_keys=True, allow_nan=False) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
            print(json.dumps(dict(section=label, completed=len(elapsed), registered=5)), flush=True)
    if any(value != witnesses[0] for value in witnesses):
        raise ValueError("measured APF samples changed canonical output")
    return result, dict(raw_ns=elapsed, p50_ns=statistics.median(elapsed),
                       p95_ns=max(elapsed), sample_witnesses=witnesses,
                       p95_scope="descriptive maximum of five observations")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=("B1", "B2"), required=True)
    parser.add_argument("--rows", type=int, choices=(384, 2048), required=True)
    args = parser.parse_args()
    identity = isolate(args.source, LANE / "scratch" /
                       ("native-import-v2" if args.source == "B2" else "native-import"))
    from quantbt.diagnostics.apf import InMemoryEvidenceSource, QuantBTDiagnostics

    example = ROOT / "docs/upgrades/q121-14/public_example.py"
    service, options, full, _, _ = runpy.run_path(str(example))["request"](rows=args.rows)
    with (LANE / f"apf-{args.rows}-{args.source}-samples.jsonl").open("x") as journal:
        fresh, fresh_time = samples(lambda: QuantBTDiagnostics(InMemoryEvidenceSource(full)).apf(**options),
                                    label="fresh", journal=journal)
        prepared = service.apf(**options)
        cached, cached_time = samples(lambda: service.apf(**options), label="prepared", journal=journal)
        if fresh.to_json() != prepared.to_json() or fresh.to_json() != cached.to_json():
            raise ValueError("fresh/prepared request changed canonical output")
        _, json_time = samples(cached.to_json, label="json_readback", journal=journal)
    output = dict(schema="quantbt.q12115.apf_cost.v1", identity=identity,
        example_sha256=hashlib.sha256(example.read_bytes()).hexdigest(), rows=args.rows,
        runs=3, train_rows=128, draws=1024, repeats=5, threads=1,
        result_id=cached.identity, canonical_sha256=hashlib.sha256(cached.to_json().encode()).hexdigest(),
        result_bytes=len(cached.to_json().encode()), timings=dict(fresh=fresh_time, prepared=cached_time,
        json_readback=json_time), work=service.work, cache_bytes=service.retained_cache_bytes,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        status="MEASURED_NOT_A_PERFORMANCE_GATE", financial_replays=service.work["financial_replays"],
        comparison="B1/B2 same Q12114 recipe only; B0 lacks APF, not treated as PASS",
        limitations=["Five repeats are descriptive, not the 20-pair public-fast-path gate.",
            "Fresh includes source validation and analysis with a new service, not process startup.",
            "Prepared retains source validation; no strategy, optimizer or replay is omitted."])
    if output["financial_replays"]:
        raise ValueError("read-only APF unexpectedly executed finance")
    service.clear()
    if service.retained_cache_bytes:
        raise ValueError("explicit APF release failed")
    assert_origins(Path(identity["core_root"]), Path(identity["native_root"]))
    for name in ("core", "native"):
        if tree_identity(identity[name + "_root"]) != identity[name + "_tree_sha256"]:
            raise ValueError("APF source/native tree changed during measurements")
    with (LANE / f"apf-{args.rows}-{args.source}.json").open("x") as stream:
        json.dump(output, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(source=args.source, rows=args.rows, status=output["status"],
                         result_id=output["result_id"], timings=output["timings"])))


if __name__ == "__main__":
    main()
