"""Exactly one original financial execution per prospective engineering role."""
from dataclasses import replace
import hashlib
import json
import time

from . import qualify as q
from . import carry167_roles as roles
from .carry167_pilot_inputs import request_projection
from .carry167_transcode import footprint


def prepare(context):
    from .carry167_pilot_worker import _zero_account
    from quantbt.contracts._shared import canonical_json
    def action():
        started, prepared = time.monotonic(), {}
        for name in roles.CASES:
            frame, facts, endpoint, window = roles.inputs(name)
            spec = roles.specification(name)
            request = window.prepare(spec["retention"]).request
            projection = request_projection(request)
            roles.check_projection(name, projection)
            raw = canonical_json(request).encode()
            prepared[name] = dict(params=spec["params"], projection=projection,
                request_raw_sha256=hashlib.sha256(raw).hexdigest(), request_raw_bytes=len(raw),
                source_identity=facts.source_identity, rows=len(frame))
        q.save(context.lane / "prepared.json", dict(status="PREPARED_FOUR_ROLES_ZERO_ACCOUNTS",
            cases=prepared, seconds=time.monotonic() - started, financial_invocations=0))
    _zero_account(action)
    return 0


def execute(context, name):
    from .final166_visual_lane import verify
    from .native_work167_public_surface import identity
    from .carry167_coordinator_bindings import writer_factory
    from .carry167_study_archive import Limits, iter_records, restore_chunk
    from .carry167_score_supplement import encode
    from .carry167_study_capture import record_study
    from .lineage167_public_worker import persist_capture
    from .wfo163_carry_fill_oracle import audit_actual_carry
    from quantbt.optimization.work_capture import capture_actual_work
    from quantbt.optimization.financial_work_capture import NativeWorkBinding
    from quantbt.optimization.work_lineage import task_scope
    from quantbt.core.research_audit import ColumnarResearchTableV1
    from quantbt.contracts._shared import canonical_json
    from quantbt.wfo_execution import execute_window
    spec = roles.specification(name)
    _, _, artifact, origin = identity(context)
    sealed = verify(context)
    prepared = json.loads((context.lane / "prepared.json").read_bytes())["cases"][name]
    out = context.lane / "cases" / name
    out.mkdir(parents=True, exist_ok=False)
    q.save(out / "intent.json", dict(**spec, origin=origin, native_slots=1,
        request_preparation_sha256=q.digest(context.lane / "prepared.json"),
        scope="FIXED_ROLE_COST_CUSTODY_NOT_OPTIMIZER_OR_ECONOMIC_SUPERIORITY"))
    started = time.monotonic()
    frame, facts, endpoint, window = roles.inputs(name)
    execution = window.prepare(spec["retention"])
    projection = request_projection(execution.request)
    roles.check_projection(name, projection)
    if (prepared["projection"] != projection or prepared["params"] != spec["params"]
            or prepared["request_raw_sha256"] != hashlib.sha256(canonical_json(execution.request).encode()).hexdigest()):
        raise ValueError("frozen original role request differs before finance")
    setup_seconds = time.monotonic() - started
    writer = writer_factory("native_refs_v1")(out / "archive", binding=dict(case=name, params=spec["params"],
        source_seal=q.digest(context.lane / "seal.json")),
        limits=Limits(max_bytes=64 * 1024**2, max_accounts=1, max_records=4096))
    binding = NativeWorkBinding(origin["extension"], origin["extension_sha256"], q.digest(context.native_pins),
        q.digest(context.lane / "commands/surface/receipt.json"))
    capture = None
    try:
        started = time.monotonic()
        with capture_actual_work(run_id="reference-role-" + name, producer_revision=sealed["python_producer_revision"],
                native_work_binding=binding, lineage=True, maximum_records=100) as capture, record_study(writer,
                run_binding=dict(case=name, params=spec["params"], source_seal=q.digest(context.lane / "seal.json"),
                    wheel_sha256=artifact["wheel_sha256"]), maximum_windows=1, maximum_proposals=1,
                    expected_request_sha256=prepared["request_raw_sha256"]) as recorder:
            with task_scope("selected_replay", labels=(("generation_contract", "prebuilt_financial_window_no_strategy_dispatch_v1"),
                    ("pilot_case", name), ("retention", spec["retention"]))):
                result = execute_window(replace(endpoint.config.wfo_execution_config, report_level=spec["retention"]),
                    frame, window, symbols=["ETHUSDT"])
        execution_seconds = time.monotonic() - started
        persist_capture(capture, out, None)
        ledger = capture.financial_work_ledger_snapshot().metadata()
        q.save(out / "ledger.json", ledger)
        chunk = ColumnarResearchTableV1.from_records(table_name="actual_work", chunk_id="actual_work:closed", records=[ledger])
        writer.append_chunk(chunk)
        manifest = writer.finalize(expected_chunks={**recorder.chunks, chunk.chunk_id: dict(table=chunk.table_name, rows=chunk.row_count)})
        q.save(out / "archive-reference.json", manifest)
        started, source_rows, native_ref, supplements, actual_request_sha = time.monotonic(), {}, None, 0, None
        for row in iter_records(writer.root, manifest_sha256=manifest["manifest_sha256"], limits=writer.limits):
            if row["kind"] == "request": actual_request_sha = row["payload"]["object"]["sha256"]
            elif row["kind"] == "supplement": supplements += 1
            elif row["kind"] == "native_packet": native_ref = row["payload"]
            elif row["kind"] == "table_chunk":
                table = restore_chunk(row["decoded"])
                source_rows.setdefault(table.table_name, []).extend(table.to_records())
        readback_seconds = time.monotonic() - started
        # Full request/native/score/work is durable before independent checks.
        if (not ledger["coverage_complete"] or not ledger["counters_available"] or ledger["native_invocations"] != 1
                or recorder.proposal_count != 0 or recorder.windows != 1 or supplements != 1 or native_ref is None
                or actual_request_sha != prepared["request_raw_sha256"]
                or result.score.sample_count != projection["daily_endpoints"] or not result.score.valid.all()
                or len(source_rows.get("window_complete", ())) != 1):
            raise ValueError("complete actual role source/request/native/score/work census differs")
        roles.validate_score(result.score, projection)
        started = time.monotonic()
        oracle = audit_actual_carry(result, execution.request, facts) if spec["retention"] == "audit" else dict(
            status="NO_NEW_PER_FILL_ORACLE_SCORE_ROLE", authority="QUALIFIED_CURRENT_ENGINE_SEPARATE_AUDIT_PAIR")
        oracle_seconds = time.monotonic() - started
        q.save(out / "oracle.json", oracle)
        if spec["retention"] == "audit" and oracle.get("status") != "PASS_BOUNDED_ACTUAL_FILL_ORACLE":
            raise ValueError("independent late actual-fill accounting oracle did not pass")
        summary = dict(status="PASS_CURRENT_REFERENCE_ROLE_CONTROL", **spec, projection=projection,
            setup_seconds=setup_seconds, execution_plus_capture_seconds=execution_seconds,
            full_archive_readback_seconds=readback_seconds, oracle_seconds=oracle_seconds,
            native_invocations=1, measurement_status=result.score.status.value, measurement_reason=result.score.reason,
            raw_sharpe=result.score.raw_sharpe, terminal_nav=result.nav, original_fill_count=result.score.original_fill_count,
            parity_sha256=hashlib.sha256(encode(roles.parity_payload(result))).hexdigest(),
            independent_fill_oracle_passed=spec["retention"] == "audit", oracle=oracle,
            actual_work=ledger["counters"], phases=source_rows["window_complete"][0],
            request_custody=source_rows["native_dispatch"][0], native_capture=source_rows["native_retained"][0],
            archive=manifest, archive_storage=footprint(writer.root), native_storage=footprint(native_ref["path"]),
            full_study_admitted=False, public_speedup_qualified=False,
            timing_scope="SINGLE_INSTRUMENTED_ROLE_NOT_NATIVE_ONLY_MATCHED_SPEEDUP_OR_STUDY_ETA")
        candidate = out / "result.unqualified.json"
        q.save(candidate, summary)
        if candidate.stat().st_size > 256 * 1024: raise ValueError("role financial summary cap exceeded; retained")
        import os
        os.link(candidate, out / "result.json", follow_symlinks=False)
        return 0
    except BaseException as error:
        if capture is not None: persist_capture(capture, out, error)
        try:
            q.save(out / "failure.json", dict(status="FAIL_RETAINED_NO_RETRY", error_type=type(error).__module__ + "." + type(error).__qualname__,
                native_dispatches="ACTUAL_WORK_SNAPSHOT_AUTHORITY_NOT_INTENT_COUNT", archive_closed=writer.closed))
        except BaseException as auxiliary:
            from quantbt.optimization.work_capture import _safe_note
            _safe_note(error, "role failure custody: " + type(auxiliary).__name__)
        raise
