"""Final wrapper field/source-schema closure; no repeated financial/cold batch."""
import ast
import hashlib
import json
from types import SimpleNamespace
from pathlib import Path
import sys
import time

from . import carry167_study_writer_successor as previous, qualify as q
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent
from .final166_visual_lane import verify

original, ROOT, PARENT = previous.original, previous.ROOT, previous.Context().lane
PRELAUNCH = PARENT.with_name("carry-study-writer-source-03")
MODULE = "tools/q121_runtime/carry167_study_archive.py"
TEST = "tests/q12116/test_carry167_study_archive.py"
RECOVERY = "docs/upgrades/q121-16/CARRY_WRAPPER_FIELDS_SUCCESSOR.md"
ORDER = ("pure", "architecture")


class Context(original.Context):
    @property
    def lane(self): return PARENT.with_name("carry-study-writer-source-04")
    @property
    def tests(self): return (TEST,)
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered final writer gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_study_writer_final", "worker", name]


def preserve():
    previous.checked(previous.Context())
    q.save(PARENT / "wrapper-source-preimages.json", {name: dict(text=(ROOT / name).read_text(), sha256=q.digest(ROOT / name))
        for name in (MODULE, TEST)})
    return dict(status="PRESERVED_WRAPPER_PREIMAGES")


def normalized(text):
    tree = ast.parse(text)
    for row in tree.body:
        if isinstance(row, ast.ClassDef) and row.name == "StudyArchive":
            row.body = [n for n in row.body if getattr(n, "name", None) != "finish_account"]
    tree.body = [n for n in tree.body if not isinstance(n, ast.Assign) or
        not any(isinstance(target, ast.Name) and target.id == "BASE_FIELDS" for target in n.targets)]
    return ast.dump(tree, include_attributes=False)


def reuse():
    parent = json.loads((PARENT / "seal.json").read_bytes())
    preimages = json.loads((PARENT / "wrapper-source-preimages.json").read_bytes())
    for name, row in preimages.items():
        if hashlib.sha256(row["text"].encode()).hexdigest() != row["sha256"] or row["sha256"] != parent["pins"][name]:
            raise ValueError("final writer preimage differs")
    # Three declared schema predicates are source-normalized exactly below;
    # all object/native/request/chunk/cold-consumer bodies otherwise stay fixed.
    before = preimages[MODULE]["text"]
    replacements = (
        ('and type(manifest["record_count"]) is int and 0 < manifest["record_count"] <= limits.max_records,',
         'and type(manifest["record_count"]) is int and 0 < manifest["record_count"] <= limits.max_records\n        and type(manifest["account_intents"]) is int and 0 <= manifest["account_intents"] <= limits.max_accounts\n        and type(manifest["table_chunks"]) is int and 0 <= manifest["table_chunks"] <= limits.max_records,'),
        ('source["schema"] == SCHEMA + ".intent" and source["limits"] == asdict(limits)',
         'set(source) == {"schema", "limits", "binding", "checkpoint_recovery", "financial_execution"}\n        and source["schema"] == SCHEMA + ".intent" and source["limits"] == asdict(limits)\n        and _sha(source["binding"]) and source["checkpoint_recovery"] == "NOT_PROVIDED"\n        and source["financial_execution"] == "NONE"'),
        ('kind in schemas and set(data) == schemas[kind]', 'type(kind) is str and kind in schemas and set(data) == schemas[kind]'),
    )
    for old, new in replacements:
        if before.count(old) != 1: raise ValueError("exact final schema preimage required")
        before = before.replace(old, new)
    if normalized(before) != normalized((ROOT / MODULE).read_text()):
        raise ValueError("change outside final wrapper/schema closure")
    for name, sha in parent["pins"].items():
        if name not in (MODULE, TEST) and q.digest(ROOT / name) != sha:
            raise ValueError("final writer unchanged dependency differs: " + name)
    nodes = list(json.loads((PARENT / "reuse.json").read_bytes())["reused_node_ids"])
    proof = json.loads((PARENT / "commands/pure/test-results.json").read_bytes())
    receipt = json.loads((PARENT / "commands/pure/receipt.json").read_bytes())
    cold = json.loads((PARENT / "commands/cold-writer/receipt.json").read_bytes())
    if (receipt["status"] != "PASS" or cold["status"] != "PASS" or not receipt["source_unchanged"]
            or q.digest(PARENT / "commands/pure/command.log") != receipt["log_sha256"]
            or q.digest(PARENT / "commands/cold-writer/command.log") != cold["log_sha256"]):
        raise ValueError("complete original writer/retained joins required")
    nodes += [r["nodeid"] for r in proof["reports"] if r["when"] == "call" and r["outcome"] == "passed"
        and r["nodeid"].split("::", 1)[0] != TEST]
    if len(nodes) != len(set(nodes)): raise ValueError("duplicate final reuse node")
    return nodes


def spent(context, *, permit_failure=False):
    return 10.0 + previous.spent(SimpleNamespace(lane=PARENT), permit_failure=True) + lane_spent(context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    value = previous.base_resources(context, entry=entry)
    for path in (previous.PARENT, PARENT, PRELAUNCH):
        value["scratch_bytes"] += allocated(path / "scratch")
        value["retained_bytes"] += q.retained_bytes(path)
    if value["scratch_bytes"] > 64 * 1024**2 or value["retained_bytes"] > 32 * 1024**2:
        raise ValueError("combined final writer resources exceeded")
    return value


def seal(context, *, writers_done=False):
    nodes = reuse()
    if json.loads((PARENT / "cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
        raise ValueError("parent writer cleanup required")
    original.resources = resources
    original.ORDER, original.TESTS = ORDER, context.tests
    value = original.seal(context, writers_done=writers_done)
    pins = {}
    for path in (previous.PARENT, PARENT, PRELAUNCH):
        pins.update({str(p.relative_to(ROOT)): q.digest(p) for p in path.rglob("*")
            if p.is_file() and not p.is_relative_to(path / "scratch")})
    pins[RECOVERY] = q.digest(ROOT / RECOVERY)
    q.save(context.lane / "reuse.json", dict(pins=pins, reused_node_ids=nodes, executed_test_files=context.tests,
        retained_cold_result_sha256=q.digest(PARENT / "result.json")))
    return value | dict(reused_nodes=len(nodes))


def checked(context):
    value = verify(context)
    for name, sha in json.loads((context.lane / "reuse.json").read_bytes())["pins"].items():
        if q.digest(ROOT / name) != sha: raise ValueError("final writer retained evidence changed")
    reuse()
    return value


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "retain-prelaunch":
        q.save(PRELAUNCH / "observed-prelaunch-failures.json", dict(
            status="TWO_PRELAUNCH_FAILURES_RETAINED_NO_WORKER_OR_ACCOUNT", source="OBSERVED_TOOL_TRACES_NOT_REEXECUTED",
            raw_logs="NOT_CAPTURED_BEFORE_CONTROLLER_ENTRY", exact_wall_seconds=None, conservative_debit_seconds=10,
            failures=[dict(command="seal", error="ValueError: registered final writer gate required"),
                dict(command="pure", error="FileNotFoundError: source03 seal.json")]))
        value = dict(status="RETAINED_PRELAUNCH_FAILURE_NOTES")
    elif name == "preserve": value = preserve()
    elif name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker":
        checked(context)
        raise SystemExit(original.worker(context, sys.argv[2]))
    elif name == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=checked, resource_state=resources, debit=spent)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), checked, resources, spent
        run.available_seconds = lambda c: min(180, 600 - spent(c) - 30, checked(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(name, context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
