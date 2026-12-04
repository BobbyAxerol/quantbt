"""Exact historical/new native differential; not a current-source claim for the old wheel."""
from __future__ import annotations

import argparse
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from enum import Enum
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import zipfile
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-16-3/attempt-001"
ALLOWED_NATIVE_DELTA = {
    "rust/crates/quantbt-engine/src/account/carry/runtime.rs",
    "rust/crates/quantbt-engine/src/account/carry/income.rs",
    "rust/crates/quantbt-engine/src/account/carry/price_observation_tests.rs",
}
SCHEDULER_DELTA = {
    "rust/crates/quantbt-engine/Cargo.toml", "rust/native_event/Cargo.toml",
    "rust/crates/quantbt-engine/src/lib.rs", "rust/crates/quantbt-engine/src/runtime_profile.rs",
    "rust/crates/quantbt-engine/src/session/causal_clock.rs",
    "rust/crates/quantbt-engine/src/session/causal_clock/generated.rs",
    "rust/crates/quantbt-engine/src/session/causal_clock/ready.rs",
    "rust/crates/quantbt-engine/src/session/causal_clock/append.rs",
    "rust/crates/quantbt-engine/src/session/causal_clock/differential_tests.rs",
    "rust/crates/quantbt-engine/src/account/carry/runtime.rs",
    "rust/crates/quantbt-engine/src/account/carry/observations.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/control.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/account_feedback.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/reports.rs",
    "rust/native_event/src/feedback_financial.rs",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(value):
    if isinstance(value, Enum):
        return snapshot(value.value)
    if value is None or type(value) in {str, bool, int}:
        return value
    if isinstance(value, np.ndarray):
        data = np.ascontiguousarray(value)
        if data.dtype.hasobject:
            raise TypeError("native comparison cannot hash object pointers")
        return dict(dtype=data.dtype.str, shape=list(data.shape),
            sha256=hashlib.sha256(data.tobytes()).hexdigest())
    if isinstance(value, (float, np.floating)):
        return dict(float_hex=float(value).hex())
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, (list, tuple)):
        return [snapshot(v) for v in value]
    if isinstance(value, Mapping):
        return {k: snapshot(v) for k, v in value.items()}
    if is_dataclass(value):
        return {f.name: snapshot(getattr(value, f.name)) for f in fields(value)}
    if type(value).__module__ == "_quantbt_native":
        return {name: snapshot(getattr(value, name)) for name in dir(value)
            if not name.startswith("_") and not callable(getattr(value, name))}
    raise TypeError(f"unsupported comparison field {type(value)}")


