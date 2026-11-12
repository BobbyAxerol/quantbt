"""Final source-bound admission, without financial execution authority."""
import json
import ast
import subprocess

from .bound165_diagnostic_context import (
    REGISTRATIONS as DIAGNOSTIC_REGISTRATIONS, REFERENCE, pack_entry,
)

NAME = LANE = "g-bounds-source-01"
REGISTRATION = "docs/upgrades/q121-16-5/COMBINED_BOUND_SOURCE_PROOF.md"
REGISTRATIONS = (*DIAGNOSTIC_REGISTRATIONS, REGISTRATION)
PREDECESSOR = "g-bounds-diagnostic-01"
PREDECESSORS = ("g-combined-source-01", "g-combined-closure-01", "g-invocation-successor-01", PREDECESSOR)
RSS_BYTES, SCRATCH_BYTES, RETAINED_BYTES = 512*1024**2, 32*1024**2, 9*1024**2//4
COMMAND_SECONDS, TOTAL_SECONDS, GRANT_SECONDS = 21, 900, 51
COMPRESSED_RESULTS = True
_FILE = "tests/liquidity_q121165/"
TESTS = (_FILE+"test_actual_wire.py", _FILE+"test_combined_literals.py",
         _FILE+"test_combined_closure.py::test_success_output_and_failure_callsite_are_separate_obligations",
         _FILE+"test_combined_closure.py::test_full_d04_native_tree_fits_the_tightened_plan_without_dropping_fields",
         _FILE+"test_combined_closure.py::test_source_changes_after_plan_invalidate_success_bounds",
         _FILE+"test_combined_goldens.py", _FILE+"test_wire_pretty.py", _FILE+"test_compact_manifest.py")
SUCCESSORS = {
    "tools/q121_runtime/actual165_control.py": ("2e45e95da52ebb466d2275891e6312c69a142682809fbfcdaf77948884d5d399", "c00c8ed022df739d3b11074dcbfe17e361901ad1bcd561989de271167ac729dd"),
    "tools/q121_runtime/limited165/wire_schema.py": ("cd3eb24cf0a20a368c80738ce7f97c384800be19aecf91c44a8b4ffd287b058a", "8c78c790fd48757fb24940d43477ceeebc8aa3a3eb69bf71fc03f4d2d89da19c"),
    "tools/q121_runtime/limited165/wire_capture.py": ("e93517332816dec21ea8aebbb5a9e8f19e5673a4b04889b2d92329a3f7731908", "9b2cb0582a97e5ba9b2aba0a9a4b09032fcd7c9363b682b3a17cc86d04a0d2f0"),
    "tools/q121_runtime/limited165/combined_output.py": ("278915c42594399edef33fc7d7888bda31a87eac23e8e33c084008fb4e391eea", "31d5c952f3b4eda1125aba228dec5209218f1d78f12b09d594495a2b50c59d81"),
    "tools/q121_runtime/limited165/combined_literals.py": ("bd63f966e34a00816f79db2301eb4aefd92fcfef12e18f6c7afdfc0f4aba91c2", "0456e37d1911311f400a3eca21c947ccbb084cb60602738abe7e753a61f5fb49"),
    "tools/q121_runtime/limited165/combined_closure.py": ("0f00a1ae6bfc9ad98e514b9f5aed9fc61290e57046f4ee057f282b898be2a23a", "7ee4d0b153ece7b6018da643d6ed11ec3f407accdba4b2f8fe675e1040d91499"),
    "tools/q121_runtime/limited165/combined_breakdown.py": ("f800089706913cee719aef1836f338b720cf42277dd40024da9c2ab5dcbe2b3d", "113a6d73ef75acbfd47db485c8197b56643b0cc122b1bc6d11f8141c0522a81a"),
    _FILE+"test_combined_closure.py": ("985d1b332b96de5de1f27b138add9e240e692473127cb550593060aa34bc6f87", "bbd00414edc135e7b3eaf3da6b1e0a6206430ecdcc476f0dab62670859a941c7")}
DIAGNOSTIC_PINS = {
    "cleanup.json": "6cfbac78a375abd250947d569c5cef5fedb55248de4f2b84b416bf7f796d0e16",
    "diagnostic/bounds.json.gz": "c28fd8474a8a29f049d45440b8b365bdb8b6b4b1659f3bb2bdb4dfdc7a24fd2a",
    "diagnostic/command.log": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "diagnostic/intent.json": "69df0651a20c4c402b47330548734cc640a7ce4245330cb23c93a7d02d0be250",
    "diagnostic/receipt.json": "26c0a797ab5fa894f5a9e8d68742247297864fd317da7d820a477d03cd47dbfc",
    "diagnostic/result.json": "2a012b7c4313587f1bb94b08551b2fc8da9564ac98f270aa828b4e6ff59f0a21",
    "entry.json": "43504e31d4d77337439d9aee19ab0dbcda3e33442da6809c408a8c2afbb63d2d"}


