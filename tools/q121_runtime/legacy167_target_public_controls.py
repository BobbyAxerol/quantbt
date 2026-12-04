"""Fixed target controls and independent arithmetic; no execution on import."""
from contextlib import contextmanager
from fractions import Fraction
import json
from types import SimpleNamespace as NS

import numpy as np

from . import qualify as q
from . import campaign164_store as store

CASES = ("direct-score", "direct-compact", "direct-audit", "direct-default",
    "prepared-cold", "prepared-columns", "public-unit", "public-adaptation-error")
SLOTS = {name: 3 if name.startswith("prepared-") else 1 for name in CASES}
ADAPTER_ERROR = "REGISTERED_LEGACY_POST_NATIVE_METADATA_ERROR"


def fixture():
    timestamps = np.array([1704067200000000000 + day * 86_400_000_000_000 for day in range(4)], dtype=np.int64)
    prices = np.array([[100.], [110.], [90.], [100.]])
    return dict(timestamps_ns=timestamps, opens=prices.copy(), highs=prices.copy(), lows=prices.copy(),
        closes=prices.copy(), volumes=np.zeros((4, 1)), funding=np.zeros((4, 1)),
        funding_mask=np.zeros(4, dtype=np.bool_), symbols=["CONTROL"], targets=np.array([[0.], [1.], [-1.], [0.]]),
        initial_capital=1000., multiplier=10., leverage=10., fee_rate=.01, maintenance_ratio=.005)


def oracle(*, active=True, shared=False):
    """Hand arithmetic independent of any QuantBT kernel or metric reducer."""
    prices, targets = [100, 110, 90, 100], [0, 1, -1, 0] if active else [0] * 4
    equity, fees, position, amount = [Fraction(1000)], [Fraction(0)], 0, Fraction(1000)
    for bar in range(1, 4):
        amount += position * (prices[bar] - prices[bar - 1]) * 10
        fee = Fraction(abs(targets[bar] - position) * prices[bar] * 10, 100)
        amount -= fee
        equity.append(amount)
        fees.append(fee)
        position = targets[bar]
    return dict(equity=list(map(float, equity)), fees=list(map(float, fees)), positions=targets,
        final_equity=float(equity[-1]), total_fee=float(sum(fees)), total_funding=0.,
        turnover=3900. if active else 0., commands=3 if active else 0, fills=(4 if shared else 3) if active else 0,
        account_starts=1, scored_bars=4, entered_scoring_bars=4, opening_baseline_observations=1)


def build_requests(inputs, profile=0):
    from quantbt.preparation.native_execution import NativeExecutionPreparationCache
    cache = NativeExecutionPreparationCache()
    market = cache.prepare_market(**{name: inputs[name] for name in (
        "timestamps_ns", "opens", "highs", "lows", "closes", "volumes", "funding", "funding_mask", "symbols")})
    template = cache.prepare_template(market, contract_sizes=np.array([inputs["multiplier"]]),
        leverages=np.array([inputs["leverage"]]), fee_rates=np.array([inputs["fee_rate"]]),
        initial_capital=inputs["initial_capital"], maintenance_ratio=inputs["maintenance_ratio"],
        slippage_rate=0., use_funding=False, event_contract_code=2)
    direct = cache.direct_target_request(template, targets=inputs["targets"], target_kind="units", output_profile=profile)
    return cache, template, direct


