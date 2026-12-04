"""Bounded U08 source gates, one cold decode and exact existing APF consumers."""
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
BASE = ROOT / ".maturin/q121-16-6/attempt-001"
ORDER = ("pure", "inputs", "consumers", "architecture")
TESTS = ("tests/q12116/test_u08_consumer166_inputs.py", "tests/q12116/test_u08_consumer166_service.py")
DEADLINE = datetime(2026, 11, 15, 4, 22, tzinfo=timezone.utc).timestamp()


class Context(Base):
    @property
    def lane(self): return BASE / "u08-consumer166-source-01"

    @property
    def tests(self): return TESTS

    @property
    def order(self): return ORDER

    def command(self, name):
        if name not in ORDER: raise ValueError("registered U08 consumer command required")
        base = [self.python, "-B"]
        return base + ["tools/check_module_architecture.py"] if name == "architecture" else base + [
            "-m", "tools.q121_runtime.u08_consumer166_lane", "worker", name]

    def rss_limit(self, _): return 512 * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines()
               if r.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    phase = sum(q.retained_bytes(p) for p in BASE.iterdir() if p.is_dir())
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + (40 * 1024**2 if entry else 0)
            or fs.f_favail < 10000 or ram < 512 * 1024**2 or scratch > 64 * 1024**2
            or retained > 32 * 1024**2 or phase + (32 * 1024**2 if entry else 0) > 512 * 1024**2):
        raise ValueError("U08_CONSUMER166_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained,
                phase_retained_bytes=phase)


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired U08 consumer lane required")
    previous = BASE / "preset166-binding-source-02"
    if (json.loads((previous / "result.json").read_bytes())["status"] != "PASS_SCOPED_SOURCE_BINDING"
            or json.loads((previous / "cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP"):
        raise ValueError("route binding and host cleanup required before U08 seal")
    from .u08_consumer166_inputs import input_pins
    pins = input_pins(ROOT)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "tests/apf_q12113/fixtures.py",
        "tools/check_module_architecture.py", "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/U08_CONSUMER_COMPLETION_ADMISSION.md",
        "docs/upgrades/q121-13/folder_and_frames_examples.py"], cwd=ROOT).decode().split("\0")
    pins.update({n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()})
    for name in ("result.json", "cleanup/receipt.json"):
        path = previous / name; pins[str(path.relative_to(ROOT))] = q.digest(path)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121166.u08_consumer_source.v1", pins=pins,
        first_main_read="2026-11-15T03:37:00Z", start=time.time(), deadline=DEADLINE,
        known_at_ns=time.time_ns(), runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, resources=before,
        limits=dict(command_seconds=600, rss_bytes=512 * 1024**2, scratch_bytes=64 * 1024**2,
                    retained_bytes=32 * 1024**2, phase_retained_bytes=512 * 1024**2),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots], figures=0,
        financial_invocations=0, installed_proof=False))
    return dict(status="SEALED_U08_CONSUMER_SOURCE", pins=len(pins))


def worker(context, name):
    from .joint166_full_inputs import isolated_packages
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    from .joint166_source_boundary import SourceExecutionBoundary, execution_name
    verify(context)
    isolated_packages(context.root)
    class Boundary(SourceExecutionBoundary):
        def find_spec(self, fullname, path=None, target=None):
            if fullname == "quantbt.backends.financial_observations": return None
            return super().find_spec(fullname, path, target)
        def verify_loaded(self):
            for module_name, module in tuple(sys.modules.items()):
                if (execution_name(module_name) and module_name != "quantbt.backends.financial_observations"
                        and getattr(module, "__file__", None) is not None):
                    raise ValueError("unregistered U08 consumer execution module: " + module_name)
    native, execution, denied = NoNative(), Boundary(), []
    sys.meta_path[:0] = [native, execution]
    sys.addaudithook(no_runtime_io)
    def guard(frame, event, arg):
        if event == "call" and frame.f_globals.get("__name__", "").startswith("quantbt.") and frame.f_code.co_name in {
                "simulate", "backtest", "optimize_params", "run_financial_replay", "run_native_financial_orders",
                "run_native_financial_replay", "full_report", "render_domain_view"}:
            denied.append(frame.f_code.co_name)
            raise ValueError("U08 consumer cannot execute finance, optimize or render")
    sys.setprofile(guard)
    try:
        if name == "pure":
            from .packet_native.worker import pure
            return pure(context)
        if name == "inputs":
            from .u08_consumer166_inputs import load
            known = verify(context)["known_at_ns"]
            value = load(context.root, available_at_ns=known)
            q.save(context.lane / "inputs.json", value)
            q.save(context.lane / "inputs-capture.json", dict(input_sha256=q.digest(context.lane / "inputs.json"),
                source_seal_sha256=q.digest(context.lane / "seal.json"), known_at_ns=known))
        else:
            from .u08_consumer166_service import run
            value = run(context)
        print(json.dumps(dict(status="PASS_U08_COLD_" + name.upper(), financial_invocations=0), sort_keys=True))
        return 0
    finally:
        sys.setprofile(None)
        execution.verify_loaded()
        mpl = any(n == "matplotlib" or n.startswith("matplotlib.") for n in sys.modules)
        q.save(context.lane / "commands" / name / "boundary.json", dict(native=native.denied,
            execution=execution.denied, execution_calls=denied, io=IO_DENIALS, matplotlib_imported=mpl))
        if native.denied or execution.denied or denied or IO_DENIALS or mpl:
            raise ValueError("U08 consumer violated cold source boundary")


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker": raise SystemExit(worker(context, sys.argv[2]))
    if sys.argv[1] == "seal": value = seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), verify, resources, spent
        run.available_seconds = lambda c: min(180, 600 - spent(c) - 90, verify(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(sys.argv[1], context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
