"""Guarded finite repo-cache retirement; existing cleanup owns deletion."""
from datetime import datetime, timezone
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

from tools.q121_runtime import carry167_capacity_lane as base
from tools.q121_runtime import carry167_capacity_recovery as controller
from tools.q121_runtime import qualify as q
from . import carry167_queue_capacity as cache

ROOT = base.ROOT
ADMISSION = "docs/upgrades/q121-16/CARRY_QUEUE_CACHE_DEBIT_SUCCESSOR.md"
PARENT_ADMISSION = "docs/upgrades/q121-16/CARRY_QUEUE_CAPACITY_EXECUTION_ADMISSION.md"
OLD = ROOT / ".maturin/q121-16-7/attempt-001/carry-queue-capacity-02"
INPUTS = OLD.with_name("carry-queue-capacity-inputs-02")
INPUTS_SHA = "329873a7d2d06c057cc37d8229f3705737541f27845f8fa702e9368b8b38d900"
ANCESTORS = tuple(OLD.with_name(name) for name in ("carry-queue-capacity-01", "carry-queue-capacity-inputs-01"))
HELPERS = ("tests/q12116/carry167_queue_capacity.py", "tests/q12116/carry167_queue_capacity_runner.py")
TESTS = ("tests/q12116/test_carry167_queue_capacity.py",)
INDEX = "docs/upgrades/q121-16/carry_output_preparation_requalification_result.json"
INDEX_SHA = "a3531d5a5485c55b2ed5fc6344ecb8d29163277de6a0faeb419a9a41a9d29fb5"
ORDER = ("pure", "retire", "check")
DEADLINE = datetime(2026, 11, 16, 6, 30, 13, tzinfo=timezone.utc).timestamp()
LIMITS = dict(base.LIMITS, command_seconds=900, pure_seconds=180,
    retire_seconds=240, check_seconds=180, **{"cache-inventory_seconds":240})
_source, _spent, _resources = base.source_inventory, base.spent, base.resources


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-queue-capacity-03"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        cache.need(name in ORDER, "registered capacity command required")
        return [self.python, "-B", "-m", "tests.q12116.carry167_queue_capacity_runner", "worker", name]


def read(path):
    from tools.q121_runtime import campaign164_store as store
    return store.json_object(store.read_file(path.parent, path.name, 8 * 1024**2))


def source_inventory(context):
    result = _source(context)
    for name in (*HELPERS, PARENT_ADMISSION): result[name] = q.digest(context.root / name)
    return result


def previous():
    cache.need(q.digest(INPUTS / "inputs.json") == INPUTS_SHA, "exact cache recovery inputs required")
    value = read(INPUTS / "inputs.json")
    cache.need(q.digest(INPUTS / "source-preimages.json") == value["source_preimages_sha256"], "old source preimages differ")
    for name, sha in value["refs"].items(): cache.need(q.digest(ROOT / name) == sha, "old cache evidence changed")
    return value


