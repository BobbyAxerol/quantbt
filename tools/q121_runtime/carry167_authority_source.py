"""Source-only qualification of the existing Carry runtime entry authority."""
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
ADMISSION = "docs/upgrades/q121-16/CARRY_RUNTIME_AUTHORITY_SOURCE_ADMISSION.md"
DEADLINE = datetime(2026, 11, 16, 1, 10, 20, tzinfo=timezone.utc).timestamp()
ORDER = ("pure", "architecture")
TESTS = tuple("tests/q12116/" + name + ".py" for name in (
    "test_carry167_full_lane", "test_carry167_full_preparation",
    "test_carry167_preparation_history", "test_carry167_preparation_recovery", "test_controller_source_timeout"))
LIMITS = dict(base.LIMITS, command_seconds=650, pure_seconds=540, retained_bytes=32 * 1024**2)
PRIOR = tuple(ROOT / f".maturin/q121-16-7/attempt-001/carry-authority-source-0{n}" for n in (1, 2, 3, 4))
_resources = base.resources


def resources(context, *, entry=False):
    state = _resources(context, entry=entry)
    combined = base.retained_allocation((*PRIOR, context.lane))
    if combined > LIMITS["retained_bytes"]:
        raise ValueError("combined Carry authority retained cap exceeded")
    return dict(state, combined_retained_bytes=combined)


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-authority-source-05"
    def source_pure_timeout(self): return LIMITS["pure_seconds"]
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered Carry authority source command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_authority_source", "worker", name]


def configure():
    controller.ORDER, controller.TESTS, controller.ADMISSION = ORDER, TESTS, ADMISSION
    controller.DEADLINE, controller.LIMITS = DEADLINE, LIMITS
    controller.configure()
    base.resources = resources


def seal(context, *, writers_done):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired Carry authority lane required")
    source, dependencies = base.source_inventory(context), base.python_dependencies()
    if not all(name in source for name in (*TESTS, ADMISSION)):
        raise ValueError("complete current source/test roster required")
    wheel = ROOT / ".maturin/q121-16-7/attempt-001/legacy-target-public-01/wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl"
    expected = "1913a40caa649dfc866c134e4dad055bf95e3d5007ddc9c2f676d3e3fb43f4f0"
    if q.digest(wheel) != expected: raise ValueError("protected exact native artifact changed")
    pins = {**source, **dependencies["pins"], str(wheel.relative_to(ROOT)): expected}
    for lane in PRIOR:
        for name in ("seal.json", "commands/pure/receipt.json", "commands/pure/custody.json", "cleanup/receipt.json"):
            if not (lane / name).is_file(): raise ValueError("complete prior operational custody required")
    prior_files = [p for lane in PRIOR for p in lane.rglob("*")
        if p.is_file() and not p.is_relative_to(lane / "scratch")]
    for path in prior_files:
        if path.is_symlink(): raise ValueError("regular retained preimage required")
        pins[str(path.relative_to(ROOT))] = q.digest(path)
    previous_seal = json.loads((PRIOR[1] / "seal.json").read_bytes())
    previous = json.loads((PRIOR[1] / "commands/pure/test-results.json").read_bytes())
    reused_file = "tests/q12116/test_carry167_coordinator.py"
    reused = tuple(node for node in previous["collected"] if node.startswith(reused_file + "::"))
    if len(reused) != 31 or previous["collection_errors"] or previous["boundary_denials"]:
        raise ValueError("complete original coordinator collection required for reuse")
    for node in reused:
        reports = [r for r in previous["reports"] if r["nodeid"] == node]
        if (len(reports) != 3 or {r["when"] for r in reports} != {"setup", "call", "teardown"}
                or any(r["outcome"] != "passed" for r in reports)):
            raise ValueError("all three original node reports must PASS")
    for name in (reused_file, "tools/q121_runtime/carry167_coordinator.py",
                 "src/quantbt/optimization/work_capture.py"):
        if q.digest(ROOT / name) != previous_seal["source_pins"][name]:
            raise ValueError("reused coordinator dependency drift")
        pins[name] = q.digest(ROOT / name)
    for path in (Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    state = base.resources(context, entry=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.carry_authority_source.v1",
        source_pins=source, pins=pins, tests=TESTS, commands={name: context.command(name) for name in ORDER},
        deadline=DEADLINE, limits=LIMITS, all_writers_done=True, resources=state,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        dependencies=dependencies["versions"], financial_calls_authorized=0,
        prior_lanes=[str(p.relative_to(ROOT)) for p in PRIOR], prior_seconds_reserved=550,
        reused_pass_nodes=reused, reuse_scope="UNCHANGED_EXACT_COORDINATOR_TEST_AND_PRODUCER_SOURCE",
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        native_owner_qualification=False, whole_study_qualification=False))
    return dict(status="SEALED_CARRY_AUTHORITY_SOURCE", pins=len(pins), resources=state)


def worker(context, name):
    controller.verify(context)
    out = context.lane / "commands" / name
    entry = json.loads((out / "entry.json").read_bytes())
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name != "pure" or (out / "receipt.json").exists() or time.time() >= DEADLINE
            or entry["command"] != context.command(name) or entry["python_financial_calls_authorized"] != 0
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live admitted zero-account Carry source worker required")
    from .lineage167_source import worker as source_worker
    return source_worker(context, name)


def main():
    configure()
    context, name = Context(), sys.argv[1]
    if name == "seal": result = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker": return worker(context, sys.argv[2])
    elif name == "cleanup": result = base.cleanup(context)
    else: result = base.run(context, name)
    print(json.dumps({k: v for k, v in result.items() if k not in {"pins", "source_pins", "evidence_pins"}}, sort_keys=True), flush=True)
    return int(result["status"].startswith("FAIL"))


if __name__ == "__main__": raise SystemExit(main())