def prepare_batch(cache, template, direct, inputs):
    from quantbt.backends.native_prepared_evaluation import NativePreparedEvaluationRuntimeV1, NativePreparedWorkloadV1
    shared = cache.shared_portfolio_target_request(template, targets=inputs["targets"], target_kind="units",
        admission_policy="reduce_first_then_increase", output_profile=0)
    empty = cache.command_request(template, command_ptr=np.zeros(5, dtype=np.int64),
        command_codes=np.empty((0, 16), dtype=np.int64), command_values=np.empty((0, 3)),
        command_expiry=np.empty(0, dtype=np.int64), output_profile=0)
    runtime = NativePreparedEvaluationRuntimeV1(cache, workers=1)
    specs = ((direct, NativePreparedWorkloadV1.TARGET_UNITS, 30, 1),
             (shared, NativePreparedWorkloadV1.PORTFOLIO_TARGET, 10, 3),
             (empty, NativePreparedWorkloadV1.STATIC_COMMAND, 20, 2))
    try:
        entries = tuple(runtime.bind_request(request, workload=workload, candidate_id=candidate,
            fold_id=2, scenario_id=0, estimated_cost=cost) for request, workload, candidate, cost in specs)
    except BaseException as error:
        from quantbt.optimization.work_capture import _finalize
        _finalize(runtime.close, error)
        raise
    return runtime, entries


@contextmanager
def retain_original_outputs():
    """Qualification-only observer of the original call, not an executor."""
    from quantbt.optimization.legacy_work_capture import _Invocation
    original, owners = _Invocation.call, []
    def observed(handle, delegate, *args, **kwargs):
        result = original(handle, delegate, *args, **kwargs)
        owners.append(result)
        return result
    try:
        _Invocation.call = observed
        yield owners
    finally:
        _Invocation.call = original


def public_endpoint(core, inputs, *, inject_error=False):
    import pandas as pd
    endpoint = core.QuantBTEndpoint(mode="single_signal", sizing="unit", backend="native_vectorized",
        target_runtime="rust", initial_capital=inputs["initial_capital"], leverage=inputs["leverage"],
        maintenance_ratio=inputs["maintenance_ratio"], contract_size=inputs["multiplier"],
        fee_rate=inputs["fee_rate"], alloc_per_trade=1000., slippage=0., use_funding=False)
    index = pd.to_datetime(inputs["timestamps_ns"], utc=True)
    frame = pd.DataFrame({name: inputs[name][:, 0] for name in ("opens", "highs", "lows", "closes", "volumes")}, index=index)
    frame.columns = ["open", "high", "low", "close", "volume"]
    signal = pd.Series(inputs["targets"][:, 0], index=index)
    if not inject_error: return endpoint.backtest(data=frame, signal=signal, symbols=inputs["symbols"])
    from quantbt.backends.native_vectorized import NativeVectorizedBackend
    original = NativeVectorizedBackend.__dict__["_rust_target_execution_metadata"]
    def fail(*args, **kwargs): raise RuntimeError(ADAPTER_ERROR)
    try:
        NativeVectorizedBackend._rust_target_execution_metadata = staticmethod(fail)
        return endpoint.backtest(data=frame, signal=signal, symbols=inputs["symbols"])
    finally:
        NativeVectorizedBackend._rust_target_execution_metadata = original


def save_declared(path, value):
    from .carry167_public_projection import public_value
    from .carry167_score_supplement import encode, decode
    raw = encode(public_value(value), max_bytes=2 * 1024**2)
    # Persist before verification; encoding/readback never dispatch execution.
    store.write_file(path.parent, path.name, raw)
    decoded = decode(store.read_file(path.parent, path.name, 2 * 1024**2), max_bytes=2 * 1024**2)
    return dict(path=str(path), sha256=q.digest(path), bytes=len(raw)), decoded


def check_native(owner, wanted):
    from .campaign164_store import require
    require(abs(owner.final_equity - wanted["final_equity"]) <= 1e-10, "independent final equity")
    require(abs(owner.total_fee - wanted["total_fee"]) <= 1e-10, "independent total fee")
    require(abs(owner.total_funding) <= 1e-12 and owner.fill_count == wanted["fills"], "funding/fills")
    require(abs(owner.total_turnover - wanted["turnover"]) <= 1e-10, "independent turnover")
    if hasattr(owner, "equity"):
        np.testing.assert_allclose(owner.equity, wanted["equity"], rtol=0, atol=1e-10)
        np.testing.assert_allclose(owner.fees, wanted["fees"], rtol=0, atol=1e-10)
        np.testing.assert_allclose(np.asarray(owner.positions).reshape(-1), wanted["positions"], rtol=0, atol=1e-12)


