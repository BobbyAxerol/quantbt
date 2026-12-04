"""Registered supplied-product batch cost, not an old/new or WFO benchmark."""
from dataclasses import replace
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time

import numpy as np

from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest,
    run_financial_replay,
)
from quantbt.core.product_lifecycle import (
    ProductBundle, ProductEvent, ProductProfile, ProductFactor,
    ProductRiskRequest, ProductRiskScenario,
)

DAY = 86_400_000_000_000


def request():
    profile = ProductProfile(0, "linear_future", 0, 0, 199*DAY,
        200*DAY, 200*DAY, 200*DAY, 201*DAY)
    events = [ProductEvent(1000, "definition", (), 0, 0, 1, 0, profile=profile)]
    for day in range(1, 121):
        ts, seq = day*DAY, day*2-1
        events.append(ProductEvent(1000+seq, "fixing", (0, ts, ts, 0),
            ts, ts, 1, seq, value=str(100+day)))
        events.append(ProductEvent(1001+seq, "variation", (0, 0, 1000+seq, 0),
            ts, ts, 1, seq+1))
    fx = (FinancialPrice(1, 0, 0, maximum_age_ns=300*DAY),)
    risk = ProductRiskRequest((ProductFactor(0, "price", 120*DAY, 120*DAY,
        DAY, (0.,), (0.,), (1.,), (0.,)),), tuple(
        ProductRiskScenario(i, 120*DAY, fx,
            (FinancialPrice(mark, 120*DAY, 120*DAY, maximum_age_ns=DAY),))
        for i, mark in enumerate((219., 221.))))
    events.append(ProductEvent(1241, "risk", (), 120*DAY, 120*DAY, 1, 241, risk=risk))
    return FinancialReplayRequest((0,), (FinancialCurrency("0.01"),), (),
        120*DAY, 0, fx, instruments=(FinancialInstrument(0, "1"),),
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 1, 100., 0),),
        marks=(FinancialPrice(220, 120*DAY, 120*DAY, maximum_age_ns=DAY),),
        product_bundle=ProductBundle(tuple(events)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    import _quantbt_native as native
    rows, baseline = [], None
    req = request()
    for retention in ("score", "compact", "audit"):
        current = replace(req, retention=retention)
        samples = []
        for i in range(23):
            start = time.perf_counter_ns()
            result = run_financial_replay(current)
            elapsed = (time.perf_counter_ns()-start)/1e6
            assert result.nav == 1120
            assert result.product_risk_values.tolist() == [1., 0.]
            assert result.product_scenario_values.tolist() == [1119., 1121.]
            signature = (result.balance_counts.tolist(), result.position_lots.tolist(), result.position_basis.tolist())
            if baseline is None:
                baseline = signature
            assert signature == baseline
            if i >= 3:
                samples.append(elapsed)
        rows.append({"retention": retention, "p50_ms": float(np.percentile(samples, 50)),
            "p95_ms": float(np.percentile(samples, 95)), "samples_ms": samples,
            "carry_events": result.carry_visited, "product_trace_rows": result.product_trace_metadata.size//10})
    output = {"schema": "quantbt.q12106.benchmark.v1", "status": "PASS",
        "scope": "ONE_BATCH_PYTHON_LOWERING_NATIVE_EXECUTION_TYPED_OUTPUT; fixture/import/report construction excluded",
        "simulated_days": 120, "event_count": len(req.product_bundle.events),
        "warmups": 3, "repetitions": 20, "rows": rows,
        "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        "native_extension": native.__file__, "native_extension_sha256": hashlib.sha256(Path(native.__file__).read_bytes()).hexdigest(),
        "no_old_new_or_wfo_speedup_claim": True}
    with args.out.open("x") as stream:
        json.dump(output, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(output, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
