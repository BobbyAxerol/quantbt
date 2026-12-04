"""Source and cold original-evidence qualification; no financial execution."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_native.context import Context as Base
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .final166_visual_lane import verify
from .carry167_transcode_lane import CASES, SOURCE
from .carry167_packed_source import TESTS as OLD_TESTS

ROOT = Path(__file__).resolve().parents[2]
ORDER = ("pure", "architecture", "cold-writer")
TESTS = (*OLD_TESTS, "tests/q12116/test_carry167_score_supplement.py", "tests/q12116/test_carry167_study_archive.py")
ADMISSION = "docs/upgrades/q121-16/CARRY_STUDY_WRITER_ADMISSION.md"
INDEX = "docs/upgrades/q121-16/carry_retained_transcode_result.json"
DEADLINE = datetime(2026, 11, 15, 13, 26, 12, tzinfo=timezone.utc).timestamp()
PACKED = ROOT / ".maturin/q121-16-7/attempt-001/carry-retained-transcode-01"


class Context(Base):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/carry-study-writer-source-01"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered study writer gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_study_writer_lane", "worker", name]
    def rss_limit(self, name): return (1024 if name == "cold-writer" else 512) * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines() if row.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    forecast = max(0, 64 * 1024**2 - scratch) + max(0, 32 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > 64 * 1024**2 or retained > 32 * 1024**2):
        raise ValueError("CARRY_STUDY_WRITER_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def input_pins():
    names = (INDEX, "docs/upgrades/q121-16/carry_current_pilot_result.json")
    pins = {}
    for name in names:
        raw = subprocess.check_output(["git", "show", "HEAD:" + name], cwd=ROOT)
        if q.digest(ROOT / name) != hashlib.sha256(raw).hexdigest():
            raise ValueError("committed original source index required")
        pins[name] = q.digest(ROOT / name)
    for name in CASES:
        for root in (SOURCE / "cases" / name / "request", SOURCE / "cases" / name / "accounts/001",
                PACKED / "cases" / name / "packet"):
            for path in root.rglob("*"):
                if path.is_symlink(): raise ValueError("no linked retained input")
                if path.is_file(): pins[str(path.relative_to(ROOT))] = q.digest(path)
        for path in (SOURCE / "cases" / name / "archive.json", SOURCE / "cases" / name / "result.json"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    return pins


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired study writer lane required")
    pins = input_pins()
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TESTS, ADMISSION, "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins.update({n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()})
    if not all(n in pins for n in TESTS): raise ValueError("complete source/test roster required")
    pins[str(Path(context.python).resolve())] = q.digest(Path(context.python).resolve())
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.study_writer_lane.v1", pins=pins,
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T12:26:12Z", all_writers_done=True, resources=before,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        limits=dict(command_seconds=600, per_command_seconds=180, source_rss_bytes=512 * 1024**2,
            consumer_rss_bytes=1024**3, scratch_bytes=64 * 1024**2, retained_bytes=32 * 1024**2),
        native_accounts=0, optimizer_proposals=0, builds=0, whole_study_qualified=False))
    return dict(status="SEALED_CARRY_STUDY_WRITER_SOURCE", pins=len(pins), resources=before)


def consume(context):
    from quantbt.core.research_audit import ColumnarResearchTableV1
    from . import carry167_score_supplement as codec
    from .carry167_study_archive import StudyArchive, Limits, iter_records
    from .wfo163_study_archive import StudyEvidenceArchive
    from .carry167_transcode import footprint
    sealed = verify(context)
    index = json.loads((ROOT / INDEX).read_bytes())
    writer = StudyArchive(context.lane / "study", binding=dict(source_index_sha256=q.digest(ROOT / INDEX),
        scope="RETAINED_ORIGINAL_EIGHT_ACCOUNTS_NO_NEW_FINANCE"), limits=Limits())
    cases, expected = {}, {}
    for name in CASES:
        started = time.monotonic()
        folder = SOURCE / "cases" / name
        public = json.loads((folder / "result.json").read_bytes())
        old = StudyEvidenceArchive.from_manifest(folder / "request", manifest_path=folder / "archive.json",
            manifest_sha256=sealed["pins"][str((folder / "archive.json").relative_to(ROOT))],
            maximum_bytes=16 * 1024**2, maximum_raw_bytes=96 * 1024**2,
            maximum_packed_bytes=16 * 1024**2, maximum_total_raw_bytes=192 * 1024**2)
        request_raw = old._read_bytes("original-request")
        request = writer.register_request(request_raw, request_identity=public["request"]["request_contract"])
        number = writer.begin_account(request=request, binding=dict(case=name, params=public["params"],
            retention=public["retention"], source_request=public["request"], actual_work=public["actual_work"],
            source_scope="ORIGINAL_ACCOUNT_NOT_NEW_NATIVE_START"),
            native_binding=dict(case=name, purpose="COLD_RETAINED_PACKET_NOT_NEW_ACCOUNT"))
        reference = index["cases"][name]
        writer.attach_native(number, PACKED / "cases" / name / "packet",
            manifest_sha256=reference["packed_manifest_sha256"])
        original = old.read("original-result").to_records()[0]["payload"]
        supplement = dict(score=original["score"], source_archive_sha256=q.digest(folder / "archive.json"),
            source_scope="ORIGINAL_LOGICAL_SCORE_FIELDS_NO_RECOMPUTATION")
        expected[number] = digest = hashlib.sha256(codec.encode(supplement)).hexdigest()
        writer.supplement(number, supplement)
        row = dict(case=name, account=number, request=request, score_sha256=digest,
            original_request_raw_bytes=len(request_raw), original_result_raw_bytes=old.entries["original-result"]["raw_bytes"],
            cold_seconds=time.monotonic() - started, native_accounts=0, optimizer_proposals=0)
        cases[name] = row
        progress = context.lane / "progress"
        progress.mkdir(exist_ok=True)
        q.save(progress / (name + ".json"), row)
        del original, supplement, old, request_raw
    rows = [dict(case=name, **{k: v for k, v in row.items() if k != "case"}) for name, row in cases.items()]
    writer.append_chunk(ColumnarResearchTableV1.from_records(table_name="retained_account_custody",
        chunk_id="eight-existing-accounts", records=rows))
    manifest = writer.finalize(expected_chunks={"eight-existing-accounts": dict(table="retained_account_custody", rows=8)})
    actual, request_count, chunks = {}, 0, []
    for row in iter_records(writer.root, manifest_sha256=manifest["manifest_sha256"], limits=writer.limits):
        if row["kind"] == "supplement":
            actual[row["payload"]["account"]] = hashlib.sha256(codec.encode(row["decoded"])).hexdigest()
        elif row["kind"] == "request": request_count += 1
        elif row["kind"] == "table_chunk": chunks.append(dict(rows=row["payload"]["rows"], digest=row["payload"]["logical_digest"]))
    result = dict(status="PASS_RETAINED_COMPLETE_STUDY_WRITER" if actual == expected else "FAIL_RETAINED_SCORE_MISMATCH",
        cases=cases, manifest=manifest, score_hashes=actual, expected_score_hashes=expected,
        native_packets=8, independent_account_intents=8, unique_full_request_bodies=request_count,
        table_chunks=chunks, retained_storage=footprint(writer.root),
        native_accounts=0, optimizer_proposals=0, builds=0, checkpoint_recovery="NOT_PROVIDED",
        whole_study_qualified=False, phase_cost_scope="COLD_STORAGE_NOT_NATIVE_OR_PUBLIC_LATENCY")
    q.save(context.lane / "result.json", result)
    if actual != expected or len(actual) != 8 or chunks[0]["rows"] != 8:
        raise ValueError("full original score/request/native joins differ")
    return 0


def worker(context, name):
    from .joint166_full_inputs import isolated_packages
    from .joint166_source_boundary import SourceExecutionBoundary, execution_name
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    verify(context)
    entry = context.lane / "commands" / name / "entry.json"
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name not in ORDER or name == "architecture" or not entry.is_file() or entry.with_name("receipt.json").exists()
            or time.time() >= DEADLINE or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live study writer worker admission required")
    isolated_packages(ROOT)
    class Boundary(SourceExecutionBoundary):
        def find_spec(self, fullname, path=None, target=None):
            return None if fullname == "quantbt.backends.financial_observations" else super().find_spec(fullname, path, target)
        def verify_loaded(self):
            for fullname, module in tuple(sys.modules.items()):
                if execution_name(fullname) and fullname != "quantbt.backends.financial_observations" and getattr(module, "__file__", None):
                    raise ValueError("unexpected study writer execution import: " + fullname)
    native, execution = NoNative(), Boundary()
    sys.meta_path[:0] = [native, execution]
    try:
        import numpy
        sys.addaudithook(no_runtime_io)
        if name == "pure":
            from .packet_native.worker import pure
            return pure(context)
        return consume(context)
    finally:
        execution.verify_loaded()
        q.save(context.lane / "commands" / name / "boundary.json", dict(native=native.denied, execution=execution.denied, io=IO_DENIALS))
        if native.denied or execution.denied or IO_DENIALS:
            raise ValueError("study writer source boundary violated")


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker": raise SystemExit(worker(context, sys.argv[2]))
    elif name == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=verify, resource_state=resources, debit=spent)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), verify, resources, spent
        run.available_seconds = lambda c: min(180, 600 - spent(c) - 30, verify(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(name, context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
