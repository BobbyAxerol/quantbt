"""Prospective fixed Carry controls with source, artifact and resource gates."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .carry167_pilot_inputs import CASES
from .controller_controls_source import allocated
from .lineage167_public_lane import Context as Base
from .final166_visual_lane import verify as verify_source

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / ".maturin/q121-16-7/attempt-001"
BUILD = BASE / "native-work-public-01"
PACK = ROOT / ".maturin/q121-16-3/attempt-001/market-pack"
REVIEW = PACK.parent / "market-facts-review-v3.json"
ADMISSION = "docs/upgrades/q121-16/CARRY_CURRENT_PILOT_ADMISSION.md"
ORDER = ("pure", "architecture", "stage", "surface", "prepare", *("control-" + c for c in CASES), "reconcile")
GRANTS = {"control-" + c: 1 for c in CASES}
TESTS = ("tests/q12116/test_carry167_pilot_admission.py", "tests/q12116/test_joint166_archive.py",
         "tests/q12116/test_joint166_archive_v2.py", "tests/q12116/test_joint166_archive_v2_integrity.py")
DEADLINE = datetime(2026, 11, 15, 10, 0, tzinfo=timezone.utc).timestamp()
WHEEL = "e18239bc0f8637ba60c0805f7254e8cc9b73f4c94570ca2149a44807e4145903"


def verify(context):
    sealed = verify_source(context)
    folder = context.lane / "commands/prepare"
    receipt = folder / "receipt.json"
    if receipt.is_file():
        row = json.loads(receipt.read_bytes())
        log = folder / "command.log"
        if row["status"] != "PASS" or row["source_unchanged"] is not True or q.digest(log) != row["log_sha256"]:
            raise ValueError("qualified immutable Carry preparation receipt/log required")
        prefix = "Q121_CARRY_INPUT_PROOF "
        proofs = [json.loads(line[len(prefix):]) for line in log.read_text().splitlines() if line.startswith(prefix)]
        if (len(proofs) != 1 or proofs[0] != dict(prepared_sha256=q.digest(context.lane / "prepared.json"),
                roundtrip_sha256=q.digest(context.lane / "input-roundtrip.json"))):
            raise ValueError("Carry prepared input proof drift or missing log binding")
    return sealed


class Context(Base):
    @property
    def lane(self): return BASE / "carry-current-fixed-01"
    @property
    def order(self): return ORDER
    @property
    def tests(self): return TESTS

    def command(self, name):
        if name not in ORDER: raise ValueError("registered fixed Carry pilot command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_pilot_lane", "worker", name]

    def rss_limit(self, name): return (512 if name in ("pure", "architecture") else 2048) * 1024**2


def lanes(context): return (context.lane,)


def spent(context, *, permit_failure=False):
    total = 0.
    for path in (context.lane / "commands").glob("*/entry.json"):
        receipt = path.with_name("receipt.json")
        if not receipt.is_file(): raise ValueError("nonterminal Carry pilot command; no implicit retry")
        row = json.loads(receipt.read_bytes())
        if not permit_failure and (row["status"] != "PASS" or not row["source_unchanged"]):
            raise ValueError("Carry pilot failure retained; stop before successor")
        total += row["wall_seconds"]
    return total


def allowance(context, name, sealed, debit):
    remaining = min(1800 - debit - 30, sealed["deadline"] - time.time() - 30)
    if name in ("pure", "architecture", "prepare"):
        source = sum(json.loads(p.read_bytes())["wall_seconds"] for n in ("pure", "architecture", "prepare")
            for p in (context.lane / "commands" / n).glob("receipt.json"))
        remaining = min(remaining, 600 - source)
    if name in GRANTS and remaining < 120: raise ValueError("whole Carry control and exit budget required")
    value = min(120 if name in GRANTS else 180, remaining)
    if value < 5: raise ValueError("Carry pilot budget exhausted")
    return value


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
        if row.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    forecast = max(0, 512 * 1024**2 - scratch) + max(0, 128 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > 512 * 1024**2 or retained > 128 * 1024**2):
        raise ValueError("CURRENT_CARRY_PILOT_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained, new_forecast_bytes=forecast)


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired Carry lane and finished writers required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "examples", "tools", *TESTS, ADMISSION,
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins = {name: q.digest(ROOT / name) for name in names if name and (ROOT / name).is_file()}
    for folder in (PACK, BUILD / "commands/native-build", BUILD / "wheels"):
        if not folder.is_dir(): raise ValueError("existing qualified source/artifact directory required")
        for path in folder.rglob("*"):
            if path.is_symlink(): raise ValueError("regular original market/artifact files required")
            if path.is_file(): pins[str(path.relative_to(ROOT))] = q.digest(path)
    pins[str(REVIEW.relative_to(ROOT))] = q.digest(REVIEW)
    pins[str(Path(context.python).resolve())] = q.digest(Path(context.python).resolve())
    row = json.loads(context.native_receipt.read_bytes())
    wheel = list(context.wheels.glob("*.whl"))
    if (row["status"] != "PASS" or row["source_unchanged"] is not True or row["exit_code"] != 0
            or q.digest(context.native_receipt.with_name("command.log")) != row["log_sha256"]
            or q.digest(context.native_pins) != row["rust_pins_sha256"]
            or len(wheel) != 1 or q.digest(wheel[0]) != WHEEL
            or row["output_wheels"] != {str(wheel[0].relative_to(ROOT)): WHEEL}):
        raise ValueError("exact qualified native build/wheel required")
    native_pins = json.loads(context.native_pins.read_bytes())
    if any(q.digest(ROOT / name) != sha for name, sha in native_pins.items()):
        raise ValueError("native source changed since exact wheel")
    source_revision = hashlib.sha256(json.dumps({p: sha for p, sha in pins.items() if p.startswith("src/")},
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir(parents=True, exist_ok=False)
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.current_carry_pilot.v1", pins=pins,
        start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T09:00:00Z", all_writers_done=True,
        python_producer_revision=source_revision, previous_actual_native_invocations=0,
        financial_attempt_grants=GRANTS, cases=CASES, optimizer_proposals=0,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        commands={name: context.command(name) for name in ORDER}, tests=TESTS, resources=before,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        limits=dict(command_seconds=1800, source_seconds=600, native_per_case_seconds=120,
            retained_bytes=128 * 1024**2, scratch_bytes=512 * 1024**2),
        existing_evidence_recharged=False, whole_study_qualified=False))
    verify(context)
    return dict(status="SEALED_EIGHT_FIXED_CARRY_PILOT_GATES", resources=before, pins=len(pins))


if __name__ == "__main__":
    context = Context()
    name = sys.argv[1]
    if name == "worker":
        from .carry167_pilot_worker import worker
        verify(context)
        raise SystemExit(worker(context, sys.argv[2]))
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=verify, resource_state=resources, debit=spent)
    else:
        from . import lineage167_public_run as run
        from .domains166_signal import run_guarded
        run.GRANTS, run.ORDER, run.lanes, run.resources, run.spent, run.verify, run.allowance = (
            GRANTS, ORDER, lanes, resources, spent, verify, allowance)
        value = run_guarded(lambda: run.run(context, name))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
