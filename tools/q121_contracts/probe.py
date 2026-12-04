"""Small preparation-only cost witness; no optimizer, financial run or speedup claim."""

from __future__ import annotations

import argparse
from dataclasses import replace
import hashlib
import importlib.metadata
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

import numpy as np

from quantbt import PreparedMarketCacheV2, QuantBTEndpoint
from quantbt.contracts import DataCapabilityRequestV1, read_mini_bundle


ROOT = Path(__file__).resolve().parents[2]


def run():
    root = ROOT / "tests/fixtures/q12102_data/adp_core"
    request = DataCapabilityRequestV1.from_dict(json.loads((root / "request.json").read_text()))
    request = replace(request, requirements=tuple(r for r in request.requirements if r.kind == "ohlcv"))
    bundle = read_mini_bundle(root, request)
    frames = bundle.market_frames()
    cache = PreparedMarketCacheV2(max_entries=2, max_bytes=1_000_000)
    plain = QuantBTEndpoint.prepare_market(frames)
    verified = QuantBTEndpoint.prepare_market(bundle)
    for name in ("opens", "highs", "lows", "closes", "volumes"):
        np.testing.assert_array_equal(getattr(plain, name), getattr(verified, name))
    assert plain.fingerprint != verified.fingerprint  # provenance is part of cache identity
    timings = {name: [] for name in ("legacy_frame", "verified_bundle_fresh", "verified_bundle_cache")}
    calls = {"legacy_frame": lambda: QuantBTEndpoint.prepare_market(frames),
             "verified_bundle_fresh": lambda: QuantBTEndpoint.prepare_market(bundle),
             "verified_bundle_cache": lambda: QuantBTEndpoint.prepare_market(bundle, cache=cache)}
    names = list(calls)
    for i in range(23):
        for name in names if i % 2 == 0 else reversed(names):
            start = time.perf_counter_ns()
            value = calls[name]()
            duration = time.perf_counter_ns() - start
            if i >= 3:
                timings[name].append(duration / 1_000_000)
            if name != "verified_bundle_cache":
                value.close()
    # Legacy default fingerprint is checked in an isolated noneditable B0 process.
    expression = ("import json,importlib.metadata;from quantbt import QuantBTEndpoint;"
                  "r=QuantBTEndpoint.prepare_instruments(symbols=['PAIR'],contract_size=10.0,leverage=1.0,fee_rate=0.0,qty_step=0.1);"
                  "print(json.dumps({'fingerprint':r.fingerprint,'metadata':r.metadata(),'core_distribution':importlib.metadata.version('quantbt-engine')},sort_keys=True))")
    before = json.loads(subprocess.check_output([sys.executable, "-I", "-B", "-c", expression], cwd="/tmp"))
    current = QuantBTEndpoint.prepare_instruments(symbols=["PAIR"], contract_size=10., leverage=1., fee_rate=0., qty_step=.1)
    if {key: before[key] for key in ("fingerprint", "metadata")} != {"fingerprint": current.fingerprint, "metadata": current.metadata()}:
        raise AssertionError("legacy default fingerprint or metadata changed against installed B0")
    return {"schema": "quantbt.q12102.preparation_cost.v1", "status": "PASS",
        "scope": "2_INSTRUMENTS_2_BARS_PREPARATION_ONLY_NOT_PUBLIC_WFO_BENCHMARK",
        "repetitions": 20, "warmups": 3, "numpy_threads": 1,
        "timing_ms": {name: {"p50": statistics.median(v), "p95": float(np.quantile(v, .95)),
                     "min": min(v), "max": max(v)} for name, v in timings.items()},
        "decoded_json_bytes": bundle.bytes_read, "prepared_array_bytes": verified.nbytes,
        "bundle_manifest_sha256": hashlib.sha256(bundle.manifest_bytes).hexdigest(),
        "legacy_B0_default_fingerprint_equal": True, "arrays_equal": True,
        "B0_core_distribution": before["core_distribution"],
        "new_native_FFI_calls": 0, "speedup_claim": False,
        "cache_limit": "market allocation reused; bounded actual byte verification still happens at ingress"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run()
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
