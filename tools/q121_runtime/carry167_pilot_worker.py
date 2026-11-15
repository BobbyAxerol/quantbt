"""One original fixed Carry account, full custody before financial assertions."""
from dataclasses import replace
import json
import sys
import time
import traceback
from types import SimpleNamespace

from . import qualify as q
from .carry167_pilot_inputs import CASES, load_inputs, payload, request_projection, specification


def intent_metadata(spec, seal, origin):
    return dict(**spec, source_seal=seal, origin=origin, automatic_retry=False,
        qualification_scope="FIXED_CURRENT_SOURCE_CONTROL_NOT_OPTIMIZER_OR_SUPERIORITY_TEST")


def retain_failure_native(error, output, publish, already_saved):
    if already_saved: return dict(status="ORIGINAL_NATIVE_PACKET_ALREADY_RETAINED")
    partial = getattr(error, "quantbt_financial_partial", None)
    if partial is None: return dict(status="UNAVAILABLE_NO_ATTACHED_PARTIAL_NOT_INVENTED")
    native = getattr(partial, "native", partial)
    publish(output / "failed-account", SimpleNamespace(native=native,
        metadata=dict(failure_custody="ATTACHED_ORIGINAL_NO_REPLAY"), observation_history=None), exception=error)
    return dict(status="ATTACHED_ORIGINAL_PARTIAL_RETAINED_NOT_CERTIFIED")


def _zero_account(action):
    denied = []
    previous = sys.getprofile()
    def guard(frame, event, arg):
        name = (getattr(arg, "__name__", "") if event == "c_call" else
            frame.f_code.co_name if event == "call" else "")
        if name in {"run_financial_account_v1", "from_financial_request", "run_financial_replay",
                    "optimize_params", "_run_optuna"}:
            denied.append(name)
            raise RuntimeError("Carry preparation cannot execute accounts or optimizer")
    sys.setprofile(guard)
    try: return action()
    finally:
        sys.setprofile(previous)
        if denied: raise ValueError("Carry preparation execution boundary violated: " + repr(denied))


