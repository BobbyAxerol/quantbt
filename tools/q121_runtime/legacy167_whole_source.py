"""Source-only legacy whole-work qualification over existing shared gates."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time

from . import carry167_capacity_lane as base
from . import carry167_capacity_recovery as controller
from . import qualify as q

ROOT = base.ROOT
ADMISSION = "docs/upgrades/q121-16/LEGACY_WHOLE_WORK_JOIN_ADMISSION.md"
DEADLINE = datetime(2026, 11, 16, 1, 3, 36, tzinfo=timezone.utc).timestamp()
ORDER = ("pure", "architecture")
TESTS = tuple("tests/q12116/" + name + ".py" for name in (
    "test_source_work_plan", "test_scalar_deployment_lineage", "test_legacy_work_ledger",
    "test_work_capture", "test_work_lineage", "test_wfo_lineage_wiring", "test_work_telemetry",
    "test_legacy_work_capture", "test_legacy_bridge_wiring", "test_legacy_native_bridge",
    "test_financial_work_ledger"))
LIMITS = dict(base.LIMITS, command_seconds=830, pure_seconds=600)
PRIOR = ROOT / ".maturin/q121-16-7/attempt-001/legacy-whole-work-source-01"
_resources = base.resources


def resources(context, *, entry=False):
    state = _resources(context, entry=entry)
    combined = base.retained_allocation((PRIOR, context.lane))
    if combined > LIMITS["retained_bytes"]:
        raise ValueError("combined legacy source retained cap exceeded")
    return dict(state, combined_retained_bytes=combined)


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/legacy-whole-work-source-02"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered legacy whole-work source command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.legacy167_whole_source", "worker", name]


def configure():
    controller.ORDER, controller.TESTS, controller.ADMISSION = ORDER, TESTS, ADMISSION
    controller.DEADLINE, controller.LIMITS = DEADLINE, LIMITS
    controller.configure()
    base.resources = resources


def seal(context, *, writers_done):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired legacy whole-work lane required")
    source, dependencies = base.source_inventory(context), base.python_dependencies()
    if not all(name in source for name in (*TESTS, ADMISSION)):
        raise ValueError("complete current source/test roster required")
    wheel = ROOT / ".maturin/q121-16-7/attempt-001/legacy-target-public-01/wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl"
    expected = "1913a40caa649dfc866c134e4dad055bf95e3d5007ddc9c2f676d3e3fb43f4f0"
    if q.digest(wheel) != expected: raise ValueError("protected exact native artifact changed")
    pins = {**source, **dependencies["pins"], str(wheel.relative_to(ROOT)): expected}
    document = "docs/actual_work_telemetry.md"
    pins[document] = q.digest(ROOT / document)
    prior_files = [PRIOR / name for name in ("seal.json", "commands/pure/receipt.json",
        "commands/pure/custody.json", "commands/pure/test-results.json", "cleanup/receipt.json")]
    prior_files += [p for p in (PRIOR / "preimages").rglob("*") if p.is_file()]
    if len(prior_files) != 9:
        raise ValueError("complete original receipt and four source preimages required")
    for path in prior_files:
        if path.is_symlink(): raise ValueError("regular retained preimage required")
        pins[str(path.relative_to(ROOT))] = q.digest(path)
    for path in (Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    state = base.resources(context, entry=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.legacy_whole_source.v1",
        source_pins=source, pins=pins, tests=TESTS, commands={name: context.command(name) for name in ORDER},
        deadline=DEADLINE, limits=LIMITS, all_writers_done=True, resources=state,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        dependencies=dependencies["versions"], financial_calls_authorized=0,
        prior_lane=str(PRIOR.relative_to(ROOT)), prior_seconds_reserved=70,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        native_owner_qualification=False, whole_study_qualification=False))
    return dict(status="SEALED_LEGACY_WHOLE_SOURCE", pins=len(pins), resources=state)


def worker(context, name):
    controller.verify(context)
    out = context.lane / "commands" / name
    entry = json.loads((out / "entry.json").read_bytes())
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name != "pure" or (out / "receipt.json").exists() or time.time() >= DEADLINE
            or entry["command"] != context.command(name) or entry["python_financial_calls_authorized"] != 0
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live admitted zero-account whole-work worker required")
    from .lineage167_source import worker as source_worker
    return source_worker(context, name)


def main():
    configure()
    context, name = Context(), sys.argv[1]
    if name == "seal": result = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker": return worker(context, sys.argv[2])
    elif name == "cleanup": result = base.cleanup(context)
    else: result = base.run(context, name)
    print(json.dumps({k: v for k, v in result.items() if k not in {"pins", "source_pins"}}, sort_keys=True), flush=True)
    return int(result["status"].startswith("FAIL"))


if __name__ == "__main__": raise SystemExit(main())
