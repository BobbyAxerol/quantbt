"""Bounded pure/helper-diagnostic gates; no financial, native or package import."""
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
from .mode1_helpers167 import INVENTORY, FACTORY, ROOT

ORDER = ("pure", "diagnostic", "architecture")
TESTS = ("tests/tools/test_mode1_helpers167.py",)
DEADLINE = datetime(2026, 11, 15, 6, 18, 26, tzinfo=timezone.utc).timestamp()


class Context(Base):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/mode1-helper-diagnostic-01"

    @property
    def order(self): return ORDER

    @property
    def tests(self): return TESTS

    def command(self, name):
        if name not in ORDER: raise ValueError("registered Mode1 helper gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.mode1_helpers167_lane", "worker", name]

    def rss_limit(self, _): return 512 * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + (40 * 1024**2 if entry else 0)
            or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > 32 * 1024**2 or retained > 8 * 1024**2):
        raise ValueError("MODE1_HELPER_DIAGNOSTIC_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired Mode1 helper lane required")
    inventory = json.loads(INVENTORY.read_bytes())
    blobs, identities = {}, {}
    for suffix in ("core/preprocessor.py", "core/market_calendar_v2.py"):
        data = subprocess.check_output(["git", "show", "v1.2.0:src/quantbt/" + suffix], cwd=ROOT)
        expected = [sha for name, sha in inventory["arms"]["B0"]["files"].items()
                    if name.endswith("/quantbt/" + suffix)]
        if expected != [hashlib.sha256(data).hexdigest()]:
            raise ValueError("historical helper Git blob does not match actual B0: " + suffix)
        blobs[suffix], identities[suffix] = data.decode(), expected[0]
    if q.digest(FACTORY) != inventory["pins"].get(str(FACTORY)):
        raise ValueError("retained Mode1 factory source changed")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/MODE1_HELPER_DIAGNOSTIC_ADMISSION.md"], cwd=ROOT).decode().split("\0")
    pins = {name: q.digest(ROOT / name) for name in names if name and (ROOT / name).is_file()}
    pins.update({str(path.relative_to(ROOT)): q.digest(path) for path in (INVENTORY, FACTORY)})
    current = {}
    for suffix in (*blobs, "core/funding_clock.py"):
        path = ROOT / "src/quantbt" / suffix
        old = next(sha for name, sha in inventory["arms"]["B2"]["files"].items()
                   if name.endswith("/quantbt/" + suffix))
        current[suffix] = dict(sha256=q.digest(path), equals_retained_B2=q.digest(path) == old)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.mode1_helper_diagnostic.v1", pins=pins,
        start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T05:48:26Z",
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        commands={name: context.command(name) for name in ORDER}, tests=TESTS, resources=before,
        limits=dict(command_seconds=300, rss_bytes=512 * 1024**2, scratch_bytes=32 * 1024**2,
                    retained_bytes=8 * 1024**2), cleanup_inventory=[str(path.relative_to(ROOT)) for path in context.roots],
        baseline_blobs=blobs, baseline_hashes=identities, current_helper_source=current,
        financial_invocations=0, optimizer_proposals=0, qualified_timing_samples=0))
    return dict(status="SEALED_MODE1_HELPER_DIAGNOSTIC", resources=before, current_source=current)


def worker(context, name):
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    from .joint166_source_boundary import SourceExecutionBoundary
    verify(context)
    native, execution, denied = NoNative(), SourceExecutionBoundary(), []
    sys.meta_path[:0] = [native, execution]
    sys.addaudithook(no_runtime_io)
    try:
        if name == "pure":
            from .packet_native.worker import pure
            return pure(context)
        if name != "diagnostic": raise ValueError("unregistered Mode1 helper worker")
        from .mode1_helpers167 import diagnostic
        return diagnostic(context)
    finally:
        execution.verify_loaded()
        q.save(context.lane / "commands" / name / "boundary.json", dict(native=native.denied,
            execution=execution.denied, io=IO_DENIALS, financial_invocations=0))
        if native.denied or execution.denied or IO_DENIALS:
            raise ValueError("Mode1 helper diagnostic boundary violated")


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker": raise SystemExit(worker(context, sys.argv[2]))
    if sys.argv[1] == "seal": value = seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), verify, resources, spent
        run.available_seconds = lambda c: min(120, 300 - spent(c) - 30, verify(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(sys.argv[1], context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
