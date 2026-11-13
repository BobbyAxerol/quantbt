"""Owner-approved fixture recovery with immutable prior evidence and no reruns."""
from __future__ import annotations

import ast
import json
import sys
import time

from . import packet_a_source as source

PRIOR = source.LANE
LANE = PRIOR.with_name("packet-a-source-02")
FAILED = "tests/test_order_business_contract.py::test_response_cannot_precede_setup_or_known_command_dispatch"
CHANGED = ("tests/test_order_business_contract.py", "tools/q121_runtime/packet_a_source.py")


def prior_evidence():
    entry = json.loads((PRIOR / "entry.json").read_bytes())
    nodes = json.loads((PRIOR / "pure-nodes.json").read_bytes())
    calls = [row for row in nodes["results"] if row["when"] == "call"]
    passed = sorted(row["nodeid"] for row in calls if row["outcome"] == "passed")
    failed = [row["nodeid"] for row in calls if row["outcome"] == "failed"]
    if len(passed) != len(set(passed)) or len(passed) != 82 or failed != [FAILED]:
        raise RuntimeError("PACKET_A_PRIOR_NODE_ROSTER_CHANGED")
    return entry, passed


def check_fixture_scope():
    old = ast.parse((PRIOR / "source-before-recovery/test_order_business_contract.py").read_bytes())
    new = ast.parse((source.ROOT / CHANGED[0]).read_bytes())
    name = FAILED.split("::")[1]
    for tree in (old, new):
        matched = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
        if len(matched) != 1:
            raise RuntimeError("PACKET_A_RECOVERY_FUNCTION_IDENTITY")
        matched[0].body = []
    if ast.dump(old) != ast.dump(new):
        raise RuntimeError("PACKET_A_UNAPPROVED_TEST_MUTATION")


def seal():
    if LANE.exists() or time.time() >= source.DEADLINE:
        raise RuntimeError("PACKET_A_SUCCESSOR_EXISTS_OR_DEADLINE")
    entry, passed = prior_evidence()
    for name, expected in entry["pins"].items():
        path = (PRIOR / "source-before-recovery" / name.split("/")[-1]
                if name in CHANGED else source.ROOT / name)
        if not path.is_file() or source.digest(path) != expected:
            raise RuntimeError("PACKET_A_PRIOR_PIN_CHANGED: " + name)
    check_fixture_scope()
    pins = dict(entry["pins"])
    for name in CHANGED:
        pins[name] = source.digest(source.ROOT / name)
    extra = [PRIOR / name for name in (
        "entry.json", "pure-nodes.json", "pure-junit.xml", "cleanup.json",
        "commands/pure/receipt.json", "commands/pure/command.log",
        "source-before-recovery/test_order_business_contract.py",
        "source-before-recovery/packet_a_source.py")]
    extra.extend((PRIOR / "nodes").glob("*.json"))
    extra.append(source.ROOT / "tools/q121_runtime/packet_a_recovery.py")
    pins.update({str(path.relative_to(source.ROOT)): source.digest(path) for path in extra})
    prior_seconds = (json.loads((PRIOR / "commands/pure/receipt.json").read_bytes())["elapsed_seconds"]
                     + json.loads((PRIOR / "cleanup.json").read_bytes())["elapsed_seconds"])
    LANE.mkdir(parents=True)
    source.save(LANE / "entry.json", dict(entry, pins=pins,
        schema="quantbt.packet_a.fixture_successor.v1", prior_entry_sha256=source.digest(PRIOR / "entry.json"),
        reused_passed_nodes=passed, corrected_node=FAILED, prior_command_seconds=prior_seconds,
        approved_mutations=list(CHANGED), no_production_or_rust_mutation=True))
    source.verify()
    return dict(status="SEALED_FIXTURE_SUCCESSOR", reused_passes=len(passed), pins=len(pins))


def main():
    source.LANE = LANE
    source.SCRATCH = LANE / "scratch"
    action = sys.argv[1]
    if action == "seal":
        return seal()
    entry = source.verify()
    if action == "worker":
        raise SystemExit(source.worker(sys.argv[2], deselected=entry["reused_passed_nodes"]))
    if action == "cleanup":
        return source.cleanup()
    source.PRIOR_COMMAND_SECONDS = entry["prior_command_seconds"]
    return source.command(action, worker_module="tools.q121_runtime.packet_a_recovery")


if __name__ == "__main__":
    result = main()
    print(json.dumps(result, sort_keys=True))
    if result.get("returncode") or result.get("guard_failure"):
        raise SystemExit(1)
