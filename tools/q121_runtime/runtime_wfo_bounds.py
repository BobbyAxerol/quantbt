"""Source-only field accounting for the fixed cross-mode fixture, not admission.

``analyze(checkout, production_root)`` reads Python ASTs; production_root contains
quantbt/ (including checkout/src). No production code or array values are loaded.
Rows overlap through graph aliases: never sum them into a complete-output cap.
"""
from __future__ import annotations

import ast
import hashlib
from math import prod
from pathlib import Path


def declared_fields(tree, name):
    """Inventory declared fields without importing a production dataclass."""
    owner = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == name)
    return {n.target.id: ast.unparse(n.annotation) for n in owner.body
            if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)}


def numeric_payload(shape, itemsize=8):
    """Only packed buffer and its base64 JSON string; excludes every wrapper."""
    if (type(itemsize) is not int or itemsize <= 0 or
            any(type(v) is not int or v < 0 for v in shape)):
        raise ValueError("nonnegative integer shape and positive itemsize required")
    size = prod(shape) * itemsize
    encoded = 4 * ((size + 2) // 3)
    return dict(shape_upper=list(shape), numeric_buffer_upper_bytes=size,
                base64_payload_upper_bytes=encoded, base64_json_string_upper_bytes=encoded + 2)


class Source:
    def __init__(self, path):
        self.path = Path(path)
        raw = self.path.read_bytes()
        self.sha256 = hashlib.sha256(raw).hexdigest()
        self.tree = ast.parse(raw)

    def ref(self, name):
        node = next(n for n in ast.walk(self.tree)
                    if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == name)
        return dict(path=str(self.path), line=node.lineno, symbol=name)

    def has(self, expression, symbol=None):
        expected = ast.dump(ast.parse(expression, mode="eval").body)
        tree = self.tree if symbol is None else next(n for n in ast.walk(self.tree)
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == symbol)
        return any(ast.dump(n) == expected for n in ast.walk(tree))

    def metadata_keys(self, constructor):
        keys = set()
        for call in ast.walk(self.tree):
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name) or call.func.id != constructor:
                continue
            for keyword in call.keywords:
                if keyword.arg == "metadata" and isinstance(keyword.value, ast.Dict):
                    keys.update(k.value for k in keyword.value.keys
                                if isinstance(k, ast.Constant) and isinstance(k.value, str))
        return sorted(keys)


def _fixture(cross, handoff):
    constants = {n.targets[0].id: ast.literal_eval(n.value) for n in cross.tree.body
                 if isinstance(n, ast.Assign) and len(n.targets) == 1
                 and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)}
    expected = dict(MODE4_FOLDS=2, MODE4_TRIALS=2, MODE5_TRIALS=4, FINANCE_CEILING=23)
    checks = [all(constants.get(k) == v for k, v in expected.items()),
              handoff.has("pd.date_range('2020-12-16', periods=32 * 24, freq='h', tz='UTC')"),
              handoff.has("{'period': (6, 24, 1)}"),
              handoff.has("dict(initial_capital=20000., fee=.0005, slippage=.0001, "
                          "alloc_per_trade=.5, leverage=1., use_funding=False, symbols=['DEMO'])")]
    if not all(checks):
        raise ValueError("fixed fixture source contract changed; no bounds inferred")
    return dict(bars=768, symbols=1, days=32, annual_views=2, mode4_folds=2,
                mode4_trials_per_fold=2, mode5_trials_per_arm=4, arms=2,
                continuous_evaluations_per_arm_upper=5, proposals=12, financial_invocations_upper=23)


