"""Four bounded prospective role controls on the exact existing native wheel."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from . import carry167_live_pilot as old
from . import carry167_roles as roles
from .carry167_native_reference_lane import TESTS as REFERENCE_TESTS
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .final166_visual_lane import verify

ROOT = old.ROOT
GRANTS = {"control-" + name: 1 for name in roles.CASES}
ORDER = ("pure", "architecture", "stage", "surface", "prepare", *GRANTS, "reconcile")
TESTS = ("tests/q12116/test_carry167_roles.py", *REFERENCE_TESTS, "tests/q12116/test_carry167_live_pilot.py")
ADMISSION = "docs/upgrades/q121-16/CARRY_ROLE_ADMISSION.md"
MAP = "docs/upgrades/q121-16/LEGACY_NATIVE_OWNER_IMPLEMENTATION_MAP.md"
DEADLINE = datetime(2026, 11, 15, 16, 33, 43, tzinfo=timezone.utc).timestamp()


class Context(old.Context):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/carry-role-runtime-01"
    @property
    def order(self): return ORDER
    @property
    def tests(self): return TESTS
    def command(self, name):
        if name not in ORDER: raise ValueError("exact registered role command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_role_lane", "worker", name]


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    forecast = max(0, 512 * 1024**2 - scratch) + max(0, 128 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > 512 * 1024**2 or retained > 128 * 1024**2):
        raise ValueError("CARRY_ROLE_RUNTIME_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def allowance(context, name, sealed, debit):
    remaining = min(2400 - debit - 30, sealed["deadline"] - time.time() - 30)
    source_names = ("pure", "architecture", "prepare")
    if name in source_names:
        source = sum(json.loads(p.read_bytes())["wall_seconds"] for n in source_names
            for p in (context.lane / "commands" / n).glob("receipt.json"))
        remaining = min(remaining, 600 - source)
    slots = sum(json.loads(p.read_bytes()).get("financial_attempt_slots_debited", 0)
        for p in (context.lane / "commands").glob("*/entry.json"))
    current_debited = (context.lane / "commands" / name / "entry.json").is_file()
    if slots + (0 if current_debited else GRANTS.get(name, 0)) > 4:
        raise ValueError("four role account attempts exhausted")
    if name in GRANTS and remaining < 120: raise ValueError("full role and exit budget required")
    if remaining < 5: raise ValueError("role command budget exhausted")
    return min(120 if name in GRANTS else 180, remaining)


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired role lane required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", "examples", *TESTS, ADMISSION, MAP, "contracts/module_ownership.json",
        "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins = {n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()}
    if not all(n in pins for n in (*TESTS, MAP)): raise ValueError("complete role tests and finished sidecar map required")
    for folder in (old.OLD / "inputs", old.OLD / "commands/prepare", context.native_receipt.parent, context.wheels):
        for path in folder.rglob("*"):
            if path.is_symlink(): raise ValueError("original input/artifact link refused")
            if path.is_file(): pins[str(path.relative_to(ROOT))] = q.digest(path)
    for path in (old.OLD / "prepared.json", old.OLD / "input-roundtrip.json", context.native_pins, Path(context.python).resolve()):
        pins[str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)] = q.digest(path)
    from .lineage167_public_lane import native_identity
    native_identity(context)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    revision = hashlib.sha256(json.dumps({n: h for n, h in pins.items() if n.startswith("src/")},
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.carry_role_runtime.v1", pins=pins,
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T15:33:43Z", all_writers_done=True, resources=before,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        python_producer_revision=revision, financial_attempt_grants=GRANTS, previous_actual_native_invocations=0,
        financial_attempt_slots=4, params=roles.PARAMS, cases=roles.CASES, optimizer_proposals=0, builds=0,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        limits=dict(command_seconds=2400, source_seconds=600, per_command_seconds=180,
            rss_bytes=2 * 1024**3, retained_bytes=128 * 1024**2, scratch_bytes=512 * 1024**2)))
    return dict(status="SEALED_FOUR_CURRENT_REFERENCE_ROLE_CONTROLS", pins=len(pins), resources=before)


def worker(context, name):
    verify(context)
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name not in ORDER or name == "architecture" or time.time() >= DEADLINE
            or not (context.lane / "commands" / name / "entry.json").is_file()
            or owner != dict(pid=os.getppid(), phase="Q121-16.7-public-lineage", command=context.command(name))):
        raise ValueError("fresh role entry/owner/clock required")
    if name == "pure":
        from .carry167_live_capture_lane import CaptureSourceBoundary
        from .joint166_full_inputs import isolated_packages
        from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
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
            q.save(context.lane / "commands/pure/boundary.json", dict(native=native.denied, execution=execution.denied, io=IO_DENIALS))
            if native.denied or execution.denied or IO_DENIALS: raise ValueError("role pure execution boundary violated")
    if name == "stage":
        from .dust164_candidate import stage
        stage(context.native_receipt, receipt_path=context.candidate, target=context.roots[2], wheel_directory=context.wheels,
            require_output_seal=True, python=context.python, scope="FOUR_REFERENCE_ROLE_CONTROLS_NOT_INSTALLED_CORE")
        return 0
    if name == "surface":
        from .lineage167_public_worker import surface
        return surface(context)
    if name == "prepare":
        from .carry167_role_controls import prepare
        return prepare(context)
    if name in GRANTS:
        from .carry167_role_controls import execute
        return execute(context, name.removeprefix("control-"))
    if name == "reconcile":
        from .carry167_pilot_worker import _zero_account
        result = _zero_account(lambda: roles.reconcile({n: json.loads(
            (context.lane / "cases" / n / "result.json").read_bytes()) for n in roles.CASES}))
        q.save(context.lane / "reconciliation.json", result)
        return 0
    raise ValueError("registered role worker required")


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker": raise SystemExit(worker(context, sys.argv[2]))
    elif name == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=verify, resource_state=resources, debit=spent)
    else:
        from . import lineage167_public_run as run
        from .domains166_signal import run_guarded
        run.GRANTS, run.ORDER, run.lanes, run.resources, run.spent, run.verify, run.allowance = (
            GRANTS, ORDER, lambda c: (c.lane,), resources, spent, verify, allowance)
        value = run_guarded(lambda: run.run(context, name))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
