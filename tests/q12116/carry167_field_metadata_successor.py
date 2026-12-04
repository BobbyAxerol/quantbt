"""Measured long-cold metadata continuation; no financial/checkpoint authority."""
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

from tests.q12116 import carry167_field_metadata_runner as prior
from tools.q121_runtime import carry167_capacity_lane as base
from tools.q121_runtime import qualify as q

ROOT = prior.ROOT
OLD = ROOT / ".maturin/q121-16-7/attempt-001/carry-field-metadata-01"
INDEX = "docs/upgrades/q121-16/carry_field_metadata_result.json"
INDEX_SHA = "dc14012d84491430b53de3b7224f54830475379b10a0b66f94e05406e86cc761"
ADMISSION = "docs/upgrades/q121-16/CARRY_FIELD_METADATA_CONTINUATION_ADMISSION.md"
HELPER = "tests/q12116/carry167_field_metadata_successor.py"
TESTS = ("tests/q12116/test_carry167_field_metadata_successor.py",)
ADDITIONS = frozenset((ADMISSION, HELPER, *TESTS))
DOCUMENT = "docs/BUILD_TEST_CLEANUP.md"
DOCUMENT_SHA = "f6d0dce7ba4ea4a031ba8e47f2dc50cb5df8a71401bb82fecabe05444dbf6d82"
ORDER = ("pure", "architecture", "public-export", "public-readback", "unavailable-export", "unavailable-readback")
DEADLINE = prior.DEADLINE
LIMITS = dict(prior.LIMITS, pure_seconds=180, **{"public-export_seconds":900})
_checked = prior.checked_declaration


def read(path):
    from tools.q121_runtime import campaign164_store as store
    return store.json_object(store.read_file(path.parent, path.name, 4 * 1024**2))


def source_maps(old, current):
    if (not set(old) <= set(current) or set(current) - set(old) != ADDITIONS
            or {name for name in old if old[name] != current[name]} != {DOCUMENT}
            or current[DOCUMENT] != DOCUMENT_SHA):
        raise ValueError("exact unchanged source plus registered cleanup-document pair required")
    return dict(path=DOCUMENT, historical_sha256=old[DOCUMENT], current_sha256=current[DOCUMENT],
        disposition="COMMITTED_NONEXECUTABLE_CLEANUP_RUNBOOK_PARAGRAPH_ONLY")


def node_reuse(value):
    nodes = value["collected"]
    if (type(nodes) is not list or len(nodes) != 200 or len(set(nodes)) != 200
            or value["exit_code"] != 0 or value["nonpass"] or value["collection_errors"]
            or value["boundary_denials"] or type(value["python_financial_calls"]) is not int
            or value["python_financial_calls"] != 0 or len(value["reports"]) != 600):
        raise ValueError("exact200 complete source node PASS required")
    seen = set()
    for row in value["reports"]:
        key = row["nodeid"], row["when"]
        if (row["nodeid"] not in nodes or row["when"] not in {"setup", "call", "teardown"}
                or row["outcome"] != "passed" or key in seen):
            raise ValueError("unique full node-stage PASS roster required")
        seen.add(key)
    return list(nodes)


class Context(prior.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-field-metadata-02"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered long-cold continuation command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tests.q12116.carry167_field_metadata_successor", "worker", name]


def historical():
    if q.digest(ROOT / INDEX) != INDEX_SHA: raise ValueError("exact partial field result required")
    value = read(ROOT / INDEX)
    if value["status"] != "PARTIAL_FIELD_SOURCE_AND_DECLARATION_PASS_PUBLICATION_TIME_FAIL":
        raise ValueError("retained public time failure required")
    return value


def source_inventory(context):
    pins = prior.source_inventory(context)
    for name in (*read(OLD / "seal.json")["source_pins"], *ADDITIONS):
        pins[name] = q.digest(context.root / name)
    return pins


def spent(context, *, permit_failure=False):
    return historical()["charged_seconds"] + 60 + prior._spent(context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    value = prior._resources(context, entry=entry)
    old = tuple(OLD.with_name("carry-whole-metadata-0" + str(i)) for i in range(1, 5))
    value["incremental_retained_bytes"] = base.retained_allocation((OLD, context.lane, prior.INPUTS))
    value["combined_retained_bytes"] = base.retained_allocation((*old, OLD, context.lane, prior.INPUTS))
    if value["incremental_retained_bytes"] > 64 * 1024**2 or value["combined_retained_bytes"] > 112 * 1024**2:
        raise ValueError("cumulative field-metadata retained cap")
    return value


def declaration_for(context):
    return _checked(SimpleNamespace(root=context.root, lane=OLD))


def configure():
    prior.ORDER, prior.TESTS, prior.ADMISSION, prior.LIMITS = ORDER, TESTS, ADMISSION, LIMITS
    prior.configure()
    base.source_inventory, base.spent, base.resources = source_inventory, spent, resources
    prior.checked_declaration = declaration_for


def seal(context, *, writers_done):
    if not writers_done or context.lane.exists() or time.time() + 120 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired long-cold lane required")
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    index, old = historical(), read(OLD / "seal.json")
    if q.digest(OLD / "seal.json") != index["seal"]["sha256"]:
        raise ValueError("exact preceding field seal required")
    source = source_inventory(context)
    pair = source_maps(old["source_pins"], source)
    # Cleanup documentation is non-executable; every other historical dependency stays exact.
    for name, sha in old["pins"].items():
        if name != DOCUMENT and q.digest(ROOT / name) != sha:
            raise ValueError("historical dependency/source changed: " + name)
    nodes = node_reuse(read(OLD / "commands/pure/test-results.json"))
    for name in ("pure", "architecture", "public-declare"):
        folder = OLD / "commands" / name
        receipt, custody = read(folder / "receipt.json"), read(folder / "custody.json")
        if (receipt["status"] != "PASS" or receipt["source_unchanged"] is not True or custody["status"] != "PASS"
                or custody["controller_receipt_sha256"] != q.digest(folder / "receipt.json")):
            raise ValueError("qualified prior source/declaration custody required")
    declaration_for(context)
    dependencies = base.python_dependencies()
    pins = {**old["pins"], **dependencies["pins"], **source, INDEX:INDEX_SHA}
    for path in OLD.rglob("*"):
        if path.is_file() and not path.is_relative_to(OLD / "scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    for path in (Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    state = resources(context, entry=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.field_metadata_long_cold.v1",
        source_pins=source, pins=pins, commands={n:context.command(n) for n in ORDER}, tests=TESTS,
        deadline=DEADLINE, limits=LIMITS, all_writers_done=True, resources=state,
        reused_source_nodes=nodes, documentation_source_pair=pair, financial_calls_authorized=0,
        prior_charged_seconds=index["charged_seconds"], administrative_booking_seconds=60,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_LONG_COLD_METADATA_NO_FINANCE", reused_source_nodes=len(nodes), resources=state)


def main():
    configure()
    context, name = Context(), sys.argv[1]
    if name == "worker": return prior.worker(context, sys.argv[2])
    if name == "seal": result = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "cleanup": result = base.cleanup(context)
    else: result = base.run(context, name)
    print(json.dumps({k:v for k,v in result.items() if k not in {"pins", "source_pins", "evidence_pins"}}, sort_keys=True), flush=True)
    return int(result["status"].startswith("FAIL"))


if __name__ == "__main__": raise SystemExit(main())