def capture(expected_extension, output, days):
    import pandas as pd
    from quantbt import QuantBTEndpoint
    from quantbt.backends.financial_wfo_adapter import execute_financial_wfo_account
    from quantbt.financial_wfo import FinancialWfoWindowV1
    from quantbt.metrics.financial_wfo import score_financial_wfo
    from examples.q121_public_carry import make_provider
    from tools.q121_runtime.wfo163_public_market import prepare

    native = importlib.import_module("_quantbt_native")
    origin = Path(native.__file__).resolve()
    if origin.suffix != ".so":
        origin = next(origin.parent.glob("*.so"))
    if sha(origin) != expected_extension:
        raise ValueError("wrong loaded native extension; no installed fallback")
    frame, facts, _ = prepare(LANE / "market-pack", LANE / "market-facts-review-v3.json",
        LANE / "market-pack/boundary-20240501-host", start=1577836800000, stop=1714521600000)
    opening = pd.Timestamp("2020-01-02T00:00Z")
    closing = opening + pd.Timedelta(days=days)
    index = frame.index[(frame.index > opening) & (frame.index <= closing)]
    window = FinancialWfoWindowV1(route="event_driven", index=index,
        provider=make_provider(facts), params={"funding_lookback": 3, "entry_bps": 0.},
        source_signature="a" * 64, interval_ns=3_600_000_000_000)
    cases, timings = {}, []
    for retention, profile in (("score", "optimize"), ("compact", "research"), ("audit", "audit")):
        execution = window.prepare(retention)
        endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", backend="rust",
            profile=profile, accounting_backend="native_currency_v1")
        # One warm run, then five measured score runs. No execution output is
        # dropped for timing, and every measured account starts independently.
        repeats = 6 if retention == "score" else 1
        for repeat in range(repeats):
            started = perf_counter()
            result = execute_financial_wfo_account(endpoint, execution.request,
                strategy=execution.strategy_factory())
            score = score_financial_wfo(result, execution.request,
                execution.request.observation_plan.grid_times,
                execution.request.observation_plan.opening_at)
            if score.sample_count != days or score.opening_at_ns != opening.value:
                raise AssertionError("comparison measurement horizon changed")
            elapsed = perf_counter() - started
            row = dict(native=snapshot(result.native), score=snapshot(score),
                callbacks=result.metadata["callback_invocations"])
            if retention in cases and cases[retention] != row:
                raise AssertionError("same-artifact fresh-account determinism failed")
            cases[retention] = row
            if retention == "score" and repeat:
                timings.append(elapsed)
    value = dict(extension_sha256=expected_extension, extension_origin=str(origin), days=days,
        opening_at_ns=opening.value, closing_at_ns=closing.value,
        cases=cases, matched_execute_and_reduce_seconds=timings,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
    with output.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def _stage_reference(candidate, target):
    if target.is_symlink() or target.resolve().parent != LANE / "scratch":
        raise ValueError("unregistered native reference staging")
    if target.exists():
        return
    target.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(ROOT / candidate["wheel"]) as archive:
        for name, expected in candidate["files"].items():
            relative = Path(name)
            if relative.is_absolute() or ".." in relative.parts or relative.parts[0] != "_quantbt_native":
                raise ValueError("unsafe reference wheel member")
            data = archive.read(name)
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("reference wheel member changed")
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(data)


def compare(output, *, scheduler=False, days=30):
    from tools.q121_runtime import qualify
    qualify.LANE = LANE
    if output.exists() or output.resolve().parent != LANE:
        raise ValueError("new comparison output must be directly inside the retained lane")
    output.mkdir()
    candidates, sources = [], []
    for suffix in (("-v2", "-v4") if scheduler else ("", "-v2")):
        candidate = json.loads((LANE / f"native-candidate{suffix}.json").read_text())
        binding = candidate["source_matched_reuse"]
        build_path = ROOT / binding["build_receipt"]
        build = json.loads(build_path.read_text())
        source_path = build_path.parent / "source-pins.json"
        if (build["status"] != "PASS" or not build["source_unchanged"]
                or sha(source_path) != binding["rust_source_pins_sha256"]
                or sha(ROOT / candidate["wheel"]) != candidate["wheel_sha256"]):
            raise ValueError("historical/current artifact build custody failed")
        sources.append(json.loads(source_path.read_text()))
        target = LANE / f"scratch/native-import{suffix}"
        if scheduler and suffix == "-v4" and candidate.get("build_role") != "NON_PROFILING_LOCAL_CANDIDATE":
            raise ValueError("profiling artifact cannot serve as the default performance candidate")
        _stage_reference(candidate, target)
        for name, expected in candidate["files"].items():
            path = target / name
            if path.is_symlink() or sha(path) != expected:
                raise ValueError("comparison import member custody failed")
        candidates.append((candidate, target))
    delta = {name for name in sources[0].keys() | sources[1].keys()
        if sources[0].get(name) != sources[1].get(name)}
    if not delta or not delta <= (SCHEDULER_DELTA if scheduler else ALLOWED_NATIVE_DELTA) or sources[1] != qualify.pins(rust_only=True):
        raise ValueError("native changes exceed the approved observation specialization")
    results = []
    for label, (candidate, target) in zip(("historical", "specialized"), candidates):
        extension = next(v for k, v in candidate["files"].items() if k.endswith(".so"))
        destination = output / f"{label}.json"
        env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(target), str(ROOT / "src"), str(ROOT))),
            QUANTBT_REPAIR_NATIVE_SHA256=extension)
        subprocess.run([sys.executable, "-m", "tools.q121_runtime.wfo163_observation_compare",
            "--capture", "--expected-extension", extension, "--output", str(destination), "--days", str(days)],
            # The selected horizon is fixed before either artifact executes.
            check=True, cwd=ROOT, env=env)
        results.append(json.loads(destination.read_text()))
    if any(row["days"] != days or row["closing_at_ns"]-row["opening_at_ns"]
            != days*86_400_000_000_000 for row in results):
        raise AssertionError("child comparison horizon differs from registration")
    equal = results[0]["cases"] == results[1]["cases"]
    medians = [float(np.median(r["matched_execute_and_reduce_seconds"])) for r in results]
    tails = [float(np.quantile(r["matched_execute_and_reduce_seconds"], .95)) for r in results]
    report = dict(schema="quantbt.q121163.native_observation_differential.v1",
        status="PASS" if equal else "FAIL_RETAINED", all_native_and_score_fields_equal=equal,
        source_delta=sorted(delta), old_artifact_role="HISTORICAL_REFERENCE_NOT_CURRENT_SOURCE",
        new_artifact_role="CURRENT_SOURCE_LOCAL_CANDIDATE004" if scheduler else "CURRENT_SOURCE_LOCAL_CANDIDATE002",
        days=days, retention=["score", "compact", "audit"],
        p50_seconds=medians, p95_seconds=tails, bounded_p50_ratio=medians[1] / medians[0],
        peak_rss_bytes=[r["peak_rss_bytes"] for r in results],
        performance_scope=f"FIXED_{days}D_REAL_INPUT_EXECUTION_PLUS_REDUCTION_NOT_FULL_WFO",
        performance_disposition="BOUNDED_MEASUREMENT_NOT_ALL_WORKLOAD_PERFORMANCE_GATE",
        study_attempts=0, publication="NOT_AUTHORIZED")
    with (output / "comparison.json").open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(report, sort_keys=True))
    if not equal:
        raise AssertionError("historical/new financial output differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--expected-extension")
    parser.add_argument("--scheduler", action="store_true")
    parser.add_argument("--days", type=int, choices=(30, 90), default=30)
    args = parser.parse_args()
    if args.capture:
        capture(args.expected_extension, args.output, args.days)
    else:
        compare(args.output, scheduler=args.scheduler, days=args.days)


if __name__ == "__main__":
    main()
