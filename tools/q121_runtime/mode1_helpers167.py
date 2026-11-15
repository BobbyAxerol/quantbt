"""Source-authenticated numeric helpers only; never a WFO/account dispatch."""
import ast
import cProfile
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import pstats
import sys
import time
from types import ModuleType

import numpy as np
import pandas as pd

from . import qualify as q

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / ".maturin/q121-16-7/attempt-001/night-n04-010/arms-final.json"
FACTORY = ROOT / "benchmarks/native_event/benchmark_phase77_1_public_matrix.py"
HELPERS = ("prepare_funding", "make_funding_mask", "_readonly_int64", "_readonly_bool")
SIZES = (4096, 365)


def definitions(text, names, module_name, *, namespace=None):
    tree = ast.parse(text)
    nodes = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names]
    if len(nodes) != len(names) or {node.name for node in nodes} != set(names):
        raise ValueError("exact named helper definitions required")
    module = ModuleType(module_name)
    module.__dict__.update(np=np, pd=pd, dataclass=dataclass, **(namespace or {}))
    sys.modules[module_name] = module
    code = compile(ast.Module(body=nodes, type_ignores=[]), module_name, "exec",
        flags=__import__("__future__").annotations.compiler_flag)
    exec(code, module.__dict__)
    return module.__dict__


def namespaces(blobs):
    old = definitions(blobs["core/preprocessor.py"], {"prepare_funding", "make_funding_mask"}, "_mode1_B0_funding")
    old.update(definitions(blobs["core/market_calendar_v2.py"], {"_readonly"}, "_mode1_B0_calendar"))
    clock = definitions((ROOT / "src/quantbt/core/funding_clock.py").read_text(),
        {"FundingEventRates", "funding_index", "funding_mask", "default_funding_events"}, "_mode1_current_clock",
        namespace=dict(LEGACY_FUNDING_STEP_NS=8 * 3_600_000_000_000))
    current = definitions((ROOT / "src/quantbt/core/preprocessor.py").read_text(),
        {"prepare_funding", "make_funding_mask", "_funding_rate_series", "_prepare_settled_funding"},
        "_mode1_current_funding", namespace={name: clock[name] for name in
            ("FundingEventRates", "funding_index", "funding_mask", "default_funding_events", "LEGACY_FUNDING_STEP_NS")})
    current.update(definitions((ROOT / "src/quantbt/core/market_calendar_v2.py").read_text(),
        {"_readonly"}, "_mode1_current_calendar"))
    return {"B0": old, "current": current}


def array_digest(array):
    value = np.ascontiguousarray(array)
    header = json.dumps(dict(dtype=value.dtype.str, shape=value.shape), sort_keys=True).encode()
    return hashlib.sha256(header + b"\0" + value.tobytes(order="C")).hexdigest()


def fixture():
    ns = definitions(FACTORY.read_text(), {"_market"}, "_mode1_exact_market")
    frame = ns["_market"](4096, frequency="1D")
    if len(frame) != 4096 or str(frame.index.tz) != "UTC" or not frame.index.is_unique:
        raise ValueError("exact4096UTC fixture required")
    return frame


def run_helper(namespace, helper, frame, readonly_input):
    if helper == "prepare_funding":
        return namespace[helper](frame["funding_rate"], ["BTC"], frame.index)["BTC"].to_numpy()
    if helper == "make_funding_mask": return namespace[helper](frame.index)
    if helper in ("_readonly_int64", "_readonly_bool"):
        return namespace["_readonly"](readonly_input, np.int64 if helper.endswith("int64") else np.bool_)
    raise ValueError("unregistered diagnostic helper")


def readonly_input(frame, helper):
    if helper == "_readonly_int64": return frame.index.asi8.copy()
    if helper == "_readonly_bool": return np.ones(len(frame), dtype=np.bool_)
    return frame["close"].to_numpy(copy=True)


def profile_once(operation):
    profiler = cProfile.Profile()
    profiler.runcall(operation)
    stats = pstats.Stats(profiler)
    return [dict(file=key[0], line=key[1], name=key[2], primitive_calls=value[0], calls=value[1],
                 own_seconds=value[2], cumulative_seconds=value[3]) for key, value in sorted(
        stats.stats.items(), key=lambda item: (-item[1][3], item[0]))]


