"""Gated pure integration tests; live financial execution is not admitted here."""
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
from .joint166_source_boundary import SourceExecutionBoundary, execution_name

ROOT = Path(__file__).resolve().parents[2]
ORDER = ("pure", "architecture")
TESTS = ("tests/q12116/test_carry167_study_capture.py", "tests/q12116/test_carry167_study_archive.py",
    "tests/q12116/test_carry167_score_supplement.py")
ADMISSION = "docs/upgrades/q121-16/CARRY_LIVE_CAPTURE_ADMISSION.md"
DEADLINE = datetime(2026, 11, 15, 13, 58, 51, tzinfo=timezone.utc).timestamp()
SOURCE_ALLOWED = frozenset({"quantbt.backends.financial_observations", "quantbt.optimization.work_capture"})


class CaptureSourceBoundary(SourceExecutionBoundary):
    def find_spec(self, fullname, path=None, target=None):
        return None if fullname in SOURCE_ALLOWED else super().find_spec(fullname, path, target)

    def verify_loaded(self):
        for fullname, module in tuple(sys.modules.items()):
            if execution_name(fullname) and fullname not in SOURCE_ALLOWED and getattr(module, "__file__", None):
                raise ValueError("unexpected live capture source execution import: " + fullname)


class Context(Base):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/carry-live-capture-source-01"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered live capture source gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_live_capture_lane", "worker", name]
    def rss_limit(self, name): return 512 * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines() if row.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    forecast = max(0, 64 * 1024**2 - scratch) + max(0, 32 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > 64 * 1024**2 or retained > 32 * 1024**2):
        raise ValueError("CARRY_LIVE_CAPTURE_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired live capture lane required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TESTS, ADMISSION, "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins = {n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()}
    if not all(n in pins for n in TESTS): raise ValueError("complete live capture test roster required")
    pins[str(Path(context.python).resolve())] = q.digest(Path(context.python).resolve())
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.live_capture_source_lane.v1", pins=pins,
        commands={n: context.command(n) for n in context.order}, tests=context.tests, start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T12:58:51Z", all_writers_done=True, resources=before,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        limits=dict(command_seconds=600, per_command_seconds=180, rss_bytes=512 * 1024**2,
            scratch_bytes=64 * 1024**2, retained_bytes=32 * 1024**2),
        native_accounts=0, optimizer_proposals=0, builds=0, whole_study_qualified=False))
    return dict(status="SEALED_CARRY_LIVE_CAPTURE_SOURCE", pins=len(pins), resources=before)


def worker(context, name):
    from .joint166_full_inputs import isolated_packages
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    verify(context)
    entry = context.lane / "commands" / name / "entry.json"
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name != "pure" or not entry.is_file() or entry.with_name("receipt.json").exists()
            or time.time() >= DEADLINE or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live source-only capture worker admission required")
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
        q.save(context.lane / "commands" / name / "boundary.json", dict(native=native.denied, execution=execution.denied, io=IO_DENIALS))
        if native.denied or execution.denied or IO_DENIALS:
            raise ValueError("live capture source boundary violated")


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
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = context.order, (), verify, resources, spent
        run.available_seconds = lambda c: min(180, 600 - spent(c) - 30, verify(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(name, context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