def execute(context, name):
    from .native_work167_public_surface import identity
    from .lineage167_public_capture import retain_invocations
    from .lineage167_public_worker import persist_capture
    from .joint166_archive_v2 import write_output, read_output, Limits
    from .wfo163_study_archive import StudyEvidenceArchive
    from .wfo163_study_reporting import retain, retain_account, values
    from .wfo163_carry_fill_oracle import audit_actual_carry
    from quantbt.optimization.financial_work_capture import NativeWorkBinding, _FinancialInvocation
    from quantbt.optimization.work_capture import capture_actual_work
    from quantbt.optimization.work_lineage import task_scope
    from quantbt.wfo_execution import execute_window
    spec = specification(name)
    _, _, candidate, origin = identity(context)
    out = context.lane / "cases" / name
    out.mkdir(parents=True, exist_ok=False)
    q.save(out / "intent.json", intent_metadata(spec, q.digest(context.lane / "seal.json"), origin))
    frame, facts, prepared = load_inputs(context)
    endpoint, window = payload(frame, facts, name)
    config = replace(endpoint.config.wfo_execution_config, report_level=spec["retention"])
    projection = request_projection(window.prepare(spec["retention"]).request)
    if projection != prepared["requests"][name]:
        raise ValueError("prepared pilot request/source identity differs before account")
    q.save(out / "request-projection.json", projection)
    source = json.loads((context.lane / "seal.json").read_bytes())
    binding = NativeWorkBinding(origin["extension"], origin["extension_sha256"], q.digest(context.native_pins),
        q.digest(context.lane / "commands/surface/receipt.json"))
    requests, published, capture = {}, [], None
    archive = StudyEvidenceArchive(out / "request", maximum_bytes=16 * 1024**2, codec="gzip")
    def publish(path, result, *, exception=None):
        manifest = write_output(path, result,
            binding=dict(case=name, wheel_sha256=candidate["wheel_sha256"], **result.metadata),
            provenance=dict(kind="actual_native", fidelity="REAL_PRICES_AND_RATES_MODELED_EXECUTION"), exception=exception,
            limits=Limits(max_raw_bytes=128 * 1024**2, max_encoded_bytes=128 * 1024**2))
        q.save(path.with_name(path.name + "-reference.json"), manifest)
        packet = read_output(path, manifest_sha256=manifest["manifest_sha256"])
        if exception is None and (not packet.manifest["complete_output"] or packet.result.capture_errors):
            raise ValueError("complete original Carry packet required before financial assertions")
        published.append(dict(manifest_sha256=manifest["manifest_sha256"], path=str(path.relative_to(context.root))))
        return published[-1]
    def retain_request(row, request):
        retain(archive, "original-request", request)
        q.save(out / "request-manifest.json", archive.manifest())
        if request_projection(request) != projection:
            raise ValueError("actual native-dispatch request differs from prepared contract")
    observations = dict(submitted=0, execution_calls=0)
    original_call = _FinancialInvocation.call
    def observed(self, kind, delegate, *args):
        if kind in {"batch", "construct", "advance", "submit", "fail_callback", "result"}:
            observations["execution_calls"] += 1
        if kind == "submit": observations["submitted"] += len(args[0])
        return original_call(self, kind, delegate, *args)
    def no_optimizer(frame, event, arg):
        if event == "call" and frame.f_globals.get("__name__", "").startswith("quantbt.") \
                and frame.f_code.co_name in {"optimize_params", "_run_optuna"}:
            raise RuntimeError("fixed Carry pilot cannot open optimizer")
    original = None
    started = time.monotonic()
    _FinancialInvocation.call = observed
    sys.setprofile(no_optimizer)
    try:
        with retain_invocations(out, maximum=1, request_by_span=requests, publish=publish,
                retain_request=retain_request) as custody, capture_actual_work(
                run_id="current-carry-" + name, producer_revision=source["python_producer_revision"],
                native_work_binding=binding, lineage=True, maximum_records=100) as capture:
            labels = (("generation_contract", "prebuilt_financial_window_no_strategy_dispatch_v1"),
                ("pilot_case", name), ("retention", spec["retention"]))
            with task_scope("selected_replay", labels=labels):
                result = execute_window(config, frame, window, symbols=["ETHUSDT"])
        execution_seconds = time.monotonic() - started
        # Capture all original result fields before checking accounting/metrics.
        retain_account(archive, "original-result", result)
        q.save(out / "result-manifest.json", archive.manifest())
        persist_capture(capture, out, None)
        ledger = capture.financial_work_ledger_snapshot().metadata()
        q.save(out / "ledger.json", ledger)
        if not ledger["coverage_complete"] or not ledger["counters_available"]:
            raise ValueError("current Carry actual-work population incomplete: " + repr(ledger["reasons"]))
        if ledger["native_invocations"] != 1 or ledger["generation_dispatches"] != 0:
            raise ValueError("prebuilt fixed pilot must be exactly one account, no invented generation")
        for counter, expected in (("commands", observations["submitted"]),
                ("native_boundary_calls", observations["execution_calls"]),
                ("fills", result.score.original_fill_count)):
            if (ledger["counters"][counter]["status"], ledger["counters"][counter]["value"]) != ("MEASURED", expected):
                raise ValueError("independent same-pass original counter mismatch: " + counter)
        task = capture.lineage_snapshot().logical_tasks[0]
        span = next(s for s in capture.snapshot().records if s.id == task.financial_span_id)
        labels = dict(span.labels)
        if (labels["opening_at_ns"], labels["closing_at_ns"]) != (
                projection["opening_at_ns"], projection["closing_at_ns"]):
            raise ValueError("current actual policy clocks differ from source span")
        score = result.score
        if score.sample_count != projection["daily_endpoints"] or not score.valid.all():
            raise ValueError("complete valid native daily NAV checkpoints required")
        oracle = (audit_actual_carry(result, requests[task.financial_span_id], facts)
            if spec["retention"] == "audit" else dict(status="SCORE_AUDIT_PAIR_PENDING"))
        summary = dict(status="PASS_FIXED_CURRENT_CARRY_CONTROL", **spec,
            execution_capture_seconds=execution_seconds, request=projection, actual_work=ledger["counters"],
            native_invocations=1, full_study_qualified=False, source_clock_qualified=True,
            measurement_status=score.status.value, measurement_reason=score.reason,
            raw_sharpe=score.raw_sharpe, terminal_nav=result.nav, daily_samples=score.sample_count,
            native_packet=published, oracle=oracle,
            score_values=values({key: getattr(score, key) for key in (
                "end_times_ns", "nav", "unit_nav", "returns", "valid", "opening_nav", "original_fill_count")}),
            native_economics=values({key: getattr(result.native, key) for key in (
                "nav", "balance_keys", "balance_counts", "position_keys", "position_lots", "position_basis",
                "position_realized_counts")}),
            finance_before_checks_preserved=True, original_wfo_methodology_unchanged=True)
        retain(archive, "qualified-summary", summary)
        q.save(out / "archive.json", archive.manifest())
        # Public summary is small; complete daily arrays stay in the lossless archive.
        q.save(out / "result.json", {key: value for key, value in summary.items()
            if key not in {"score_values", "native_economics"}})
        if (out / "result.json").stat().st_size > 256 * 1024 or (out / "ledger.json").stat().st_size > 256 * 1024:
            raise ValueError("complete pilot financial JSON cap exceeded; retained, not truncated")
        return summary
    except BaseException as error:
        original = error
        from quantbt.optimization.work_capture import _safe_note
        failure_trace = traceback.format_exc()
        try:
            partial_custody = retain_failure_native(error, out, publish, bool(published))
        except BaseException as auxiliary:
            partial_custody = dict(status="FAIL_RETAINED_PARTIAL_CUSTODY", error_type=type(auxiliary).__name__)
            _safe_note(error, "Carry pilot partial custody failed: " + type(auxiliary).__name__)
        try:
            q.save(out / "failure.json", dict(status="FAIL_RETAINED_NO_AUTOMATIC_RETRY", partial_custody=partial_custody,
                error_type=type(error).__module__ + "." + type(error).__qualname__,
                traceback=failure_trace, seconds=time.monotonic() - started, archive=archive.manifest()))
        except BaseException as auxiliary:
            _safe_note(error, "Carry pilot failure receipt failed: " + type(auxiliary).__name__)
        raise
    finally:
        sys.setprofile(None)
        _FinancialInvocation.call = original_call
        if capture is not None and original is not None: persist_capture(capture, out, original)


