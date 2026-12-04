"""Approved source-only diagnosis with complete reference-based manifest."""
import json

from .combined165_invocation_context import REGISTRATIONS as PREVIOUS_REGISTRATIONS

NAME = LANE = "g-bounds-diagnostic-01"
REGISTRATION = "docs/upgrades/q121-16-5/COMBINED_BOUND_REGISTRATION.md"
FACTS = "docs/upgrades/q121-16-5/combined_invocation_result.json"
FACTS_SHA256 = "72ec2b1ca8c74efef5d0d83c257e82a4db7f1deef8f9c3a64b23d78d5a1d3cd5"
REFERENCE = ".maturin/q121-16-5/attempt-001/g-invocation-successor-01/entry.json"
REGISTRATIONS = (*PREVIOUS_REGISTRATIONS, REGISTRATION, FACTS,
                 "docs/upgrades/q121-16-5/COMBINED_BOUND_DIAGNOSIS_PROPOSAL.md")
PREDECESSOR = "g-invocation-successor-01"
PREDECESSORS = ("g-combined-source-01", "g-combined-closure-01", PREDECESSOR)
RSS_BYTES, SCRATCH_BYTES, RETAINED_BYTES = 512*1024**2, 32*1024**2, 2*1024**2
COMMAND_SECONDS, TOTAL_SECONDS, GRANT_SECONDS = 27, 900, 57
TESTS = ("tests/liquidity_q121165/test_compact_manifest.py",)
SUCCESSORS = {"tools/q121_runtime/actual165_control.py": (
    "c5987d59881c6ddea1bcc5bfd49a73d11e17aa63e4b9ce1c243f1b95c4f1eaf4", "2e45e95da52ebb466d2275891e6312c69a142682809fbfcdaf77948884d5d399")}


def predecessor(root, phase, pins, hash_file):
    if hash_file(root/FACTS) != FACTS_SHA256:
        raise ValueError("BOUND_PRIOR_FACTS_CHANGED")
    facts = json.loads((root/FACTS).read_text())
    evidence = {FACTS: FACTS_SHA256}
    evidence.update({str((phase/PREDECESSOR/name).relative_to(root)): sha
                     for name, sha in facts["evidence"].items()})
    if any(hash_file(root/name) != sha for name, sha in evidence.items()):
        raise ValueError("BOUND_PRIOR_EVIDENCE_CHANGED")
    old = json.loads((root/REFERENCE).read_text())
    for name, sha in old["pins"].items():
        prior, current = SUCCESSORS.get(name, (sha, sha))
        if prior != sha or pins.get(name) != current:
            raise ValueError("BOUND_UNREVIEWED_SOURCE_CHANGE: "+name)
    if facts["budget"]["current_source_upper_seconds"] != 708.7619268579059:
        raise ValueError("BOUND_PRIOR_DEBIT_CHANGED")
    return dict(baseline="b726fec", context=NAME, predecessor_evidence_pins=evidence,
        carried_upper_seconds=708.7619268579059, reviewed_successors=SUCCESSORS,
        native_calls_authorized=0, execution_upper_seconds_unchanged=577.6772434144054)


def pack_entry(entry, root):
    from .compact165_manifest import pack
    return pack(entry, root, REFERENCE)


def diagnostic(lane):
    from .limited165.combined_breakdown import export
    return export(lane)
