"""Bounded opt-in representation tests and one retained-account conversion."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from . import carry167_coordinator_lane as base
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .final166_visual_lane import verify

ROOT = base.ROOT
CASE = ROOT / ".maturin/q121-16-7/attempt-001/carry-live-writer-pilot-01/cases/center-audit"
ORDER = ("pure", "architecture", "cold-roundtrip")
TESTS = ("tests/q12116/test_carry167_native_reference.py", *base.TESTS)
ADMISSION = "docs/upgrades/q121-16/CARRY_NATIVE_REFERENCE_ADMISSION.md"
DEADLINE = datetime(2026, 11, 15, 16, 13, 39, tzinfo=timezone.utc).timestamp()


class Context(base.Context):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/carry-native-reference-01"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered reference-cold command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_native_reference_lane", "worker", name]
    def rss_limit(self, name): return (1024 if name == "cold-roundtrip" else 512) * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    forecast = max(0, 64 * 1024**2 - scratch) + max(0, 64 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > 64 * 1024**2 or retained > 64 * 1024**2):
        raise ValueError("CARRY_NATIVE_REFERENCE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and one new unexpired reference lane required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", "examples", *TESTS, ADMISSION, "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins = {n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()}
    if not all(n in pins for n in TESTS): raise ValueError("complete reference-cold test roster required")
    for path in CASE.rglob("*"):
        if path.is_symlink(): raise ValueError("retained source symlink refused")
        if path.is_file(): pins[str(path.relative_to(ROOT))] = q.digest(path)
    receipt = CASE.parents[1] / "commands/control-center-audit/receipt.json"
    row = json.loads(receipt.read_bytes())
    if row["status"] != "PASS" or not row["source_unchanged"] or q.digest(receipt.with_name("command.log")) != row["log_sha256"]:
        raise ValueError("qualified retained original pilot receipt required")
    for path in (receipt, receipt.with_name("command.log"), Path(context.python).resolve()):
        pins[str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)] = q.digest(path)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.native_reference_lane.v1", pins=pins,
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T15:13:39Z", all_writers_done=True, resources=before,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        native_accounts=0, optimizer_proposals=0, model_fits=0, builds=0,
        limits=dict(command_seconds=600, per_command_seconds=180, source_rss_bytes=512 * 1024**2,
            cold_rss_bytes=1024 * 1024**2, retained_bytes=64 * 1024**2, scratch_bytes=64 * 1024**2)))
    return dict(status="SEALED_NATIVE_REFERENCE_COLD", pins=len(pins), resources=before)


def worker(context, name):
    if name == "pure":
        base.DEADLINE = DEADLINE
        return base.worker(context, name)
    from .joint166_full_inputs import isolated_packages
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    from .joint166_source_boundary import SourceExecutionBoundary
    verify(context)
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name != "cold-roundtrip" or time.time() >= DEADLINE
            or not (context.lane / "commands" / name / "entry.json").is_file()
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("one registered retained reference conversion required")
    isolated_packages(ROOT)
    native, execution = NoNative(), SourceExecutionBoundary()
    sys.meta_path[:0] = [native, execution]
    try:
        import numpy
        sys.addaudithook(no_runtime_io)
        from .carry167_native_reference_cold import convert
        target = context.lane / "derived"
        target.mkdir()
        result = convert(CASE, target / "archive")
        q.save(context.lane / "cold-result.json", result)
        return 0
    finally:
        execution.verify_loaded()
        q.save(context.lane / "commands" / name / "boundary.json", dict(native=native.denied, execution=execution.denied, io=IO_DENIALS))
        if native.denied or execution.denied or IO_DENIALS: raise ValueError("reference cold boundary violated")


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