def reconcile(context):
    from .wfo163_study_archive import StudyEvidenceArchive
    from .wfo163_observation_compare import snapshot
    rows = {}
    for name in CASES:
        folder = context.lane / "cases" / name
        public = json.loads((folder / "result.json").read_bytes())
        if public["status"] != "PASS_FIXED_CURRENT_CARRY_CONTROL":
            raise ValueError("all eight qualified fixed controls required")
        archive = StudyEvidenceArchive.from_manifest(folder / "request", manifest_path=folder / "archive.json",
            manifest_sha256=q.digest(folder / "archive.json"), maximum_bytes=16 * 1024**2,
            maximum_raw_bytes=32 * 1024**2, maximum_packed_bytes=16 * 1024**2,
            maximum_total_raw_bytes=64 * 1024**2)
        chunk = archive.read("qualified-summary")
        rows[name] = chunk.to_records()[0]["payload"]
    for kind in ("low", "mid", "high"):
        score, audit = rows[kind + "-score"], rows[kind + "-audit"]
        if (snapshot(score["score_values"]) != snapshot(audit["score_values"])
                or snapshot(score["native_economics"]) != snapshot(audit["native_economics"])):
            raise ValueError("same-control score/audit original economics differ")
    result = dict(status="PASS_EIGHT_FIXED_CURRENT_CARRY_CONTROLS_NOT_FULL_STUDY", financial_invocations=8,
        optimizer_proposals=0, score_audit_pairs=3, daily_samples={k: v["daily_samples"] for k, v in rows.items()},
        source_clock_qualified=True, full_study_qualified=False,
        estimates="CURRENT_CASE_TIMES_AND_STORAGE_ONLY_NO_WHOLE_QUEUE_ADMISSION")
    q.save(context.lane / "reconciliation.json", result)
    return 0


def worker(context, name):
    if name == "pure":
        from .lineage167_source import worker as source_worker
        return source_worker(context, "pure")
    if name == "stage":
        from .dust164_candidate import stage
        stage(context.native_receipt, receipt_path=context.candidate, target=context.roots[2],
            wheel_directory=context.wheels, require_output_seal=True, python=context.python,
            scope="CURRENT_CARRY_FIXED_PILOT_NOT_INSTALLED_CORE")
        return 0
    if name == "surface":
        from .lineage167_public_worker import surface
        return surface(context)
    if name == "prepare":
        from .carry167_pilot_inputs import prepare
        _zero_account(lambda: prepare(context))
        print("Q121_CARRY_INPUT_PROOF " + json.dumps(dict(
            prepared_sha256=q.digest(context.lane / "prepared.json"),
            roundtrip_sha256=q.digest(context.lane / "input-roundtrip.json")), sort_keys=True), flush=True)
        return 0
    if name == "reconcile": return reconcile(context)
    if name.startswith("control-"):
        execute(context, name.removeprefix("control-"))
        return 0
    raise ValueError("registered Carry pilot worker required")
