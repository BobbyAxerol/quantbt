"""Owner-approved durable pure successor; no native execution authority."""
import gzip
import json
import os

from .bound165_source_context import (
    REGISTRATIONS as SOURCE_REGISTRATIONS, PREDECESSORS as SOURCE_PREDECESSORS,
    TESTS, pack_entry, gate_admission, after_tests,
)

NAME = LANE = "g-bounds-qualification-01"
PREDECESSOR = "g-bounds-source-01"
PREDECESSORS = (*SOURCE_PREDECESSORS, PREDECESSOR)
REGISTRATION = "docs/upgrades/q121-16-5/COMBINED_BOUND_QUALIFICATION_REGISTRATION.md"
FACTS = "docs/upgrades/q121-16-5/combined_bound_result.json"
FACTS_SHA256 = "3b6da829875fac59efbdd0bdb4cb92e10af1a0018bf4b07fffaa346bb716bb95"
REGISTRATIONS = (*SOURCE_REGISTRATIONS, REGISTRATION, FACTS,
                 "docs/upgrades/q121-16-5/COMBINED_BOUND_QUALIFICATION_SUCCESSOR_PROPOSAL.md")
RSS_BYTES, SCRATCH_BYTES, RETAINED_BYTES = 512*1024**2, 32*1024**2, 9*1024**2//4
COMMAND_SECONDS, TOTAL_SECONDS, GRANT_SECONDS = 55, 900, 90
COMPRESSED_RESULTS = COMPRESS_JUNIT = DURABLE_NODE_RESULTS = True
CONTROL = "tools/q121_runtime/actual165_control.py"
CONTROL_PRIOR = "c00c8ed022df739d3b11074dcbfe17e361901ad1bcd561989de271167ac729dd"
CONTROL_CURRENT = "3b5d3deb902e74f86d77c091047e61662256ef9c80d2b8ea721160d14dd7bb7b"


def admit_resources(before):
    if before["retained_bytes"]+112*1024 > RETAINED_BYTES:
        raise ValueError("DURABLE_SUCCESSOR_EVIDENCE_FORECAST")


def predecessor(root, phase, pins, hash_file):
    from .compact165_manifest import expand
    if hash_file(root/FACTS) != FACTS_SHA256:
        raise ValueError("DURABLE_PRIOR_FACTS_CHANGED")
    facts = json.loads((root/FACTS).read_text())
    evidence = {str((phase/PREDECESSOR/name).relative_to(root)): sha for name, sha in facts["source_evidence"].items()}
    evidence[FACTS] = FACTS_SHA256
    if any(hash_file(root/name) != sha for name, sha in evidence.items()):
        raise ValueError("DURABLE_PRIOR_EVIDENCE_CHANGED")
    old = expand(json.loads((phase/PREDECESSOR/"entry.json").read_text()), root)
    for name, sha in old["pins"].items():
        expected = CONTROL_CURRENT if name == CONTROL else sha
        if (name == CONTROL and sha != CONTROL_PRIOR) or pins.get(name) != expected:
            raise ValueError("DURABLE_UNREVIEWED_SOURCE_CHANGE: "+name)
    prior = phase/PREDECESSOR
    for action in ("diagnostic", "collect"):
        if json.loads((prior/action/"receipt.json").read_text())["status"] != "PASS":
            raise ValueError("DURABLE_REUSE_REQUIRES_COMPLETED_INPUT")
    failed = json.loads((prior/"tests/receipt.json").read_text())
    if failed["status"] != "FAIL_RETAINED" or failed["error"] != "RuntimeError('TIME_RSS_GUARD')":
        raise ValueError("DURABLE_PREDECESSOR_DISPOSITION_CHANGED")
    collection = json.loads(gzip.decompress((prior/"collect/result.json.gz").read_bytes()))
    if old["tests"] != list(TESTS) or len(collection["roster"]) != 167 or collection["tests_executed"]:
        raise ValueError("DURABLE_REUSED_ROSTER_CHANGED")
    if facts["budget"]["current_source_upper_seconds"] != 766.5273726288345:
        raise ValueError("DURABLE_PRIOR_COST_CHANGED")
    evidence.update(old["predecessor_evidence_pins"])
    return dict(baseline="5ae5fdb", context=NAME, predecessor_evidence_pins=evidence,
        carried_upper_seconds=766.5273726288345,
        reviewed_successors={CONTROL: [CONTROL_PRIOR, CONTROL_CURRENT]}, reused_passed_cases=138,
        reuse_scope="167 collected nodes and seven diagnostic domains source-matched; 138 prior PASS separate",
        native_calls_authorized=0, execution_upper_seconds_unchanged=577.6772434144054)


def prepare_sealed(lane, entry):
    from .actual165_control import digest, save
    old = lane.parent/PREDECESSOR
    reused = {}
    for name in ("diagnostic/result.json.gz", "collect/result.json.gz"):
        source = old/name
        expected = entry["predecessor_evidence_pins"][str(source.relative_to(lane.parents[3]))]
        if digest(source) != expected:
            raise ValueError("DURABLE_INPUT_CHANGED_BEFORE_LINK")
        target = lane/name
        target.parent.mkdir(exist_ok=True)
        os.link(source, target)
        reused[name] = dict(sha256=expected, kind="AUTHENTICATED_HARDLINK_NO_OLD_MUTATION")
    save(lane/"collect/receipt.json", dict(status="PASS", kind="REUSED_SOURCE_MATCH_NOT_FRESH_COLLECTION",
         seconds=0, prior_receipt_sha256=digest(old/"collect/receipt.json"),
         prior_result_sha256=reused["collect/result.json.gz"]["sha256"],
         prep_cost_included_in_entry=True, tests_executed=False))
    return reused
