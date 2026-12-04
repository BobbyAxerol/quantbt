"""Fresh bounded field-wise metadata qualification; never financial authority."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from tools.q121_runtime import carry167_capacity_lane as base
from tools.q121_runtime import carry167_capacity_recovery as controller
from tools.q121_runtime import qualify as q

ROOT = base.ROOT
ADMISSION = "docs/upgrades/q121-16/CARRY_METADATA_FIELD_CHUNKS_ADMISSION.md"
INPUTS = ROOT / ".maturin/q121-16-7/attempt-001/carry-field-metadata-inputs-01"
OLD_INDEX = "docs/upgrades/q121-16/carry_whole_metadata_result.json"
OLD_SHA = "d2435681a49bbd8e9c7fe3460cf1681f4b7099dab5d753851bbbc22a37672528"
METADATA_SHA = "7082dabdad9731d1d5f7ef6ad59505a6e02abd027279d9e3b3fb4877b0fd86fc"
ORDER = ("pure", "architecture", "public-declare", "public-export", "public-readback",
    "unavailable-export", "unavailable-readback")
TESTS = ("tests/q12116/test_carry167_metadata_field_chunks.py",
    "tests/q12116/test_carry167_field_metadata_declaration.py", "tests/q12116/test_carry167_study_provenance.py")
HELPERS = ("tests/q12116/carry167_field_metadata_runner.py", "tests/q12116/carry167_whole_metadata_runner.py",
    "tests/q12116/carry167_whole_metadata_fixture.py", "tests/q12116/carry167_whole_metadata_cold.py")
DEADLINE = datetime(2026, 11, 16, 4, 56, 17, tzinfo=timezone.utc).timestamp()
LIMITS = dict(base.LIMITS, command_seconds=6000, pure_seconds=300, retained_bytes=64 * 1024**2,
    **{name + "_seconds":540 for name in ORDER[2:]})
_resources, _spent, _source_inventory = base.resources, base.spent, base.source_inventory


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-field-metadata-01"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def source_pure_timeout(self): return LIMITS["pure_seconds"]
    def command(self, name):
        if name not in ORDER: raise ValueError("registered field metadata command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tests.q12116.carry167_field_metadata_runner", "worker", name]


def source_inventory(context):
    pins = _source_inventory(context)
    for name in (*HELPERS, *TESTS): pins[name] = q.digest(context.root / name)
    return pins


def old_result():
    if q.digest(ROOT / OLD_INDEX) != OLD_SHA: raise ValueError("exact prior partial result required")
    value = json.loads((ROOT / OLD_INDEX).read_bytes())
    if value["status"] != "PARTIAL_CLOSED_WORK_PASS_PUBLIC_AND_UNAVAILABLE_HELD":
        raise ValueError("prior partial disposition changed")
    return value


def spent(context, *, permit_failure=False):
    return old_result()["charged_seconds"] + _spent(context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    result = _resources(context, entry=entry)
    old = tuple(ROOT / ".maturin/q121-16-7/attempt-001" / ("carry-whole-metadata-0" + str(i)) for i in range(1, 5))
    result["incremental_retained_bytes"] = base.retained_allocation((context.lane, INPUTS))
    result["combined_retained_bytes"] = base.retained_allocation((*old, context.lane, INPUTS))
    if result["incremental_retained_bytes"] > 64 * 1024**2 or result["combined_retained_bytes"] > 112 * 1024**2:
        raise ValueError("field metadata incremental/combined retained cap")
    return result


def configure():
    controller.ORDER, controller.TESTS, controller.ADMISSION = ORDER, TESTS, ADMISSION
    controller.LIMITS, controller.DEADLINE = LIMITS, DEADLINE
    controller.configure()
    base.source_inventory, base.resources, base.spent = source_inventory, resources, spent


def seal(context, *, writers_done):
    if not writers_done or context.lane.exists() or time.time() + 120 >= DEADLINE:
        raise ValueError("finished writers and fresh field metadata lane required")
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    source, dependencies = source_inventory(context), base.python_dependencies()
    pins = {**source, **dependencies["pins"], OLD_INDEX:OLD_SHA}
    for path in INPUTS.rglob("*"):
        if path.is_file(): pins[str(path.relative_to(ROOT))] = q.digest(path)
    previous = old_result()
    for value in previous["lanes"].values():
        for ref in (value["seal"], value["cleanup"]["reference"]):
            path = ROOT / ref["path"]
            if q.digest(path) != ref["sha256"]: raise ValueError("old sealed receipt changed")
            pins[ref["path"]] = ref["sha256"]
    closed = previous["closed_work"]["reference"]
    if q.digest(ROOT / closed["path"]) != closed["sha256"]: raise ValueError("closed readback changed")
    pins[closed["path"]] = closed["sha256"]
    old = ROOT / ".maturin/q121-16-3/attempt-001/public-study-carry-mode4-v3"
    manifest = json.loads((old / "archive.json").read_bytes())
    if q.digest(old / "archive.json") != METADATA_SHA: raise ValueError("exact original metadata manifest required")
    paths = [old / "archive.json"] + [old / "evidence" / r["file"]
        for r in manifest["chunks"].values() if r["table"] == "meta_task_revisions"]
    if len(paths) != 29: raise ValueError("original28metadata inputs required")
    for path in (*paths, Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)] = q.digest(path)
    before = resources(context, entry=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.field_metadata_lane.v1",
        source_pins=source, pins=pins, commands={n:context.command(n) for n in ORDER}, tests=TESTS,
        deadline=DEADLINE, limits=LIMITS, all_writers_done=True, resources=before,
        prior_charged_seconds=previous["charged_seconds"], financial_calls_authorized=0,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_FIELD_METADATA_NO_FINANCE", pins=len(pins), resources=before)


def checked_declaration(context):
    from tools.q121_runtime import campaign164_store as store
    from .carry167_whole_metadata_cold import validate_public_declaration
    out = context.lane / "commands/public-declare"
    read = lambda name: store.json_object(store.read_file(out, name, 256 * 1024))
    receipt, custody = read("receipt.json"), read("custody.json")
    reference = read("declaration-reference.json")
    path = out / "declaration.json"
    if (receipt.get("status") != "PASS" or receipt.get("source_unchanged") is not True
            or type(receipt.get("python_financial_calls")) is not int or receipt["python_financial_calls"] != 0
            or custody.get("status") != "PASS" or custody.get("controller_receipt_sha256") != q.digest(out / "receipt.json")
            or custody.get("evidence_pins", {}).get(str((out / "declaration-reference.json").relative_to(context.root)))
                != q.digest(out / "declaration-reference.json")
            or set(reference) != {"declaration_sha256", "source_seal_sha256", "input_manifest_sha256"}
            or reference["declaration_sha256"] != q.digest(path)
            or reference["source_seal_sha256"] != q.digest(context.lane / "seal.json")
            or reference["input_manifest_sha256"] != METADATA_SHA):
        raise ValueError("qualified independently pinned declaration producer required")
    return validate_public_declaration(read("declaration.json"))


def worker(context, name):
    controller.verify(context)
    out = context.lane / "commands" / name
    entry = json.loads((out / "entry.json").read_bytes())
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name not in set(ORDER) - {"architecture"} or (out / "receipt.json").exists()
            or time.time() >= DEADLINE or entry["command"] != context.command(name)
            or entry["python_financial_calls_authorized"] != 0
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live sealed zero-account field metadata worker required")
    from tools.q121_runtime.joint166_full_inputs import isolated_packages
    from tools.q121_runtime.joint166_source_boundary import SourceExecutionBoundary, execution_name
    from tools.q121_runtime.packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    from .carry167_whole_metadata_runner import profile_guard
    isolated_packages(ROOT)
    allowed = {"quantbt.walkforward", "quantbt.backends._financial_callback", "quantbt.backends.financial_wfo_policy"}
    permitted = lambda module: module in allowed or module.startswith("quantbt.optimization.")
    class Boundary(SourceExecutionBoundary):
        def find_spec(self, fullname, path=None, target=None):
            return None if permitted(fullname) else super().find_spec(fullname, path, target)
        def verify_loaded(self):
            for key, module in tuple(sys.modules.items()):
                if execution_name(key) and not permitted(key) and getattr(module, "__file__", None):
                    raise ValueError("unexpected field metadata execution import: " + key)
    native, execution, denied = NoNative(), Boundary(), []
    sys.meta_path[:0] = [native, execution]
    sys.setprofile(lambda frame, event, arg: profile_guard(frame, event, denied))
    try:
        import numpy
        import numba
        sys.addaudithook(no_runtime_io)
        if name == "pure":
            from tools.q121_runtime.packet_native.worker import pure
            return pure(context)
        from .carry167_whole_metadata_cold import public_declaration, publish_case, verify_case, validate_public_declaration
        if name == "public-declare":
            value = validate_public_declaration(public_declaration(context.root))
            q.save(out / "declaration.json", value)
            if (out / "declaration.json").stat().st_size > 256 * 1024: raise ValueError("complete declaration overflow retained")
            q.save(out / "declaration-reference.json", dict(declaration_sha256=q.digest(out / "declaration.json"),
                source_seal_sha256=q.digest(context.lane / "seal.json"), input_manifest_sha256=METADATA_SHA))
        elif name == "public-export": publish_case(context, "open-public-history", declaration=checked_declaration(context))
        elif name == "public-readback": verify_case(context, "open-public-history")
        elif name == "unavailable-export": publish_case(context, "unavailable-work")
        elif name == "unavailable-readback": verify_case(context, "unavailable-work")
        else: raise ValueError("registered field metadata work required")
        return 0
    finally:
        sys.setprofile(None)
        execution.verify_loaded()
        q.save(out / "boundary.json", dict(native=native.denied, execution=execution.denied,
            io=IO_DENIALS, execution_calls=denied, financial_invocations=0, optimizer_proposals=0, model_fits=0))
        if native.denied or execution.denied or denied or IO_DENIALS: raise ValueError("field metadata cold boundary violated")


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