def market_array_chain(source):
    """Match the reviewed wrapper/delegate contract, not allocations elsewhere."""
    functions = {n.name: n for n in source.tree.body if isinstance(n, ast.FunctionDef)}
    if not {"build_arrays", "build_market_arrays"} <= functions.keys():
        return False
    wrapper, delegate = functions["build_arrays"], functions["build_market_arrays"]
    body = [n for n in wrapper.body if not (isinstance(n, ast.Expr)
            and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str))]
    observation_names = {"observed_closes", "sanitize_ranges"}
    flags = [{arg.arg for arg in function.args.kwonlyargs} & observation_names
             for function in (wrapper, delegate)]
    if flags == [observation_names, observation_names]:
        market_flags = ", observed_closes=observed_closes, sanitize_ranges=sanitize_ranges"
        output_masks = (
            ", observed_close=None if observed_close is None or observed_close.all() else observed_close"
            ", observed_hlc=None if observed_hlc is None or observed_hlc.all() else observed_hlc"
        )
    elif any(flags):
        return False
    else:
        market_flags = output_masks = ""
    expected = ast.parse(f"""market = build_market_arrays(symbols=symbols, idx=idx,
closes_dict=closes_dict, highs_dict=highs_dict, lows_dict=lows_dict, funding_dict=funding_dict{market_flags})
signals = build_signal_matrix(symbols=symbols, idx=idx, signals_dict=signals_dict,
preserve_nan=preserve_signal_nan)
return market.closes, market.highs, market.lows, signals, market.funding, market.is_funding_bar
""").body
    if [ast.dump(n) for n in body] != [ast.dump(n) for n in expected]:
        return False
    # Rebinding dimensions/buffers or returning a decoy invalidates this proof.
    for name, expressions in {
        "n": ["len(idx)"], "s": ["len(symbols)"],
        "closes": ["np.zeros((n, s), dtype=np.float64)",
                   "np.ascontiguousarray(closes, dtype=np.float64)"],
    }.items():
        writes = [n for n in ast.walk(delegate) if isinstance(n, ast.Name)
                  and isinstance(n.ctx, ast.Store) and n.id == name]
        assignments = [n for n in delegate.body if isinstance(n, ast.Assign)
                       and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                       and n.targets[0].id == name]
        if len(writes) != len(expressions) or [ast.dump(n.value) for n in assignments] != [
                ast.dump(ast.parse(text, mode="eval").body) for text in expressions]:
            return False
    returns = [n for n in ast.walk(delegate) if isinstance(n, ast.Return)]
    expected_return = ast.parse("PreparedMarketArrays(idx=idx, symbols=tuple(symbols), closes=closes, "
        "highs=highs, lows=lows, funding=funding, is_funding_bar=is_funding_bar, "
        f"signature=market_data_signature(idx, symbols){output_masks})", mode="eval").body
    return (len(returns) == 1 and returns[0] is delegate.body[-1]
            and ast.dump(returns[0].value) == ast.dump(expected_return))


