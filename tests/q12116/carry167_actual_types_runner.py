"""Bounded concrete-type source gates; never an account or optimizer launcher."""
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
ADMISSION = "docs/upgrades/q121-16/CARRY_ACTUAL_TYPE_AND_SCRATCH_ADMISSION.md"
HELPERS = ("tests/q12116/carry167_actual_types_runner.py", "tests/q12116/carry167_actual_public_fixture.py")
TESTS = ("tests/q12116/test_carry167_actual_public_types.py", "tests/q12116/test_carry167_actual_types_boundary.py")
ORDER = ("pure", "architecture", "check")
DEADLINE = datetime(2026, 11, 16, 7, 9, tzinfo=timezone.utc).timestamp()
LIMITS = dict(base.LIMITS, command_seconds=900, pure_seconds=300, check_seconds=180,
    retained_bytes=16 * 1024**2)
_source, _spent = base.source_inventory, base.spent
TYPE_MODULES = frozenset("quantbt.optimization.meta_selection" + suffix for suffix in (
    "", ".common", ".records", ".memo", ".history", ".panel", ".model", ".numerics",
    ".work_cache", ".descriptors", ".selection")) | frozenset({
    "quantbt.optimization.parameter_space", "quantbt.optimization.space", "quantbt.optimization.work_capture",
    "quantbt.backends.financial_observations"})


def forbidden_call(module, name):
    return (module.startswith("quantbt.optimization.meta_selection") and name in {"fit", "reference_fit"}
        or module.startswith("optuna") and (name in {"create_study", "optimize", "ask", "tell"}
            or name.startswith("suggest_")))


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-actual-types-01"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered concrete-type command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tests.q12116.carry167_actual_types_runner", "worker", name]
    def source_pure_timeout(self): return 300


def read(path):
    from tools.q121_runtime import campaign164_store as store
    return store.json_object(store.read_file(path.parent, path.name, 4 * 1024**2))


def source_inventory(context):
    value = _source(context)
    for name in HELPERS: value[name] = q.digest(context.root / name)
    return value


def spent(context, *, permit_failure=False):
    # Include sidecar's entire bounded shell allowance, not an invented measurement.
    return 90 + _spent(context, permit_failure=permit_failure)


def configure():
    controller.ORDER, controller.TESTS, controller.ADMISSION = ORDER, TESTS, ADMISSION
    controller.DEADLINE, controller.LIMITS = DEADLINE, LIMITS
    controller.configure()
    base.source_inventory, base.spent = source_inventory, spent


def seal(context, *, writers_done):
    if not writers_done or context.lane.exists() or time.time() + 120 >= DEADLINE:
        raise ValueError("finished writers and fresh concrete-type lane required")
    source, dependencies = source_inventory(context), base.python_dependencies()
    pins = {**source, **dependencies["pins"]}
    for path in (Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    state = base.resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.concrete_public_types.v1",
        pins=pins, source_pins=source, tests=TESTS, commands={name:context.command(name) for name in ORDER},
        limits=LIMITS, deadline=DEADLINE, all_writers_done=True, resources=state,
        administrative_booking_seconds=60, sidecar_shell_booking_seconds=30,
        financial_calls_authorized=0, model_fits_authorized=0,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_CONCRETE_TYPES_NO_FINANCE", resources=state)


def worker(context, name):
    controller.verify(context)
    out = context.lane / "commands" / name
    entry, owner = read(out / "entry.json"), read(ROOT / ".maturin/q121-runtime-owner.lock")
    if (name not in {"pure", "check"} or time.time() >= DEADLINE or (out / "receipt.json").exists()
            or entry["command"] != context.command(name) or entry["python_financial_calls_authorized"] != 0
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live zero-account concrete-type intent required")
    from tools.q121_runtime.joint166_full_inputs import isolated_packages
    from tools.q121_runtime.packet_a_source import NoNative
    from tools.q121_runtime.joint166_source_boundary import SourceExecutionBoundary, execution_name
    class TypeBoundary(SourceExecutionBoundary):
        def find_spec(self, fullname, path=None, target=None):
            return None if fullname in TYPE_MODULES else super().find_spec(fullname, path, target)
        def verify_loaded(self):
            for fullname, module in tuple(sys.modules.items()):
                if execution_name(fullname) and fullname not in TYPE_MODULES and getattr(module, "__file__", None):
                    raise ValueError("unexpected concrete-type execution import: " + fullname)
    isolated_packages(ROOT)
    native, execution, fitting = NoNative(), TypeBoundary(), []
    sys.meta_path[:0] = [native, execution]
    def no_fitting(frame, event, _):
        if event == "call" and forbidden_call(frame.f_globals.get("__name__", ""), frame.f_code.co_name):
            fitting.append(dict(module=frame.f_globals.get("__name__"), function=frame.f_code.co_name))
            raise RuntimeError("concrete-type preflight forbids learner fit and optimizer calls")
    sys.setprofile(no_fitting)
    try:
        if name == "pure":
            from tools.q121_runtime.packet_native.worker import pure
            return pure(context)
        from tests.q12116.carry167_queue_capacity_runner import current_receipt
        index = current_receipt()
        q.save(out / "result.json", dict(status="PASS_CONCRETE_TYPE_GATES_CURRENT_PREPARATION_NOT_STUDY",
            current_receipt=index["current_receipt"], financial_calls=0, model_fits=0,
            scope="AUTHORED_SMALL_PRODUCTION_TYPES_NOT_ALL_ACTUAL_VALUES_OR_FULL_SIZE"))
        return 0
    finally:
        sys.setprofile(None)
        execution.verify_loaded()
        q.save(out / "boundary.json", dict(native=native.denied, execution=execution.denied,
            fitting=fitting, financial_calls=0, model_fits=0))
        if native.denied or execution.denied or fitting: raise ValueError("concrete-type source boundary violation")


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