def cell_key(helper, size):
    if helper not in HELPERS or type(size) is not int or size not in SIZES:
        raise ValueError("registered helper/size required")
    return f"{helper}-{size}"


def diagnostic(context):
    from .mode1_helpers167_lane import verify
    sealed = verify(context)
    namespaces_by_arm = namespaces(sealed["baseline_blobs"])
    data = fixture()
    inputs = {str(n): dict(timestamps=array_digest(data.index[:n].asi8),
        frame=array_digest(data.iloc[:n].to_numpy()), columns=list(data.columns)) for n in SIZES}
    out = context.lane / "commands/diagnostic"
    # Input identity is persisted before any measurement, not reconstructed later.
    q.save(out / "inputs.json", inputs)
    cells = list(getattr(context, "reused_cells", ()))
    covered = {cell_key(cell["helper"], cell["rows"]) for cell in cells}
    for size in SIZES:
        frame = data.iloc[:size]
        for helper in HELPERS:
            name = cell_key(helper, size)
            if name in covered:
                continue
            raw, outputs = {arm: [] for arm in namespaces_by_arm}, {}
            for arm, ns in namespaces_by_arm.items():
                for _ in range(3):
                    run_helper(ns, helper, frame, readonly_input(frame, helper))
            for pair in range(20):
                order = ("B0", "current") if pair % 2 == 0 else ("current", "B0")
                buffers = {arm: readonly_input(frame, helper) for arm in order}
                for arm in order:
                    start = time.perf_counter_ns()
                    output = run_helper(namespaces_by_arm[arm], helper, frame, buffers[arm])
                    elapsed = time.perf_counter_ns() - start
                    raw[arm].append(elapsed)
                    outputs[arm] = output
            q.save(out / (name + "-attempt.json"), dict(raw_ns=raw, outputs={arm: dict(
                dtype=value.dtype.str, values=value.tolist(), sha256=array_digest(value))
                for arm, value in outputs.items()}))
            if not np.array_equal(outputs["B0"], outputs["current"]):
                raise ValueError("old/current helper numeric divergence: " + helper)
            digest = array_digest(outputs["current"])
            input_buffer = readonly_input(frame, helper)
            profile = profile_once(lambda: run_helper(namespaces_by_arm["current"], helper, frame, input_buffer))
            q.save(out / (name + "-profile.json"), profile)
            q.save(out / (name + "-output.json"), dict(dtype=outputs["current"].dtype.str,
                values=outputs["current"].tolist(), sha256=digest))
            medians = {arm: float(np.median(values)) for arm, values in raw.items()}
            cell = dict(helper=helper, rows=size, raw_ns=raw, medians_ns=medians,
                median_delta_ns=medians["current"] - medians["B0"], output_sha256=digest,
                pair_order="alternating_B0_first_even_current_first_odd", warmups_per_arm=3,
                pairs=20, scope="HELPER_DIAGNOSTIC_NOT_STUDY_LATENCY_OR_GATE", profile_separate=True)
            cells.append(cell)
            q.save(out / (name + "-cell.json"), cell)
    if inputs != {str(n): dict(timestamps=array_digest(data.index[:n].asi8),
            frame=array_digest(data.iloc[:n].to_numpy()), columns=list(data.columns)) for n in SIZES}:
        raise ValueError("helper diagnostic mutated materialized market inputs")
    q.save(out / "result.json", dict(status="PASS_DIAGNOSTIC_NUMERIC_PARITY_NOT_PERFORMANCE_GATE",
        inputs=inputs, cells=cells, source_manifest_sha256=q.digest(context.lane / "seal.json"),
        financial_invocations=0, optimizer_proposals=0, qualified_timing_samples=0,
        reused_cells=len(covered), newly_measured_cells=len(cells)-len(covered),
        changed_ownership_contract_for_readonly=True, actual_study_call_multiplicities="NOT_MEASURED"))
    return 0
