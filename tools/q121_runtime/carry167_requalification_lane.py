"""Gated complete-preparation source/cold qualification; zero financial authority."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

from . import carry167_capacity_lane as base
from . import carry167_capacity_recovery as controller
from . import carry167_full_lane as full
from . import qualify as q

ROOT = base.ROOT
ADMISSION = "docs/upgrades/q121-16/CARRY_COMPLETE_PREPARATION_REQUALIFICATION_ADMISSION.md"
INDEX = "docs/upgrades/q121-16/carry_preparation_completion_result.json"
INDEX_SHA = "c20d709838906138c5b86b66d4ec8ecc07ace1767ed5ce8fc865dd6fda3ae45a"
AUDIT = "docs/upgrades/q121-16/carry_preparation_all_pin_audit.json"
AUDIT_SHA = "67b70d401240fbebe7ed7aaa4f4b70692c8a033992c773680fdd722b4ccf8c92"
DEADLINE = datetime(2026, 11, 16, 2, 22, 46, tzinfo=timezone.utc).timestamp()
ORDER = ("pure", "architecture", "cold", "publish", "check")
TESTS = tuple("tests/q12116/" + name + ".py" for name in (
    "test_carry167_complete_preparation", "test_carry167_preparation_dependencies",
    "test_carry167_requalification_receipt", "test_carry167_full_lane", "test_controller_source_timeout"))
LIMITS = dict(base.LIMITS, command_seconds=1200, pure_seconds=540,
    cold_seconds=180, publish_seconds=120, check_seconds=120)
_source_inventory = base.source_inventory


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-complete-requalification-01"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def source_pure_timeout(self): return LIMITS["pure_seconds"]
    def command(self, name):
        if name not in ORDER: raise ValueError("registered complete-preparation qualification command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_requalification_lane", "worker", name]


def preparation_source(context):
    return full.source_inventory(full.Context("prepare", root=context.root))


def source_inventory(context):
    return {**_source_inventory(context), **preparation_source(context)}


def configure():
    controller.ORDER, controller.TESTS, controller.ADMISSION = ORDER, TESTS, ADMISSION
    controller.DEADLINE, controller.LIMITS = DEADLINE, LIMITS
    controller.configure()
    base.source_inventory = source_inventory


def seal(context, *, writers_done):
    if not writers_done or context.lane.exists() or time.time() + 120 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired complete qualification lane required")
    if q.digest(ROOT / INDEX) != INDEX_SHA or q.digest(ROOT / AUDIT) != AUDIT_SHA:
        raise ValueError("authenticated historical completion/audit authority required")
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    index = full.read(ROOT / INDEX)
    original = full.read(ROOT / index["lane"] / "seal.json")
    if q.digest(ROOT / index["lane"] / "seal.json") != index["seal_sha256"]:
        raise ValueError("original complete preparation source seal changed")
    source, canonical, dependencies = source_inventory(context), preparation_source(context), full.python_dependencies()
    if not all(name in source for name in (*TESTS, ADMISSION)):
        raise ValueError("complete current test/source roster required")
    runtime = subprocess.check_output(["git", "show", "8ba5fd6:tools/q121_runtime/carry167_full_lane.py"], cwd=ROOT)
    grant_test = subprocess.check_output(["git", "show", "4f4bf4a:tests/q12116/test_carry167_full_lane.py"], cwd=ROOT)
    reviewed = full.read(ROOT / AUDIT)["source_census"]
    test_row = next(row for row in reviewed["changed"] if row["path"] == "tests/q12116/test_carry167_full_lane.py")
    if (hashlib.sha256(runtime).hexdigest() != original["source_pins"]["tools/q121_runtime/carry167_full_lane.py"]
            or hashlib.sha256(grant_test).hexdigest() != test_row["current_sha256"]):
        raise ValueError("authenticated runtime/test integration preimages required")
    pins = {**original["pins"], **dependencies["pins"], **source, INDEX:INDEX_SHA, AUDIT:AUDIT_SHA}
    for path in (Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    state = base.resources(context, entry=True)
    context.lane.mkdir()
    preimages = context.lane / "preimages.json"
    q.save(preimages, dict(runtime=runtime.decode("utf-8"), grant_test=grant_test.decode("utf-8")))
    pins[str(preimages.relative_to(ROOT))] = q.digest(preimages)
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.complete_requalification_lane.v1",
        source_pins=source, pins=pins, preparation_source_pins=canonical, tests=TESTS,
        commands={name:context.command(name) for name in ORDER}, deadline=DEADLINE, limits=LIMITS,
        all_writers_done=True, resources=state, financial_calls_authorized=0,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        dependencies=dependencies["versions"], cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_COMPLETE_PREPARATION_QUALIFICATION_NO_FINANCE", pins=len(pins), resources=state)


def main():
    configure()
    context, name = Context(), sys.argv[1]
    if name == "seal": result = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker":
        from .carry167_requalification_worker import worker
        return worker(context, sys.argv[2])
    elif name == "cleanup": result = base.cleanup(context)
    else: result = base.run(context, name)
    print(json.dumps({k:v for k,v in result.items() if k not in {"pins", "source_pins", "evidence_pins"}}, sort_keys=True), flush=True)
    return int(result["status"].startswith("FAIL"))


if __name__ == "__main__": raise SystemExit(main())
