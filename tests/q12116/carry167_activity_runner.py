"""One complete retained revision query, with no account or model authority."""
from datetime import datetime, timezone
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from tools.q121_runtime import carry167_capacity_lane as base
from tools.q121_runtime import carry167_capacity_recovery as controller
from tools.q121_runtime import qualify as q
from .carry167_actual_types_runner import TYPE_MODULES, forbidden_call

ROOT = base.ROOT
ADMISSION = "docs/upgrades/q121-16/CARRY_ACTIVITY_IMPORT_ROSTER_SUCCESSOR.md"
HELPERS = ("tests/q12116/carry167_activity_runner.py", "tests/q12116/carry167_activity_inventory.py",
    "tests/q12116/carry167_actual_types_runner.py", "tests/q12116/carry167_whole_metadata_fixture.py",
    "docs/upgrades/q121-16/CARRY_ACTIVITY_REUSE_ADMISSION.md")
TESTS = ("tests/q12116/test_carry167_activity_inventory.py",)
ORDER = ("pure", "architecture", "activity")
DEADLINE = datetime(2026, 11, 16, 7, 10, tzinfo=timezone.utc).timestamp()
LIMITS = dict(base.LIMITS, command_seconds=900, activity_seconds=180, retained_bytes=16 * 1024**2)
ALLOWED = TYPE_MODULES | frozenset("quantbt.optimization." + suffix for suffix in (
    "meta_selection.persistence", "meta_selection.financial_metrics", "financial_work_capture",
    "financial_work_ledger", "native_work_snapshot", "work_lineage", "work_telemetry"))
PREVIOUS = ROOT / ".maturin/q121-16-7/attempt-001/carry-activity-reuse-01"
OLD = ROOT / ".maturin/q121-16-3/attempt-001/public-study-carry-mode4-v3"
MANIFEST_SHA = "7082dabdad9731d1d5f7ef6ad59505a6e02abd027279d9e3b3fb4877b0fd86fc"
_source, _spent, _resources = base.source_inventory, base.spent, base.resources


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-activity-reuse-02"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered activity query required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tests.q12116.carry167_activity_runner", "worker", name]


def read(path):
    from tools.q121_runtime import campaign164_store as store
    return store.json_object(store.read_file(path.parent, path.name, 8 * 1024**2))


def source_inventory(context):
    value = _source(context)
    for name in HELPERS: value[name] = q.digest(ROOT / name)
    return value


