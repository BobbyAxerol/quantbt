"""Gated native-owner source/Rust qualification; no wheel or public finance."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_native.context import Context as Base, TOOLCHAIN, LIBPYTHON
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .final166_visual_lane import verify

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / ".maturin/q121-16-7/attempt-001"
ORDER = ("pure", "architecture", "rust-engine", "rust-ffi")
TESTS = ("tests/test_q121_financial_transport_contract.py", "tests/q12116/test_native_work_contract.py")
DEADLINE = datetime(2026, 11, 15, 6, 12, 20, tzinfo=timezone.utc).timestamp()
WITNESSES = ("original_partial_spot_and_position_rows_count_in_all_retentions",
    "counter_overflow_is_sticky_without_changing_financial_commit_results",
    "disjoint_attempts_are_not_unique_or_accepted_commands",
    "overflow_is_unavailable_and_cannot_reject_finance_or_become_zero")


class Context(Base):
    @property
    def lane(self): return BASE / "native-work-owner-01"

    @property
    def tests(self): return TESTS

    @property
    def order(self): return ORDER

    def command(self, name):
        if name not in ORDER:
            raise ValueError("registered native actual-work command required")
        if name == "pure":
            return [self.python, "-B", "-m", "tools.q121_runtime.native_work167", "worker", name]
        if name == "architecture":
            return [self.python, "-B", "tools/check_module_architecture.py"]
        argv = [str(TOOLCHAIN / "cargo"), "test", "--offline", "--locked", "--manifest-path", "rust/Cargo.toml"]
        return argv + (["-p", "quantbt-engine"] if name == "rust-engine" else ["-p", "quantbt-native", "--lib"]) + [
            "--", "--test-threads=1"]

    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        if name.startswith("rust-"):
            env["CARGO_TARGET_DIR"] = str(self.roots[0])
            env["RUSTFLAGS"] = "-C link-arg=" + str(LIBPYTHON)
            env.pop("CARGO_ENCODED_RUSTFLAGS", None)
        return env

    def rss_limit(self, name): return (2048 if name.startswith("rust-") else 512) * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    forecast = max(0, 4 * 1024**3 - scratch) + max(0, 32 * 1024**2 - retained) if entry else 0
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > 4 * 1024**3 or retained > 32 * 1024**2):
        raise ValueError("NATIVE_WORK_OWNER_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired native actual-work lane required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/NATIVE_WORK_OWNER_ADMISSION.md"], cwd=ROOT).decode().split("\0")
    pins = {name: q.digest(ROOT / name) for name in names if name and (ROOT / name).is_file()}
    absolute = {str(path): q.digest(path) for path in (TOOLCHAIN / "cargo", TOOLCHAIN / "rustc",
        TOOLCHAIN / "rustdoc", LIBPYTHON, Path(context.python).resolve())}
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir(parents=True)
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.native_work_owners.v1", pins=pins,
        absolute_pins=absolute, start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T04:42:20Z",
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        commands={name: context.command(name) for name in ORDER}, tests=TESTS, resources=before,
        rust_named_witnesses=WITNESSES, command_seconds=1800, source_command_seconds=600,
        cleanup_inventory=[str(path.relative_to(ROOT)) for path in context.roots],
        python_financial_invocations=0, optimizer_proposals=0, wheel_builds=0))
    return dict(status="SEALED_NATIVE_WORK_OWNER_SOURCE_AND_RUST", pins=len(pins), resources=before)


def verify_all(context):
    value = verify(context)
    for name, sha in value["absolute_pins"].items():
        if q.digest(Path(name)) != sha:
            raise ValueError("native-work toolchain identity drift: " + name)
    return value


def worker(context, name):
    from .joint166_full_inputs import isolated_packages
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    from .joint166_source_boundary import SourceExecutionBoundary
    verify_all(context)
    isolated_packages(ROOT)
    native, execution, denied = NoNative(), SourceExecutionBoundary(), []
    sys.meta_path[:0] = [native, execution]
    sys.addaudithook(no_runtime_io)
    def guard(frame, event, arg):
        if event == "call" and frame.f_globals.get("__name__", "").startswith("quantbt.") and frame.f_code.co_name in {
                "simulate", "backtest", "optimize_params", "run_financial_replay", "run_native_financial_orders"}:
            denied.append(frame.f_code.co_name)
            raise ValueError("native work source gate cannot execute finance")
    sys.setprofile(guard)
    try:
        if name != "pure": raise ValueError("only source pure worker registered")
        from .packet_native.worker import pure
        return pure(context)
    finally:
        sys.setprofile(None)
        execution.verify_loaded()
        q.save(context.lane / "commands" / name / "boundary.json", dict(native=native.denied,
            execution=execution.denied, execution_calls=denied, io=IO_DENIALS))
        if native.denied or execution.denied or denied or IO_DENIALS:
            raise ValueError("native work source boundary violated")


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker": raise SystemExit(worker(context, sys.argv[2]))
    if sys.argv[1] == "seal": value = seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, WITNESSES, verify_all, resources, spent
        run.available_seconds = lambda c: min(900, 1800 - spent(c) - 60, verify_all(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(sys.argv[1], context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
