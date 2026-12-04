"""Fixed-request Mode1 profiling, with no optimizer or historical WFO replay."""
from dataclasses import fields, is_dataclass
from enum import Enum
import inspect
import math
from pathlib import Path
import sys
import time
import traceback

from . import qualify as q
from .mode1_helpers167 import profile_once

PARAMS = dict(amplitude=0.4, period=20)
ROLES = ("is", "forward", "final")


def wire(value, *, arrays=False):
    import numpy as np
    import pandas as pd
    def child(item): return wire(item, arrays=arrays)
    if isinstance(value, Enum): return child(value.value)
    if isinstance(value, (pd.Series, pd.DataFrame)):
        return dict(index=child(value.index), columns=None if isinstance(value, pd.Series) else child(value.columns),
            data=child(value.to_numpy()))
    if isinstance(value, pd.DatetimeIndex): return dict(utc_ns=child(value.as_unit("ns").asi8), timezone=str(value.tz))
    if isinstance(value, pd.Index): return child(value.tolist())
    if isinstance(value, np.ndarray): return value if arrays else dict(dtype=value.dtype.str, shape=list(value.shape), values=child(value.tolist()))
    if isinstance(value, np.generic): return child(value.item())
    if is_dataclass(value): return {f.name: child(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, dict) or hasattr(value, "items"): return {str(k): child(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [child(v) for v in value]
    if type(value) is float and not math.isfinite(value): return dict(nonfinite="nan" if math.isnan(value) else "+inf" if value > 0 else "-inf")
    if value is None or type(value) in (str, bool, int, float): return value
    raise TypeError("unsupported diagnostic value: " + type(value).__qualname__)


def save_result(out, role, value):
    from types import SimpleNamespace
    from .limited165.packets import write_packet, read_packet
    wrapper = SimpleNamespace(native=wire(value, arrays=True), metadata=dict(scope="FIXED_SYNTHETIC_TARGET_DIAGNOSTIC"), observation_history=None)
    manifest = write_packet(out / (role + "-output"), wrapper, binding=dict(role=role),
        provenance=dict(kind="synthetic_test", execution="ACTUAL_TARGET_ACCOUNT_NOT_FINANCIAL_REPLAY_OUTPUT_CORE"), failure_custody=True)
    q.save(out / (role + "-result.json"), dict(packet=role + "-output", manifest_sha256=manifest["manifest_sha256"]))
    restored = read_packet(out / (role + "-output"), manifest_sha256=manifest["manifest_sha256"])
    if wire(restored.result.native) != wire(value): raise ValueError("lossless fixed diagnostic output roundtrip required")


def read_result(path):
    import json
    from .limited165.packets import read_packet
    ref = json.loads(path.read_bytes())
    if set(ref) != {"packet", "manifest_sha256"} or ref["packet"] != path.name.removesuffix("-result.json") + "-output":
        raise ValueError("exact fixed diagnostic output reference required")
    return wire(read_packet(path.parent / ref["packet"], manifest_sha256=ref["manifest_sha256"]).result.native)


def fixture():
    from .public15_cases import make_case
    # Inspect the already-pinned factory closure; never invoke its optimizer.
    case = make_case("wfo_mode1")
    captured = inspect.getclosurevars(case.call).nonlocals
    if set(captured) != {"data", "endpoint", "ranges"}: raise ValueError("exact Mode1 closure required")
    endpoint, data = captured["endpoint"], captured["data"]
    config = endpoint.config.walkforward_config
    if (len(data) != 4096 or config.optimization_mode != "mode_1_decay"
            or config.optimization_schedule != "global" or config.meta_selection is not None
            or config.metadata["native_prepared_wfo"] != "off" or not config.metadata["use_scalar_trial_scoring"]):
        raise ValueError("original global scalar Mode1 fixture required")
    return endpoint, data, case.contract


def isolate(context, arm):
    import json
    from .night167_worker import PinnedPackageFinder, require_selected_spec
    selected = json.loads((context.lane / "arms.json").read_bytes())[arm]
    if any(n == "quantbt" or n.startswith("quantbt.") or n == "_quantbt_native" or n.startswith("_quantbt_native.") for n in sys.modules):
        raise ValueError("fresh process required for selected arm")
    sys.path[:0] = list(dict.fromkeys((selected["native_root"], selected["core_root"])))
    sys.meta_path.insert(0, PinnedPackageFinder(selected))
    require_selected_spec("quantbt", selected, "core_root")
    require_selected_spec("_quantbt_native", selected, "native_root")
    import quantbt
    import _quantbt_native as native
    if (quantbt.__version__, native.__version__) != (selected["core_version"], selected["native_version"]):
        raise ValueError("exact arm version required")
    return selected, dict(core_origin=quantbt.__file__, native_origin=native.__file__,
        core_version=quantbt.__version__, native_version=native.__version__)


def loaded_members(selected):
    result = {}
    for name, module in tuple(sys.modules.items()):
        if (name == "quantbt" or name.startswith("quantbt.") or name == "_quantbt_native"
                or name.startswith("_quantbt_native.")) and getattr(module, "__file__", None):
            path = str(Path(module.__file__).resolve())
            if path not in selected["files"] or q.digest(Path(path)) != selected["files"][path]:
                raise ValueError("loaded selected-arm member drift: " + name)
            result[name] = path
    return result


def profile(context, arm):
    from .packet_a_source import no_runtime_io
    selected, origin = isolate(context, arm)
    from .mode1_profile167_guard import runtime_guard
    out = context.lane / "commands" / ("profile-" + arm)
    sys.addaudithook(no_runtime_io)
    with runtime_guard(out) as boundary:
        return profile_requests(context, arm, selected, origin, boundary, out)


def profile_requests(context, arm, selected, origin, boundary, out):
    from quantbt.endpoint import QuantBTEndpoint, _WalkForwardEndpointScorer, _walkforward_scoring_config
    from quantbt.walkforward import WalkForwardEngine, PreparedWalkForwardContext
    import numpy as np
    endpoint, data, contract = fixture()
    wf = endpoint.config.walkforward_config
    strategy = endpoint.config.strategy_class
    folds = WalkForwardEngine(strategy, wf, scorer=lambda **kw: None).build_folds(data.index)
    if len(folds) != 4: raise ValueError("exact four original folds required")
    prepared = PreparedWalkForwardContext.prepare(data=data, datetime_index=data.index, folds=folds, config=wf)
    save_result(out, "input", dict(market=data,
        folds=[dict(fold_id=f.fold_id, train=f.train_index, test=f.test_index) for f in folds]))
    q.save(out / "input.json", dict(contract=contract, params=PARAMS,
        input_packet_ref_sha256=q.digest(out / "input-result.json"), origin=origin))

    class Capture(_WalkForwardEndpointScorer):
        def _score_single_vectorized_prepared(self, *args, **kwargs):
            value = super()._score_single_vectorized_prepared(*args, **kwargs)
            self.observed_result = value
            return value

    scorer = Capture(endpoint.config, "signal_notional", symbols=["BTC"], wf_config=wf,
        market_data=data, market_datetime_index=data.index)
    scorer.bind_walkforward_context(prepared)
    completed = []
    try:
        for role in ROLES:
            idx = folds[0].train_index if role == "is" else folds[0].test_index if role == "forward" else data.index
            output = strategy(data=data, params=PARAMS, train_index=folds[0].train_index, test_index=idx, fold=folds[0])
            save_result(out, role + "-signal", dict(signal=output))
            q.save(out / (role + "-intent.json"), dict(arm=arm, role=role, params=PARAMS,
                signal_packet_ref_sha256=q.digest(out / (role + "-signal-result.json")),
                financial_invocations_authorized=1, optimizer_proposals=0, started_at=time.time()))
            holder = {}
            if role == "final":
                target = QuantBTEndpoint(_walkforward_scoring_config(endpoint.config, "signal_notional"))
                def operation(): holder["result"] = target.backtest(data=data, signal=output, symbols=["BTC"])
            else:
                def operation():
                    if hasattr(scorer, "observed_result"): del scorer.observed_result
                    try:
                        holder["metrics"] = scorer(data=data, output=output, index=idx, fold=folds[0], params=PARAMS,
                            context="diagnostic." + role, trading_days=365, _quantbt_prepared_window=prepared.window_for(idx))
                    finally:
                        if hasattr(scorer, "observed_result"): holder["result"] = scorer.observed_result
            before = dict(scorer._stats)
            start = time.perf_counter()
            errors = []
            def caught_operation():
                try: operation()
                except BaseException as error: errors.append(error)
            with boundary.account(role):
                rows = profile_once(caught_operation)
            elapsed = time.perf_counter() - start
            # Complete output and profiles precede parity/status assertions.
            save_result(out, role, holder)
            q.save(out / (role + "-profile.json"), rows)
            if errors:
                q.save(out / (role + "-failure.json"), dict(exception_type=type(errors[0]).__qualname__,
                    traceback=traceback.format_exception(errors[0]), completed_roles=completed))
                raise errors[0]
            if boundary.counts.get(role) != 1: raise ValueError("exactly one native dispatch per role required")
            stats = {k: scorer._stats[k] - before[k] for k in before if type(before[k]) in (int, float)}
            q.save(out / (role + "-summary.json"), dict(profiled_execute_seconds=elapsed,
                scorer_phase_deltas=stats, result_sha256=q.digest(out / (role + "-result.json")),
                profile_sha256=q.digest(out / (role + "-profile.json")), measured_rows=len(idx),
                scope="REPRESENTATIVE_FIXED_REQUEST_NOT_QUALIFIED_TIMING_OR_WFO_REPLAY"))
            result = holder["result"]
            if role != "final" and result.metadata.get("target_runtime") != "rust_direct_target_v1":
                raise ValueError("actual Rust scalar scorer required")
            if role == "final" and not np.isfinite(result.equity.to_numpy()).all():
                raise ValueError("finite final equity required")
            completed.append(role)
    finally:
        scorer.release_prepared_state()
        prepared.close_witnesses()
    q.save(out / "result.json", dict(status="PASS_FIXED_PROFILE_CAPTURE", arm=arm, completed_roles=completed,
        original_account_invocations=3, optimizer_proposals=0, qualified_timing_samples=0, origin=origin,
        loaded=loaded_members(selected)))
    return 0


def reconcile(context):
    import json
    from .packet_a_source import NoNative, no_runtime_io
    sys.meta_path.insert(0, NoNative())
    sys.addaudithook(no_runtime_io)
    root = context.lane / "commands"
    results = []
    for role in ROLES:
        pair = [read_result(root / ("profile-" + arm) / (role + "-result.json")) for arm in ("B0", "CURRENT")]
        if role == "final":
            names = ("equity", "returns", "positions", "fees", "funding", "margin", "initial_capital", "liquidated", "liquidation_bar")
            economics = [{k: row["result"][k] for k in names} for row in pair]
        else:
            names = ("final_equity", "final_positions", "metrics", "liquidated", "liquidation_bar")
            economics = [dict(result={k: row["result"][k] for k in names}, metrics=row["metrics"]) for row in pair]
        equal = economics[0] == economics[1]
        results.append(dict(role=role, exact_economic_parity=equal, fields=names))
    q.save(root / "reconcile/result.json", dict(status="PASS" if all(r["exact_economic_parity"] for r in results) else "FAIL_RETAINED",
        pairs=results, original_account_invocations=6, optimizer_proposals=0, qualified_timing_samples=0))
    if not all(r["exact_economic_parity"] for r in results): raise ValueError("fixed current/B0 economic divergence retained")
    return 0
