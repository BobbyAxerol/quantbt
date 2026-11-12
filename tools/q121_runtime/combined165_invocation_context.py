"""Approved qualified-resolver successor; source/pure authority only."""
import json

from .combined165_closure_context import REGISTRATIONS as PREVIOUS_REGISTRATIONS

NAME = LANE = "g-invocation-successor-01"
REGISTRATION = "docs/upgrades/q121-16-5/COMBINED_INVOCATION_REGISTRATION.md"
FACTS = "docs/upgrades/q121-16-5/combined_closure_result.json"
FACTS_SHA256 = "125919b2125d2d3e5d2ed71e1ec2658c2f3eaf86389ac2ed1b8c9cb3f83d02b5"
REGISTRATIONS = (*PREVIOUS_REGISTRATIONS, REGISTRATION, FACTS,
                 "docs/upgrades/q121-16-5/COMBINED_INVOCATION_SUCCESSOR_PROPOSAL.md")
PREDECESSOR = "g-combined-closure-01"
PREDECESSORS = ("g-combined-source-01", PREDECESSOR)
RSS_BYTES, SCRATCH_BYTES, RETAINED_BYTES = 512*1024**2, 32*1024**2, 2*1024**2
COMMAND_SECONDS, TOTAL_SECONDS, GRANT_SECONDS = 68, 900, 98
TESTS = tuple("tests/liquidity_q121165/" + name for name in (
    "test_combined_invocation.py", "test_combined_closure.py", "test_combined_goldens.py"))
REUSED = tuple("tests/liquidity_q121165/" + name for name in (
    "test_combined_requests.py", "test_combined_oracle.py", "test_combined_output.py",
    "test_actual_wire.py", "test_combined_literals.py"))
SUCCESSORS = {
    "tools/q121_runtime/actual165_control.py": (
        "2618e2a4f497617dfc2d32c8ba6e948f52be92ad669b16a718d7969e5fd2050d", "c5987d59881c6ddea1bcc5bfd49a73d11e17aa63e4b9ce1c243f1b95c4f1eaf4"),
    "tools/q121_runtime/limited165/combined_invocation.py": (
        "a05b9bafa080d918443fcee1f1c8951ad35b723ba2c03db75921ee330df7d789", "94a1b842a6296dfbe6347efa9cf1bf3ae5e208b7a7eb00847746b241a9ca13ee"),
    "tools/q121_runtime/limited165/combined_closure.py": (
        "6446951dd998dc17d63dba57f52d4b8b5ea76a464567b8d644e8a0494d377f8f", "0f00a1ae6bfc9ad98e514b9f5aed9fc61290e57046f4ee057f282b898be2a23a"),
    "tests/liquidity_q121165/test_combined_goldens.py": (
        "8129deef95aedac9e4b46a0dfe1ed0d14a8582751a929c87fa1d236add3b9870", "75a6bcc7552a55e3df889d5b9b80536922607d98f6293cffc5196ab6f1ab47d6")}


def predecessor(root, phase, pins, hash_file):
    if hash_file(root/FACTS) != FACTS_SHA256:
        raise ValueError("INVOCATION_PRIOR_FACTS_CHANGED")
    facts = json.loads((root/FACTS).read_text())
    evidence = {FACTS: FACTS_SHA256}
    evidence.update({str((phase/PREDECESSOR/name).relative_to(root)): sha
                     for name, sha in facts["evidence"].items()})
    if any(hash_file(root/name) != sha for name, sha in evidence.items()):
        raise ValueError("INVOCATION_PREDECESSOR_EVIDENCE_CHANGED")
    old = json.loads((phase/PREDECESSOR/"entry.json").read_text())
    for name, sha in old["pins"].items():
        prior, current = SUCCESSORS.get(name, (sha, sha))
        if prior != sha or pins.get(name) != current:
            raise ValueError("INVOCATION_UNREVIEWED_SOURCE_CHANGE: " + name)
    if facts["budget"]["current_source_upper_seconds"] != 667.7691012599156:
        raise ValueError("INVOCATION_PRIOR_DEBIT_CHANGED")
    results = json.loads((phase/PREDECESSOR/"tests/result.json").read_text())
    selected = [node for node in results["roster"] if node.split("::")[0] in REUSED]
    passed = {r["nodeid"] for r in results["reports"] if r["when"] == "call" and r["outcome"] == "passed"}
    if len(selected) != 206 or not set(selected) <= passed or set(TESTS) & set(REUSED):
        raise ValueError("INVOCATION_REUSE_COVERAGE_CHANGED")
    return dict(baseline="d077ab7", context=NAME, predecessor_evidence_pins=evidence,
        carried_upper_seconds=facts["budget"]["current_source_upper_seconds"],
        reviewed_successors=SUCCESSORS, native_calls_authorized=0,
        execution_upper_seconds_unchanged=facts["budget"]["execution_upper_seconds_unchanged"],
        reused_passed_cases=206, reused_test_files=REUSED,
        reuse_scope="Old pins unchanged except resolver/component pin/context dispatch and two unrun golden expected prefixes; closure/goldens rerun")


def after_tests(lane):
    from .actual165_control import save
    from .limited165.combined_closure import plan_for
    from .limited165.combined_requests import CASES, build
    save(lane/"tests/closure_certificates.json", dict(cases=[
        plan_for(build(case), case_id=case).certificate() for case in CASES],
        native_execution_authorized=False))
    return dict(certificates=7, native_calls=0, financial_calls=0,
                reused_passed_cases=206, reuse_evidence=FACTS)
