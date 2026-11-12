"""Preparation-only checkpoint grant; pure tests cannot activate source decode."""
import hashlib
import json
import subprocess

from . import actual165_commit_context as prior
from .checkpoint165_metadata import DATA, NORMALIZED, prepare

NAME = "checkpoint-inventory-preflight-01"
LANE = NAME
REGISTRATION = "docs/upgrades/q121-16-5/CHECKPOINT_INVENTORY_PREFLIGHT_REGISTRATION.md"
REGISTRATIONS = (*prior.REGISTRATIONS, REGISTRATION, DATA, NORMALIZED)
PREDECESSOR = prior.LANE
PREDECESSORS = (*prior.PREDECESSORS, PREDECESSOR)
BASELINE = "ea3bfa9"
CARRIED_SECONDS = 119.98422097484581
RSS_BYTES = 512 * 1024**2
EXTRA_TESTS = ("tests/liquidity_q121165/test_checkpoint_inventory.py",
               "tests/liquidity_q121165/test_checkpoint_metadata.py",
               "tests/liquidity_q121165/test_preparation_progress.py")
FACTS = "docs/upgrades/q121-16-5/actual_commit_fixture_successor_result.json"
FACTS_SHA256 = "ca969d13bcd8a31add1f9ec1aa06bb956abd2113533cddddc90f58e84fb85b83"
FINAL_SHA256 = "de97617acbbd172f68a4617bd8885bd2360bcef6472ce3b8eb750cfa5d8cdca7"
CHANGED = frozenset(("tools/q121_runtime/actual165_control.py",))
ADDED = frozenset(("tools/q121_runtime/limited165/checkpoint_inventory.py",
    "tools/q121_runtime/checkpoint165_metadata.py", "tools/q121_runtime/checkpoint165_context.py",
    "tests/liquidity_q121165/test_checkpoint_inventory.py",
    "tests/liquidity_q121165/test_checkpoint_metadata.py", REGISTRATION, DATA, NORMALIZED))


def predecessor(root, phase, pins, hash_file):
    if hash_file(root / FACTS) != FACTS_SHA256:
        raise ValueError("CHECKPOINT_PREDECESSOR_FACTS_CHANGED")
    facts = json.loads((root / FACTS).read_text())
    old = phase / PREDECESSOR
    expected = dict(facts["evidence_pins"])
    expected[str((old / "final-metadata.json").relative_to(root))] = FINAL_SHA256
    actual = {str(p.relative_to(root)): hash_file(p) for p in old.rglob("*") if p.is_file()}
    if actual != expected:
        raise ValueError("CHECKPOINT_PREDECESSOR_EVIDENCE_CHANGED")
    evidence = dict(facts["predecessor_evidence_pins"])
    evidence.update(actual)
    evidence[FACTS] = FACTS_SHA256
    if any(hash_file(root / n) != h for n, h in evidence.items()):
        raise ValueError("CHECKPOINT_OLDER_EVIDENCE_CHANGED")
    entry = json.loads((old / "entry.json").read_text())
    budget = json.loads((old / "budget-exit.json").read_text())
    if (budget["total_charged_upper_seconds"] != CARRIED_SECONDS or budget["grant_total_seconds"] != 600
            or not budget["future_successor_must_carry_this_upper_debit"]
            or facts["status"] != "APPROVED_NARROW_SCOPE_PASS"):
        raise ValueError("CHECKPOINT_PREDECESSOR_BUDGET_OR_STATUS")
    previous = entry["pins"]
    changed = {n for n in previous if previous[n] != pins.get(n)}
    if changed != CHANGED or set(pins) - set(previous) != ADDED:
        raise ValueError("CHECKPOINT_SOURCE_SCOPE")
    for name in CHANGED:
        blob = subprocess.check_output(["git", "show", BASELINE + ":" + name], cwd=root)
        if hashlib.sha256(blob).hexdigest() != previous[name]:
            raise ValueError("CHECKPOINT_PREDECESSOR_SOURCE_NOT_COMMITTED")
    inventory = prepare(root)
    evidence.update(inventory["metadata_pins"])
    return dict(baseline=BASELINE, context=NAME, carried_upper_seconds=CARRIED_SECONDS,
        predecessor_evidence_pins=evidence, predecessor_source_delta=sorted(changed),
        predecessor_new_source=sorted(ADDED), checkpoint_inventory=inventory,
        source_decode_authorized=False, native_calls_authorized=0)
