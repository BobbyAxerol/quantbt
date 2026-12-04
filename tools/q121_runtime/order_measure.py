"""Public legacy-bar costs; artifact comparability is a separate reporting gate."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import resource
import statistics
import time

import numpy as np
import pandas as pd
import _quantbt_native as native
from quantbt import QuantBTEndpoint, OrderCommand, OrderSide, OrderType
from quantbt.core.event_contracts import EVENT_LIFECYCLE_V3_NEXT_OPEN

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-08/attempt-001"
BARS = 513


def order(timestamp, quantity, name):
    return OrderCommand(timestamp=timestamp, symbol="BTC", order_type=OrderType.MARKET,
        side=OrderSide.BUY if quantity > 0 else OrderSide.SELL, qty=abs(quantity), order_id=name)


class EveryBar:
    def __init__(self):
        self.callbacks = 0

    def initialize(self, context):
        return (order(context.timestamp, 1, "b0"),)

    def on_bar_close(self, context):
        self.callbacks += 1
        bar = context.bar_index
        if bar == 0 or bar >= BARS - 1 or bar % 32:
            return ()
        target = 1 if (bar // 32) % 2 == 0 else -1
        delta = target - context.positions["BTC"]
        return () if delta == 0 else (order(context.timestamp, delta, f"b{bar}"),)


def fixture():
    index = pd.date_range("2026-01-01", periods=BARS, freq="1h", tz="UTC")
    data = pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0,
        "close": 100.0, "volume": 1000.0}, index=index)
    commands, previous = [], 0
    for bar in range(0, BARS - 1, 32):
        target = 1 if (bar // 32) % 2 == 0 else -1
        commands.append(order(index[bar + 1], target - previous, f"b{bar}"))
        previous = target
    return data, tuple(commands)


def endpoint(backend, mode, profile):
    return QuantBTEndpoint.event_driven(input_mode=mode, backend=backend, profile=profile,
        execution_contract=EVENT_LIFECYCLE_V3_NEXT_OPEN, initial_capital=20000,
        leverage=3, fee_rate=0.0004, slippage_bps=0, use_funding=False,
        audit_mode="native_trace")


def values(result):
    output = {name: None if getattr(result, name) is None else np.asarray(getattr(result, name)) for name in
        ("equity", "positions", "fees", "funding", "margin")}
    output["turnover"] = result.diagnostics["turnover"].to_numpy()
    return output


def compare(left, right):
    for name in left:
        if left[name] is None or right[name] is None:
            assert left[name] is right[name], f"output availability differs: {name}"
            continue
        np.testing.assert_allclose(left[name], right[name], atol=1e-8, rtol=1e-12, equal_nan=False)


def save(name, value):
    with (LANE / name).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def main():
    data, commands = fixture()
    before = pd.util.hash_pandas_object(data, index=True).to_numpy().tobytes()
    rows, references = [], {}
    for profile in ("research", "audit"):
        for mode in ("orders", "strategy"):
            for backend in ("python", "rust"):
                e = endpoint(backend, mode, profile)
                samples, callbacks, result = [], [], None
                for repetition in range(23):
                    strategy = EveryBar() if mode == "strategy" else None
                    started = time.perf_counter_ns()
                    result = e.simulate(data=data, symbols=["BTC"],
                        **({"strategy": strategy} if strategy else {"order_commands": commands}))
                    elapsed = (time.perf_counter_ns() - started) / 1e6
                    assert result.metadata["native_event_backend_requested"] == backend
                    assert result.metadata["native_event_backend_resolved"] == backend
                    assert result.metadata["execution_contract_id"] == EVENT_LIFECYCLE_V3_NEXT_OPEN
                    assert result.metadata["lifecycle_counters"]["fill_count"] == len(commands)
                    actual = values(result)
                    if profile == "audit":
                        assert all(value is not None for value in actual.values())
                    key = (profile, mode)
                    if key in references:
                        compare(references[key], actual)
                    else:
                        references[key] = actual
                    if strategy:
                        assert strategy.callbacks == BARS
                    if repetition >= 3:
                        samples.append(elapsed)
                        callbacks.append(0 if strategy is None else strategy.callbacks)
                rows.append({"profile": profile, "input_mode": mode, "backend": backend,
                    "bars": BARS, "warmups": 3, "repetitions": 20,
                    "p50_ms": statistics.median(samples), "p95_ms": sorted(samples)[18],
                    "samples_ms": samples, "observed_callbacks_per_run": callbacks,
                    "actual_fill_count": int(result.metadata["lifecycle_counters"]["fill_count"]),
                    "materialized_fill_rows": len(result.fills),
                    "final_equity": float(result.equity.iloc[-1])})
                print(json.dumps({key: value for key, value in rows[-1].items()
                    if key not in {"samples_ms", "observed_callbacks_per_run"}}, sort_keys=True), flush=True)
    assert pd.util.hash_pandas_object(data, index=True).to_numpy().tobytes() == before
    extension = Path(native.__file__)
    if extension.suffix != ".so":
        extension = next(extension.parent.glob("*.so"))
    save("order-public-cost-values.json", {
        "schema": "quantbt.q12108.public_cost.v1", "measurements": rows,
        "fixture_sha256": hashlib.sha256(before).hexdigest(),
        "extension_sha256": hashlib.sha256(extension.read_bytes()).hexdigest(),
        "process_high_water_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "scope": "Current Python/Numba versus Rust public legacy bar routes; same input/account/requested retention, materialized artifacts recorded separately; fresh strategy each run; imports excluded; comparisons require order_evidence.cost_comparisons; no optimizer or financial-request fidelity comparison.",
        "historical_speedup_or_wfo_claim": False,
        "financial_parity": "PASS_ABS_1E_MINUS_8_REL_1E_MINUS_12",
    })


if __name__ == "__main__":
    main()