def reuse(root, phase):
    names = {"test_legacy_default_layout_fingerprint_and_utf8_bound_are_unchanged",
             "test_printable_ascii_bound_includes_quote_and_backslash_escapes",
             "test_ascii_domain_rejects_rather_than_casting_or_trimming",
             "test_reachable_counts_are_not_expected_fills_or_profile_caps"}
    path = _FILE+"test_combined_closure.py"
    old_source = subprocess.check_output(["git", "show", "b726fec:"+path], cwd=root).decode()
    def bodies(source):
        return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(source).body
                if isinstance(n, ast.FunctionDef) and n.name in names}
    if bodies(old_source) != bodies((root/path).read_text()) or len(bodies(old_source)) != 4:
        raise ValueError("BOUND_REUSED_TEST_BODY_CHANGED")
    passed = set()
    for lane in ("g-combined-closure-01", "g-invocation-successor-01"):
        result = json.loads((phase/lane/"tests/result.json").read_text())
        passed.update(r["nodeid"] for r in result["reports"] if r["when"] == "call" and r["outcome"] == "passed")
    files = {_FILE+f for f in ("test_combined_requests.py", "test_combined_oracle.py",
                              "test_combined_output.py", "test_combined_invocation.py")}
    selected = {n for n in passed if n.split("::")[0] in files
                or n.split("::")[0] == path and n.split("::")[1].split("[")[0] in names}
    if len(selected) != 138:
        raise ValueError("BOUND_REUSE_ROSTER_CHANGED")
    return len(selected)


def predecessor(root, phase, pins, hash_file):
    from .compact165_manifest import expand
    record = json.loads((phase/PREDECESSOR/"entry.json").read_text())
    old = expand(record, root)
    evidence = {str((phase/PREDECESSOR/name).relative_to(root)): sha for name, sha in DIAGNOSTIC_PINS.items()}
    if any(hash_file(root/name) != sha for name, sha in evidence.items()):
        raise ValueError("BOUND_DIAGNOSTIC_EVIDENCE_CHANGED")
    for name, sha in old["pins"].items():
        prior, current = SUCCESSORS.get(name, (sha, sha))
        if prior != sha or pins.get(name) != current:
            raise ValueError("BOUND_SOURCE_UNREVIEWED_CHANGE: "+name)
    receipt = json.loads((phase/PREDECESSOR/"diagnostic/receipt.json").read_text())
    if receipt["status"] != "PASS" or not (phase/PREDECESSOR/"cleanup.json").is_file():
        raise ValueError("BOUND_DIAGNOSTIC_NOT_CLOSED")
    carried = old["carried_upper_seconds"]+old["preparation_seconds"]+receipt["seconds"]
    if abs(carried-714.7320852278848) > 1e-9:
        raise ValueError("BOUND_SOURCE_PRIOR_DEBIT_CHANGED")
    evidence.update(old["predecessor_evidence_pins"])
    return dict(baseline="b726fec", context=NAME, predecessor_evidence_pins=evidence,
        carried_upper_seconds=carried, reviewed_successors=SUCCESSORS, reused_passed_cases=reuse(root, phase),
        reuse_scope="107 unchanged/default foundations +12 qualified resolver +19 unchanged count/ASCII closure cases",
        native_calls_authorized=0, execution_upper_seconds_unchanged=577.6772434144054)


def diagnostic(lane):
    from .limited165.combined_breakdown import export
    return export(lane, certificates=True)


def gate_admission(lane):
    from .actual165_control import load
    result = load(lane/"diagnostic/result.json")
    if not result.get("cases") or any(c["wire"]["status"] != "DECLARED_WIRE_DOMAIN_FITS" for c in result["cases"]):
        raise ValueError("SOURCE_BOUNDS_HELD_NO_CAPTURE_TESTS")


def after_tests(lane):
    from .actual165_control import load, save
    certificates = load(lane/"diagnostic/result.json")["provisional_certificates"]
    if not all(c["declared_output_bound"] and not c["actual_source_certified"]
               and not c["native_execution_authorized"] for c in certificates):
        raise ValueError("SOURCE_CERTIFICATE_CHANGED_AFTER_ADMISSION")
    save(lane/"tests/closure_certificates.json", dict(cases=certificates, native_execution_authorized=False))
    return dict(certificates=7, native_calls=0, financial_calls=0, reused_passed_cases=138)
