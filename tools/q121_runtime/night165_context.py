"""Approved overnight N01 source-only context for the existing guarded runner."""
import gzip
import hashlib
import json
import subprocess

from .bound165_qualification_context import REGISTRATIONS as PRIOR_REGISTRATIONS

NAME = LANE = "night-n01-01"
REGISTRATION = "docs/upgrades/q121-16/NIGHT_REGISTRATION_2026_11_13.md"
REGISTRATIONS = (*PRIOR_REGISTRATIONS, REGISTRATION, "docs/upgrades/q121-16/NIGHT_EXECUTION_PACKAGE_2026_11_13.md",
    "docs/upgrades/q121-16-5/reason_source_review.json",
    "docs/upgrades/q121-16-5/REASON_SOURCE_REVIEW_REGISTRATION.md",
    "docs/upgrades/q121-16-5/compact_regular_file_result.json",
    "docs/upgrades/q121-16-5/G_REQUEST_ORACLE_ADMISSION.md", "upgrade/implement.md")
PREDECESSOR = "g-oracle-type-01"
PREDECESSORS = ()
RSS_BYTES, SCRATCH_BYTES, RETAINED_BYTES = 512*1024**2, 32*1024**2, 1024**2
COMMAND_SECONDS, TOTAL_SECONDS, GRANT_SECONDS = 120, 1200, 285
COMPRESSED_RESULTS = COMPRESS_JUNIT = DURABLE_NODE_RESULTS = True
TESTS = ("tests/liquidity_q121165/test_night165_binding.py",
         "tests/liquidity_q121165/test_night165_goldens.py",
         "tests/liquidity_q121165/test_night165_slots.py")
BASELINE = "1a72831"
OLD_CONTROLLER = "3b5d3deb902e74f86d77c091047e61662256ef9c80d2b8ea721160d14dd7bb7b"
OLD_FACTS = "28855126b15e01a9cd22be0a638082a5bbc704274cd2b46b101560a8fb73f880"


def predecessor(root, phase, pins, hash_file):
    from .actual165_control import load
    from .limited165.reason_binding import reviewed_sources
    reviewed_sources(root)
    facts_path = root / "docs/upgrades/q121-16-5/compact_regular_file_result.json"
    if hash_file(facts_path) != OLD_FACTS:
        raise ValueError("NIGHT_PRIOR_FACTS_CHANGED")
    facts = json.loads(facts_path.read_text())
    retained = root / facts["evidence"]["path"]
    if hash_file(retained) != facts["evidence"]["sha256"]:
        raise ValueError("NIGHT_PRIOR_STREAM_CHANGED")
    old = json.loads(gzip.decompress((phase/PREDECESSOR/"entry.json.gz").read_bytes()))
    reference = root / old["prior_manifest"]["path"]
    if hash_file(reference) != old["prior_manifest"]["sha256"]:
        raise ValueError("NIGHT_PRIOR_MANIFEST_CHANGED")
    previous = dict(load(reference)["pins"])
    for name, (before, after) in old["reviewed_source_delta"].items():
        if previous[name] != before:
            raise ValueError("NIGHT_PRIOR_DELTA_CHANGED")
        previous[name] = after
    previous["tools/q121_runtime/compact165_manifest.py"] = facts["source_delta"][1]
    changed = {name for name, digest in previous.items() if pins.get(name) != digest}
    oracle_path = "tools/q121_runtime/limited165/combined_oracle.py"
    if changed != {"tools/q121_runtime/actual165_control.py", oracle_path}:
        raise ValueError("NIGHT_UNREVIEWED_OLD_SOURCE_CHANGE:" + repr(sorted(changed)))
    original = subprocess.check_output(["git", "show", BASELINE+":tools/q121_runtime/actual165_control.py"], cwd=root)
    wanted = original.replace(b'    if CONTEXT == "g-bounds-qualification-01":\n',
        b'    if CONTEXT == "night-n01-01":\n'
        b'        from . import night165_context as SUCCESSOR\n'
        b'    elif CONTEXT == "g-bounds-qualification-01":\n', 1)
    if hashlib.sha256(original).hexdigest() != OLD_CONTROLLER or (root/"tools/q121_runtime/actual165_control.py").read_bytes() != wanted:
        raise ValueError("NIGHT_CONTROLLER_DELTA_NOT_EXACT")
    original_oracle = subprocess.check_output(["git", "show", BASELINE+":"+oracle_path], cwd=root)
    wanted_oracle = original_oracle.replace(b'and q[19] == 6 and any(', b'and q[19] == 5 and any(', 1)
    if hashlib.sha256(original_oracle).hexdigest() != previous[oracle_path] or (root/oracle_path).read_bytes() != wanted_oracle:
        raise ValueError("NIGHT_ORACLE_DELTA_NOT_EXACT")
    evidence = {str(facts_path.relative_to(root)): OLD_FACTS, str(retained.relative_to(root)): facts["evidence"]["sha256"],
                str(reference.relative_to(root)): old["prior_manifest"]["sha256"]}
    return dict(baseline=BASELINE, context=NAME, carried_upper_seconds=853.1328800616669+15,
                preparation_metadata_allowance_seconds=15, predecessor_evidence_pins=evidence,
                native_calls_authorized=0, execution_upper_seconds_unchanged=577.6772434144054,
                reused_passed_cases=311, fresh_execution_claim_for_reuse=False,
                reviewed_source_delta={n:[previous[n], pins[n]] for n in sorted(changed)},
                new_source_paths=sorted(set(pins)-set(previous)))


def gate_admission(lane):
    from .actual165_control import load
    entry = load(lane/"entry.json")
    if len(entry["tests"]) != 3:
        raise ValueError("NIGHT_TEST_FILE_ROSTER")
    collection = lane/"collect/result.json.gz"
    if collection.exists() and len(load(lane/"collect/result.json")["roster"]) > 40:
        raise ValueError("NIGHT_NODE_CAP")


def after_tests(lane):
    from .actual165_control import save
    from .limited165.reason_binding import bind
    from .limited165.combined_requests import build, CASES
    certificates = [bind(build(case), case_id=case).certificate() for case in CASES]
    save(lane/"tests/closure_certificates.json", dict(cases=certificates,
         native_execution_authorized=False, native_conformance="NOT_EVALUATED"))
    return dict(source_certificates=7, native_calls=0, financial_calls=0)