def check_work(work, *, prepared=False):
    from .campaign164_store import require
    records = work.records
    require(len(records) == 1 and records[0].execution_crossings == 1 and records[0].closed, "one original legacy bridge")
    row = records[0]
    require(row.native_work is not None, "native work export consumed")
    batch = row.native_work
    require(batch.call_status == "COMPLETE", "native call completed before adaptation")
    require(batch.expected_rows == (3 if prepared else 1) and len(batch.rows) == batch.expected_rows,
        "complete registered native row roster")
    if prepared:
        require(batch.capture_status == "INCOMPLETE" and not batch.capture_complete, "mixed-owner capture remains incomplete")
        require([r.output_ordinal for r in batch.rows] == [2, 0, 1], "physical versus sorted output ordinals")
        require([r.candidate_id for r in batch.rows] == [30, 10, 20], "frozen input identity")
        require(all(getattr(batch.rows[2], field) is None for field in ("account_starts", "entered_scoring_bars",
            "scored_bars", "opening_baseline_observations", "commands", "fills", "last_entered_bar", "last_completed_bar"))
            and batch.rows[2].unavailable_reason == "UNQUALIFIED_OWNER", "unknown owner is not zero")
        known = batch.rows[:2]
    else:
        require(batch.capture_complete and batch.capture_status == "COMPLETE", "complete direct native owner")
        known = batch.rows
    for native in known:
        wanted = oracle(shared=native.route == "SHARED_PORTFOLIO_TARGET")
        for name in ("account_starts", "scored_bars", "entered_scoring_bars", "opening_baseline_observations", "commands", "fills"):
            require(getattr(native, name) == wanted[name], "actual owner counter " + name)
        require(native.last_completed_bar == native.last_entered_bar == 3, "terminal scoring frontier")
    return dict(known_account_starts=sum(r.account_starts for r in known),
        unqualified_rows=len(batch.rows) - len(known), work_capture_status=batch.capture_status)


def check_matrix(payload):
    from .campaign164_store import require
    require(list(payload["candidate_id"]) == [10, 20, 30], "original native matrix order")
    for i, candidate in enumerate(payload["candidate_id"]):
        wanted = oracle(active=candidate != 20, shared=candidate == 10)
        for name, field in (("final_equity", "final_equity"), ("total_fee", "total_fee"),
                            ("total_funding", "total_funding"), ("turnover", "turnover")):
            require(abs(payload[field][i] - wanted[name]) <= 1e-10, "same-pass prepared " + name)
        require(payload["fill_count"][i] == wanted["fills"] and payload["status"][i] == 0, "native matrix fills/status")


def save_matrix(out, owner):
    """Retain available already-read bytes on failure, never retry a getter."""
    from quantbt.optimization.work_capture import _finalize, _safe_note
    from .pilot164.packet import _capture
    from .packet_public.failure_custody import retain
    raw, state = None, dict(arrays={})
    try:
        raw = dict(owner.as_dict())
        ref, cold = save_declared(out / "native-matrix.json", dict(
            owner_class=type(owner).__module__ + "." + type(owner).__qualname__, payload=raw))
        return ref, cold["payload"]
    except BaseException as error:
        _finalize(lambda: setattr(error, "quantbt_native_output_owner", owner), error)
        failure = dict(status="UNCERTIFIED_PREPARED_CAPTURE_FAILURE", type=type(error).__name__, message=str(error),
            original_owner_class=type(owner).__module__ + "." + type(owner).__qualname__, raw_getter_returned=raw is not None)
        try:
            if raw is not None: state["root"] = _capture(raw, state["arrays"])
            target = out / "matrix-failure"
            target.mkdir(exist_ok=False)
            failure["custody"] = retain(target, error, state)
        except BaseException as auxiliary:
            failure["custody"] = dict(status="UNCERTIFIED_CUSTODY_UNAVAILABLE", type=type(auxiliary).__name__)
            _safe_note(error, "matrix failure custody unavailable: " + type(auxiliary).__name__)
        _finalize(lambda: q.save(out / "capture-failure.json", failure), error)
        raise


