"""Matched fresh/prepared public APF workload costs, no financial replay."""
import argparse
import cProfile
import json
from pathlib import Path
import pstats
import runpy
import statistics
import time

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-14/attempt-001"


def sample(call, n=5):
    times = []
    value = None
    for _ in range(n):
        start = time.perf_counter()
        value = call()
        times.append(time.perf_counter()-start)
    return value,dict(raw_seconds=times,p50_seconds=statistics.median(times),p95_seconds=max(times),
        p95_definition="nearest-rank five repeats, descriptive maximum not precise tail inference")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows",type=int,choices=(384,2048),required=True)
    rows = parser.parse_args().rows
    from quantbt.diagnostics.apf import InMemoryEvidenceSource, QuantBTDiagnostics
    request = runpy.run_path(str(ROOT/"docs/upgrades/q121-14/public_example.py"))["request"]
    service,options,full,_,_ = request(rows=rows)
    def fresh():
        return QuantBTDiagnostics(InMemoryEvidenceSource(full)).apf(**options)
    report,timing_fresh = sample(fresh)
    prepared = service.apf(**options)
    assert report.identity==prepared.identity
    cached,timing_cached = sample(lambda:service.apf(**options))
    assert cached.identity==report.identity
    text,timing_readback = sample(report.to_json)
    assert text==report.to_json()
    raw,timing_to_dict = sample(report.to_dict)
    assert raw["analysis"]["recipe_id"]==options["analysis_recipe"].identity
    profiler = cProfile.Profile()
    profiler.enable()
    profiled = fresh()
    profiler.disable()
    assert profiled.identity==report.identity
    totals = {}
    for (path,_line,_name),(_cc,_nc,total,_cum,_callers) in pstats.Stats(profiler).stats.items():
        if "/diagnostics/apf/" in path or "/metrics/reporting/" in path or "/mode5/statistics/" in path:
            key = path.split("/src/",1)[-1]
            totals[key] = totals.get(key,0.)+total
    output = dict(schema="quantbt.q12114.public_cost.v1",rows=rows,train_rows=128,evaluation_rows=rows-128,
        runs=3,repeats=5,threads=1,financial_replays=service.work["financial_replays"],
        result_bytes=len(text.encode()),result_id=report.identity,
        work=service.work,retained_cache_bytes=service.retained_cache_bytes,
        timings=dict(fresh=timing_fresh,prepared=timing_cached,json_readback=timing_readback,to_dict=timing_to_dict),
        profiled_python_self_seconds=totals,
        limitations=["New synthetic research workload, not WFO/Rust/version speedup.",
            "Fresh includes immutable source admission and full service request, not interpreter cold start.",
            "Prepared retains source validation; cache eviction may require recomputation.",
            "Canonical JSON encoding is inside service request; to_json only reads immutable bytes.",
            "cProfile timings are instrumented self-time, not unprofiled component latency.",
            "2048-row scaling benchmark is not an additional economic study."])
    with (LANE/f"performance-{rows}.json").open("x") as out:
        json.dump(output,out,sort_keys=True,indent=2,allow_nan=False)
        out.write("\n")
    print(json.dumps(dict(rows=rows,status="PASS_BOUNDED_MATCHED_PUBLIC_WORKLOAD",financial_replays=0,
        fresh_p50=timing_fresh["p50_seconds"],prepared_p50=timing_cached["p50_seconds"])))


if __name__=="__main__":
    main()
