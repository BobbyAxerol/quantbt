"""Reuse unchanged content proofs; qualify only the isolated debit fixture tail."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

from . import carry167_capacity_lane as base
from . import carry167_capacity_content_successor as previous
from .carry167_capacity_successor import check_parameters, ORIGINAL_RESOURCES, ORIGINAL_SPENT
from . import qualify as q

ROOT = base.ROOT
OLD = ROOT / ".maturin/q121-16-7/attempt-001/carry-capacity-inventory-03"
CHANGED = "tests/q12116/test_carry167_capacity_lane.py"
FUNCTION = "test_final_custody_wall_is_debited_instead_of_controller_subtotal"
RECOVERY = "docs/upgrades/q121-16/CARRY_CAPACITY_DEBIT_FIXTURE_SUCCESSOR.md"


def reuse():
    out = OLD / "commands/pure"
    tests = json.loads((out / "test-results.json").read_bytes())
    row = json.loads((out / "receipt.json").read_bytes())
    custody = json.loads((out / "custody.json").read_bytes())
    calls = [r for r in tests["reports"] if r["when"] == "call"]
    passed = [r["nodeid"] for r in calls if r["outcome"] == "passed"]
    failed = [r["nodeid"] for r in calls if r["outcome"] != "passed"]
    if (row["status"] != "FAIL_RETAINED" or custody["status"] != "FAIL_RETAINED"
            or not row["source_unchanged"] or q.digest(out / "command.log") != row["log_sha256"]
            or q.digest(out / "receipt.json") != custody["controller_receipt_sha256"]
            or tests["collection_errors"] or tests["boundary_denials"] or len(passed) != 159
            or len(set(tests["collected"])) != 161 or failed != [CHANGED + "::" + FUNCTION]):
        raise ValueError("exact 159PASS/debit-fixtureFAIL source population required")
    old = OLD / "preimages" / Path(CHANGED).name
    def body(path):
        tree = ast.parse(path.read_text())
        tree.body = [n for n in tree.body if not isinstance(n, ast.FunctionDef) or n.name != FUNCTION]
        return ast.dump(tree)
    if body(old) != body(ROOT / CHANGED): raise ValueError("unchanged fixture ASTs required for reuse")
    remaining = [n for n in tests["collected"] if n not in set(passed)]
    if len(remaining) != 2: raise ValueError("exact two-node tail required")
    return passed, remaining


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-capacity-inventory-04"
    @property
    def tests(self): return tuple(reuse()[1])
    def command(self, name):
        if name not in base.ORDER: raise ValueError("registered final capacity command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_capacity_final_successor", "worker", name]


def prior():
    pins = previous.prior()
    sealed = json.loads((OLD / "seal.json").read_bytes())
    for name, sha in sealed["pins"].items():
        path = OLD / "preimages" / Path(name).name if name == CHANGED else ROOT / name
        if q.digest(path) != sha: raise ValueError("content successor dependency/preimage drift: " + name)
    if json.loads((OLD / "cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
        raise ValueError("content successor host cleanup required")
    reuse()
    for path in OLD.rglob("*"):
        if path.is_file() and not path.is_relative_to(OLD / "scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    return pins


def spent(context, *, permit_failure=False):
    parent = previous.spent(SimpleNamespace(lane=OLD), permit_failure=True)
    return parent + json.loads((OLD / "cleanup/receipt.json").read_bytes())["wall_seconds"] \
        + ORIGINAL_SPENT(context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    result = ORIGINAL_RESOURCES(context, entry=entry)
    result["retained_bytes"] += base.retained_allocation((*previous.PREVIOUS, OLD))
    if result["retained_bytes"] > base.LIMITS["retained_bytes"]:
        raise ValueError("four-lane capacity retained guard")
    return result


ORIGINAL_VERIFY = base.verify


def verify(context):
    value = ORIGINAL_VERIFY(context)
    if value["executed_tests"] != list(context.tests): raise ValueError("final capacity two-node roster drift")
    return value


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= base.DEADLINE:
        raise ValueError("finished writers and fresh final capacity successor required")
    if Path(sys.prefix) != ROOT / ".venv": raise ValueError("original offline interpreter required")
    for name in base.TESTS: check_parameters(ROOT / name)
    historical = prior()
    source, deps = base.source_inventory(context), base.python_dependencies()
    pins = {**source, **deps["pins"], **historical, RECOVERY: q.digest(ROOT / RECOVERY)}
    for name in previous.RECOVERIES: pins[name] = q.digest(ROOT / name)
    for path in (Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"): pins[str(path)] = q.digest(path)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.capacity_debit_fixture_successor.v1", pins=pins,
        source_pins=source, commands={n: context.command(n) for n in base.ORDER}, tests=base.TESTS,
        executed_tests=context.tests, reused_pass_nodes=reuse()[0], targets=base.TARGETS,
        start=time.time(), first_main_read="2026-11-15T19:08:00Z", deadline=base.DEADLINE, all_writers_done=True,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        dependencies=deps["versions"], limits=base.LIMITS, resources=before, mutation_authorized=False,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots], prior_debit_seconds=spent(context),
        native_accounts=0, optimizer_proposals=0, model_fits=0, builds=0, whole_study_qualified=False))
    return dict(status="SEALED_FINAL_TWO_NODE_CAPACITY_SUCCESSOR", reused=159, executed=2, resources=before)


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    base.verify, base.resources, base.spent = verify, resources, spent
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker": raise SystemExit(base.worker(context, sys.argv[2]))
    elif name == "cleanup": value = base.cleanup(context)
    else: value = base.run(context, name)
    print(json.dumps({k: v for k, v in value.items() if k not in {"pins", "source_pins", "evidence_pins"}}, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