def persist_outputs(out, name, origin, result, native_owner, error, capture, *, prepared=False):
    from .limited165.packets import write_packet, read_packet
    from .campaign164_store import require
    q.save(out / "execution-error.json", None if error is None else dict(type=type(error).__module__ + "." + type(error).__qualname__, message=str(error)))
    work = None if capture is None else capture.legacy_snapshot()
    q.save(out / "work.json", None if work is None else work.metadata())
    native_ref, saved, complete = None, None, False
    if native_owner is not None and prepared:
        native_ref, saved = save_matrix(out, native_owner)
        complete = True
    elif native_owner is not None:
        wrapper = NS(native=native_owner, metadata=dict(case=name, artifact=origin), observation_history=None)
        manifest = write_packet(out / "native", wrapper, binding=dict(case=name, artifact=origin),
            provenance=dict(kind="actual_native", role="ORIGINAL_SAME_PASS_OWNER"), exception=error, failure_custody=True)
        native_ref = dict(path=str(out / "native"), manifest_sha256=manifest["manifest_sha256"])
        packet = read_packet(out / "native", manifest_sha256=manifest["manifest_sha256"])
        saved = packet.result.native
        complete = manifest["complete_output"] and not packet.result.capture_errors
    public_ref = None
    if result is not None: public_ref, _ = save_declared(out / "public.json", result)
    q.save(out / "capture.json", dict(native=native_ref, public=public_ref, returned=result is not None,
        owner_available=native_owner is not None, work_available=work is not None, complete_native_output=complete))
    require(complete, "complete original native output without getter/capture errors")
    return work, native_ref, public_ref, saved


