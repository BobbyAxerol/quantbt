"""Registered small public APF workload; no simulation/optimizer or private input."""
from __future__ import annotations
from dataclasses import asdict
import argparse
import json
import math
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-13/attempt-001"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--round",default="v1",choices=("v1","v2","v3"))
    label = parser.parse_args().round
    import runpy
    from quantbt import APFPlan,EvidenceBundle,QuantBTDiagnostics,InMemoryEvidenceSource,DirectoryEvidenceSource
    from quantbt.diagnostics.apf import export_evidence
    example = runpy.run_path(str(ROOT/"docs/upgrades/q121-13/folder_and_frames_examples.py"))
    base = example["example_bundle"]().record.data
    day, repeats, cells = 86_400_000_000_000, 5, []
    for size in (100,2000):
        m = json.loads(json.dumps(base["manifest"]))
        m.pop("table_digest",None)
        m["clock"].update(end_ns=(size-1)*day,watermark_ns=(size-1)*day,available_at_ns=(size-1)*day,frequency_ns=day)
        m["economics"].update(flow_contract="ATTESTED_NONE",flow_attestation="c"*64)
        m["evidence_role"] = "strict_OOS"
        rows = [dict(time_ns=i*day,sequence=2,available_at_ns=i*day,equity=1000.+i*.01+5*math.sin(i/19),
            status="VALID",segment_id="one",active_exposure=1.,event_refs=[]) for i in range(size)]
        bundle = EvidenceBundle.from_frames(m,economic_path=rows)
        source = InMemoryEvidenceSource((bundle,))
        plan = APFPlan(asof_ns=(size-1)*day,reporting_currency="USD",risk_numeraire="USD",calendar="UTC_24x7",frequency_ns=day)
        timings = dict(fresh=[],cached=[],serialization=[],catalog=[],directory_full=[])
        retained, current = None, QuantBTDiagnostics(source)
        for _ in range(repeats):
            start = time.perf_counter()
            fresh = QuantBTDiagnostics(source).apf(runs=(bundle.manifest.key,),plan=plan)
            timings["fresh"].append(time.perf_counter()-start)
            current.apf(runs=(bundle.manifest.key,),plan=plan)
            start = time.perf_counter()
            cached = current.apf(runs=(bundle.manifest.key,),plan=plan)
            timings["cached"].append(time.perf_counter()-start)
            if fresh.identity != cached.identity:
                raise ValueError("cache changed numeric/status output")
            start = time.perf_counter()
            payload = cached.to_json()
            timings["serialization"].append(time.perf_counter()-start)
            retained = cached
        scratch = LANE/"scratch/pytest"/f"measure-{label}-{size}"
        scratch.mkdir(exist_ok=False)
        archive = export_evidence(bundle,scratch/"archive")
        directory = DirectoryEvidenceSource(archive)
        for _ in range(repeats):
            start = time.perf_counter()
            directory.catalog(asof_ns=plan.asof_ns)
            timings["catalog"].append(time.perf_counter()-start)
            start = time.perf_counter()
            result = QuantBTDiagnostics(directory).apf(runs=(bundle.manifest.key,),plan=plan)
            timings["directory_full"].append(time.perf_counter()-start)
            if result.identity != retained.identity:
                raise ValueError("directory/frame result differs")
        def summary(values):
            return dict(p50_seconds=statistics.median(values),p95_seconds=sorted(values)[-1],
                        raw_seconds=values,p95_definition="nearest_rank_5_repeats_max_not_precision_claim")
        cells.append(dict(rows=size,repeats=repeats,timings={k:summary(v) for k,v in timings.items()},
            result_id=retained.identity,result_bytes=len(payload.encode()),cache_bytes=current.retained_cache_bytes,
            work=current.work,financial_replays=current.work["financial_replays"],
            public_request=asdict(plan)))
        current.clear()
        if current.retained_cache_bytes:
            raise ValueError("explicit cache release failed")
    output = dict(schema="quantbt.q12113.public_cost.v1",cells=cells,
        contract="same_prepared_in_memory_source_and_same_plan; directory includes discovery/read/normalization",
        sources="PUBLIC_SYNTHETIC_NO_ALPHA_OR_EXECUTION",threads=1,
        limitations=["Not a WFO, Rust or version-to-version speed comparison.",
            "Fresh means new service with prepared in-memory evidence, not interpreter cold import.",
            "to_json measures immutable JSON readback; canonical encoding is included in each service request.",
            "Five repeats describe this host, not a precise tail-latency estimate.",
            "Source revalidation remains on cache-hit requests; no financial execution is skipped."])
    name = "apf-performance.json" if label == "v1" else "apf-performance-"+label+".json"
    (LANE/name).write_text(json.dumps(output,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print(json.dumps(dict(rows=[c["rows"] for c in cells],financial_replays=0,parity="PASS")))


if __name__ == "__main__":
    main()
