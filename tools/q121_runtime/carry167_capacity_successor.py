"""One collection-fixture successor; no failed cost or source is discarded."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

from . import carry167_capacity_lane as base
from . import qualify as q

ROOT = base.ROOT
OLD = ROOT / ".maturin/q121-16-7/attempt-001/carry-capacity-inventory-01"
RECOVERY = "docs/upgrades/q121-16/CARRY_CAPACITY_COLLECTION_SUCCESSOR.md"
ORIGINAL_VERIFY, ORIGINAL_RESOURCES, ORIGINAL_SPENT = base.verify, base.resources, base.spent


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-capacity-inventory-02"

    def command(self, name):
        if name not in base.ORDER: raise ValueError("registered capacity successor command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_capacity_successor", "worker", name]


def check_parameters(path):
    for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
        args = {v.arg for v in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs)}
        for item in node.decorator_list:
            if not (isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute)
                    and item.func.attr == "parametrize" and item.args): continue
            names = ast.literal_eval(item.args[0])
            names = names.split(",") if isinstance(names, str) else names
            if {name.strip() for name in names} - args:
                raise ValueError("parametrized fixture argument missing: " + node.name)


def prior():
    value = json.loads((OLD / "seal.json").read_bytes())
    images = {name: OLD / "preimages" / Path(name).name for name in base.TESTS}
    for name, expected in value["pins"].items():
        path = images.get(name, ROOT / name)
        if q.digest(path) != expected: raise ValueError("original capacity source/preimage drift: " + name)
    out = OLD / "commands/pure"
    row, custody = (json.loads((out / name).read_bytes()) for name in ("receipt.json", "custody.json"))
    tests = json.loads((out / "test-results.json").read_bytes())
    if (row["status"] != "FAIL_RETAINED" or custody["status"] != "FAIL_RETAINED" or not row["source_unchanged"]
            or row["log_sha256"] != q.digest(out / "command.log")
            or custody["controller_receipt_sha256"] != q.digest(out / "receipt.json")
            or not tests["collection_errors"] or tests["reports"]
            or "function uses no argument 'name'" not in (out / "command.log").read_text()
            or json.loads((OLD / "cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP"):
        raise ValueError("exact no-test-body collection FAIL and cleanup required")
    pins = {str(path.relative_to(ROOT)): q.digest(path) for path in OLD.rglob("*")
            if path.is_file() and not path.is_relative_to(OLD / "scratch")}
    return pins


def spent(context, *, permit_failure=False):
    old = ORIGINAL_SPENT(SimpleNamespace(lane=OLD), permit_failure=True)
    cleanup = json.loads((OLD / "cleanup/receipt.json").read_bytes())["wall_seconds"]
    return old + cleanup + ORIGINAL_SPENT(context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    value = ORIGINAL_RESOURCES(context, entry=entry)
    value["retained_bytes"] += base.retained_allocation((OLD,))
    if value["retained_bytes"] > base.LIMITS["retained_bytes"]:
        raise ValueError("combined capacity original/successor retained guard")
    return value


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= base.DEADLINE:
        raise ValueError("finished writers and fresh unexpired capacity successor required")
    if Path(sys.prefix) != ROOT / ".venv": raise ValueError("original offline interpreter required")
    for name in base.TESTS: check_parameters(ROOT / name)
    historical = prior()
    source = base.source_inventory(context)
    dependencies = base.python_dependencies()
    pins = {**source, **dependencies["pins"], **historical, RECOVERY: q.digest(ROOT / RECOVERY)}
    for path in (Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.capacity_inventory_successor.v1", pins=pins,
        source_pins=source, commands={n: context.command(n) for n in base.ORDER}, tests=base.TESTS, targets=base.TARGETS,
        start=time.time(), first_main_read="2026-11-15T19:08:00Z", deadline=base.DEADLINE, all_writers_done=True,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        dependencies=dependencies["versions"], limits=base.LIMITS, resources=before, mutation_authorized=False,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots], historical_pins=list(historical),
        prior_debit_seconds=spent(context), original_fail_retained=True, reused_test_nodes=0,
        native_accounts=0, optimizer_proposals=0, model_fits=0, builds=0, whole_study_qualified=False))
    return dict(status="SEALED_CAPACITY_COLLECTION_SUCCESSOR", pins=len(pins), resources=before)


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    base.resources, base.spent = resources, spent
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker": raise SystemExit(base.worker(context, sys.argv[2]))
    elif name == "cleanup": value = base.cleanup(context)
    else: value = base.run(context, name)
    print(json.dumps({k: v for k, v in value.items() if k not in {"pins", "source_pins", "evidence_pins"}}, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