def execute(context, name):
    from .legacy167_target_public_worker import identity
    from quantbt.optimization.work_capture import capture_actual_work
    from quantbt.optimization.work_lineage import TaskSpec, batch_scope, task_scope
    from quantbt.optimization.legacy_work_capture import direct_identity, legacy_invocation
    native, core, candidate, origin = identity(context)
    out = context.lane / "cases" / name
    out.mkdir(parents=True, exist_ok=False)
    inputs, wanted = fixture(), oracle()
    input_ref, _ = save_declared(out / "inputs.json", inputs)
    q.save(out / "intent.json", dict(case=name, slots=SLOTS[name], inputs=input_ref, expected=wanted,
        source_seal_sha256=q.digest(context.lane / "seal.json"), artifact=origin))
    result, native_owner, error, runtime, capture = None, None, None, None, None
    profile = {"direct-score": 0, "direct-compact": 1, "direct-audit": 2, "direct-default": 2}.get(name, 0)
    enabled = name != "direct-default"
    revision = json.loads((context.lane / "seal.json").read_bytes())["python_producer_revision"]
    owners = []
    try:
        with retain_original_outputs() as owners, capture_actual_work(run_id="target-public-" + name, producer_revision=revision, lineage=True, legacy=enabled) as capture:
            if name.startswith("direct-"):
                cache, template, request = build_requests(inputs, profile)
                q.save(out / "requests.json", dict(python_signature=request.signature, native_fingerprint=request.core.fingerprint,
                    template_fingerprint=template.core.fingerprint, profile=profile))
                with task_scope("selected_replay"):
                    with legacy_invocation(lambda: direct_identity(request)) as handle:
                        native_owner = request.core.execute_typed() if handle is None else handle.call_native(request.core)
                        if handle is not None: handle.owner_counts(native_owner.fill_count, native_owner.command_count)
            elif name.startswith("prepared-"):
                cache, template, request = build_requests(inputs)
                runtime, entries = prepare_batch(cache, template, request, inputs)
                q.save(out / "requests.json", [dict(python_signature=e.request.signature, native_fingerprint=e.request.core.fingerprint,
                    binding_fingerprint=e.binding_fingerprint, candidate=e.candidate_id, fold=e.fold_id, scenario=e.scenario_id)
                    for e in entries])
                with batch_scope(tuple(TaskSpec("candidate_is") for _ in entries), (0, 1, 2), {}):
                    result = runtime.evaluate(entries) if name == "prepared-cold" else runtime.evaluate_score_columns(entries)
            else:
                with task_scope("selected_replay"):
                    result = public_endpoint(core, inputs, inject_error=name == "public-adaptation-error")
    except BaseException as failure:
        error = failure
        native_owner = getattr(failure, "quantbt_native_output_owner", native_owner)
    if native_owner is None and len(owners) == 1: native_owner = owners[0]
    secondary = None
    try:
        work, native_ref, public_ref, saved = persist_outputs(out, name, origin, result, native_owner, error,
            capture, prepared=name.startswith("prepared-"))
    except BaseException as failure:
        secondary = failure
        if error is not None:
            from quantbt.optimization.work_capture import _safe_note
            _safe_note(error, "control output custody failed: " + type(failure).__name__)
            raise error from failure
        raise
    finally:
        if runtime is not None:
            from quantbt.optimization.work_capture import _finalize
            _finalize(runtime.close, error if error is not None else secondary)
    from .campaign164_store import require
    require(len(owners) == (1 if enabled else 0), "once-only original execution observer")
    if enabled: require(native_owner is owners[0], "same-pass original output owner")
    expected_type = (native.NativePreparedEvaluationMatrixCore if name.startswith("prepared-") else
        native.NativeScoreOutputV1 if profile == 0 and name.startswith("direct-") else
        native.NativeAuditOutputV1 if profile == 2 else native.NativeCompactOutputV1)
    require(type(native_owner) is expected_type, "exact original native output class")
    expected_error = name == "public-adaptation-error"
    if error is not None and not expected_error: raise error
    require((error is not None) is expected_error, "registered execution/adaptation outcome")
    if expected_error:
        require(type(error) is RuntimeError and str(error) == ADAPTER_ERROR and saved is not None,
            "original post-native exception and output retained")
    if name == "direct-default":
        require(work is None, "disabled legacy capture stays unavailable")
        observed = dict(known_account_starts=None, unqualified_rows=None, work_capture_status="DISABLED")
    else: observed = check_work(work, prepared=name.startswith("prepared-"))
    if name.startswith("prepared-"):
        original_work = native_owner.actual_work_v1().as_dict()
        q.save(out / "matrix-work.json", original_work)
        require(original_work == work.records[0].native_work.metadata(), "matrix and capsule export the same frozen work after close")
        check_matrix(saved)
    elif saved is not None: check_native(saved, wanted)
    if name == "public-unit":
        np.testing.assert_allclose(result.equity.to_numpy(), wanted["equity"], rtol=0, atol=1e-10)
        np.testing.assert_allclose(result.positions.to_numpy().reshape(-1), wanted["positions"], rtol=0, atol=1e-12)
        np.testing.assert_allclose(result.fees.to_numpy(), wanted["fees"], rtol=0, atol=1e-10)
    if name == "prepared-cold":
        require([r.candidate_id for r in result.rows] == [10, 20, 30], "actual cold score output order")
        for row in result.rows:
            expected = oracle(active=row.candidate_id != 20, shared=row.candidate_id == 10)
            require(abs(row.final_equity - expected["final_equity"]) <= 1e-10
                and abs(row.total_fee - expected["total_fee"]) <= 1e-10 and row.fill_count == expected["fills"], "prepared finance")
    elif name == "prepared-columns":
        require(result.candidate_id.tolist() == [10, 20, 30], "actual hot score output order")
        np.testing.assert_allclose(result.total_return, [-.339, 0., -.339], rtol=0, atol=1e-12)
    q.save(out / "result.json", dict(status="PASS_EXACT_NATIVE_TARGET_CONTROL", case=name,
        financial_attempt_slots=SLOTS[name], expected_error=expected_error, native=native_ref, public=public_ref,
        observed=observed, artifact=origin))
    return 0
