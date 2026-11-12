"""Closed synthetic reader grant; actual payload opening stays unauthorized."""
import hashlib
import json
import subprocess

from . import checkpoint165_schema_context as prior
from .checkpoint165_metadata import _stat

NAME = "checkpoint-reader-source-01"
LANE = NAME
REGISTRATION = "docs/upgrades/q121-16-5/CHECKPOINT_READER_SOURCE_REGISTRATION.md"
REGISTRATIONS = (*prior.REGISTRATIONS, REGISTRATION)
PREDECESSOR = prior.LANE
PREDECESSORS = (*prior.PREDECESSORS, PREDECESSOR)
BASELINE = "53e912e"
CARRIED_SECONDS = 202.69870874191358
RSS_BYTES = prior.RSS_BYTES
EXTRA_TESTS = (*prior.EXTRA_TESTS, "tests/liquidity_q121165/test_checkpoint_reader.py",
               "tests/liquidity_q121165/test_checkpoint_scan.py")
FACTS = "docs/upgrades/q121-16-5/checkpoint_metadata_schema_successor_result.json"
FACTS_SHA256 = "49580834a3ce6faccf124e0626efad9158544bf8c8d378ef9903ee3e30b8dfd6"
FINAL_SHA256 = "2c12ae34086a71b1e388438e2a635c6d8ba3c1a8e11646d043b31f86e997f293"
CHANGED = frozenset(("tools/q121_runtime/actual165_control.py",))
ADDED = frozenset((REGISTRATION, "tools/q121_runtime/checkpoint165_reader_context.py",
    "tools/q121_runtime/limited165/checkpoint_reader.py", "tools/q121_runtime/limited165/checkpoint_scan.py",
    "tests/liquidity_q121165/test_checkpoint_reader.py", "tests/liquidity_q121165/test_checkpoint_scan.py"))


def predecessor(root, phase, pins, hash_file):
    if hash_file(root / FACTS) != FACTS_SHA256:
        raise ValueError("CHECKPOINT_READER_PREDECESSOR_FACTS_CHANGED")
    facts = json.loads((root / FACTS).read_text())
    old = phase / PREDECESSOR
    expected = dict(facts["evidence_pins"])
    expected[str((old / "final-metadata.json").relative_to(root))] = FINAL_SHA256
    actual = {str(p.relative_to(root)): hash_file(p) for p in old.rglob("*") if p.is_file()}
    if actual != expected or facts["status"] != "APPROVED_NARROW_SCOPE_PASS":
        raise ValueError("CHECKPOINT_READER_PREDECESSOR_EVIDENCE_CHANGED")
    entry = json.loads((old / "entry.json").read_text())
    changed = {n for n in entry["pins"] if entry["pins"][n] != pins.get(n)}
    if changed != CHANGED or set(pins) - set(entry["pins"]) != ADDED:
        raise ValueError("CHECKPOINT_READER_SOURCE_SCOPE")
    for name in CHANGED:
        raw = subprocess.check_output(["git", "show", BASELINE + ":" + name], cwd=root)
        if hashlib.sha256(raw).hexdigest() != entry["pins"][name]:
            raise ValueError("CHECKPOINT_READER_BASELINE_NOT_COMMITTED")
    evidence = dict(entry["predecessor_evidence_pins"])
    evidence.update(actual)
    evidence[FACTS] = FACTS_SHA256
    if any(hash_file(root / n) != h for n, h in evidence.items()):
        raise ValueError("CHECKPOINT_READER_OLDER_EVIDENCE_CHANGED")
    budget = json.loads((old / "budget-exit.json").read_text())
    if budget["total_charged_upper_seconds"] != CARRIED_SECONDS or budget["grant_total_seconds"] != 600:
        raise ValueError("CHECKPOINT_READER_BUDGET_CARRY")
    inventory = entry["checkpoint_inventory"]
    for name, expected_stat in inventory["payload_stat_identities"].items():
        if _stat(root, name, expected_stat[0]) != expected_stat:
            raise ValueError("CHECKPOINT_READER_PAYLOAD_STAT_CHANGED")
    return dict(baseline=BASELINE, context=NAME, carried_upper_seconds=CARRIED_SECONDS,
        predecessor_evidence_pins=evidence, predecessor_source_delta=sorted(changed),
        predecessor_new_source=sorted(ADDED), checkpoint_inventory=inventory,
        source_decode_authorized=False, native_calls_authorized=0)
