"""Closed schema-repair grant; authenticate the failed preflight, never retry it."""
import hashlib
import json
import subprocess

from . import checkpoint165_context as prior
from .checkpoint165_metadata import prepare

NAME = "checkpoint-schema-successor-01"
LANE = NAME
REGISTRATION = "docs/upgrades/q121-16-5/CHECKPOINT_METADATA_SCHEMA_SUCCESSOR_REGISTRATION.md"
REGISTRATIONS = (*prior.REGISTRATIONS, REGISTRATION)
PREDECESSOR = prior.LANE
PREDECESSORS = (*prior.PREDECESSORS, PREDECESSOR)
BASELINE = "94ccdaf"
CARRIED_SECONDS = 150.2068624518458
RSS_BYTES = prior.RSS_BYTES
EXTRA_TESTS = prior.EXTRA_TESTS
FACTS = "docs/upgrades/q121-16-5/checkpoint_inventory_preflight_result.json"
FACTS_SHA256 = "76612688d74e5bf0b45a1381c578547b861f0117fcd144ae509713b150a0b84b"
FINAL_SHA256 = "c2695075fc2244197e695d671adaaaea17e1ab6de40282e657f7eb67581eea2a"
CHANGED = frozenset(("tools/q121_runtime/actual165_control.py",
    "tools/q121_runtime/checkpoint165_metadata.py", "tests/liquidity_q121165/test_checkpoint_metadata.py"))
ADDED = frozenset(("tools/q121_runtime/checkpoint165_schema_context.py", REGISTRATION))


def predecessor(root, phase, pins, hash_file):
    if hash_file(root / FACTS) != FACTS_SHA256:
        raise ValueError("CHECKPOINT_SCHEMA_PREDECESSOR_FACTS_CHANGED")
    facts = json.loads((root / FACTS).read_text())
    old = phase / PREDECESSOR
    expected = dict(facts["evidence_pins"])
    expected[str((old / "final-metadata.json").relative_to(root))] = FINAL_SHA256
    actual = {str(p.relative_to(root)): hash_file(p) for p in old.rglob("*") if p.is_file()}
    if actual != expected or (old / "entry.json").exists():
        raise ValueError("CHECKPOINT_SCHEMA_PREDECESSOR_EVIDENCE_CHANGED")
    evidence = dict(facts["predecessor_evidence_pins"])
    evidence.update(actual)
    evidence[FACTS] = FACTS_SHA256
    # The earlier custody authenticated this committed fact separately.
    evidence[prior.FACTS] = prior.FACTS_SHA256
    if any(hash_file(root / n) != h for n, h in evidence.items()):
        raise ValueError("CHECKPOINT_SCHEMA_OLDER_EVIDENCE_CHANGED")
    budget = json.loads((old / "budget-exit.json").read_text())
    if (budget["total_charged_upper_seconds"] != CARRIED_SECONDS or budget["grant_total_seconds"] != 600
            or not budget["future_successor_must_carry_this_upper_debit"]
            or facts["status"] != "SEAL_FAIL_RETAINED_PURE_NOT_RUN"):
        raise ValueError("CHECKPOINT_SCHEMA_PREDECESSOR_BUDGET_OR_STATUS")
    previous = json.loads((old / "source-pins-after-failure.json").read_text())
    changed = {n for n in previous if previous[n] != pins.get(n)}
    if changed != CHANGED or set(pins) - set(previous) != ADDED:
        raise ValueError("CHECKPOINT_SCHEMA_SOURCE_SCOPE")
    for name in CHANGED:
        blob = subprocess.check_output(["git", "show", BASELINE + ":" + name], cwd=root)
        if hashlib.sha256(blob).hexdigest() != previous[name]:
            raise ValueError("CHECKPOINT_SCHEMA_FAILED_SOURCE_NOT_COMMITTED")
    inventory = prepare(root)
    evidence.update(inventory["metadata_pins"])
    return dict(baseline=BASELINE, context=NAME, carried_upper_seconds=CARRIED_SECONDS,
        predecessor_evidence_pins=evidence, predecessor_source_delta=sorted(changed),
        predecessor_new_source=sorted(ADDED), checkpoint_inventory=inventory,
        source_decode_authorized=False, native_calls_authorized=0)
