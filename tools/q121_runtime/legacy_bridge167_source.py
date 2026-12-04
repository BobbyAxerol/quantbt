"""Prospective legacy bridge source gates, never native/account execution."""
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
from .financial_ledger167_source import TESTS as EXISTING_TESTS

ROOT = Path(__file__).resolve().parents[2]
ORDER = ("pure", "architecture")
TESTS = (*EXISTING_TESTS, "tests/q12116/test_legacy_work_capture.py", "tests/q12116/test_legacy_bridge_wiring.py")
ADMISSION = "docs/upgrades/q121-16/LEGACY_BRIDGE_SOURCE_ADMISSION.md"
DEADLINE = datetime(2026, 11, 15, 11, 29, 20, tzinfo=timezone.utc).timestamp()


class Context(Base):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/legacy-bridge-source-01"
    @property
    def order(self): return ORDER
    @property
    def tests(self): return TESTS
    def command(self, name):
        if name not in ORDER: raise ValueError("registered legacy source gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.legacy_bridge167_source", "worker", name]
    def rss_limit(self, _): return 512 * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    forecast = max(0, 64 * 1024**2 - scratch) + max(0, 32 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > 64 * 1024**2 or retained > 32 * 1024**2):
        raise ValueError("LEGACY_BRIDGE_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail, ram_available_bytes=ram,
        scratch_bytes=scratch, retained_bytes=retained)


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired legacy lane required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TESTS, ADMISSION, "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins = {n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()}
    for name in ("LEGACY_ACTUAL_WORK_NEXT_HOOK_REVIEW.md", "FINANCIAL_WORK_LEDGER_SOURCE_REPORT.md"):
        p = ROOT / "docs/upgrades/q121-16" / name
        pins[str(p.relative_to(ROOT))] = q.digest(p)
    pins[str(Path(context.python).resolve())] = q.digest(Path(context.python).resolve())
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.legacy_bridge_source.v1", pins=pins,
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T10:29:20Z", all_writers_done=True,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version), resources=before,
        limits=dict(commands_seconds=600, per_command_seconds=180, rss_bytes=512 * 1024**2,
            retained_bytes=32 * 1024**2, scratch_bytes=64 * 1024**2),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        financial_invocations=0, optimizer_proposals=0, whole_phase_qualified=False,
        native_owner_qualified=False, legacy_counter_complete=False))
    return dict(status="SEALED_LEGACY_BRIDGE_SOURCE", pins=len(pins), resources=before)


def worker(context, name):
    verify(context)
    entry = context.lane / "commands" / name / "entry.json"
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (not entry.is_file() or entry.with_name("receipt.json").exists() or time.time() >= DEADLINE
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live source-only admission/owner required")
    if name != "pure": raise ValueError("only registered pure worker allowed")
    from .lineage167_source import worker as pure_worker
    return pure_worker(context, name)


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "worker": raise SystemExit(worker(context, sys.argv[2]))
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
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
