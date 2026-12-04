"""Immutable COMMIT-fixture successor; retain both spent lanes and their costs."""
import hashlib
import json
import subprocess

from . import actual165_dtype_context as prior

NAME = "commit-fixture-successor-01"
LANE = "actual-output-commit-successor-01"
REGISTRATION = "docs/upgrades/q121-16-5/ACTUAL_COMMIT_FIXTURE_SUCCESSOR_REGISTRATION.md"
REGISTRATIONS = (prior.REGISTRATION, REGISTRATION)
PREDECESSOR = prior.LANE
PREDECESSORS = (prior.PREDECESSOR, PREDECESSOR)
BASELINE = "47cc746"
CARRIED_SECONDS = 70.60886404186022
FACTS = "docs/upgrades/q121-16-5/actual_output_dtype_successor_result.json"
FACTS_SHA256 = "caa4fb2ac664b174b5cc6134b329f50b31749e0aa8be677895567411b7199abe"
FINAL_SHA256 = "5cc941c08b4ce9d3c908d0c2bcf14b8724131c0600db994664e6035efb345211"
CHANGED = frozenset(("tools/q121_runtime/actual165_control.py",
    "tests/liquidity_q121165/test_actual_wire.py"))
ADDED = frozenset(("tools/q121_runtime/actual165_commit_context.py", REGISTRATION))


def predecessor(root, phase, pins, digest):
    evidence = prior.authenticate_evidence(root, phase / prior.PREDECESSOR, digest)
    evidence[prior.FACTS] = prior.FACTS_SHA256
    if digest(root / FACTS) != FACTS_SHA256:
        raise ValueError("DTYPE_PREDECESSOR_FACTS_CHANGED")
    facts = json.loads((root / FACTS).read_text())
    old = phase / PREDECESSOR
    expected = dict(facts["evidence_pins"])
    expected[str((old / "final-metadata.json").relative_to(root))] = FINAL_SHA256
    actual = {str(p.relative_to(root)): digest(p) for p in old.rglob("*") if p.is_file()}
    if actual != expected:
        raise ValueError("DTYPE_PREDECESSOR_EVIDENCE_CHANGED")
    evidence.update(actual)
    evidence[FACTS] = FACTS_SHA256
    read = lambda name: json.loads((old / name).read_text())
    entry, budget = read("entry.json"), read("budget-exit.json")
    if (budget["total_charged_upper_seconds"] != CARRIED_SECONDS or budget["grant_total_seconds"] != 600
            or not budget["future_successor_must_carry_this_upper_debit"]
            or read("collect/result.json")["cases"] != 375
            or read("tests/receipt.json")["status"] != "FAIL_RETAINED"
            or read("cleanup.json")["status"] != "PASS" or (old / "architecture").exists()
            or any(evidence.get(n) != h for n, h in entry["predecessor_evidence_pins"].items())):
        raise ValueError("DTYPE_PREDECESSOR_IDENTITY_OR_BUDGET")
    previous = entry["pins"]
    changed = {n for n in previous if previous[n] != pins.get(n)}
    if changed != CHANGED or set(pins) - set(previous) != ADDED:
        raise ValueError("COMMIT_SUCCESSOR_SOURCE_SCOPE")
    for name in CHANGED:
        blob = subprocess.check_output(["git", "show", BASELINE + ":" + name], cwd=root)
        if hashlib.sha256(blob).hexdigest() != previous[name]:
            raise ValueError("DTYPE_PREDECESSOR_SOURCE_NOT_COMMITTED")
    return dict(baseline=BASELINE, context=NAME, carried_upper_seconds=CARRIED_SECONDS,
        predecessor_evidence_pins=evidence, predecessor_source_delta=sorted(changed),
        predecessor_new_source=sorted(ADDED))
