"""Scalar schema recovery with original failure and exact old-node reuse."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace

from . import carry167_study_writer_lane as original, qualify as q
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent
from .final166_visual_lane import verify

ROOT = original.ROOT
PARENT = original.Context().lane
MODULE = "tools/q121_runtime/carry167_score_supplement.py"
RECOVERY = "docs/upgrades/q121-16/CARRY_SCORE_SCALAR_SUCCESSOR.md"
base_resources = original.resources
OLD = 'type(raw) is bytes and len(raw) == dtype.itemsize'
NEW = 'type(raw) is bytes and (len(raw) == dtype.itemsize or\n            (dtype.itemsize == 0 and dtype.kind in "SU" and raw == b"\\0" * (4 if dtype.kind == "U" else 1)))'


class Context(original.Context):
    @property
    def lane(self): return PARENT.with_name("carry-study-writer-source-02")
    @property
    def tests(self): return original.TESTS[-2:]
    def command(self, name):
        if name not in original.ORDER: raise ValueError("registered scalar successor gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_study_writer_successor", "worker", name]


def preserve():
    previous = verify(original.Context())
    text = (ROOT / MODULE).read_text()
    if text.count(OLD) != 1 or q.digest(ROOT / MODULE) != previous["pins"][MODULE]:
        raise ValueError("exact failed scalar source required")
    q.save(PARENT / "scalar-source-preimage.json", dict(module=MODULE, text=text, sha256=q.digest(ROOT / MODULE)))
    return dict(status="PRESERVED_EXACT_SCALAR_SOURCE")


def reuse():
    before = json.loads((PARENT / "scalar-source-preimage.json").read_bytes())
    parent = json.loads((PARENT / "seal.json").read_bytes())
    if hashlib.sha256(before["text"].encode()).hexdigest() != parent["pins"][MODULE] or before["sha256"] != parent["pins"][MODULE]:
        raise ValueError("scalar preimage differs")
    expected = before["text"].replace(OLD, NEW)
    if ast.dump(ast.parse(expected), include_attributes=False) != ast.dump(ast.parse((ROOT / MODULE).read_bytes()), include_attributes=False):
        raise ValueError("change outside scalar byte validation")
    for name, sha in parent["pins"].items():
        if name != MODULE and q.digest(ROOT / name) != sha: raise ValueError("unchanged scalar dependency differs: " + name)
    proof = json.loads((PARENT / "commands/pure/test-results.json").read_bytes())
    receipt = json.loads((PARENT / "commands/pure/receipt.json").read_bytes())
    if (receipt["status"] != "FAIL_RETAINED" or not receipt["source_unchanged"]
            or q.digest(PARENT / "commands/pure/command.log") != receipt["log_sha256"]
            or proof["collection_errors"] or proof["boundary_denials"]):
        raise ValueError("exact original scalar failure receipt required")
    nodes = [r["nodeid"] for r in proof["reports"] if r["when"] == "call" and r["outcome"] == "passed"
        and r["nodeid"].split("::", 1)[0] in original.OLD_TESTS]
    if len(nodes) != 236 or len(set(nodes)) != 236: raise ValueError("exact236 unchanged old nodes required")
    return nodes


def spent(context, *, permit_failure=False):
    return lane_spent(SimpleNamespace(lane=PARENT), permit_failure=True) + lane_spent(context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    value = base_resources(context, entry=entry)
    value["scratch_bytes"] += allocated(PARENT / "scratch")
    value["retained_bytes"] += q.retained_bytes(PARENT)
    if value["scratch_bytes"] > 64 * 1024**2 or value["retained_bytes"] > 32 * 1024**2:
        raise ValueError("combined study writer resources exceeded")
    return value


def seal(context, *, writers_done=False):
    nodes = reuse()
    if json.loads((PARENT / "cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
        raise ValueError("original host cleanup required")
    original.resources = resources
    value = original.seal(context, writers_done=writers_done)
    pins = {str(p.relative_to(ROOT)): q.digest(p) for p in PARENT.rglob("*")
        if p.is_file() and not p.is_relative_to(PARENT / "scratch")}
    pins[RECOVERY] = q.digest(ROOT / RECOVERY)
    q.save(context.lane / "reuse.json", dict(pins=pins, reused_node_ids=nodes, invalidated_codec_pass=20,
        executed_test_files=context.tests))
    return value | dict(reused_nodes=len(nodes))


def checked(context):
    value = verify(context)
    for name, sha in json.loads((context.lane / "reuse.json").read_bytes())["pins"].items():
        if q.digest(ROOT / name) != sha: raise ValueError("retained scalar evidence changed")
    reuse()
    return value


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "preserve": value = preserve()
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
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = original.ORDER, (), checked, resources, spent
        run.available_seconds = lambda c: min(180, 600 - spent(c) - 30, checked(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(name, context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
