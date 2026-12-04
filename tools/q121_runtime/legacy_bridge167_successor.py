"""Architecture extraction successor; reuse unchanged source witnesses only."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace

from . import legacy_bridge167_source as original, qualify as q
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent
from .final166_visual_lane import verify

ROOT = original.ROOT
PARENT = ROOT / ".maturin/q121-16-7/attempt-001/legacy-bridge-source-01"
RECOVERY = "docs/upgrades/q121-16/LEGACY_BRIDGE_ARCHITECTURE_SUCCESSOR.md"
CHANGED = ("src/quantbt/optimization/legacy_work_capture.py",
    "src/quantbt/backends/native_prepared_evaluation.py", "tests/q12116/test_legacy_bridge_wiring.py")


class Context(original.Context):
    @property
    def lane(self): return PARENT.with_name("legacy-bridge-source-02")
    @property
    def tests(self): return original.TESTS[-2:]
    def command(self, name):
        if name not in original.ORDER: raise ValueError("registered legacy successor gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.legacy_bridge167_successor", "worker", name]


def reuse():
    seal = json.loads((PARENT / "seal.json").read_bytes())
    preimages = json.loads((PARENT / "architecture-recovery-preimages.json").read_bytes())
    for name, expected in seal["pins"].items():
        if name not in CHANGED and q.digest(ROOT / name) != expected:
            raise ValueError("legacy reuse dependency changed: " + name)
    for name in CHANGED:
        row = preimages[name]
        if hashlib.sha256(row["text"].encode()).hexdigest() != row["sha256"] or row["sha256"] != seal["pins"][name]:
            raise ValueError("exact pre-seal recovery preimage required")
        before, after = ast.parse(row["text"]), ast.parse((ROOT / name).read_bytes())
        if name.endswith("legacy_work_capture.py"):
            after.body = [n for n in after.body if getattr(n, "name", None) != "prepared_score_invocation"]
        elif name.endswith("test_legacy_bridge_wiring.py"):
            added = {"test_prepared_missing_columns_keeps_original_error_and_once_only_dispatch",
                "test_prepared_cold_getter_failure_preserves_error_without_second_execution"}
            after.body = [n for n in after.body if getattr(n, "name", None) not in added]
        else:
            for tree in (before, after):
                cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NativePreparedEvaluationRuntimeV1")
                cls.body = [n for n in cls.body if getattr(n, "name", None) not in {"evaluate", "evaluate_score_columns"}]
        if ast.dump(before, include_attributes=False) != ast.dump(after, include_attributes=False):
            raise ValueError("change outside registered prepared observation extraction")
    proof = json.loads((PARENT / "commands/pure/test-results.json").read_bytes())
    receipt = json.loads((PARENT / "commands/pure/receipt.json").read_bytes())
    log = PARENT / "commands/pure/command.log"
    if (receipt["status"] != "PASS" or receipt["source_unchanged"] is not True or proof["exit_code"] != 0
            or proof["nonpass"] or proof["collection_errors"] or proof["boundary_denials"]
            or q.digest(log) != receipt["log_sha256"]):
        raise ValueError("exact original pure PASS required for reuse")
    nodes = [n for n in proof["collected"] if n.split("::", 1)[0] in original.EXISTING_TESTS]
    passed = [r["nodeid"] for r in proof["reports"] if r["when"] == "call" and r["outcome"] == "passed"]
    if len(nodes) != 925 or len(set(nodes)) != len(nodes) or not set(nodes) <= set(passed):
        raise ValueError("exact925 unchanged source witness roster required")
    return nodes


def spent(context, *, permit_failure=False):
    return lane_spent(SimpleNamespace(lane=PARENT), permit_failure=True) + lane_spent(
        context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    value = base_resources(context, entry=entry)
    value["scratch_bytes"] += allocated(PARENT / "scratch")
    value["retained_bytes"] += q.retained_bytes(PARENT)
    if value["scratch_bytes"] > 64 * 1024**2 or value["retained_bytes"] > 32 * 1024**2:
        raise ValueError("combined original/successor legacy resource guard")
    return value


def seal(context, *, writers_done=False):
    nodes = reuse()
    if json.loads((PARENT / "cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
        raise ValueError("original lane host cleanup required")
    original.resources = resources
    value = original.seal(context, writers_done=writers_done)
    pins = {str(p.relative_to(ROOT)): q.digest(p) for p in PARENT.rglob("*")
            if p.is_file() and not p.is_relative_to(PARENT / "scratch")}
    pins[RECOVERY] = q.digest(ROOT / RECOVERY)
    q.save(context.lane / "reuse.json", dict(pins=pins, reused_node_ids=nodes,
        changed_dependencies=CHANGED, executed_test_files=context.tests,
        original_test_inventory=original.TESTS, source_qualification_only=True))
    resources(context)
    return value | dict(reused_nodes=len(nodes))


base_resources = original.resources


def checked(context):
    value = verify(context)
    manifest = json.loads((context.lane / "reuse.json").read_bytes())
    for name, expected in manifest["pins"].items():
        if q.digest(ROOT / name) != expected: raise ValueError("protected legacy reuse evidence changed")
    reuse()
    return value


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker":
        checked(context)
        raise SystemExit(original.worker(context, sys.argv[2]))
    elif name == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=checked, resource_state=resources, debit=spent)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = original.ORDER, (), checked, resources, spent
        run.available_seconds = lambda c: min(180, 600 - spent(c) - 30, checked(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(name, context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
