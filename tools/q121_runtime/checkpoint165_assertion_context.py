"""Two assertion spellings and owner-approved storage; no real read authority."""
import hashlib
import json
import subprocess

from . import checkpoint165_reader_context as prior
from .checkpoint165_metadata import _stat

NAME = "checkpoint-reader-assertion-successor-01"
LANE = NAME
REGISTRATION = "docs/upgrades/q121-16-5/CHECKPOINT_READER_ASSERTION_SUCCESSOR_REGISTRATION.md"
REGISTRATIONS = (*prior.REGISTRATIONS, REGISTRATION)
PREDECESSOR = prior.LANE
PREDECESSORS = (*prior.PREDECESSORS, PREDECESSOR)
BASELINE = "5742101"
CARRIED_SECONDS = 255.47998164907287
RSS_BYTES = prior.RSS_BYTES
RETAINED_BYTES = 6 * 1024**2
EXTRA_TESTS = prior.EXTRA_TESTS
FACTS = "docs/upgrades/q121-16-5/checkpoint_reader_source_result.json"
FACTS_SHA256 = "9e3ddc8fefae7868f1a298c540207cb28f742d9543c7ebf8b365557dc4926d63"
FINAL_SHA256 = "c9ab4dc95a50d2e72fcbe1a1a7d594cfa57328e21fe989e0310d19e400c083a2"
CHANGED = frozenset(("tools/q121_runtime/actual165_control.py", "tests/liquidity_q121165/test_checkpoint_reader.py"))
ADDED = frozenset((REGISTRATION, "tools/q121_runtime/checkpoint165_assertion_context.py"))


def predecessor(root, phase, pins, hash_file):
    if hash_file(root / FACTS) != FACTS_SHA256:
        raise ValueError("CHECKPOINT_ASSERTION_PREDECESSOR_FACTS_CHANGED")
    facts = json.loads((root / FACTS).read_text())
    old = phase / PREDECESSOR
    expected = dict(facts["evidence_pins"])
    expected[str((old / "final-metadata.json").relative_to(root))] = FINAL_SHA256
    actual = {str(p.relative_to(root)): hash_file(p) for p in old.rglob("*") if p.is_file()}
    if actual != expected or facts["status"] != "SYNTHETIC_GATE_FAIL_RETAINED":
        raise ValueError("CHECKPOINT_ASSERTION_PREDECESSOR_EVIDENCE_CHANGED")
    entry = json.loads((old / "entry.json").read_text())
    changed = {n for n in entry["pins"] if entry["pins"][n] != pins.get(n)}
    if changed != CHANGED or set(pins) - set(entry["pins"]) != ADDED:
        raise ValueError("CHECKPOINT_ASSERTION_SOURCE_SCOPE")
    for name in CHANGED:
        raw = subprocess.check_output(["git", "show", BASELINE + ":" + name], cwd=root)
        if hashlib.sha256(raw).hexdigest() != entry["pins"][name]:
            raise ValueError("CHECKPOINT_ASSERTION_BASELINE_NOT_COMMITTED")
        if name.startswith("tests/"):
            expected_test = raw.replace(b'("trailing", "TRAILING_MEMBER_OR_BYTES"), ("members", "TRAILING_MEMBER_OR_BYTES")',
                b'("trailing", "GZIP_TRAILING_MEMBER_OR_BYTES"), ("members", "GZIP_TRAILING_MEMBER_OR_BYTES")')
            if (root / name).read_bytes() != expected_test:
                raise ValueError("CHECKPOINT_ASSERTION_EXACT_TWO_STRINGS_ONLY")
    evidence = dict(entry["predecessor_evidence_pins"])
    evidence.update(actual)
    evidence[FACTS] = FACTS_SHA256
    if any(hash_file(root / n) != h for n, h in evidence.items()):
        raise ValueError("CHECKPOINT_ASSERTION_OLDER_EVIDENCE_CHANGED")
    budget = json.loads((old / "budget-exit.json").read_text())
    if budget["total_charged_upper_seconds"] != CARRIED_SECONDS or budget["grant_total_seconds"] != 600:
        raise ValueError("CHECKPOINT_ASSERTION_BUDGET_CARRY")
    inventory = entry["checkpoint_inventory"]
    for name, expected_stat in inventory["payload_stat_identities"].items():
        if _stat(root, name, expected_stat[0]) != expected_stat:
            raise ValueError("CHECKPOINT_ASSERTION_PAYLOAD_STAT_CHANGED")
    return dict(baseline=BASELINE, context=NAME, carried_upper_seconds=CARRIED_SECONDS,
        predecessor_evidence_pins=evidence, predecessor_source_delta=sorted(changed),
        predecessor_new_source=sorted(ADDED), checkpoint_inventory=inventory,
        source_decode_authorized=False, native_calls_authorized=0)
