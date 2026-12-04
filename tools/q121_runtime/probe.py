"""Matched fixed public controls, with separate installed/source native processes."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-03/attempt-001"


def worker(label):
    import numpy as np
    import pandas as pd
    import quantbt
    import _quantbt_native as native
    from quantbt import OrderCommand, OrderSide, OrderType, QuantBTEndpoint, StrategyContextRequirements
    size = 100_000
    index = pd.date_range("2024-01-01", periods=size, freq="h", tz="UTC")
    prices = 100. + 0.01*np.sin(np.arange(size)/20.)
    frame = pd.DataFrame({"open": prices, "high": prices+1., "low": prices-1.,
                          "close": prices, "volume": 100.}, index=index)
    common = dict(initial_capital=20_000., leverage=3., fee_rate=.0004,
                  use_funding=False, native_backend="rust", report_level="minimal",
                  reactive_kernel_mode="single_pass", audit_mode="native_trace",
                  execution_contract="event_lifecycle_v3_next_open")

    class Generic:
        def __init__(self): self.calls = 0
        def on_bar_close(self, context):
            self.calls += 1
            _ = float(context.close[0])
            if context.bar_index not in (0, size//2): return ()
            return (OrderCommand(timestamp=context.timestamp, symbol="X", order_type=OrderType.MARKET,
                side=OrderSide.BUY if context.bar_index == 0 else OrderSide.SELL,
                qty=1., reduce_only=context.bar_index != 0, order_id=f"command-{context.bar_index}"),)

    class Numeric:
        quantbt_reactive_numeric_v1 = True
        quantbt_requirements = StrategyContextRequirements(market=("close",), account=("equity",),
            positions=("qty",), fills="none", events="none", active_orders="none", context_mode="numeric")
        def __init__(self): self.calls = 0
        def on_bar_close(self, context, out):
            self.calls += 1
            _ = context.close(0)
            if context.bar_index == 0: out.market(0, OrderSide.BUY, 1.)
            if context.bar_index == size//2: out.market(0, OrderSide.SELL, 1., reduce_only=True)

    endpoints = {
        "generic_callback": QuantBTEndpoint.native_event_strategy(**common, reactive_runtime="legacy_python_loop"),
        "numeric_every_bar": QuantBTEndpoint.native_event_strategy(**common, reactive_runtime="numeric_every_bar_v1"),
        "static_commands": QuantBTEndpoint.native_event_lifecycle(**common),
    }
    commands = [OrderCommand(timestamp=index[1], symbol="X", side=OrderSide.BUY, order_type=OrderType.MARKET,
        qty=1., order_id="entry"), OrderCommand(timestamp=index[size//2], symbol="X", side=OrderSide.SELL,
        order_type=OrderType.MARKET, qty=1., reduce_only=True, order_id="exit")]
    print(json.dumps({"ready": label, "core_import": quantbt.__file__, "native_import": native.__file__}), flush=True)
    for line in sys.stdin:
        workload = json.loads(line)["workload"]
        strategy = Generic() if workload == "generic_callback" else Numeric()
        args = {"order_commands": commands} if workload == "static_commands" else {"strategy": strategy}
        started = time.perf_counter_ns()
        result = endpoints[workload].simulate(data=frame, symbols=["X"], **args)
        elapsed = time.perf_counter_ns()-started
        digest = hashlib.sha256()
        for field in ("equity", "positions", "fees", "funding", "margin"):
            values = np.ascontiguousarray(getattr(result, field).to_numpy(), dtype=np.float64)
            digest.update(values.tobytes())
        print(json.dumps({"workload": workload, "wall_ns": elapsed,
            "financial_sha256": digest.hexdigest(), "callbacks": 0 if workload == "static_commands" else strategy.calls,
            "context_market_snapshot_copy_bytes": result.metadata.get("execution_counters", {}).get("context_market_snapshot_copy_bytes", 0),
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}), flush=True)
        del result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker")
    parser.add_argument("--name", default="costs001")
    parser.add_argument("--candidate-revision", type=int, choices=(1,2,3), default=3)
    parser.add_argument("--smoke", action="store_true", help="One routing/admission sample, not a performance gate")
    args = parser.parse_args()
    if args.worker:
        return worker(args.worker)
    if not args.name.isalnum():
        raise ValueError("alphanumeric receipt name required")
    output = LANE / args.name
    output.mkdir(exist_ok=False)
    progress = (output / "samples.jsonl").open("x")
    warmups, repetitions = (0, 1) if args.smoke else (3, 20)
    import numpy as np
    processes, logs, identities, samples = {}, [], {}, {}
    try:
        for arm in ("B0", "candidate"):
            env = dict(os.environ)
            suffix = "" if args.candidate_revision == 1 else f"-v{args.candidate_revision}"
            env["PYTHONPATH"] = "" if arm == "B0" else str(LANE / f"scratch/native-import{suffix}")+os.pathsep+str(ROOT / "src")
            log = (output / f"probe-{arm}.stderr.log").open("x")
            logs.append(log)
            process = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "--worker", arm],
                cwd="/tmp", env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True)
            processes[arm] = process
            identities[arm] = json.loads(process.stdout.readline())
        if str(ROOT / "src") not in identities["candidate"]["core_import"] or "site-packages" not in identities["B0"]["core_import"]:
            raise ValueError("baseline/source import isolation failed")
        if "native-import" not in identities["candidate"]["native_import"] or "site-packages" not in identities["B0"]["native_import"]:
            raise ValueError("baseline/candidate native isolation failed")
        for workload in ("generic_callback", "numeric_every_bar", "static_commands"):
            rows = {"B0": [], "candidate": []}
            for rep in range(warmups + repetitions):
                for arm in (("B0", "candidate") if rep % 2 == 0 else ("candidate", "B0")):
                    process = processes[arm]
                    process.stdin.write(json.dumps({"workload": workload})+"\n")
                    process.stdin.flush()
                    row = json.loads(process.stdout.readline())
                    progress.write(json.dumps({"arm": arm, "repetition": rep, "warmup": rep < warmups, **row}, sort_keys=True)+"\n")
                    progress.flush()
                    if rep >= warmups: rows[arm].append(row)
            samples[workload] = rows
            print(json.dumps({"completed_workload": workload, "repetitions_per_arm": repetitions}), flush=True)
        summary = {}
        for workload, rows in samples.items():
            financial = {row["financial_sha256"] for arm in rows.values() for row in arm}
            callbacks = {row["callbacks"] for arm in rows.values() for row in arm}
            timing = {arm: {"p50_ms": float(np.percentile([r["wall_ns"]/1e6 for r in values], 50)),
                            "p95_ms": float(np.percentile([r["wall_ns"]/1e6 for r in values], 95)),
                            "max_peak_rss_bytes": max(r["peak_rss_bytes"] for r in values)} for arm, values in rows.items()}
            ratio = {key: timing["candidate"][key]/timing["B0"][key] for key in timing["B0"]}
            summary[workload] = {"financial_equal": len(financial) == 1, "callbacks_equal": len(callbacks) == 1,
                "timing": timing, "ratios": ratio,
                "default_budget": "NOT_EVALUATED_ADMISSION_ONLY" if args.smoke else ("PASS" if ratio["p50_ms"] <= 1.05 and ratio["p95_ms"] <= 1.10 and ratio["max_peak_rss_bytes"] <= 1.10 else "NOT_MET")}
        receipt = {"schema": "quantbt.q12103.fixed_control_cost.v1", "identities": identities,
            "bars": 100000, "warmups": warmups, "paired_repetitions": repetitions, "samples": samples, "summary": summary,
            "kernel_mode": "single_pass", "audit_mode": "native_trace", "admission_only": args.smoke,
            "scope": "FIXED_PUBLIC_CONTROLS_NOT_ALL_WORKLOAD_OR_WFO_SPEEDUP"}
        with (output / "fixed-control-cost.json").open("x") as stream:
            json.dump(receipt, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
        print(json.dumps(summary, sort_keys=True))
        if not all(row["financial_equal"] and row["callbacks_equal"] for row in summary.values()):
            raise ValueError("financial/callback parity failed")
    finally:
        for process in processes.values():
            if process.stdin: process.stdin.close()
            try: process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=5)
        for log in logs: log.close()
        progress.close()


if __name__ == "__main__":
    main()
