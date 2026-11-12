"""Owner-approved cold-only combined grant; old receipts/costs remain unchanged."""
import json

NAME = LANE = "g-combined-source-01"
BASELINE = "55c1fe8"
REGISTRATION = "docs/upgrades/q121-16-5/COMBINED_SOURCE_REGISTRATION.md"
FACTS = "docs/upgrades/q121-16-5/g_request_design_result.json"
FACTS_SHA256 = "1a5df51624aad1117e8d9b4307ecdab18efd217d23245fe26e015f34a3509ce0"
REGISTRATIONS = (REGISTRATION, FACTS,
    "docs/upgrades/q121-16-5/g_request_designs.json",
    "docs/upgrades/q121-16-5/G_REQUEST_ORACLE_ADMISSION.md")
PREDECESSOR = None
PREDECESSORS = ()
RSS_BYTES = 512 * 1024**2
SCRATCH_BYTES = 32 * 1024**2
RETAINED_BYTES = 2 * 1024**2
COMMAND_SECONDS, TOTAL_SECONDS, GRANT_SECONDS = 120, 900, 300
TESTS = tuple("tests/liquidity_q121165/" + name for name in (
    "test_combined_requests.py", "test_combined_oracle.py", "test_combined_output.py",
    "test_actual_wire.py"))
CAPTURE_SUCCESSOR = {
    "tools/q121_runtime/limited165/wire_capture.py": (
        "287f916bd6cc2f6f8414f535766c32fdb9fed58afdce9db0c9cf5110bb7c79ad",
        "8f54c159b4169a65376ba17a294f57c94a0e5e55617557790f9203032bd06715")}


def predecessor(root, phase, pins, hash_file):
    if hash_file(root / FACTS) != FACTS_SHA256:
        raise ValueError("COMBINED_PRIOR_FACTS_CHANGED")
    facts = json.loads((root / FACTS).read_text())
    if (facts["status"] != "METADATA_VERIFIED_DESIGN_COMPLETE_NATIVE_NOT_ADMITTED"
            or facts["budget"]["current_source_upper_seconds"] != 537.9801859859729
            or facts["budget"]["execution_upper_seconds_unchanged"] != 577.6772434144054):
        raise ValueError("COMBINED_PRIOR_BUDGET_CHANGED")
    design = json.loads((root / facts["design"]["path"]).read_text())
    if hash_file(root / facts["design"]["path"]) != facts["design"]["sha256"]:
        raise ValueError("COMBINED_PRIOR_DESIGN_CHANGED")
    evidence = {FACTS: FACTS_SHA256, facts["design"]["path"]: facts["design"]["sha256"],
                **design["predecessor_pins"]}
    if any(hash_file(root / name) != sha for name, sha in evidence.items()):
        raise ValueError("COMBINED_PREDECESSOR_CUSTODY_CHANGED")
    for name, sha in design["source_pins"].items():
        old, current = CAPTURE_SUCCESSOR.get(name, (sha, sha))
        if sha != old or hash_file(root / name) != current:
            raise ValueError("COMBINED_DESIGN_SOURCE_CHANGED: " + name)
    return dict(baseline=BASELINE, context=NAME,
        carried_upper_seconds=facts["budget"]["current_source_upper_seconds"],
        execution_upper_seconds_unchanged=facts["budget"]["execution_upper_seconds_unchanged"],
        predecessor_evidence_pins=evidence, source_decode_authorized=False,
        native_calls_authorized=0, source_cap_owner_amended_from=600,
        reviewed_capture_successor=CAPTURE_SUCCESSOR)


def after_tests(lane):
    """Save immutable request identities before any separately granted account."""
    from .actual165_control import save
    from quantbt.contracts._shared import canonical_json
    from .limited165.combined_output import plan_for_combined
    from .limited165.combined_requests import CASES, build, qualify_input
    rows, certificates = [], []
    for case in CASES:
        request = build(case)
        rows.append(dict(**qualify_input(case, request),
                         canonical_request=json.loads(canonical_json(request))))
        certificates.append(plan_for_combined(request, case_id=case).certificate())
    result = dict(schema="quantbt.q121165.combined_inputs.v1", status="TYPED_INPUTS_ONLY",
                  cases=rows, financial_calls=0, native_calls=0,
                  output_admission="SEPARATE_SOURCE_BOUND_CERTIFICATE_REQUIRED")
    save(lane / "tests" / "inputs.json", result)
    save(lane / "tests" / "output_certificates.json", dict(cases=certificates,
        synthetic_source_only=True, native_execution_authorized=False))
    return dict(input_cases=len(rows), output_certificates=len(certificates),
                native_execution_authorized=False)