def spent(context, *, permit_failure=False):
    return previous()["prior_charged_seconds"] + 60 + _spent(context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    value = _resources(context, entry=entry)
    value["combined_retained_bytes"] = base.retained_allocation((*ANCESTORS, OLD, INPUTS, context.lane))
    cache.need(value["combined_retained_bytes"] <= 32 * 1024**2, "combined cache-retirement retained cap")
    return value


def configure():
    controller.ORDER, controller.TESTS, controller.ADMISSION = ORDER, TESTS, ADMISSION
    controller.DEADLINE, controller.LIMITS = DEADLINE, LIMITS
    controller.configure()
    base.source_inventory, base.spent, base.resources = source_inventory, spent, resources


def current_receipt():
    from tools.q121_runtime.carry167_requalification_receipt import validate_current_preparation
    from tools.q121_runtime import carry167_full_lane as full
    cache.need(q.digest(ROOT / INDEX) == INDEX_SHA, "exact current receipt index required")
    index = read(ROOT / INDEX)
    value = read(ROOT / index["current_receipt"]["path"])
    canonical = full.source_inventory(full.Context("prepare", root=ROOT))
    validate_current_preparation(ROOT, index["current_receipt"], current_source_pins=canonical,
        historical_seal_sha256=value["historical_seal_sha256"], historical_result_sha256=value["historical_result_sha256"])
    return index


def seal(context, *, writers_done):
    cache.need(writers_done and not context.lane.exists() and time.time() + 120 < DEADLINE,
        "finished writers and fresh capacity lane required")
    cache.need(q.digest(ROOT / INDEX) == INDEX_SHA, "exact current receipt authority required")
    index = read(ROOT / INDEX)
    old_seal = read(ROOT / index["seal"]["path"])
    cache.need(q.digest(ROOT / index["seal"]["path"]) == index["seal"]["sha256"], "current receipt source seal changed")
    source = source_inventory(context)
    pins = {name:q.digest(ROOT / name) for name in old_seal["pins"]}
    pins.update(source)
    pins[INDEX] = INDEX_SHA
    old = read(OLD / "seal.json")
    images = read(INPUTS / "source-preimages.json")
    history = previous()
    for name, sha in old["pins"].items():
        if name in (*HELPERS, *TESTS):
            cache.need(images[name]["sha256"] == sha, "exact changed-source preimage required")
        else: cache.need(q.digest(ROOT / name) == sha, "unrelated cache dependency changed")
    for path in (INPUTS / "inputs.json", INPUTS / "source-preimages.json"):
        pins[str(path.relative_to(ROOT))] = q.digest(path)
    pins.update(history["refs"])
    architecture = read(OLD / "commands/architecture/custody.json")
    cache.need(architecture["status"] == "PASS" and architecture["controller_receipt_sha256"]
        == q.digest(OLD / "commands/architecture/receipt.json"), "exact unchanged architecture PASS required")
    failure = read(OLD / "commands/retire/custody.json")
    log = (OLD / "commands/retire/command.log").read_text()
    cache.need(failure["status"] == "FAIL_RETAINED" and failure["stop_reason"] == "ValueError: COMMAND_NONZERO"
        and log.endswith("ValueError: nonterminal ingress command; no implicit retry\n")
        and not (OLD / "cache-retirement/cleanup/entry.json").exists()
        and not (OLD / "cache-retirement/cleanup/receipt.json").exists(), "exact premutation debit failure required")
    for path in (Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    state = base.resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.queue_cache.v1", pins=pins,
        source_pins=source, tests=TESTS, commands={n:context.command(n) for n in ORDER}, deadline=DEADLINE,
        limits=LIMITS, all_writers_done=True, resources=state, financial_calls_authorized=0,
        administrative_booking_seconds=60, prior_charged_seconds=history["prior_charged_seconds"],
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_REPRODUCIBLE_CACHE_NO_FINANCE", resources=state)


def protected(sealed):
    return tuple(ROOT / name for name in sealed["pins"])


def plan_for(context):
    folder = OLD / "commands/cache-inventory"
    receipt, custody = read(folder / "receipt.json"), read(folder / "custody.json")
    reference = folder / "reference.json"
    cache.need(receipt["status"] == custody["status"] == "PASS"
        and custody["controller_receipt_sha256"] == q.digest(folder / "receipt.json")
        and custody["evidence_pins"].get(str(reference.relative_to(ROOT))) == q.digest(reference)
        and read(reference)["plan_sha256"] == q.digest(OLD / "inventory.json"), "qualified exact inventory required")
    plan = read(OLD / "inventory.json")
    for name in plan["roots"]: cache.allowed_root(Path(name), ROOT)
    return plan


def retire(context, sealed, owner):
    from tools.q121_runtime.controller_native import cleanup as cleanup_module
    plan = plan_for(context)
    cache.need(list(map(str, cache.candidates(ROOT))) == plan["roots"], "cache discovery changed")
    cache.unchanged(plan, protected=protected(sealed))
    folder = context.lane / "cache-retirement"
    folder.mkdir()
    pins = dict(sealed["pins"])
    q.save(folder / "seal.json", dict(pins=pins, plan_sha256=q.digest(OLD / "inventory.json")))
    child = SimpleNamespace(root=ROOT, lane=folder, roots=tuple(map(Path, plan["roots"])))
    def verify(_):
        controller.verify(context)
        return read(folder / "seal.json")
    def state(_):
        value = base.resources(context)
        if any(root.exists() for root in child.roots): cache.unchanged(plan, protected=protected(sealed))
        return value
    @contextmanager
    def inherited(path, *, phase, command):
        cache.need(path == ROOT / ".maturin/q121-runtime-owner.lock" and phase == "controller-native-cleanup"
            and command == "host-verified registered scratch cleanup", "exact delegated cleanup owner scope required")
        with cache.borrowed_owner(path, owner) as proof:
            q.save(context.lane / "commands/retire/inherited-lock.json", proof)
            yield proof
    original = cleanup_module.runtime_owner
    cleanup_module.runtime_owner = inherited
    entry = read(context.lane / "commands/retire/entry.json")
    try:
        result = cleanup_module.cleanup(child, verify_seal=verify, resource_state=state,
            debit=lambda _, **kw:cache.active_debit(entry, context.command("retire"), now=time.time(),
                deadline=DEADLINE, cap=LIMITS["command_seconds"]))
    finally:
        cleanup_module.runtime_owner = original
    cache.need(result["status"] == "PASS_HOST_VERIFIED_CLEANUP", "cache retirement failed; retained")
    cache.need(all(not root.exists() for root in child.roots), "registered cache root remains")
    q.save(context.lane / "commands/retire/reference.json", dict(cleanup_sha256=q.digest(folder / "cleanup/receipt.json"),
        plan_sha256=q.digest(OLD / "inventory.json"), last_link_allocated_bytes=plan["last_link_allocated_bytes"]))


def check(context, sealed):
    plan = plan_for(context)
    cache.need(all(not Path(root).exists() for root in plan["roots"]), "retired cache root returned")
    row = read(context.lane / "cache-retirement/cleanup/receipt.json")
    cache.need(row["status"] == "PASS_HOST_VERIFIED_CLEANUP", "host retirement proof required")
    current_receipt()
    q.save(context.lane / "commands/check/result.json", dict(status="PASS_RETIRED_CACHE_CURRENT_PREPARATIONS_NOT_STUDY",
        roots_absent=len(plan["roots"]), last_link_allocated_bytes=plan["last_link_allocated_bytes"],
        observed_free_delta_bytes=row["observed_free_delta_bytes"], current_receipt=read(ROOT / INDEX)["current_receipt"],
        resources=base.resources(context), financial_calls=0))


def worker(context, name):
    sealed = controller.verify(context)
    out = context.lane / "commands" / name
    entry, owner = read(out / "entry.json"), read(ROOT / ".maturin/q121-runtime-owner.lock")
    cache.need(name in set(ORDER) - {"architecture"} and not (out / "receipt.json").exists()
        and time.time() < DEADLINE and entry["command"] == context.command(name)
        and entry["python_financial_calls_authorized"] == 0
        and owner == dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name)),
        "live zero-account capacity worker required")
    if name == "pure":
        from tools.q121_runtime.packet_a_source import NoNative, no_runtime_io
        sys.meta_path.insert(0, NoNative())
        sys.addaudithook(no_runtime_io)
        from tools.q121_runtime.packet_native.worker import pure
        return pure(context)
    from tools.q121_runtime.packet_a_source import NoNative
    from tools.q121_runtime.carry167_live_capture_lane import CaptureSourceBoundary
    native, execution = NoNative(), CaptureSourceBoundary()
    sys.meta_path[:0] = [native, execution]
    try:
        if name == "retire": retire(context, sealed, owner)
        else: check(context, sealed)
    finally:
        execution.verify_loaded()
        q.save(out / "boundary.json", dict(native=native.denied, execution=execution.denied, financial_calls=0))
        cache.need(not native.denied and not execution.denied, "no-finance cache boundary violated")
    return 0


def main():
    configure()
    context, name = Context(), sys.argv[1]
    if name == "worker": return worker(context, sys.argv[2])
    if name == "seal": result = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "cleanup": result = base.cleanup(context)
    else: result = base.run(context, name)
    print(json.dumps({k:v for k,v in result.items() if k not in {"pins", "source_pins", "evidence_pins"}}, sort_keys=True), flush=True)
    return int(result["status"].startswith("FAIL"))


if __name__ == "__main__": raise SystemExit(main())
