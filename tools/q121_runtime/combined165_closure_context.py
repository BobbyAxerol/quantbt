"""Cold successor: bounded source closure, no financial execution authority."""
import json

NAME = LANE = "g-combined-closure-01"
BASELINE = "e53f006"
REGISTRATION = "docs/upgrades/q121-16-5/COMBINED_CLOSURE_REGISTRATION.md"
FACTS = "docs/upgrades/q121-16-5/combined_source_result.json"
FACTS_SHA256 = "2cc57ffd5fb5372867a81064204499deba52811bb2d458a839a0cf5deccad0b4"
FAILURE = "docs/upgrades/q121-16-5/combined_closure_seal_failure.json"
REGISTRATIONS = (REGISTRATION, FACTS, FAILURE,
    "docs/upgrades/q121-16-5/COMBINED_CLOSURE_SEAL_FAILURE.md",
    "docs/upgrades/q121-16-5/COMBINED_SOURCE_REGISTRATION.md",
    "docs/upgrades/q121-16-5/G_REQUEST_ORACLE_ADMISSION.md",
    "docs/upgrades/q121-16-5/g_request_design_result.json",
    "docs/upgrades/q121-16-5/g_request_designs.json")
PREDECESSOR = "g-combined-source-01"
PREDECESSORS = (PREDECESSOR,)
RSS_BYTES, SCRATCH_BYTES, RETAINED_BYTES = 512*1024**2, 32*1024**2, 2*1024**2
COMMAND_SECONDS, TOTAL_SECONDS, GRANT_SECONDS = 120, 900, 149
TESTS = tuple("tests/liquidity_q121165/" + name for name in (
    "test_combined_requests.py", "test_combined_oracle.py", "test_combined_output.py",
    "test_actual_wire.py", "test_combined_literals.py", "test_combined_closure.py", "test_combined_goldens.py"))
# Exact reviewed old/new hashes are filled before seal; no blanket exemption.
SUCCESSORS = {
    "tools/q121_runtime/actual165_control.py": (
        "053fff52a4a7d62ca3f45e662fd7e8806a738e21a25683213903aafedda5e77d",
        "2618e2a4f497617dfc2d32c8ba6e948f52be92ad669b16a718d7969e5fd2050d"),
    "tools/q121_runtime/limited165/combined_oracle.py": (
        "d6adb1dc030cad1678267c7f856d548ff522c3398208899c6bff6a72790dc979",
        "dd13dad10f82f4464605eb3e258a54ed85c58a0808077c1c684350f5901fb944"),
    "tools/q121_runtime/limited165/combined_output.py": (
        "85fee960428d053e68126cb6ddc0b7d3dc8a362e43202f2cc8e9966fcdf2035a",
        "278915c42594399edef33fc7d7888bda31a87eac23e8e33c084008fb4e391eea"),
    "tools/q121_runtime/limited165/wire_schema.py": (
        "163a9392df9c58202c3d2b7b577e649b08b280a7567fb776f33d33723a9289b1",
        "cd3eb24cf0a20a368c80738ce7f97c384800be19aecf91c44a8b4ffd287b058a"),
    "tools/q121_runtime/limited165/wire_capture.py": (
        "8f54c159b4169a65376ba17a294f57c94a0e5e55617557790f9203032bd06715",
        "e93517332816dec21ea8aebbb5a9e8f19e5673a4b04889b2d92329a3f7731908")}


def predecessor(root, phase, pins, hash_file):
    if hash_file(root/FACTS) != FACTS_SHA256:
        raise ValueError("CLOSURE_PRIOR_FACTS_CHANGED")
    facts = json.loads((root/FACTS).read_text())
    evidence = {FACTS: FACTS_SHA256}
    evidence.update({str((phase/PREDECESSOR/name).relative_to(root)): sha
                     for name, sha in facts["evidence"].items()})
    if any(hash_file(root/name) != sha for name, sha in evidence.items()):
        raise ValueError("CLOSURE_PREDECESSOR_EVIDENCE_CHANGED")
    old = json.loads((phase/PREDECESSOR/"entry.json").read_text())
    for name, sha in old["pins"].items():
        prior, current = SUCCESSORS.get(name, (sha, sha))
        if prior != sha or pins.get(name) != current:
            raise ValueError("CLOSURE_UNREVIEWED_SOURCE_CHANGE: " + name)
    if facts["budget"]["current_source_upper_seconds"] != 586.694416059938:
        raise ValueError("CLOSURE_PRIOR_DEBIT_CHANGED")
    failed = json.loads((root/FAILURE).read_text())
    if failed["current_source_upper_seconds"] != 617.075622206938:
        raise ValueError("CLOSURE_FAILURE_DEBIT_CHANGED")
    return dict(baseline=BASELINE, context=NAME, predecessor_evidence_pins=evidence,
        carried_upper_seconds=failed["current_source_upper_seconds"],
        reviewed_successors=SUCCESSORS, native_calls_authorized=0,
        execution_upper_seconds_unchanged=facts["budget"]["execution_upper_seconds_unchanged"])


def after_tests(lane):
    from .actual165_control import save
    from .limited165.combined_closure import plan_for
    from .limited165.combined_requests import CASES, build
    save(lane/"tests/closure_certificates.json", dict(cases=[
        plan_for(build(case), case_id=case).certificate() for case in CASES],
        native_execution_authorized=False))
    return dict(certificates=7, native_calls=0, financial_calls=0)
