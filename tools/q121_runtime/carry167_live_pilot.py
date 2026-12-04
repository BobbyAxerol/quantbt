"""One prospective live writer control; no optimizer, build or automatic retry."""
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

from . import qualify as q
from .carry167_live_capture_lane import TESTS as SOURCE_TESTS
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .final166_visual_lane import verify
from .lineage167_public_lane import Context as Base

ROOT = Path(__file__).resolve().parents[2]
OLD = ROOT / ".maturin/q121-16-7/attempt-001/carry-current-fixed-01"
PARAMS = dict(funding_lookback=33, entry_bps=1.1)
ORDER = ("pure", "architecture", "stage", "surface", "prepare", "control-center-audit")
GRANTS = {"control-center-audit": 1}
TESTS = (*SOURCE_TESTS, "tests/q12116/test_carry167_live_pilot.py")
ADMISSION = "docs/upgrades/q121-16/CARRY_LIVE_PILOT_ADMISSION.md"
WHEEL = "e18239bc0f8637ba60c0805f7254e8cc9b73f4c94570ca2149a44807e4145903"
DEADLINE = datetime(2026, 11, 15, 14, 16, 35, tzinfo=timezone.utc).timestamp()


class Context(Base):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/carry-live-writer-pilot-01"
    @property
    def order(self): return ORDER
    @property
    def tests(self): return TESTS
    def command(self, name):
        if name not in ORDER: raise ValueError("registered single live pilot command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_live_pilot", "worker", name]
    def rss_limit(self, name): return (512 if name in {"pure", "architecture"} else 2048) * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines() if row.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    forecast = max(0, 512 * 1024**2 - scratch) + max(0, 128 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > 512 * 1024**2 or retained > 128 * 1024**2):
        raise ValueError("CARRY_LIVE_WRITER_PILOT_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def allowance(context, name, sealed, debit):
    remaining = min(1200 - debit - 30, sealed["deadline"] - time.time() - 30)
    if name in {"pure", "architecture", "prepare"}:
        used = sum(json.loads(p.read_bytes())["wall_seconds"] for n in ("pure", "architecture", "prepare")
            for p in (context.lane / "commands" / n).glob("receipt.json"))
        remaining = min(remaining, 600 - used)
    if name in GRANTS and remaining < 180: raise ValueError("whole original pilot and exit budget required")
    if remaining < 5: raise ValueError("live pilot command budget exhausted")
    return min(180, remaining)


def check_projection(value):
    if (value["daily_endpoints"] != 730 or value["retention"] != "audit"
            or value["opening_at_ns"] != 1577923200000000000
            or value["closing_at_ns"] != 1640995200000000000):
        raise ValueError("unchanged early730D/audit economic clocks required")


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired one-account pilot lane and finished writers required")
    paths = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", "examples", *TESTS, ADMISSION, "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins = {n: q.digest(ROOT / n) for n in paths if n and (ROOT / n).is_file()}
    for folder in (OLD / "inputs", OLD / "commands/prepare", context.native_receipt.parent, context.wheels):
        for path in folder.rglob("*"):
            if path.is_symlink(): raise ValueError("original input/artifact link refused")
            if path.is_file(): pins[str(path.relative_to(ROOT))] = q.digest(path)
    for path in (OLD / "prepared.json", OLD / "input-roundtrip.json", context.native_pins):
        pins[str(path.relative_to(ROOT))] = q.digest(path)
    pins[str(Path(context.python).resolve())] = q.digest(Path(context.python).resolve())
    build = json.loads(context.native_receipt.read_bytes())
    wheels = list(context.wheels.glob("*.whl"))
    if (build["status"] != "PASS" or not build["source_unchanged"] or len(wheels) != 1
            or q.digest(wheels[0]) != WHEEL or q.digest(context.native_receipt.with_name("command.log")) != build["log_sha256"]
            or q.digest(context.native_pins) != build["rust_pins_sha256"]
            or build["output_wheels"] != {str(wheels[0].relative_to(ROOT)): WHEEL}
            or any(q.digest(ROOT / n) != sha for n, sha in json.loads(context.native_pins.read_bytes()).items())):
        raise ValueError("exact current-source native build and retained wheel required")
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    revision = hashlib.sha256(json.dumps({n: sha for n, sha in pins.items() if n.startswith("src/")},
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.live_writer_pilot.v1", pins=pins,
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T13:31:35Z", all_writers_done=True, resources=before,
        python_producer_revision=revision, financial_attempt_grants=GRANTS, previous_actual_native_invocations=0,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        params=PARAMS, financial_attempt_slots=1, optimizer_proposals=0, builds=0,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        limits=dict(command_seconds=1200, source_seconds=600, per_command_seconds=180,
            rss_bytes=2 * 1024**3, retained_bytes=128 * 1024**2, scratch_bytes=512 * 1024**2)))
    return dict(status="SEALED_ONE_NEW_LIVE_WRITER_PILOT", pins=len(pins), resources=before)


def verify_prepared_inputs():
    receipt = json.loads((OLD / "commands/prepare/receipt.json").read_bytes())
    log = OLD / "commands/prepare/command.log"
    marker = "Q121_CARRY_INPUT_PROOF "
    rows = [json.loads(line[len(marker):]) for line in log.read_text().splitlines() if line.startswith(marker)]
    if (receipt["status"] != "PASS" or not receipt["source_unchanged"] or q.digest(log) != receipt["log_sha256"]
            or rows != [dict(prepared_sha256=q.digest(OLD / "prepared.json"), roundtrip_sha256=q.digest(OLD / "input-roundtrip.json"))]):
        raise ValueError("original complete Carry input roundtrip receipt differs")


def inputs():
    from .carry167_pilot_inputs import load_inputs, payload
    verify_prepared_inputs()
    frame, facts, previous = load_inputs(SimpleNamespace(lane=OLD))
    endpoint, window = payload(frame, facts, "mid-audit")
    return frame, facts, endpoint, replace(window, params=PARAMS)


def prepare(context):
    from .carry167_pilot_worker import _zero_account
    from .carry167_pilot_inputs import request_projection
    from quantbt.contracts._shared import canonical_json
    def action():
        started = time.monotonic()
        frame, facts, endpoint, window = inputs()
        execution = window.prepare("audit")
        projection = request_projection(execution.request)
        check_projection(projection)
        raw = canonical_json(execution.request).encode()
        q.save(context.lane / "prepared.json", dict(status="PREPARED_ZERO_ACCOUNTS", params=PARAMS,
            projection=projection, request_raw_sha256=hashlib.sha256(raw).hexdigest(), request_raw_bytes=len(raw),
            source_identity=facts.source_identity, rows=len(frame), seconds=time.monotonic() - started))
    _zero_account(action)
    return 0


def execute(context):
    from .native_work167_public_surface import identity
    from .carry167_study_archive import StudyArchive, Limits, iter_records
    from .carry167_study_capture import record_study
    from .lineage167_public_worker import persist_capture
    from .wfo163_carry_fill_oracle import audit_actual_carry
    from .carry167_pilot_inputs import request_projection
    from quantbt.optimization.work_capture import capture_actual_work
    from quantbt.optimization.financial_work_capture import NativeWorkBinding
    from quantbt.optimization.work_lineage import task_scope
    from quantbt.core.research_audit import ColumnarResearchTableV1
    from quantbt.contracts._shared import canonical_json
    from quantbt.wfo_execution import execute_window
    _, _, artifact, origin = identity(context)
    sealed, prepared = verify(context), json.loads((context.lane / "prepared.json").read_bytes())
    out = context.lane / "cases/center-audit"
    out.mkdir(parents=True, exist_ok=False)
    q.save(out / "intent.json", dict(params=PARAMS, native_slots=1, optimizer_proposals=0,
        request_preparation_sha256=q.digest(context.lane / "prepared.json"), origin=origin,
        scope="NEW_FIXED_WRITER_CONTROL_NOT_OPTIMIZER_OR_ECONOMIC_SUPERIORITY"))
    started = time.monotonic()
    frame, facts, endpoint, window = inputs()
    execution = window.prepare("audit")
    projection = request_projection(execution.request)
    check_projection(projection)
    if (prepared["projection"] != projection or prepared["params"] != PARAMS
            or prepared["request_raw_sha256"] != hashlib.sha256(canonical_json(execution.request).encode()).hexdigest()):
        raise ValueError("frozen original request differs before finance")
    setup_seconds = time.monotonic() - started
    writer = StudyArchive(out / "archive", binding=dict(params=PARAMS, source_seal=q.digest(context.lane / "seal.json")),
        limits=Limits(max_bytes=128 * 1024**2, max_accounts=1, max_records=4096))
    binding = NativeWorkBinding(origin["extension"], origin["extension_sha256"], q.digest(context.native_pins),
        q.digest(context.lane / "commands/surface/receipt.json"))
    capture, recorder, original = None, None, None
    try:
        started = time.monotonic()
        with capture_actual_work(run_id="live-writer-center33-11", producer_revision=sealed["python_producer_revision"],
                native_work_binding=binding, lineage=True, maximum_records=100) as capture, record_study(writer,
                run_binding=dict(params=PARAMS, source_seal=q.digest(context.lane / "seal.json"),
                    wheel_sha256=artifact["wheel_sha256"]), maximum_windows=1, maximum_proposals=1) as recorder:
            with task_scope("selected_replay", labels=(("generation_contract", "prebuilt_financial_window_no_strategy_dispatch_v1"),
                    ("pilot_case", "center-audit"), ("retention", "audit"))):
                result = execute_window(replace(endpoint.config.wfo_execution_config, report_level="audit"),
                    frame, window, symbols=["ETHUSDT"])
        execution_seconds = time.monotonic() - started
        persist_capture(capture, out, None)
        ledger = capture.financial_work_ledger_snapshot().metadata()
        q.save(out / "ledger.json", ledger)
        chunk = ColumnarResearchTableV1.from_records(table_name="actual_work", chunk_id="actual_work:closed", records=[ledger])
        writer.append_chunk(chunk)
        roster = {**recorder.chunks, chunk.chunk_id: dict(table=chunk.table_name, rows=chunk.row_count)}
        manifest = writer.finalize(expected_chunks=roster)
        q.save(out / "archive-reference.json", manifest)
        source_rows = {}
        actual_request_sha = None
        supplements = 0
        for row in iter_records(writer.root, manifest_sha256=manifest["manifest_sha256"], limits=writer.limits):
            if row["kind"] == "request": actual_request_sha = row["payload"]["object"]["sha256"]
            elif row["kind"] == "supplement": supplements += 1
            elif row["kind"] == "table_chunk":
                from .wfo163_study_archive import restore_chunk
                record = restore_chunk(row["decoded"])
                source_rows.setdefault(record.table_name, []).extend(record.to_records())
        started = time.monotonic()
        oracle = audit_actual_carry(result, execution.request, facts)
        oracle_seconds = time.monotonic() - started
        q.save(out / "oracle.json", oracle)
        if (not ledger["coverage_complete"] or not ledger["counters_available"] or ledger["native_invocations"] != 1
                or recorder.proposal_count != 0 or recorder.windows != 1 or supplements != 1
                or actual_request_sha != prepared["request_raw_sha256"] or result.score.sample_count != 730
                or not result.score.valid.all() or len(source_rows.get("window_complete", ())) != 1):
            raise ValueError("complete actual source/request/native/score/work census differs")
        summary = dict(status="PASS_ONE_NEW_LIVE_WRITER_CONTROL", params=PARAMS, projection=projection,
            setup_seconds=setup_seconds, execution_plus_capture_seconds=execution_seconds, oracle_seconds=oracle_seconds,
            native_invocations=1, optimizer_proposals=0, source_clock_qualified=True,
            measurement_status=result.score.status.value, measurement_reason=result.score.reason,
            raw_sharpe=result.score.raw_sharpe, terminal_nav=result.nav, original_fill_count=result.score.original_fill_count,
            actual_work=ledger["counters"], phases=source_rows["window_complete"][0],
            request_custody=source_rows["native_dispatch"][0], native_capture=source_rows["native_retained"][0],
            oracle=oracle, archive=manifest, whole_study_qualified=False,
            timing_scope="SINGLE_INSTRUMENTED_ENGINEERING_CONTROL_NOT_SPEEDUP_OR_WHOLE_STUDY_ETA")
        q.save(out / "result.json", summary)
        if (out / "result.json").stat().st_size > 256 * 1024: raise ValueError("financial summary cap exceeded; retained")
        return 0
    except BaseException as error:
        original = error
        if capture is not None: persist_capture(capture, out, error)
        try:
            q.save(out / "failure.json", dict(status="FAIL_RETAINED_NO_RETRY", error_type=type(error).__module__ + "." + type(error).__qualname__,
                native_dispatches="ACTUAL_WORK_SNAPSHOT_AUTHORITY_NOT_INTENT_COUNT", archive_closed=writer.closed))
        except BaseException as auxiliary:
            from quantbt.optimization.work_capture import _safe_note
            _safe_note(error, "live pilot failure receipt: " + type(auxiliary).__name__)
        raise


def worker(context, name):
    verify(context)
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name not in ORDER or name == "architecture" or owner != dict(pid=os.getppid(),
            phase="Q121-16.7-public-lineage", command=context.command(name))
            or not (context.lane / "commands" / name / "entry.json").is_file() or time.time() >= DEADLINE):
        raise ValueError("live pilot entry/owner/clock required")
    if name == "pure":
        from .joint166_full_inputs import isolated_packages
        from .carry167_live_capture_lane import CaptureSourceBoundary
        from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
        isolated_packages(ROOT)
        native, execution = NoNative(), CaptureSourceBoundary()
        sys.meta_path[:0] = [native, execution]
        try:
            import numpy
            sys.addaudithook(no_runtime_io)
            from .packet_native.worker import pure
            return pure(context)
        finally:
            execution.verify_loaded()
            q.save(context.lane / "commands/pure/boundary.json", dict(native=native.denied, execution=execution.denied, io=IO_DENIALS))
            if native.denied or execution.denied or IO_DENIALS: raise ValueError("pilot pure execution boundary violated")
    if name == "stage":
        from .dust164_candidate import stage
        stage(context.native_receipt, receipt_path=context.candidate, target=context.roots[2], wheel_directory=context.wheels,
            require_output_seal=True, python=context.python, scope="ONE_CURRENT_LIVE_WRITER_CONTROL_NOT_INSTALLED_CORE")
        return 0
    if name == "surface":
        from .lineage167_public_worker import surface
        return surface(context)
    if name == "prepare": return prepare(context)
    if name == "control-center-audit": return execute(context)
    raise ValueError("registered pilot worker required")


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker": raise SystemExit(worker(context, sys.argv[2]))
    elif name == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=verify, resource_state=resources, debit=spent)
    else:
        from . import lineage167_public_run as run
        from .domains166_signal import run_guarded
        run.GRANTS, run.ORDER, run.lanes, run.resources, run.spent, run.verify, run.allowance = (
            GRANTS, ORDER, lambda c: (c.lane,), resources, spent, verify, allowance)
        value = run_guarded(lambda: run.run(context, name))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
