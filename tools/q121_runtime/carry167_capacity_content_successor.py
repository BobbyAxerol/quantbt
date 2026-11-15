"""Content-verification successor, retaining both earlier failures and costs."""
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

from . import carry167_capacity_lane as base
from .carry167_capacity_successor import check_parameters, ORIGINAL_RESOURCES, ORIGINAL_SPENT
from . import qualify as q

ROOT = base.ROOT
PARENT = ROOT / ".maturin/q121-16-7/attempt-001"
PREVIOUS = tuple(PARENT / f"carry-capacity-inventory-{i:02d}" for i in (1, 2))
HELPER = "tools/q121_runtime/carry167_capacity_inventory.py"
RECOVERIES = tuple("docs/upgrades/q121-16/" + n for n in (
    "CARRY_CAPACITY_COLLECTION_SUCCESSOR.md", "CARRY_CAPACITY_STAT_DIAGNOSTIC_ADMISSION.md",
    "CARRY_CAPACITY_CONTENT_SUCCESSOR.md"))


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-capacity-inventory-03"

    def command(self, name):
        if name not in base.ORDER: raise ValueError("registered content successor command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_capacity_content_successor", "worker", name]


def prior():
    pins = {}
    for ordinal, folder in enumerate(PREVIOUS):
        sealed = json.loads((folder / "seal.json").read_bytes())
        for name, sha in sealed["pins"].items():
            if name == HELPER:
                path = PREVIOUS[1] / "preimages" / Path(name).name
            elif name in base.TESTS:
                path = folder / "preimages" / Path(name).name
            else: path = ROOT / name
            if q.digest(path) != sha: raise ValueError("prior capacity source/preimage drift: " + name)
        out = folder / "commands/pure"
        row, custody, tests = (json.loads((out / name).read_bytes()) for name in
                              ("receipt.json", "custody.json", "test-results.json"))
        if (row["status"] != "FAIL_RETAINED" or custody["status"] != "FAIL_RETAINED"
                or not row["source_unchanged"] or row["log_sha256"] != q.digest(out / "command.log")
                or custody["controller_receipt_sha256"] != q.digest(out / "receipt.json")
                or json.loads((folder / "cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP"):
            raise ValueError("prior failure/log/source/cleanup custody differs")
        calls = [r for r in tests["reports"] if r["when"] == "call"]
        if (ordinal == 0 and (not tests["collection_errors"] or calls)
                or ordinal == 1 and (tests["collection_errors"] or sum(r["outcome"] == "passed" for r in calls) != 122
                    or sum(r["outcome"] == "failed" for r in calls) != 1)):
            raise ValueError("exact prior collection and same-size failure population required")
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder / "scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    for label in ("sandbox", "host"):
        path = PREVIOUS[1] / f"stat-diagnostic-{label}.json"
        data = json.loads(path.read_bytes())
        if data["financial_calls"] != 0 or data["result"]["status"] != "FAIL_RETAINED_INPUT_INVENTORY":
            raise ValueError("bounded synthetic metadata diagnosis differs")
    return pins


def spent(context, *, permit_failure=False):
    previous = sum(ORIGINAL_SPENT(SimpleNamespace(lane=folder), permit_failure=True)
                   + json.loads((folder / "cleanup/receipt.json").read_bytes())["wall_seconds"] for folder in PREVIOUS)
    return 30 + previous + ORIGINAL_SPENT(context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    result = ORIGINAL_RESOURCES(context, entry=entry)
    result["retained_bytes"] += base.retained_allocation(PREVIOUS)
    if result["retained_bytes"] > base.LIMITS["retained_bytes"]:
        raise ValueError("three-lane capacity retained guard")
    return result


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= base.DEADLINE:
        raise ValueError("finished writers and fresh content successor required")
    if Path(sys.prefix) != ROOT / ".venv": raise ValueError("original offline interpreter required")
    for name in base.TESTS: check_parameters(ROOT / name)
    historical = prior()
    source, dependencies = base.source_inventory(context), base.python_dependencies()
    pins = {**source, **dependencies["pins"], **historical, **{name: q.digest(ROOT / name) for name in RECOVERIES}}
    for path in (Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.capacity_content_successor.v1", pins=pins,
        source_pins=source, commands={n: context.command(n) for n in base.ORDER}, tests=base.TESTS, targets=base.TARGETS,
        start=time.time(), first_main_read="2026-11-15T19:08:00Z", deadline=base.DEADLINE, all_writers_done=True,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        dependencies=dependencies["versions"], limits=base.LIMITS, resources=before, mutation_authorized=False,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots], prior_debit_seconds=spent(context),
        historical_test_passes_invalidated=122, reused_test_nodes=0, diagnostics_conservative_debit_seconds=30,
        native_accounts=0, optimizer_proposals=0, model_fits=0, builds=0, whole_study_qualified=False))
    return dict(status="SEALED_CONTENT_VERIFIED_CAPACITY_SUCCESSOR", pins=len(pins), resources=before)


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    base.resources, base.spent = resources, spent
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker": raise SystemExit(base.worker(context, sys.argv[2]))
    elif name == "cleanup": value = base.cleanup(context)
    else: value = base.run(context, name)
    print(json.dumps({k: v for k, v in value.items() if k not in {"pins", "source_pins", "evidence_pins"}}, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
