"""Zero-account census of the five unchanged long joint-account requests."""
from dataclasses import asdict
from decimal import Decimal
from importlib.machinery import ModuleSpec
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

from . import campaign164_store as store
from . import qualify as q

OPENING, CLOSING = 1640995200000000000, 1704067200000000000
CASES = ("P0", "Pcash5", "Pnew5", "Pcash10", "Pnew10")


def forbidden_endpoint(*args, **kwargs):
    raise RuntimeError("LONG_INPUTS_ENDPOINT_EXECUTION_FORBIDDEN")


def isolated_packages(root):
    """Source-only namespace, not a public facade or native qualification."""
    for suffix in ("", "core", "contracts", "backends", "viz", "diagnostics", "diagnostics.apf",
                   "mode5", "mode5.diagnostics", "mode5.dossier", "optimization", "metrics"):
        name = "quantbt"+("."+suffix if suffix else "")
        module = ModuleType(name)
        module.__path__ = [str(root/"src/quantbt"/suffix.replace(".", "/"))]
        module.__package__, module.__spec__ = name, ModuleSpec(name, loader=None, is_package=True)
        sys.modules[name] = module


def original_generator(root):
    from quantbt.core.execution_contract import ExecutionContract
    facade = sys.modules["quantbt"]
    facade.ExecutionContract, facade.QuantBTEndpoint = ExecutionContract, forbidden_endpoint
    from examples import q121_public_ta as original
    if (Path(original.__file__).resolve() != root/"examples/q121_public_ta.py"
            or original.QuantBTEndpoint is not forbidden_endpoint
            or original.ExecutionContract is not ExecutionContract):
        raise ValueError("original pure generator source/import metadata required")
    return original.generate


def census(inputs):
    request = inputs.request
    request.validate_components()
    request.financial.observation_plan.validate_horizon(request.financial.as_of)
    from .joint166_identity import canonical_identity
    plan, tape = request.financial.observation_plan, inputs.tape
    value = dict(request_identity=canonical_identity(request), source_counts=asdict(inputs.source_counts),
        observation_plan=dict(schema_version=plan.schema_version, capture_events=plan.capture_events,
            grid_points=len(plan.grid_times), maximum_snapshots=plan.maximum_snapshots,
            maximum_cells=plan.maximum_cells),
        schedule_identity=inputs.schedules.window_identity,
        native_anchor_rows=len(inputs.schedules.rows), entry_caps=inputs.case.entry_caps,
        reserve_input_count=inputs.case.reserve_input_count,
        terminal_policy="MARK_TO_MARKET_NO_FORCED_FLATTEN",
        source_event_census=None, controller=None)
    from collections import Counter
    value["source_event_census"] = dict(Counter(e.kind for e in request.financial.carry_bundle.events))
    if tape is not None:
        value["controller"] = dict(opening_bars=tape.opening_bars, completed_ranges=tape.completed_ranges,
            audit_rows_upper=tape.audit_rows_upper, active_signal_count=len(tape.distances),
            neutral_transition_opens=list(tape.neutral_transition_opens),
            excluded_terminal_range_available_at=tape.excluded_terminal_range_available_at,
            maximum_abs_decimal_transport_error=str(max(
                (abs(Decimal(row.decimal_error)) for row in tape.distances), default=Decimal(0))))
    return value


def prepare(context):
    import gc
    import ast
    import json
    import time
    from .joint166_pilot_prepare import restored
    from .joint166_inputs import make_case
    from .controller_actual_lane import save
    original = context.root/".maturin/q121-16-6/attempt-001/joint-pilot-runtime-01"
    facts, frozen = restored(SimpleNamespace(root=context.root, lane=original))
    generate = original_generator(context.root)
    rows, blobs = {}, store.BlobStore(context.lane/"inputs/blobs", max_store_bytes=4*1024**2)
    held_root = context.lane.parent/"joint-long-inputs-03"
    receipt = store.json_object((held_root/"commands/prepare/receipt.json").read_bytes())
    log = held_root/"commands/prepare/command.log"
    if not receipt["source_unchanged"] or q.digest(log) != receipt["log_sha256"]:
        raise ValueError("frozen input progress receipt/log authentication")
    def normalized(path):
        tree = ast.parse(path.read_bytes())
        tree.body = [n for n in tree.body if getattr(n, "name", None) != "prepare"]
        return ast.dump(tree, include_attributes=False)
    if normalized(Path(__file__)) != normalized(held_root/"inputs-before.py"):
        raise ValueError("preparation recovery changed census or generator helpers")
    for name, sha in store.json_object((held_root/"seal.json").read_bytes())["pins"].items():
        if name not in {"tools/q121_runtime/joint166_full_inputs.py", "tools/q121_runtime/joint166_full_lane.py"}:
            path = held_root/"full-tests-before.py" if name == "tests/q12116/test_joint166_full_inputs.py" else context.root/name
            if q.digest(path) != sha:
                raise ValueError("frozen case financial/source identity drift: "+name)
    reused = []
    for name in CASES:
        if name in {"P0", "Pcash5"}:
            row = store.json_object((held_root/"inputs"/(name+".json")).read_bytes())
            token = "FROZEN_CASE "+name+" "+row["request_identity"]["sha256"]
            if log.read_text().splitlines().count(token) != 1:
                raise ValueError("unique frozen case progress witness required")
            save(context.lane/"inputs"/(name+".json"), row)
            rows[name] = row
            reused.append(name)
            print("REUSED_FROZEN_CASE "+name+" "+row["request_identity"]["sha256"], flush=True)
            continue
        started = time.perf_counter()
        inputs = make_case(facts, name, opening_at_ns=OPENING, closing_at_ns=CLOSING, generate=generate)
        built = time.perf_counter()
        row = census(inputs)
        print("PREPARATION_SECONDS "+json.dumps(dict(case=name, build=built-started,
            census=time.perf_counter()-built), sort_keys=True), flush=True)
        if inputs.tape is not None:
            raw = store.json_bytes(dict(schema="quantbt.joint166.full_distance_witnesses.v1",
                                        rows=[asdict(v) for v in inputs.tape.distances]))
            if len(raw) > 8*1024**2:
                raise ValueError("bounded complete distance witness table exceeded")
            row["distance_witness_blob"] = blobs.put(raw)
        row["case_id"] = name
        if name == "P0":
            held = context.lane.parent/"joint-long-inputs-02/inputs/P0.json"
            if row != store.json_object(held.read_bytes()):
                raise ValueError("large retained P0 canonical identity/census differs")
        save(context.lane/"inputs"/(name+".json"), row)
        rows[name] = row
        print("FROZEN_CASE "+name+" "+row["request_identity"]["sha256"], flush=True)
        del inputs
        gc.collect()
    result = dict(schema="quantbt.joint166.full_input_census.v1", status="PASS_FIVE_INPUTS_NO_FINANCE",
        opening_at_ns=OPENING, closing_at_ns=CLOSING, daily_periods=730, cases=rows,
        source_market_identity=facts.market_identity, source_custody_identity=facts.custody_identity,
        reused_frozen_cases=reused,
        inherited_input_blob=frozen["cache_ref"], financial_invocations=0, optimizer_proposals=0,
        native_imports=0, long_finance_admission="HELD_EMITTER_AND_FULL_OUTPUT_BOUNDS_REQUIRED",
        generator_scope="ORIGINAL_SOURCE_PURE_FUNCTION_ISOLATED_FACADE_NOT_PUBLIC_ENDPOINT_PROOF")
    save(context.lane/"result.json", result)
    return result
