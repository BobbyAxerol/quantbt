"""Immutable-registry recovery; retain failed source receipt and valid nodes."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace

from . import carry167_packed_source as original, qualify as q
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent
from .final166_visual_lane import verify

ROOT = original.ROOT
PARENT = ROOT / ".maturin/q121-16-7/attempt-001/carry-packed-source-01"
RECOVERY = "docs/upgrades/q121-16/CARRY_PACKED_MAPPING_SUCCESSOR.md"
MODULE = "tools/q121_runtime/carry167_packed_archive.py"
TEST = "tests/q12116/test_carry167_packed_archive.py"
base_resources = original.resources


class Context(original.Context):
    @property
    def lane(self): return PARENT.with_name("carry-packed-source-02")
    @property
    def tests(self): return (TEST,)
    def command(self, name):
        if name not in original.ORDER: raise ValueError("registered packed successor gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_packed_successor", "worker", name]


def reuse():
    old = json.loads((PARENT / "seal.json").read_bytes())
    preimages = json.loads((PARENT / "mapping-recovery-preimages.json").read_bytes())
    for name, sha in old["pins"].items():
        if name not in {MODULE, TEST} and q.digest(ROOT / name) != sha:
            raise ValueError("packed unchanged dependency differs: " + name)
    for name in (MODULE, TEST):
        row = preimages[name]
        if hashlib.sha256(row["text"].encode()).hexdigest() != row["sha256"] or row["sha256"] != old["pins"][name]:
            raise ValueError("exact packed source preimage required")
        before, after = row["text"], (ROOT / name).read_text()
        if name == MODULE:
            needle = 'self.pending_packets[index] = (header["chunks"], arrays)'
            if before.count(needle) != 1: raise ValueError("exact immutable-registry repair required")
            before = before.replace(needle, 'self.pending_packets[index] = (header["chunks"], dict(arrays))')
            if ast.dump(ast.parse(before), include_attributes=False) != ast.dump(ast.parse(after), include_attributes=False):
                raise ValueError("change outside private registry copy")
        else:
            tree = ast.parse(after)
            tree.body = [n for n in tree.body if getattr(n, "name", None) !=
                "test_consumption_uses_private_registry_without_mutating_decoder_mapping"]
            if ast.dump(ast.parse(before), include_attributes=False) != ast.dump(tree, include_attributes=False):
                raise ValueError("existing packed tests changed")
    proof = json.loads((PARENT / "commands/pure/test-results.json").read_bytes())
    receipt = json.loads((PARENT / "commands/pure/receipt.json").read_bytes())
    if (receipt["status"] != "FAIL_RETAINED" or receipt["source_unchanged"] is not True
            or q.digest(PARENT / "commands/pure/command.log") != receipt["log_sha256"]
            or proof["collection_errors"] or proof["boundary_denials"]):
        raise ValueError("exact retained packed failure evidence required")
    nodes = [r["nodeid"] for r in proof["reports"] if r["when"] == "call" and r["outcome"] == "passed"]
    if len(nodes) != len(set(nodes)) or len(nodes) != 200 or any(n.split("::", 1)[0] not in original.previous.TESTS for n in nodes):
        raise ValueError("exact200 unchanged source witness roster required")
    return nodes


def spent(context, *, permit_failure=False):
    return lane_spent(SimpleNamespace(lane=PARENT), permit_failure=True) + lane_spent(context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    value = base_resources(context, entry=entry)
    value["scratch_bytes"] += allocated(PARENT / "scratch")
    value["retained_bytes"] += q.retained_bytes(PARENT)
    if value["scratch_bytes"] > 64 * 1024**2 or value["retained_bytes"] > 16 * 1024**2:
        raise ValueError("combined packed original/successor budget exceeded")
    return value


def seal(context, *, writers_done=False):
    nodes = reuse()
    if json.loads((PARENT / "cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
        raise ValueError("original packed host cleanup required")
    original.resources = resources
    value = original.seal(context, writers_done=writers_done)
    pins = {str(p.relative_to(ROOT)): q.digest(p) for p in PARENT.rglob("*")
            if p.is_file() and not p.is_relative_to(PARENT / "scratch")}
    pins[RECOVERY] = q.digest(ROOT / RECOVERY)
    q.save(context.lane / "reuse.json", dict(pins=pins, reused_node_ids=nodes,
        executed_test_files=context.tests, original_test_inventory=original.TESTS))
    return value | dict(reused_nodes=len(nodes))


def checked(context):
    value = verify(context)
    manifest = json.loads((context.lane / "reuse.json").read_bytes())
    for name, sha in manifest["pins"].items():
        if q.digest(ROOT / name) != sha: raise ValueError("retained packed witness changed")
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
