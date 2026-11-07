"""One isolated Phase 15 arm/workload; line-delimited finite JSON protocol."""
from __future__ import annotations

import argparse
from collections.abc import Mapping
import contextlib
from dataclasses import fields, is_dataclass
from datetime import date, datetime
from enum import Enum
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import sysconfig
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-15/attempt-001"
RETAINED_LIMIT = 64 * 1024**2
FINANCIAL_HASH_SCHEMA = "quantbt.public15.financial.typed.v3"
COUNTER_SCHEMA = "quantbt.public15.actual_counters.v2"
TIMING_KEYS = {"datetime_start", "datetime_complete", "start_time", "end_time",
               "started_at", "finished_at", "duration", "timing", "timings",
               "performance_profile", "perf_01_profile", "sampler_wall_seconds"}


def digest_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024**2), b""):
            digest.update(chunk)
    return digest.hexdigest()


def dumps(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def canonical(value, *, lineage=False):
    """Explicit nonfinite markers are allowed in metrics, never finance paths."""
    import numpy as np
    import pandas as pd
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else {"unavailable_nonfinite": str(value)}
    if isinstance(value, np.generic):
        return canonical(value.item(), lineage=lineage)
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return value.isoformat()
    if isinstance(value, Enum):
        return canonical(value.value, lineage=lineage)
    if isinstance(value, Mapping):
        def included(key):
            name = str(key).lower()
            return not lineage or not (name in TIMING_KEYS or name.endswith(("_seconds", "_ns", "_ms")) and
                any(word in name for word in ("wall", "time", "elapsed", "duration", "latency")))
        return {str(key): canonical(item, lineage=lineage) for key, item in sorted(value.items(), key=lambda pair: str(pair[0]))
                if included(key)}
    if isinstance(value, pd.DataFrame):
        table = value
        if lineage:
            table = table[[column for column in table.columns
                           if canonical({str(column): 0}, lineage=True)]]
        return canonical({"columns": list(table.columns), "index": list(table.index),
                          "values": table.to_numpy().tolist()}, lineage=lineage)
    if isinstance(value, (pd.Series, pd.Index)):
        return canonical({"index": list(value.index), "values": value.tolist()}, lineage=lineage) if isinstance(value, pd.Series) else canonical(value.tolist(), lineage=lineage)
    if isinstance(value, np.ndarray):
        return canonical(value.tolist(), lineage=lineage)
    if isinstance(value, (tuple, list)):
        return [canonical(item, lineage=lineage) for item in value]
    if is_dataclass(value):
        return canonical({item.name: getattr(value, item.name) for item in fields(value)}, lineage=lineage)
    raise TypeError(f"unregistered JSON value: {type(value).__module__}.{type(value).__name__}")


def tree_identity(root):
    root = Path(root).resolve()
    members = {str(path.relative_to(root)): digest_file(path) for path in sorted(root.rglob("*"))
               if path.is_file() and path.suffix not in {".pyc", ".pyo"} and "__pycache__" not in path.parts}
    if not members:
        raise ValueError(f"empty source/native root: {root}")
    return hashlib.sha256(dumps(members).encode()).hexdigest()


def isolate(arm, native_root):
    if any(name == "quantbt" or name.startswith("quantbt.") or name.startswith("_quantbt_native") for name in sys.modules):
        raise RuntimeError("library imported before arm isolation")
    baseline = json.loads((LANE / "baseline.json").read_text())
    site = Path(sysconfig.get_paths()["purelib"]).resolve()
    core_root = site if arm == "B0" else (LANE / "scratch/source-b1/src" if arm == "B1" else ROOT / "src").resolve()
    native_root = site if arm == "B0" else Path(native_root).resolve()
    if arm != "B0":
        suffix = native_root.name.removeprefix("native-import")
        candidate = json.loads((LANE / f"native-candidate{suffix}.json").read_text())
        for relative, expected in candidate["files"].items():
            if digest_file(native_root / relative) != expected:
                raise ValueError(f"selected native artifact member changed: {relative}")
    # -I discards PYTHONPATH; additionally remove every checkout path before
    # selecting one explicit package root. Never append current src for B1.
    sys.path[:] = [path for path in sys.path if path and not Path(path).resolve().is_relative_to(ROOT)]
    if arm == "B0":
        for artifact in baseline["B0"].values():
            for relative, expected in artifact["installed_members"].items():
                if digest_file(site / relative) != expected:
                    raise ValueError(f"installed wheel member changed: {relative}")
    elif arm == "B1":
        snapshot = core_root.parent
        for relative, expected in baseline["source_members"].items():
            if digest_file(snapshot / relative) != expected:
                raise ValueError(f"immutable B1 source changed: {relative}")
        expected_members = {str(Path(relative).relative_to("src")) for relative in baseline["source_members"]}
        actual_members = {str(path.relative_to(core_root)) for path in core_root.rglob("*")
                          if path.is_file() and "__pycache__" not in path.parts}
        if expected_members != actual_members:
            raise ValueError("B1 snapshot has missing/additional source members")
    if arm != "B0":
        sys.path[:0] = [str(native_root), str(core_root)]
    import quantbt
    import _quantbt_native
    assert_origins(core_root / "quantbt", native_root / "_quantbt_native")
    native_modules = {name: str(Path(module.__file__).resolve()) for name, module in sys.modules.items()
                      if name.startswith("_quantbt_native") and getattr(module, "__file__", None)}
    if not any(path.endswith((".so", ".pyd")) for path in native_modules.values()):
        raise ValueError("native binary origin not exposed after import")
    identity = {"arm": arm, "python": sys.executable, "core_import": str(Path(quantbt.__file__).resolve()),
        "native_import": str(Path(_quantbt_native.__file__).resolve()), "native_modules": native_modules,
        "native_binary_sha256": {name: digest_file(path) for name, path in native_modules.items() if path.endswith((".so", ".pyd"))},
        "core_root": str(core_root / "quantbt"), "native_root": str(native_root / "_quantbt_native"),
        "core_tree_sha256": tree_identity(core_root / "quantbt"),
        "native_tree_sha256": tree_identity(native_root / "_quantbt_native"),
        "native_candidate_receipt_sha256": None if arm == "B0" else
            digest_file(LANE / f"native-candidate{suffix}.json"),
        "baseline_receipt_sha256": digest_file(LANE / "baseline.json"),
        "source_baseline": baseline["source_baseline"] if arm == "B1" else None,
        "B0_wheels": {key: {field: value[field] for field in ("wheel", "sha256")} for key, value in baseline["B0"].items()} if arm == "B0" else None,
        "isolated_sys_path": list(sys.path), "numeric_threads": {name: os.environ.get(name) for name in
            ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMBA_NUM_THREADS", "NUMEXPR_NUM_THREADS")}}
    return identity


def assert_origins(core, native):
    for name, module in list(sys.modules.items()):
        expected = core if name == "quantbt" or name.startswith("quantbt.") else (
            native if name == "_quantbt_native" or name.startswith("_quantbt_native.") else None)
        if expected is None:
            continue
        filename = getattr(module, "__file__", None)
        if filename and not Path(filename).resolve().is_relative_to(expected):
            raise RuntimeError(f"cross-arm import: {name}: {filename}; expected {expected}")
        for location in getattr(module, "__path__", ()):
            if not Path(location).resolve().is_relative_to(expected):
                raise RuntimeError(f"cross-arm package path: {name}: {location}")


def retained_bytes(value, seen=None):
    """Logical deep result footprint, including pandas/native buffers once."""
    import numpy as np
    import pandas as pd
    seen = set() if seen is None else seen
    if id(value) in seen:
        return 0
    seen.add(id(value))
    if isinstance(value, pd.DataFrame):
        return int(value.memory_usage(index=True, deep=True).sum())
    if isinstance(value, (pd.Series, pd.Index)):
        return int(value.memory_usage(deep=True))
    if isinstance(value, np.ndarray):
        return int(value.nbytes)
    size = sys.getsizeof(value)
    if isinstance(value, Mapping):
        return size + sum(retained_bytes(key, seen) + retained_bytes(item, seen) for key, item in value.items())
    if isinstance(value, (tuple, list, set)):
        return size + sum(retained_bytes(item, seen) for item in value)
    if is_dataclass(value):
        return size + sum(retained_bytes(getattr(value, item.name), seen) for item in fields(value))
    if hasattr(value, "__dict__") and type(value).__module__.startswith("quantbt"):
        return size + retained_bytes(vars(value), seen)
    return size


def financial_scalar(value):
    """Keep categorical identity and scalar type; never stringify all cells."""
    import numpy as np
    import pandas as pd
    if value is pd.NA:
        return {"type": "pandas.NA"}
    if value is pd.NaT:
        return {"type": "pandas.NaT"}
    if isinstance(value, np.generic):
        return {"type": str(value.dtype), "value": financial_scalar(value.item())}
    if value is None or isinstance(value, (str, bool, int)):
        return {"type": type(value).__name__, "value": value}
    if isinstance(value, float):
        if math.isnan(value):
            return {"type": "float", "missing": "NaN"}
        if not math.isfinite(value):
            raise ValueError("infinite financial table scalar")
        return {"type": "float", "value": value}
    if isinstance(value, Enum):
        return {"type": type(value).__module__ + "." + type(value).__name__,
                "value": financial_scalar(value.value)}
    if isinstance(value, (datetime, date, pd.Timestamp, pd.Timedelta)):
        return {"type": type(value).__name__, "value": value.isoformat()}
    if isinstance(value, tuple):
        return {"type": "tuple", "value": [financial_scalar(item) for item in value]}
    raise TypeError(f"unsupported financial scalar: {type(value).__module__}.{type(value).__name__}")


def financial_vector(values):
    """Separate exact numeric buffers from ordered typed categorical values."""
    import numpy as np
    import pandas as pd
    dtype = getattr(values, "dtype", None)
    if dtype is None:
        dtype = np.asarray(values).dtype
    schema = {"dtype": str(dtype), "length": len(values)}
    if isinstance(dtype, pd.CategoricalDtype):
        schema.update(ordered=bool(dtype.ordered),
                      categories=[financial_scalar(item) for item in dtype.categories])
    temporal = pd.api.types.is_datetime64_any_dtype(dtype) or pd.api.types.is_timedelta64_dtype(dtype)
    numeric = pd.api.types.is_numeric_dtype(dtype) and not pd.api.types.is_complex_dtype(dtype)
    digest = hashlib.sha256()
    nonzero, missing = None, 0
    if temporal:
        clock = pd.TimedeltaIndex(values) if pd.api.types.is_timedelta64_dtype(dtype) else pd.DatetimeIndex(values)
        mask = np.asarray(clock.isna(), dtype=np.bool_)
        missing = int(mask.sum())
        packed = np.ascontiguousarray(clock.asi8[~mask], dtype="<i8")
        schema.update(partition="numeric", packed_dtype=packed.dtype.str,
                      clock_representation="dtype-unit integer ticks with timezone retained in dtype")
        bitmap, payload = mask.tobytes(), packed.tobytes()
        digest.update(dumps(schema).encode() + b"\0" + bitmap + payload)
        size, nonzero = len(bitmap) + len(payload), int(np.count_nonzero(packed))
    elif numeric:
        data = values.to_numpy() if hasattr(values, "to_numpy") else np.asarray(values)
        # Missing slots have a separate bitmap; no invented zero values enter
        # the financial hash. Integer quantities are never rounded via float64.
        mask = np.asarray(pd.isna(data), dtype=np.bool_)
        missing = int(mask.sum())
        native_dtype = getattr(dtype, "numpy_dtype", dtype)
        packed = np.ascontiguousarray(data[~mask], dtype=native_dtype)
        if packed.dtype.kind not in "biuf" or not np.isfinite(packed).all():
            raise ValueError(f"unsupported/nonfinite numeric financial dtype: {dtype}")
        packed = packed.astype(packed.dtype.newbyteorder("<"), copy=False)
        schema.update(partition="numeric", packed_dtype=packed.dtype.str)
        bitmap, payload = mask.tobytes(), packed.tobytes()
        digest.update(dumps(schema).encode() + b"\0" + bitmap + payload)
        size = len(bitmap) + len(payload)
        nonzero = int(np.count_nonzero(packed))
    else:
        schema["partition"] = "categorical"
        digest.update(dumps(schema).encode() + b"\0")
        size = 0
        for item in values:
            token = dumps(financial_scalar(item)).encode()
            digest.update(len(token).to_bytes(8, "little") + token)
            size += 8 + len(token)
    return {"schema": schema, "sha256": digest.hexdigest(), "bytes": size,
            "nonzero_values": nonzero, "missing_values": missing,
            "last": financial_scalar(values[-1] if not hasattr(values, "iloc") else values.iloc[-1]) if len(values) else None}


def financial_axis(axis):
    import pandas as pd
    schema = {"class": type(axis).__name__, "names": [financial_scalar(name) for name in axis.names],
              "dtype": str(axis.dtype), "frequency": getattr(axis, "freqstr", None),
              "timezone": str(axis.tz) if getattr(axis, "tz", None) is not None else None}
    if isinstance(axis, pd.RangeIndex):
        schema.update(start=axis.start, stop=axis.stop, step=axis.step)
    if isinstance(axis, pd.MultiIndex):
        schema["levels"] = [financial_axis(level) for level in axis.levels]
    return {"schema": schema, "values": financial_vector(axis)}


def financial_field(field, values):
    import numpy as np
    import pandas as pd
    schema = {"version": FINANCIAL_HASH_SCHEMA, "field": field,
              "container": type(values).__name__, "shape": list(values.shape)}
    if isinstance(values, pd.DataFrame):
        schema.update(index=financial_axis(values.index), columns=financial_axis(values.columns))
        columns = [(position, financial_scalar(label), financial_vector(values.iloc[:, position]))
                   for position, label in enumerate(values.columns)]
    elif isinstance(values, pd.Series):
        schema.update(index=financial_axis(values.index), name=financial_scalar(values.name))
        columns = [(0, financial_scalar(values.name), financial_vector(values))]
    else:
        array = np.asarray(values)
        columns = [(0, None, financial_vector(array.reshape(-1)))]
    partitions = {"numeric": hashlib.sha256(), "categorical": hashlib.sha256()}
    descriptions, size, nonzero = [], 0, 0
    for ordinal, label, vector in columns:
        column = {"ordinal": ordinal, "label": label, **vector}
        descriptions.append(column)
        partitions[vector["schema"]["partition"]].update(dumps(column).encode() + b"\0")
        size += vector["bytes"]
        nonzero += vector["nonzero_values"] or 0
    schema["data_columns"] = [{"ordinal": item["ordinal"], "label": item["label"],
                                **item["schema"]} for item in descriptions]
    hashes = {key + "_sha256": value.hexdigest() for key, value in partitions.items()}
    identity = {"schema": schema, **hashes}
    return {"sha256": hashlib.sha256(dumps(identity).encode()).hexdigest(),
            "schema": schema, **hashes, "column_values": descriptions,
            "shape": schema["shape"], "bytes": size, "nonzero_values": nonzero,
            "last": [item["last"] for item in descriptions]}


def actual_counters(result, case, payload, metadata):
    import numpy as np
    lifecycle = dict(metadata.get("lifecycle_counters", {}))
    execution = dict(metadata.get("execution_counters", {}))
    source = payload if payload is not None else metadata
    counters = dict(execution)
    for key, value in source.items():
        if isinstance(value, (str, bool, int, float, np.generic)) and any(word in key for word in
            ("count", "copied_bytes", "copy_bytes", "calls", "fallback", "cache")):
            counters[key] = value
    level = str(metadata.get("report_level", case.contract.get("report_level", "unknown"))).lower()
    retained = {"fills": len(result.fills) if hasattr(result, "fills") else None,
                "orders": len(result.orders) if hasattr(result, "orders") else None}
    origins, notes = {}, []

    def count(value, origin):
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)) or value < 0:
            raise ValueError(f"invalid actual counter {origin}: {value}")
        return int(value)

    fills = None
    if "observed_total_fill_count" in metadata:
        fills = count(metadata["observed_total_fill_count"], "metadata.observed_total_fill_count")
        origins["fills"] = "metadata.observed_total_fill_count"
    elif payload is not None and "fill_count" in payload:
        fills = count(payload["fill_count"], "native payload.fill_count")
        origins["fills"] = "native payload.fill_count"
    elif "fill_count" in lifecycle:
        value = count(lifecycle["fill_count"], "metadata.lifecycle_counters.fill_count")
        if value == 0 and level in {"minimal", "score"} and not metadata.get("score_direct_arrays"):
            notes.append("legacy minimal/score lifecycle fill_count=0 may be unretained; actual total unavailable")
        else:
            fills, origins["fills"] = value, "metadata.lifecycle_counters.fill_count"
            notes.append("legacy lifecycle counter may be retention-dependent; not independently session-attested")
    elif "fill_count" in metadata:
        fills = count(metadata["fill_count"], "metadata.fill_count")
        origins["fills"] = "metadata.fill_count"
    # A retained sequence is not proof of a complete execution count.
    if fills is None:
        notes.append("retained fills length disclosed separately, never substituted for actual fills")
    commands = None
    command_sources = ((metadata, "emitted_command_count", "metadata.emitted_command_count"),
        (lifecycle, "command_count", "metadata.lifecycle_counters.command_count"),
        (metadata, "lifecycle_command_count", "metadata.lifecycle_command_count"),
        (source, "command_count", "native payload.command_count" if payload is not None else "metadata.command_count"),
        (metadata, "native_execution_command_count", "metadata.native_execution_command_count"),
        (execution, "commands_compiled", "metadata.execution_counters.commands_compiled"))
    for owner, key, origin in command_sources:
        if key in owner:
            commands, origins["commands"] = count(owner[key], origin), origin
            break
    if commands is None and getattr(case.strategy, "commands", None) is not None:
        commands = count(case.strategy.commands, "strategy.commands")
        origins["commands"] = "strategy.commands: actual submitted callback commands"
    if commands is None and case.commands is not None:
        commands = count(case.commands, "fixture submitted input count")
        origins["commands"] = "submitted package count" if "option_config" in case.contract else "submitted command tape length"
    callbacks = getattr(case.strategy, "calls", None)
    if callbacks is not None:
        callbacks = count(callbacks, "strategy.calls")
        origins["callbacks"] = "strategy.calls"
    elif case.strategy is None and not case.contract.get("mode"):
        callbacks, origins["callbacks"] = 0, "fixture has no strategy callback"
    return {"counter_schema": COUNTER_SCHEMA, "callbacks": callbacks, "fills": fills, "commands": commands,
            "retained_fills_count": retained["fills"], "retained_orders_count": retained["orders"],
            "counter_sources": origins, "counter_retention": {"report_level": level, "retained_sequence_lengths": retained,
                "legacy_lifecycle_counters": canonical(lifecycle), "notes": notes},
            "lifecycle_counters": canonical(lifecycle), "execution_counters": canonical(counters),
            "counter_unavailable": [key for key, value in {"callbacks": callbacks, "fills": fills, "commands": commands}.items() if value is None]}


def result_evidence(result, case):
    import numpy as np
    payload = getattr(result, "payload", None)
    metadata = getattr(result, "metadata", {})
    finance, digest = {}, hashlib.sha256(FINANCIAL_HASH_SCHEMA.encode())
    for field in ("equity", "positions", "fees", "funding", "margin"):
        if payload is None:
            values = getattr(result, field)  # Missing finance is an error, never a zero substitute.
        elif field == "margin":
            values = np.column_stack((payload["initial_margin"], payload["maintenance_margin"]))
        else:
            values = payload[field]
        if not hasattr(values, "shape"):
            values = np.asarray(values)
        finance[field] = financial_field(field, values)
        digest.update(field.encode() + b"\0" + finance[field]["sha256"].encode())
        finance[field]["source"] = "native payload" if payload is not None else "public result"
    source = payload if payload is not None else metadata
    counters = actual_counters(result, case, payload, metadata)
    if finance["positions"]["nonzero_values"] == 0 and counters["fills"] is None:
        raise ValueError("registered active fixture has neither observed position nor an actual fill witness")
    if counters["fills"] is not None and counters["fills"] == 0:
        raise ValueError("registered active fixture produced no actual fill")
    resolved = {key: value for key, value in source.items() if isinstance(value, (str, int, bool, float, dict)) and
                any(token in key for token in ("backend", "authority", "runtime", "execution_contract", "output_profile", "fallback", "cache_policy"))}
    wf = metadata.get("walk_forward")
    lineage_hash, proposal_counts, lineage_fields = None, None, None
    if wf is not None:
        keys = ("params", "params_by_fold", "best_trial", "trial_table", "candidate_table", "fold_table",
                "fold_selection_table", "inner_fold_table", "fold_boundary_table", "account_execution_plan",
                "sampler_studies", "random_seed", "optimization_mode", "optimization_schedule")
        lineage = canonical({key: wf[key] for key in keys if key in wf}, lineage=True)
        if "trial_table" not in lineage or "sampler_studies" not in lineage:
            raise ValueError("WFO trial/sampler lineage absent from public result")
        lineage_hash = hashlib.sha256(dumps(lineage).encode()).hexdigest()
        lineage_fields = list(lineage)
        studies = wf["sampler_studies"]
        studies = list(studies.values()) if isinstance(studies, Mapping) else list(studies)
        proposal_counts = [{key: study.get(key) for key in
            ("attempts", "requested_trials", "duplicate_attempts", "unique_effective_candidates", "ask_tell_digest", "states")}
            for study in studies]
        if sum(row["attempts"] for row in proposal_counts) != 16:
            raise ValueError(f"WFO did not retain exactly 16 attempts: {proposal_counts}")
        resolved["walk_forward"] = {key: wf.get(key) for key in
            ("scoring_backend", "native_prepared_wfo", "wfo_evaluation_runtime", "financial_retention", "research_retention")}
    retained = retained_bytes(result) + sum(value["bytes"] for value in case.extras.get("render_outputs", {}).values())
    row = {"financial_hash_schema": FINANCIAL_HASH_SCHEMA,
        "financial_sha256": digest.hexdigest(), "financial_fields": finance,
        **counters, "actual_lowering": canonical(resolved),
        "retained_output_bytes": retained, "retained_bytes_definition": "logical deep result buffers and rendered byte lengths; not RSS",
        "wfo_lineage_sha256": lineage_hash, "wfo_lineage_fields": lineage_fields,
        "wfo_proposal_counts": canonical(proposal_counts),
        **case.extras}
    if retained > RETAINED_LIMIT:
        row.update(status="ERROR_RESOURCE", error="retained public result exceeds 64MiB")
    return row


def rss_bytes():
    rows = Path("/proc/self/status").read_text().splitlines()
    return next(int(row.split()[1]) * 1024 for row in rows if row.startswith("VmRSS:"))


def observed_pools():
    import importlib.util
    result = {"numba": None, "blas": None,
              "scope": "observed initialized numeric pools; process thread count is not active CPU concurrency"}
    if "numba" in sys.modules:
        result["numba"] = sys.modules["numba"].get_num_threads()
    if importlib.util.find_spec("threadpoolctl") is not None:
        from threadpoolctl import threadpool_info
        result["blas"] = threadpool_info()
    return result


def emit(row):
    print(dumps(row), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=("B0", "B1", "B2"), required=True)
    parser.add_argument("--workload", required=True)
    parser.add_argument("--native-root", type=Path, required=True)
    args = parser.parse_args()
    stage = "identity"
    try:
        with contextlib.redirect_stdout(sys.stderr):
            identity = isolate(args.arm, args.native_root)
            # Only the harness is added, after arm library imports and checks.
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            stage = "fixture"
            from public15_cases import make_case
            case = make_case(args.workload)
            assert_origins(Path(identity["core_root"]), Path(identity["native_root"]))
        contract = canonical(case.contract)
        emit({"type": "ready", "identity": identity, "contract": contract,
              "contract_sha256": hashlib.sha256(dumps(contract).encode()).hexdigest(),
              "input_factories": case.provenance})
        for line in sys.stdin:
            request = json.loads(line)
            if request.get("op") == "close":
                break
            stage = "public_call"
            before = rss_bytes()
            with contextlib.redirect_stdout(sys.stderr):
                started = time.perf_counter_ns()
                result = case.call()
                wall_ns = time.perf_counter_ns() - started
                stage = "result_evidence"
                row = result_evidence(result, case)
                assert_origins(Path(identity["core_root"]), Path(identity["native_root"]))
                row.update(type="sample", status=row.get("status", "MEASURED"), workload=args.workload,
                    wall_ns=wall_ns, rss_before_bytes=before, rss_after_bytes=rss_bytes(),
                    peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                    core_import=identity["core_import"], native_import=identity["native_import"],
                    core_tree_sha256=identity["core_tree_sha256"], native_tree_sha256=identity["native_tree_sha256"],
                    contract_sha256=hashlib.sha256(dumps(contract).encode()).hexdigest(),
                    timing_scope="public call only; fixture/imports and evidence hashing excluded",
                    observed_numeric_pools=observed_pools(),
                    timing_partitions={"public_call_ns": wall_ns, "other_partitions": "UNINSTRUMENTED_NOT_INFERRED"})
                del result
            emit(row)
        if tree_identity(Path(identity["core_root"])) != identity["core_tree_sha256"] or tree_identity(Path(identity["native_root"])) != identity["native_tree_sha256"]:
            raise ValueError("arm source/native changed during measurement")
        emit({"type": "closed", "source_unchanged": True})
        return 0
    except Exception as error:
        traceback.print_exc(file=sys.stderr)
        emit({"type": "error", "status": "ERROR", "arm": args.arm, "workload": args.workload,
              "stage": stage, "error_type": type(error).__name__, "error": str(error)})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