def analyze(checkout, production_root):
    """Return JSON-safe source-private accounting; never executes a fixture."""
    checkout, production_root = Path(checkout).resolve(), Path(production_root).resolve()
    files = {
        "cross": checkout / "examples/mode5_cross_mode_qualification.py",
        "handoff": checkout / "examples/mode5_diagnostic_handoff.py",
        "capture": checkout / "tools/q121_runtime/runtime_installed.py",
        "leaf": checkout / "tools/q121_runtime/night168_consumer.py",
        "dtype": checkout / "tools/q121_runtime/runtime_dtype.py",
    }
    files.update({key: production_root / "quantbt" / path for key, path in {
        "types": "core/types.py", "engine": "core/engine.py", "arrays": "core/preprocessor.py",
        "backtest": "backtester.py", "endpoint": "endpoint.py", "wfo": "walkforward.py",
        "continuous": "mode5/continuous.py", "retention": "mode5/continuous_retention.py",
        "runtime": "mode5/continuous_runtime.py", "selection": "mode5/runtime.py",
        "observations": "metrics/reporting/inputs.py", "snapshots": "metrics/reporting/snapshots.py",
        "evaluation": "mode5/evaluation.py", "export": "viz/domain_renderer.py",
        "records": "mode5/dossier/records.py", "geometry": "mode5/geometry/schema.py",
        "coverage": "metrics/report_contracts.py",
    }.items()})
    sources = {key: Source(path) for key, path in files.items()}
    fixture = _fixture(sources["cross"], sources["handoff"])
    domains = {name: [] for name in ("backtest_result", "wfo_graph", "continuous_retention", "export", "read_graph")}

    def row(domain, path, type_name, writer, symbol, *, cardinality=None, shape=None, reason=None):
        value = dict(path=path, type=type_name, cardinality_upper=cardinality,
                     writer_refs=[sources[writer].ref(symbol)], status="UNKNOWN",
                     numeric_buffer_upper_bytes=None, base64_payload_upper_bytes=None,
                     json_upper_bytes=None, memory_upper_bytes=None,
                     reason=reason or "Object/string domains, container overhead and graph wrappers are not closed")
        if shape is not None:
            value.update(numeric_payload(shape), status="NUMERIC_PAYLOAD_BOUND_PROVEN")
        domains[domain].append(value)
        return value

    # These are the legacy pct-equity writers selected by this fixed fixture.
    numeric_source = (sources["engine"].has("np.zeros(n_bars, dtype=np.float64)", "_engine_pct_equity")
                      and sources["backtest"].has("np.zeros((self.n_bars, self.n_syms), dtype=np.float64)", "run")
                      and market_array_chain(sources["arrays"]))
    for name, annotation in declared_fields(sources["types"].tree, "BacktestResult").items():
        shape = (768, 1) if name in {"positions", "closes"} else (768,)
        vector = name in {"equity", "returns", "positions", "closes"}
        value = row("backtest_result", name, annotation, "backtest", "run",
            cardinality=768 if vector else (None if name == "metadata" else 1),
            shape=shape if vector and numeric_source else None,
            reason="Float64 value buffer only; pandas index, names, columns, attrs and Python memory excluded"
            if vector and numeric_source else None)
        if name in {"initial_capital", "leverage", "liquidated", "liquidation_bar"}:
            value.update(status="SCALAR_JSON_BOUND_PROVEN", json_upper_bytes={
                "initial_capital": 7, "leverage": 3, "liquidated": 5, "liquidation_bar": 3}[name],
                reason="Fixed 20000.0/1.0, boolean, or integer in [-1, 767]; excludes field key/wrapper")
        if vector and numeric_source:
            value["writer_refs"].extend(sources["arrays"].ref(symbol)
                for symbol in ("build_arrays", "build_market_arrays"))
    row("backtest_result", "numeric_fields.index.asi8", "int64 UTC ticks", "capture", "encode",
        cardinality=768, shape=(768,), reason="Per distinct DatetimeIndex, not once per referencing field")
    for key in sources["backtest"].metadata_keys("BacktestResult"):
        shape = (768, 1) if key == "legacy_requested_positions_report" and numeric_source else None
        row("backtest_result", "metadata." + key, "DataFrame[float64]" if shape else "source expression",
            "backtest", "run", shape=shape,
            cardinality=768 if shape else 1)
    for name in ("orders", "fills", "metadata.order_report", "metadata.orders_report",
                 "metadata.fills_report", "metadata.positions_report"):
        value = row("backtest_result", name, "empty tuple/table on legacy route", "endpoint",
                    "_normalize_result_contract", cardinality=0,
                    reason="No legacy fills/orders writer; empty payload does not bound pandas graph headers")
        value["numeric_buffer_upper_bytes"] = 0
    row("backtest_result", "metadata.run_config", "dict", "endpoint", "_attach_endpoint_run_config")
    row("backtest_result", "metadata.walk_forward_result", "WalkForwardResult graph alias", "endpoint", "_run_walk_forward")
    row("backtest_result", "__dict__ extra fields", "open attributes", "capture", "encode",
        reason="FullCodec includes vars(), not just declared dataclass fields; all attachment writers need closure")

    counts = {"folds": dict(mode4=2, mode5=1), "fold_table": dict(mode4=2, mode5=1),
              "trial_table": dict(mode4=4, mode5=4), "candidate_table": dict(mode4=4, mode5=4), "backtest_result": 1,
              "mode5_continuous_accounts": dict(mode4=0, mode5=1)}
    for name, annotation in declared_fields(sources["wfo"].tree, "WalkForwardResult").items():
        value = row("wfo_graph", name, annotation, "wfo", "WalkForwardResult", cardinality=counts.get(name))
        if name == "backtest_result":
            value["reason"] = "Alias back to public result; FullCodec $id/$ref breaks the cycle, not a second result"
            value["writer_refs"].append(sources["endpoint"].ref("_run_walk_forward"))
    for key in sources["wfo"].metadata_keys("WalkForwardResult"):
        row("wfo_graph", "metadata." + key, "source expression", "wfo", "_run_aligned")
    for field in declared_fields(sources["wfo"].tree, "WalkForwardFold"):
        row("wfo_graph", "folds[]." + field, declared_fields(sources["wfo"].tree, "WalkForwardFold")[field],
            "wfo", "WalkForwardFold", cardinality=768 if field.endswith("index") else 1)
    row("wfo_graph", "metadata.sampler_studies[].rows", "sampler dictionaries", "cross",
        "selected_fold_rows", cardinality=dict(mode4_studies=2, mode4_rows_per_study=2, mode5_rows=4))
    for table, symbol in (("fold_table", "_fold_table"), ("trial_table", "_trial_to_dict")):
        writer = next(n for n in ast.walk(sources["wfo"].tree) if isinstance(n, ast.FunctionDef) and n.name == symbol)
        keys = {k.value for n in ast.walk(writer) if isinstance(n, ast.Dict) for k in n.keys
                if isinstance(k, ast.Constant) and isinstance(k.value, str)}
        for key in sorted(keys):
            row("wfo_graph", table + "." + key, "pandas inferred column dtype", "wfo", symbol,
                cardinality=counts[table], reason="Row count is bounded; nullable/object column encoding is not closed")

    row("continuous_retention", "entries", "tuple[(sha256, ContinuousAccountEvaluation)]", "runtime",
        "detach_account_retention", cardinality=5,
        reason="Per arm: at most four fresh queries plus one selected replay; duplicate/pruned trials can reduce this")
    for name, annotation in declared_fields(sources["continuous"].tree, "ContinuousAccountEvaluation").items():
        row("continuous_retention", "entries[].evaluation." + name, annotation, "continuous",
            "ContinuousAccountEvaluation", cardinality=2 if name == "annual_views" else 1)
    for owner, cls in (("continuous", "ContinuousObservationRequest"), ("continuous", "ContinuousExecutionWitness"),
                       ("observations", "AccountObservations"), ("continuous", "ContinuousStream"),
                       ("geometry", "ResolvedPoint"), ("coverage", "ReportingCoverageV1"), ("records", "Record")):
        for name, annotation in declared_fields(sources[owner].tree, cls).items():
            row("continuous_retention", cls + "." + name, annotation, owner, cls)
    for name, dtype in (("times_ns", "int64"), ("equity", "float64")):
        row("continuous_retention", "observations." + name, dtype, "observations", "AccountObservations",
            cardinality=768, shape=(768,), reason="Per retained evaluation; frozen_array enforces eight-byte elements")
    row("continuous_retention", "streams[].values", "float64", "continuous", "ContinuousStream",
        cardinality=dict(legacy_streams=1, allowed_names=5, bars=768), shape=(768,),
        reason="Fixed legacy account exposes positions only; not five invented financial streams")
    row("continuous_retention", "whole.daily_returns", "list[float64]", "evaluation", "observe",
        cardinality=32, reason="At most 32 UTC days; stored inside Record.payload JSON text, then escaped by outer JSON, not base64")
    row("continuous_retention", "annual_views[].daily_returns", "list[float64]", "continuous", "_annual",
        cardinality=dict(year_2020=16, year_2021=16), reason="Dependent views, no reset accounts or extra finance")
    row("continuous_retention", "*._snapshot_layout", "(array headers, child snapshots)", "snapshots", "_seal_arrays",
        reason="Includes arrays, dtype, shape, strides, live integer pointer and byte owner; aliases and owner copies overlap")
    row("continuous_retention", "*._snapshot_layout.array.dtype", "numpy.dtype descriptor", "dtype", "encode_dtype",
        reason="Dtype codec is closed; exact fixed descriptor and all enclosing graph overhead still need byte accounting")
    row("continuous_retention", "*._snapshot_layout.array.owner", "bytes backing storage", "snapshots", "immutable_storage",
        reason="Bytes leaves are not graph-deduplicated; backing owner may exceed view nbytes; no nbytes-only cap")
    export = row("export", "PNG/SVG/PDF", "renderer outputs", "export", "export_figure",
        reason="Figure/file reservations and fixed canvas do not bound text, vector paths, fonts or compressed output bytes")
    export["estimate_not_upper_bound"] = dict(canvas_inches=[14, 9], dpi=150, rgba_bytes=14 * 9 * 150**2 * 4)
    row("read_graph", "$id/$ref and snapshots", "encoded graph reconstruction", "capture", "encode",
        reason="Dtype decode is not a complete graph reader; live pointers/owners require explicit reconstruction qualification")
    return dict(schema="quantbt.runtime_wfo_field_bounds.v1", status="PARTIAL_SOURCE_BOUNDS_NOT_ADMISSION",
                privacy="SOURCE_PRIVATE_NO_ARRAY_DATA", fixture=fixture, domains=domains,
                source_pins={str(s.path): s.sha256 for s in sources.values()},
                complete_output_upper_bound_proven=False, complete_output_upper_bytes=None,
                unresolved_domains=["dynamic metadata/attachments", "snapshot owners/pointers and graph wrappers",
                                    "complete export bytes", "complete graph reconstruction"],
                accounting="Per field/per evaluation, overlapping aliases; buffer bounds exclude Python/pandas memory and JSON wrappers",
                financial_calls=0, production_imports=0)
