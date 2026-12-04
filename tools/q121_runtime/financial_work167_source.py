"""Prospective cold bridge qualification, without a native financial account."""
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

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / ".maturin/q121-16-7/attempt-001"
ORDER = ("pure", "architecture")
TESTS = ("tests/q12116/test_native_work_snapshot.py", "tests/q12116/test_financial_work_capture.py",
         "tests/q12116/test_work_capture.py", "tests/q12116/test_work_capture_wiring.py",
         "tests/q12116/test_work_telemetry.py")
DEADLINE = datetime(2026, 11, 15, 6, 31, 22, tzinfo=timezone.utc).timestamp()


class Context(Base):
    @property
    def lane(self): return BASE / "financial-work-bridge-01"

    @property
    def tests(self): return TESTS

    @property
    def order(self): return ORDER

    def command(self, name):
        if name not in ORDER: raise ValueError("registered financial work source gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.financial_work167_source", "worker", name]

    def rss_limit(self, _): return 512 * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + (96 * 1024**2 if entry else 0)
            or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > 64 * 1024**2 or retained > 32 * 1024**2):
        raise ValueError("FINANCIAL_WORK_BRIDGE_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired bridge source lane required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/FINANCIAL_WORK_BRIDGE_SOURCE_ADMISSION.md"], cwd=ROOT).decode().split("\0")
    pins = {name: q.digest(ROOT / name) for name in names if name and (ROOT / name).is_file()}
    if not all(name in pins for name in TESTS): raise ValueError("complete bridge source test roster required")
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir(parents=True)
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.financial_work_source.v1", pins=pins,
        start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T05:31:22Z",
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        commands={name: context.command(name) for name in ORDER}, tests=TESTS, resources=before,
        limits=dict(command_seconds=600, rss_bytes=512 * 1024**2,
                    scratch_bytes=64 * 1024**2, retained_bytes=32 * 1024**2),
        cleanup_inventory=[str(path.relative_to(ROOT)) for path in context.roots],
        financial_invocations=0, optimizer_proposals=0, installed_proof=False))
    return dict(status="SEALED_FINANCIAL_WORK_BRIDGE_SOURCE", pins=len(pins), resources=before)


def worker(context, name):
    from .joint166_full_inputs import isolated_packages
    from .joint166_source_boundary import SourceExecutionBoundary, execution_name
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    verify(context)
    isolated_packages(ROOT)
    allowed = {"quantbt.optimization.work_capture", "quantbt.optimization.work_telemetry",
        "quantbt.optimization.financial_work_capture", "quantbt.optimization.native_work_snapshot",
        "quantbt.backends._financial_callback"}
    class Boundary(SourceExecutionBoundary):
        def find_spec(self, fullname, path=None, target=None):
            return None if fullname in allowed else super().find_spec(fullname, path, target)

        def verify_loaded(self):
            for module_name, module in tuple(sys.modules.items()):
                if execution_name(module_name) and module_name not in allowed and getattr(module, "__file__", None):
                    raise ValueError("unexpected bridge source import: " + module_name)
    native, execution, denied = NoNative(), Boundary(), []
    sys.meta_path[:0] = [native, execution]
    sys.addaudithook(no_runtime_io)
    def guard(frame, event, arg):
        if event == "call" and frame.f_globals.get("__name__", "").startswith("quantbt.") and frame.f_code.co_name in {
                "simulate", "backtest", "optimize_params", "run_financial_replay", "run_native_financial_orders",
                "run_native_financial_replay", "_feedback_execution", "full_report", "render_domain_view"}:
            denied.append(frame.f_code.co_name)
            raise ValueError("cold bridge proof cannot execute an account")
    sys.setprofile(guard)
    try:
        if name != "pure": raise ValueError("only pure bridge worker registered")
        from .packet_native.worker import pure
        return pure(context)
    finally:
        sys.setprofile(None)
        execution.verify_loaded()
        q.save(context.lane / "commands" / name / "boundary.json", dict(native=native.denied,
            execution=execution.denied, execution_calls=denied, io=IO_DENIALS))
        if native.denied or execution.denied or denied or IO_DENIALS:
            raise ValueError("bridge source boundary violated")


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker": raise SystemExit(worker(context, sys.argv[2]))
    if sys.argv[1] == "seal": value = seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), verify, resources, spent
        run.available_seconds = lambda c: min(180, 600 - spent(c) - 60, verify(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(sys.argv[1], context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
