"""One exact release wheel followed by eight bounded, separately debited controls."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_native.context import Context as Base, TOOLCHAIN
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .final166_visual_lane import verify as verify_pins

ROOT = Path(__file__).resolve().parents[2]
CASES = ("FACTS_SCORE", "FACTS_COMPACT", "FACTS_AUDIT", "STATIC", "CALLBACK", "CALLBACK_ERROR", "PACKAGE", "RAW_REJECT")
ORDER = ("pure", "architecture", "native-build", "stage", "surface", *("control-" + name for name in CASES), "reconcile")
TESTS = ("tests/q12116/test_native_work_fixtures.py", "tests/q12116/test_native_work_public_codec.py")
DEADLINE = datetime(2026, 11, 15, 7, 3, 26, tzinfo=timezone.utc).timestamp()


class Context(Base):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/native-work-public-01"

    @property
    def order(self): return ORDER

    @property
    def tests(self): return TESTS

    def command(self, name):
        if name not in ORDER: raise ValueError("registered exact-wheel work qualification command required")
        if name in ("native-build", "architecture"): return super().command(name)
        return [self.python, "-B", "-m", "tools.q121_runtime.native_work167_public_lane", "worker", name]

    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        if name not in ("pure", "architecture", "native-build", "stage"):
            env["PYTHONPATH"] = os.pathsep.join(map(str, (self.roots[2], ROOT / "src", ROOT)))
        return env

    def rss_limit(self, name): return (512 if name in ("pure", "architecture") else 2048) * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    forecast = max(0, 3 * 1024**3 - scratch) + max(0, 64 * 1024**2 - retained) if entry else 0
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > 4 * 1024**3 or retained > 64 * 1024**2):
        raise ValueError("NATIVE_WORK_PUBLIC_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def verify(context):
    value = verify_pins(context)
    for name, sha in value["absolute_pins"].items():
        if q.digest(Path(name)) != sha: raise ValueError("native public qualification toolchain drift")
    return value


def seal(context):
    if context.lane.exists() or time.time() + 300 >= DEADLINE:
        raise ValueError("fresh unexpired native-work public lane required")
    old = ROOT / ".maturin/q121-16-7/attempt-001/native-work-owner-05"
    for name, count in (("rust-engine", 624), ("rust-ffi", 21)):
        row = json.loads((old / "commands" / name / "receipt.json").read_bytes())
        pins = old / "commands" / name / "rust-pins.json"
        if (row["status"] != "PASS" or not row["source_unchanged"] or q.digest(pins) != row["rust_pins_sha256"]
                or json.loads(pins.read_bytes()) != q.pins(rust_only=True)
                or row["result"]["passed"] != count):
            raise ValueError("exact unchanged native-owner Rust proof required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/NATIVE_WORK_PUBLIC_QUALIFICATION_ADMISSION.md"], cwd=ROOT).decode().split("\0")
    pins = {name:q.digest(ROOT / name) for name in names if name and (ROOT / name).is_file()}
    if not all(name in pins for name in TESTS): raise ValueError("complete prospective native work test roster required")
    for path in old.rglob("*"):
        if path.is_file() and not path.is_relative_to(old / "scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    absolute = {str(path):q.digest(path) for path in (TOOLCHAIN / "cargo", TOOLCHAIN / "rustc",
        TOOLCHAIN / "rustdoc", Path(context.python).resolve())}
    before = resources(context, entry=True)
    revision = hashlib.sha256(json.dumps({k:v for k,v in pins.items() if k.startswith("src/")},
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.native_work_public.v1", pins=pins,
        absolute_pins=absolute, start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T06:03:26Z",
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        commands={name:context.command(name) for name in ORDER}, tests=TESTS, cases=CASES, resources=before,
        python_producer_revision=revision, reused_rust_nodes=645, reused_rust_not_fresh=True,
        limits=dict(command_seconds=1800, source_command_seconds=600, control_seconds=120,
                    rss_bytes=2 * 1024**3, scratch_bytes=4 * 1024**3, retained_bytes=64 * 1024**2),
        cleanup_inventory=[str(path.relative_to(ROOT)) for path in context.roots],
        financial_attempt_slots=8, optimizer_proposals=0, installed_core_proof=False))
    return dict(status="SEALED_NATIVE_WORK_EXACT_WHEEL_AND_EIGHT_CONTROLS", resources=before)


def pure(context):
    from .joint166_full_inputs import isolated_packages
    from .joint166_source_boundary import SourceExecutionBoundary, execution_name
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    isolated_packages(ROOT)
    allowed = {"quantbt.optimization.native_work_snapshot"}
    class Boundary(SourceExecutionBoundary):
        def find_spec(self, fullname, path=None, target=None):
            return None if fullname in allowed else super().find_spec(fullname, path, target)
        def verify_loaded(self):
            for name, module in tuple(sys.modules.items()):
                if execution_name(name) and name not in allowed and getattr(module, "__file__", None):
                    raise ValueError("unexpected native-work source execution import: " + name)
    native, execution = NoNative(), Boundary()
    sys.meta_path[:0] = [native, execution]
    sys.addaudithook(no_runtime_io)
    try:
        from .packet_native.worker import pure as qualify
        return qualify(context)
    finally:
        execution.verify_loaded()
        q.save(context.lane / "commands/pure/boundary.json", dict(native=native.denied,
            execution=execution.denied, io=IO_DENIALS, financial_invocations=0))
        if native.denied or execution.denied or IO_DENIALS:
            raise ValueError("native work cold qualification boundary violated")


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker":
        verify(context)
        from .native_work167_public_worker import main
        raise SystemExit(main(context, sys.argv[2]))
    if sys.argv[1] == "seal": value = seal(context)
    else:
        from .native_work167_public_run import run
        from .domains166_signal import run_guarded
        value = run_guarded(lambda:run(context, sys.argv[1]))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
