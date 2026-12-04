"""Fixture-only continuation: current node reuse, no native/account retry."""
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
BASE = ROOT / ".maturin/q121-16-7/attempt-001"
PARENTS = tuple(BASE / ("carry-packed-source-" + suffix) for suffix in ("01", "02"))
TEST = "tests/q12116/test_carry167_packed_archive.py"
MODULE = "tools/q121_runtime/carry167_packed_archive.py"
RECOVERY = "docs/upgrades/q121-16/CARRY_PACKED_FIXTURE_SUCCESSOR.md"
FUNCTION = TEST + "::test_exact_chunk_reader_checks_packet_header_and_raw_budget"
base_resources = original.resources


class Context(original.Context):
    @property
    def lane(self): return BASE / "carry-packed-source-03"
    @property
    def tests(self): return reuse()["remaining"]
    def command(self, name):
        if name not in original.ORDER: raise ValueError("registered packed fixture gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_packed_fixture", "worker", name]


def reuse():
    seals = [json.loads((p / "seal.json").read_bytes()) for p in PARENTS]
    for number, seal in enumerate(seals):
        for name, sha in seal["pins"].items():
            if name != TEST and (number == 1 or name != MODULE) and q.digest(ROOT / name) != sha:
                raise ValueError("packed fixture dependency changed: " + name)
    before = json.loads((PARENTS[1] / "fixture-recovery-preimage.json").read_bytes())
    if (before["path"] != TEST or hashlib.sha256(before["text"].encode()).hexdigest() != before["sha256"]
            or before["sha256"] != seals[1]["pins"][TEST]):
        raise ValueError("exact budget fixture preimage required")
    needle = 'else: arrays[field] = np.zeros(packed.PACKED_BYTES+1, dtype="uint8")'
    fixed = 'else:\n        arrays = dict(arrays)\n        arrays[field] = np.zeros(packed.PACKED_BYTES+1, dtype="uint8")'
    if before["text"].count(needle) != 1 or ast.dump(ast.parse(before["text"].replace(needle, fixed)), include_attributes=False) != ast.dump(
            ast.parse((ROOT / TEST).read_bytes()), include_attributes=False):
        raise ValueError("change outside private budget-fixture registry")
    proofs = []
    for parent in PARENTS:
        receipt = json.loads((parent / "commands/pure/receipt.json").read_bytes())
        proof = json.loads((parent / "commands/pure/test-results.json").read_bytes())
        if (receipt["status"] != "FAIL_RETAINED" or receipt["source_unchanged"] is not True
                or q.digest(parent / "commands/pure/command.log") != receipt["log_sha256"]
                or proof["collection_errors"] or proof["boundary_denials"]):
            raise ValueError("exact retained packed fixture failure required")
        proofs.append(proof)
    calls = lambda proof: [r["nodeid"] for r in proof["reports"] if r["when"] == "call" and r["outcome"] == "passed"]
    existing = calls(proofs[0])
    packed = [n for n in calls(proofs[1]) if not n.startswith(FUNCTION + "[")]
    remaining = [n for n in proofs[1]["collected"] if n not in packed]
    if (len(existing) != 200 or any(n.split("::", 1)[0] not in original.previous.TESTS for n in existing)
            or len(packed) != 20 or len(remaining) != 16 or len(set(existing + packed)) != 220):
        raise ValueError("exact200+20 reused and16remaining packed source nodes required")
    return dict(reused=existing + packed, remaining=remaining, invalidated_passes=3)


def spent(context, *, permit_failure=False):
    return sum(lane_spent(SimpleNamespace(lane=p), permit_failure=True) for p in PARENTS) + lane_spent(
        context, permit_failure=permit_failure)


def resources(context, *, entry=False):
    value = base_resources(context, entry=entry)
    value["scratch_bytes"] += sum(allocated(p / "scratch") for p in PARENTS)
    value["retained_bytes"] += sum(q.retained_bytes(p) for p in PARENTS)
    if value["scratch_bytes"] > 64 * 1024**2 or value["retained_bytes"] > 16 * 1024**2:
        raise ValueError("combined packed fixture resource cap exceeded")
    return value


def seal(context, *, writers_done=False):
    proof = reuse()
    for p in PARENTS:
        if json.loads((p / "cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
            raise ValueError("both prior packed host cleanups required")
    original.resources = resources
    value = original.seal(context, writers_done=writers_done)
    pins = {str(p.relative_to(ROOT)): q.digest(p) for parent in PARENTS for p in parent.rglob("*")
            if p.is_file() and not p.is_relative_to(parent / "scratch")}
    pins[RECOVERY] = q.digest(ROOT / RECOVERY)
    q.save(context.lane / "reuse.json", dict(pins=pins, **proof, executed_node_ids=context.tests))
    return value | dict(reused_nodes=220, scheduled_nodes=16)


def checked(context):
    value = verify(context)
    manifest = json.loads((context.lane / "reuse.json").read_bytes())
    for name, sha in manifest["pins"].items():
        if q.digest(ROOT / name) != sha: raise ValueError("packed fixture retained proof changed")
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
