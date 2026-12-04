"""Bounded exact historical evidence recovery; no financial execution authority."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import carry167_capacity_lane as base
from . import qualify as q

ROOT = base.ROOT
ADMISSION = "docs/upgrades/q121-16/CARRY_CAPACITY_RECOVERY_ADMISSION.md"
OPERATION = "docs/upgrades/q121-16/CARRY_IMMUTABLE_DEDUP_OPERATION.md"
OLD = ROOT / ".maturin/q121-16-7/attempt-001/carry-capacity-inventory-04"
DEADLINE = datetime(2026, 11, 15, 23, 23, 28, tzinfo=timezone.utc).timestamp()
ORDER = ("pure", "architecture", "plan", "dedup")
TESTS = ("tests/q12116/test_carry167_immutable_dedup.py",)
LIMITS = dict(base.LIMITS, command_seconds=1200, plan_seconds=120, dedup_seconds=300)
INVENTORY_SHA = "2a0a6666c7e4e0b7261c7b1d93e78e7cbbab102733712e015b18a993f620c97b"


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-capacity-recovery-01"
    @property
    def order(self): return ORDER
    @property
    def tests(self): return TESTS
    def command(self, name):
        if name not in ORDER: raise ValueError("registered recovery command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_capacity_recovery", "worker", name]


def configure():
    base.ORDER, base.TESTS, base.ADMISSION = ORDER, TESTS, ADMISSION
    base.DEADLINE, base.LIMITS = DEADLINE, LIMITS
    base.verify = verify


def verify(context):
    value = json.loads((context.lane / "seal.json").read_bytes())
    if (value["commands"] != {n: context.command(n) for n in ORDER}
            or value["tests"] != list(TESTS) or value["deadline"] != DEADLINE
            or value["limits"] != LIMITS or not value["all_writers_done"]
            or value["source_pins"] != base.source_inventory(context)):
        raise ValueError("recovery registration/source drift")
    for name, sha in value["pins"].items():
        path = context.root / name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("recovery protected dependency drift: " + name)
    return value


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("new unexpired recovery lane with finished writers required")
    if Path(sys.prefix) != context.root / ".venv": raise ValueError("current offline interpreter required")
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(context.root))], check=True)
    source, deps = base.source_inventory(context), base.python_dependencies()
    pins = {**source, **deps["pins"], OPERATION: q.digest(context.root / OPERATION)}
    for name in ("inventory.json.gz", "inventory-output.json", "commands/inventory/receipt.json",
                 "commands/inventory/custody.json", "cleanup/receipt.json"):
        path = OLD / name
        pins[str(path.relative_to(context.root))] = q.digest(path)
    if q.digest(OLD / "inventory.json.gz") != INVENTORY_SHA:
        raise ValueError("exact authenticated historical inventory required")
    for path in (Path(context.python).resolve(), context.root / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    before = base.resources(context, entry=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.capacity_recovery_lane.v1",
        pins=pins, source_pins=source, tests=TESTS, commands={n: context.command(n) for n in ORDER},
        deadline=DEADLINE, started_at=time.time(), limits=LIMITS, all_writers_done=True,
        dependencies=deps["versions"], resources=before, cleanup_inventory=[str(p) for p in context.roots],
        convention="SEALED_READ_ONLY_HISTORICAL_EVIDENCE", financial_calls_authorized=0))
    return dict(status="SEALED_CAPACITY_RECOVERY", pins=len(pins), resources=before)


def host_check(out):
    from .cleanup import host_owners
    roots = tuple(ROOT / name for name in base.TARGETS)
    checked, busy = host_owners(roots)
    q.save(out / "host-owners.json", dict(host_pids_checked=checked, busy_pids=busy,
        roots=list(map(str, roots))))
    if busy: raise ValueError("historical evidence still has active owners")
    return roots


def worker(context, name):
    from .joint166_full_inputs import isolated_packages
    from .joint166_source_boundary import SourceExecutionBoundary
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    verify(context)
    out = context.lane / "commands" / name
    entry = json.loads((out / "entry.json").read_bytes())
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name not in {"pure", "plan", "dedup"} or time.time() >= DEADLINE
            or (out / "receipt.json").exists() or entry["command"] != context.command(name)
            or entry["python_financial_calls_authorized"] != 0
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live admitted recovery worker required")
    isolated_packages(ROOT)
    native, financial = NoNative(), SourceExecutionBoundary()
    sys.meta_path[:0] = [native, financial]
    sys.addaudithook(no_runtime_io)
    try:
        if name == "pure":
            from .packet_native.worker import pure
            return pure(context)
        from .carry167_immutable_dedup import build_plan, execute
        roots = host_check(out)
        if name == "plan":
            from types import SimpleNamespace
            inventory = base.load_inventory(SimpleNamespace(lane=OLD))
            plan = build_plan(inventory, roots)
            if not plan["groups"]: raise ValueError("no exact eligible immutable groups")
            q.save(context.lane / "plan.json", plan)
            if (context.lane / "plan.json").stat().st_size > 24 * 1024**2:
                raise ValueError("complete exact plan exceeds cap; retained")
            q.save(context.lane / "operation-authority.json", dict(
                schema="quantbt.q121167.immutable_dedup_authority.v1", plan_sha256=q.digest(context.lane / "plan.json"),
                original_inventory_sha256=INVENTORY_SHA, supplement_sha256=q.digest(ROOT / OPERATION),
                groups=len(plan["groups"]), paths=sum(len(g["paths"]) for g in plan["groups"]),
                potential_allocated_savings_bytes=plan["potential_allocated_savings_bytes"],
                live_metadata_change_explicit=True, financial_calls_authorized=0))
            q.save(out / "plan-output.json", dict(plan_sha256=q.digest(context.lane / "plan.json"),
                authority_sha256=q.digest(context.lane / "operation-authority.json")))
            return 0
        prior = context.lane / "commands/plan"
        custody = json.loads((prior / "custody.json").read_bytes())
        proof = prior / "plan-output.json"
        output = json.loads(proof.read_bytes())
        if (custody["status"] != "PASS"
                or custody["controller_receipt_sha256"] != q.digest(prior / "receipt.json")
                or custody["evidence_pins"].get(str(proof.relative_to(ROOT))) != q.digest(proof)
                or output != dict(plan_sha256=q.digest(context.lane / "plan.json"),
                                  authority_sha256=q.digest(context.lane / "operation-authority.json"))):
            raise ValueError("exact successful plan custody required")
        authority = json.loads((context.lane / "operation-authority.json").read_bytes())
        if (authority["plan_sha256"] != q.digest(context.lane / "plan.json")
                or authority["original_inventory_sha256"] != INVENTORY_SHA
                or authority["supplement_sha256"] != q.digest(ROOT / OPERATION)):
            raise ValueError("exact prepublished operation authority differs")
        plan = json.loads((context.lane / "plan.json").read_bytes())
        before = base.resources(context)
        journal = context.lane / "dedup-events.jsonl"
        with journal.open("x") as stream:
            def emit(value):
                stream.write(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
                if stream.tell() > 16 * 1024**2: raise ValueError("full event journal exceeds cap; retained")
            remaining = min(240, entry["timeout"] - (time.time() - entry["started_at"]) - 30,
                DEADLINE - time.time() - 30)
            if remaining <= 5: raise ValueError("operation/exit allowance exhausted")
            result = execute(plan, emit=emit, deadline=time.monotonic() + remaining)
        result["resources_before"] = before
        result["resources_after"] = base.resources(context)
        result["observed_free_delta_bytes"] = result["resources_after"]["free_bytes"] - before["free_bytes"]
        q.save(context.lane / "result.json", result)
        if result["status"] != "PASS_IMMUTABLE_EVIDENCE_DEDUP":
            raise ValueError("immutable dedup incomplete; full prefix retained")
        return 0
    finally:
        financial.verify_loaded()
        q.save(out / "boundary.json", dict(native=native.denied, financial=financial.denied, io=IO_DENIALS))
        if native.denied or financial.denied or IO_DENIALS:
            raise ValueError("recovery no-finance boundary violated")


def main():
    configure()
    context, name = Context(), sys.argv[1]
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker": return worker(context, sys.argv[2])
    elif name == "cleanup": value = base.cleanup(context)
    else: value = base.run(context, name)
    print(json.dumps({k: v for k, v in value.items() if k not in {"pins", "source_pins", "evidence_pins"}}, sort_keys=True), flush=True)
    return int(value["status"].startswith("FAIL"))


if __name__ == "__main__": raise SystemExit(main())
