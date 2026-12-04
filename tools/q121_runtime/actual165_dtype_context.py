"""Closed successor identity; the failed source lane and its debit are immutable."""
import json
import subprocess

NAME = "dtype-successor-01"
LANE = "actual-output-dtype-successor-01"
REGISTRATION = "docs/upgrades/q121-16-5/ACTUAL_OUTPUT_DTYPE_SUCCESSOR_REGISTRATION.md"
PREDECESSOR = "actual-output-source-01"
BASELINE = "23278ab"
CARRIED_SECONDS = 34.467906382866204
FACTS = "docs/upgrades/q121-16-5/actual_output_source_result.json"
FACTS_SHA256 = "76c203e43ed0eecb8a8cf9b1e1132d857967b2345def8aba0a5a65c9aeb1a76d"
EXIT_PINS = {
    "budget-exit.json": "0fe7bb5849ddf3166f339695ea7b4d1013c3eef799272c5df0b680e46bbb7ac2",
    "final-metadata.json": "06a7ef4c955c8998553cf7f314dfa83047dc4705f494ba1456db5f5089e07873",
}
CHANGED = frozenset(("tools/q121_runtime/limited165/wire_schema.py",
    "tools/q121_runtime/actual165_control.py", "tests/liquidity_q121165/test_actual_wire.py"))
ADDED = frozenset(("tools/q121_runtime/actual165_dtype_context.py",
    "tests/liquidity_q121165/test_actual_dtype_context.py", REGISTRATION))


def authenticate_evidence(root, old, digest):
    if digest(root / FACTS) != FACTS_SHA256:
        raise ValueError("PREDECESSOR_FACTS_CHANGED")
    expected = json.loads((root / FACTS).read_text())["evidence_pins"]
    expected.update({str((old / name).relative_to(root)): sha for name, sha in EXIT_PINS.items()})
    actual = {str(p.relative_to(root)): digest(p) for p in old.rglob("*") if p.is_file()}
    if actual != expected:
        raise ValueError("PREDECESSOR_EVIDENCE_CHANGED")
    return actual


def predecessor(root, phase, pins, digest):
    old = phase / PREDECESSOR
    evidence = authenticate_evidence(root, old, digest)
    read = lambda name: json.loads((old / name).read_text())
    entry, budget = read("entry.json"), read("budget-exit.json")
    if (budget["total_charged_upper_seconds"] != CARRIED_SECONDS or budget["grant_total_seconds"] != 600
            or not budget["future_successor_must_carry_this_upper_debit"]
            or read("collect/result.json")["cases"] != 332
            or read("tests/receipt.json")["status"] != "FAIL_RETAINED"
            or read("cleanup.json")["status"] != "PASS" or (old / "architecture").exists()):
        raise ValueError("PREDECESSOR_IDENTITY_OR_BUDGET")
    previous = entry["pins"]
    changed = {n for n in previous if previous[n] != pins.get(n)}
    if changed != CHANGED or set(pins) - set(previous) != ADDED:
        raise ValueError("SUCCESSOR_SOURCE_SCOPE")
    import hashlib
    for name in CHANGED:
        blob = subprocess.check_output(["git", "show", BASELINE + ":" + name], cwd=root)
        if hashlib.sha256(blob).hexdigest() != previous[name]:
            raise ValueError("PREDECESSOR_SOURCE_NOT_COMMITTED")
    evidence[FACTS] = FACTS_SHA256
    return dict(baseline=BASELINE, context=NAME, carried_upper_seconds=CARRIED_SECONDS,
        predecessor_evidence_pins=evidence, predecessor_source_delta=sorted(changed),
        predecessor_new_source=sorted(ADDED))