def spent(context, *, permit_failure=False):
    return 75 + _spent(context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    value = _resources(context, entry=entry)
    value["combined_retained_bytes"] = base.retained_allocation((PREVIOUS, context.lane))
    if value["combined_retained_bytes"] > 16 * 1024**2:
        raise ValueError("combined retained activity-query cap")
    return value


def configure():
    controller.ORDER, controller.TESTS, controller.ADMISSION = ORDER, TESTS, ADMISSION
    controller.DEADLINE, controller.LIMITS = DEADLINE, LIMITS
    controller.configure()
    base.source_inventory, base.spent, base.resources = source_inventory, spent, resources


def seal(context, *, writers_done):
    if not writers_done or context.lane.exists() or time.time() + 120 >= DEADLINE:
        raise ValueError("finished writers and fresh activity lane required")
    if q.digest(OLD / "archive.json") != MANIFEST_SHA: raise ValueError("original revision manifest changed")
    source, deps = source_inventory(context), base.python_dependencies()
    pins = {**source, **deps["pins"], str((OLD / "archive.json").relative_to(ROOT)):MANIFEST_SHA}
    preimage, prior = read(PREVIOUS / "prelaunch-source.json"), read(PREVIOUS / "seal.json")
    if (prior["source_pins"][preimage["path"]] != preimage["sha256"]
            or hashlib.sha256(preimage["source"].encode()).hexdigest() != preimage["sha256"]
            or (PREVIOUS / "commands").exists()):
        raise ValueError("exact unused prelaunch seal and source preimage required")
    for name, sha in prior["pins"].items():
        if name != preimage["path"] and q.digest(ROOT / name) != sha:
            raise ValueError("unrelated activity prelaunch dependency changed")
    for path in (PREVIOUS / "prelaunch-source.json", PREVIOUS / "seal.json"):
        pins[str(path.relative_to(ROOT))] = q.digest(path)
    for path in (Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    state = base.resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.retained_activity_query.v1",
        pins=pins, source_pins=source, tests=TESTS, commands={n:context.command(n) for n in ORDER},
        limits=LIMITS, deadline=DEADLINE, all_writers_done=True, resources=state,
        financial_calls_authorized=0, administrative_booking_seconds=60, prelaunch_booking_seconds=15,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_READ_ONLY_ACTIVITY_NO_FINANCE", resources=state)


def activity(context):
    from .carry167_whole_metadata_fixture import original_revisions
    from .carry167_activity_inventory import summarize
    from quantbt.optimization.meta_selection.financial_metrics import FINANCIAL_METRIC_CONTRACT_V1
    revisions = original_revisions(ROOT)
    rows = []
    for revision in revisions:
        task = revision.task
        def item(record, params):
            return dict(evaluation_id=record.evaluation_id, params=dict(params),
                activity=record.observation.activity_count, status=record.observation.status.value,
                metric_contract_id=record.observation.metric_contract_id)
        params = {c.evaluation_id:c.effective_params for c in task.candidates}
        rows.append(dict(task_id=task.task_id, origin=task.origin.isoformat(),
            verification=revision.verification,
            is_days=(task.is_end-task.is_start).total_seconds()/86400 + 1/24,
            forward_days=(task.forward_end-task.forward_start).total_seconds()/86400 + 1/24,
            **{"is":[item(c, c.effective_params) for c in task.candidates],
                "forward":[item(o, params[o.evaluation_id]) for o in revision.outcomes]}))
    result = summarize(rows, expected_origins=28, expected_metric_id=FINANCIAL_METRIC_CONTRACT_V1.metric_id)
    q.save(context.lane / "commands/activity/result.json", result)
    if (context.lane / "commands/activity/result.json").stat().st_size > 256 * 1024:
        raise ValueError("activity summary overflow retained, no truncation")


def worker(context, name):
    controller.verify(context)
    out = context.lane / "commands" / name
    entry, owner = read(out / "entry.json"), read(ROOT / ".maturin/q121-runtime-owner.lock")
    if (name not in {"pure", "activity"} or time.time() >= DEADLINE or (out / "receipt.json").exists()
            or entry["command"] != context.command(name) or entry["python_financial_calls_authorized"] != 0
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live zero-account activity query required")
    from tools.q121_runtime.joint166_full_inputs import isolated_packages
    from tools.q121_runtime.packet_a_source import NoNative
    from tools.q121_runtime.joint166_source_boundary import SourceExecutionBoundary, execution_name
    class Boundary(SourceExecutionBoundary):
        def find_spec(self, fullname, path=None, target=None):
            return None if fullname in ALLOWED else super().find_spec(fullname, path, target)
        def verify_loaded(self):
            for key, module in tuple(sys.modules.items()):
                if execution_name(key) and key not in ALLOWED and getattr(module, "__file__", None):
                    raise ValueError("unexpected activity execution import: " + key)
    isolated_packages(ROOT)
    native, execution, fitting = NoNative(), Boundary(), []
    sys.meta_path[:0] = [native, execution]
    def no_fit(frame, event, _):
        if event == "call" and forbidden_call(frame.f_globals.get("__name__", ""), frame.f_code.co_name):
            fitting.append(frame.f_code.co_name)
            raise RuntimeError("activity query forbids learner/optimizer execution")
    sys.setprofile(no_fit)
    try:
        if name == "pure":
            from tools.q121_runtime.packet_native.worker import pure
            return pure(context)
        from tools.q121_runtime.packet_a_source import no_runtime_io
        sys.addaudithook(no_runtime_io)
        activity(context)
        return 0
    finally:
        sys.setprofile(None)
        execution.verify_loaded()
        q.save(out / "boundary.json", dict(native=native.denied, execution=execution.denied, fitting=fitting,
            financial_calls=0, model_fits=0))
        if native.denied or execution.denied or fitting: raise ValueError("activity query boundary violation")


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
