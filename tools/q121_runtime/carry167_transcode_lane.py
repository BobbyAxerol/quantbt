"""Gated cold consumers of eight pinned accounts; never financial execution."""
from datetime import datetime, timezone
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
from .carry167_packed_source import TESTS as PREVIOUS_TESTS

ROOT = Path(__file__).resolve().parents[2]
CASES = ("low-score", "mid-score", "high-score", "low-audit", "mid-audit", "high-audit", "late-audit", "continuous-audit")
ORDER = ("pure", "architecture", *("cold-" + n for n in CASES), "reconcile")
TESTS = (*PREVIOUS_TESTS, "tests/q12116/test_carry167_transcode.py")
INDEX = "docs/upgrades/q121-16/carry_current_pilot_result.json"
ADMISSION = "docs/upgrades/q121-16/CARRY_RETAINED_TRANSCODE_ADMISSION.md"
DEADLINE = datetime(2026, 11, 15, 12, 46, 17, tzinfo=timezone.utc).timestamp()
SOURCE = ROOT / ".maturin/q121-16-7/attempt-001/carry-current-fixed-01"


class Context(Base):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/carry-retained-transcode-01"
    @property
    def order(self): return ORDER
    @property
    def tests(self): return TESTS
    def command(self, name):
        if name not in ORDER: raise ValueError("registered retained transcode gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_transcode_lane", "worker", name]
    def rss_limit(self, name): return (512 if name in {"pure", "architecture"} else 1024) * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines() if row.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    forecast = max(0, 64 * 1024**2 - scratch) + max(0, 64 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > 64 * 1024**2 or retained > 64 * 1024**2):
        raise ValueError("CARRY_RETAINED_TRANSCODE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def inputs():
    raw = (ROOT / INDEX).read_bytes()
    committed = subprocess.check_output(["git", "show", "HEAD:" + INDEX], cwd=ROOT)
    if q.digest(ROOT / INDEX) != __import__("hashlib").sha256(committed).hexdigest():
        raise ValueError("committed original Carry evidence index required")
    index, rows, pins = json.loads(raw), {}, {INDEX: q.digest(ROOT / INDEX)}
    for name in CASES:
        case = index["cases"][name]
        if case["status"] != "PASS_FIXED_CURRENT_CARRY_CONTROL" or len(case["native_packet"]) != 1:
            raise ValueError("eight original qualified packet cases required")
        ref = case["native_packet"][0]
        path = ROOT / ref["path"]
        if path != SOURCE / "cases" / name / "accounts/001" or path.resolve() != path or path.is_symlink():
            raise ValueError("fixed original packet path required")
        manifest = path / "manifest.json"
        if manifest.stat().st_size > 256 * 1024 or q.digest(manifest) != ref["manifest_sha256"]:
            raise ValueError("original packet manifest pin differs")
        meta = json.loads(manifest.read_bytes())
        if (meta["schema"] != "quantbt.q121166.joint.full_output.v2" or not meta["complete_output"]
                or not meta["capture_complete"] or meta["native_class"] != "_quantbt_native.FinancialReplayOutputCore"
                or meta["raw_bytes"] > 128 * 1024**2):
            raise ValueError("bounded complete original native source required")
        members = [p for p in path.rglob("*") if p.is_file()]
        if any(p.is_symlink() for p in path.rglob("*")):
            raise ValueError("original packet symlink refused")
        pins.update({str(p.relative_to(ROOT)): q.digest(p) for p in members})
        rows[name] = dict(path=str(path), manifest_sha256=ref["manifest_sha256"], raw_bytes=meta["raw_bytes"],
            encoded_bytes=meta["encoded_bytes"], files=len(members))
    return rows, pins


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired transcode lane required")
    rows, pins = inputs()
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TESTS, ADMISSION, "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins.update({n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()})
    if not all(n in pins for n in TESTS): raise ValueError("complete source test roster required")
    pins[str(Path(context.python).resolve())] = q.digest(Path(context.python).resolve())
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.retained_transcode_lane.v1", pins=pins,
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T11:46:17Z", all_writers_done=True, resources=before, cases=rows,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        limits=dict(command_seconds=600, per_command_seconds=180, source_rss_bytes=512 * 1024**2,
            consumer_rss_bytes=1024**3, scratch_bytes=64 * 1024**2, retained_bytes=64 * 1024**2),
        new_native_accounts=0, optimizer_proposals=0, builds=0, whole_study_qualified=False))
    return dict(status="SEALED_CARRY_RETAINED_TRANSCODE", pins=len(pins), cases=len(rows), resources=before)


def consume(context, name):
    from .carry167_transcode import transcode
    from .carry167_packed_archive import Limits
    row = verify(context)["cases"][name]
    out = context.lane / "cases" / name
    out.mkdir(parents=True, exist_ok=False)
    q.save(out / "intent.json", dict(case=name, source=row, native_accounts=0, implicit_retry=False))
    result = transcode(row["path"], out / "packet", manifest_sha256=row["manifest_sha256"],
        binding=dict(case=name, purpose="COLD_RETAINED_PACKET_NOT_NEW_ACCOUNT"),
        limits=Limits(max_raw_bytes=128 * 1024**2, max_encoded_bytes=4 * 1024**2, max_segments=64))
    q.save(out / "result.json", result)
    return 0


def reconcile(context):
    rows = {n: json.loads((context.lane / "cases" / n / "result.json").read_bytes()) for n in CASES}
    if any(r["status"] != "PASS_FULL_CAPTURE_TREE_EQUAL" or r["before"] != r["after"] for r in rows.values()):
        raise ValueError("all eight full-tree transcodes required")
    q.save(context.lane / "reconciliation.json", dict(status="PASS_EIGHT_RETAINED_FULL_TREE_TRANSCODES", cases=rows,
        new_native_accounts=0, new_optimizer_proposals=0, whole_study_qualified=False,
        phase_cost_scope="COLD_STORAGE_SINGLE_OBSERVATIONS_NOT_NATIVE_OR_PUBLIC_SPEEDUP"))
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
        raise ValueError("live transcode worker admission required")
    isolated_packages(ROOT)
    class Boundary(SourceExecutionBoundary):
        def find_spec(self, fullname, path=None, target=None):
            return None if fullname == "quantbt.backends.financial_observations" else super().find_spec(fullname, path, target)
        def verify_loaded(self):
            for fullname, module in tuple(sys.modules.items()):
                if execution_name(fullname) and fullname != "quantbt.backends.financial_observations" and getattr(module, "__file__", None):
                    raise ValueError("unexpected retained transcode execution import: " + fullname)
    native, execution = NoNative(), Boundary()
    sys.meta_path[:0] = [native, execution]
    try:
        import numpy
        sys.addaudithook(no_runtime_io)
        if name == "pure":
            from .packet_native.worker import pure
            return pure(context)
        return reconcile(context) if name == "reconcile" else consume(context, name.removeprefix("cold-"))
    finally:
        execution.verify_loaded()
        q.save(context.lane / "commands" / name / "boundary.json", dict(native=native.denied, execution=execution.denied, io=IO_DENIALS))
        if native.denied or execution.denied or IO_DENIALS:
            raise ValueError("retained transcode source boundary violated")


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
