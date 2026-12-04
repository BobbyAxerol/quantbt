"""Q121-01 manifest/provenance controls, separate from financial qualification."""

from copy import deepcopy
from pathlib import Path
import io
import stat
import zipfile
import json
import sys

import pytest

from tools.q121_baseline.bindings import source_bindings
from tools.q121_baseline import admission
from tools.q121_baseline.capture import probe_command, validate_wheel_members
from tools.q121_baseline.catalogue import COMPANION, COMPANION_SHA, GUIDE, checked_binding, digest, guide_records, guide_work_packages
from tools.q121_baseline.coverage import phases_for, validate_manifests
from tools.q121_baseline.manifests import build, issue_intake, portable


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def documents():
    # Synthetic metadata exercises the manifest builder, not native execution.
    identity = {"prefix": "/synthetic-env", "distributions": {}, "native": {}}
    capture = {"source_commit": "626805e88da14c92057f2db113c6766a923ea40f", "b0": identity,
               "b1": identity, "candidate_b2": {"status": "NOT_BUILT_NOT_AUTHORIZED"},
               "artifacts": [], "protected_runtime_source": {}, "fresh_process_identity_repeated": True,
               "b0_b1_observations_equal": True, "observations": {"results": []}}
    return build(ROOT, capture, assembly_only=True)


def test_original_guide_and_companion_are_exact_owner_bytes():
    assert digest(ROOT / "upgrade" / COMPANION) == COMPANION_SHA
    assert len(guide_records(ROOT / "upgrade" / GUIDE)) == 310
    wps = guide_work_packages(ROOT / "upgrade" / GUIDE)
    assert len(wps) == 96
    assert len({row["id"] for row in wps}) == 96


def test_corrupt_guide_cannot_be_used_as_baseline(tmp_path):
    path = tmp_path / "guide.md"
    path.write_bytes((ROOT / "upgrade" / GUIDE).read_bytes() + b"\n")
    with pytest.raises(ValueError, match="approved baseline"):
        guide_records(path)


def test_all_mandatory_routes_have_real_definition_hashes():
    rows = source_bindings(ROOT)
    assert len(rows) == 19
    assert {"target", "static_event", "callback", "reactive_numeric", "intrabar", "intrabar_rust",
            "portfolio", "legacy_portfolio", "arbitrage", "options", "wfo", "diagnostics", "mode5", "apf"} <= {row["id"] for row in rows}
    assert next(row for row in rows if row["id"] == "apf")["public_entry"] == "NOT_IMPLEMENTED_AT_B1"


def test_comment_is_not_a_verified_python_source_definition(tmp_path):
    (tmp_path / "source.py").write_text("# def imaginary_route(: deliberately not a function\n")
    with pytest.raises(ValueError, match="absent"):
        checked_binding(tmp_path, "source.py", "def imaginary_route(")


@pytest.mark.parametrize("path", ["../outside.py", "/tmp/outside.py"])
def test_binding_path_cannot_escape_approved_root(path):
    with pytest.raises(ValueError, match="repository-relative"):
        checked_binding(ROOT, path, "class QuantBTEndpoint")


def test_source_symlink_escape_is_rejected(tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("def outside(): pass\n")
    inside = tmp_path / "inside"
    inside.mkdir()
    (inside / "alias.py").symlink_to(outside)
    with pytest.raises(ValueError, match="outside approved source"):
        checked_binding(inside, "alias.py", "def outside(")


def test_all_manifests_validate_without_promoting_runtime(documents):
    assert validate_manifests(ROOT, documents) == []
    rows = documents["acceptance_coverage_matrix.json"]["rows"]
    assert all(row["status"] == "NOT_RUN" for row in rows)
    assert all(row["evidence_class"] == "REQUIREMENT_NOT_RECEIPT" for row in rows)


@pytest.mark.parametrize("mutation", ["drop_requirement", "duplicate_requirement", "bad_hash", "bad_symbol",
                                     "bad_route", "swapped_authority", "escaped_binding", "fake_pass", "axis_pass",
                                     "promote", "missing_wp"])
def test_manifest_mutations_fail_closed(documents, mutation):
    broken = deepcopy(documents)
    rows = broken["acceptance_coverage_matrix.json"]["rows"]
    binding = broken["source_binding_map.json"]["routes"][0]["lowering"]
    if mutation == "drop_requirement": rows.pop()
    elif mutation == "duplicate_requirement": rows[1] = deepcopy(rows[0])
    elif mutation == "bad_hash": binding["sha256"] = "0" * 64
    elif mutation == "bad_symbol": binding["symbol"] = "def imaginary_route("
    elif mutation == "bad_route": rows[0]["binding_id"] = "imaginary"
    elif mutation == "swapped_authority": rows[0]["binding_id"] = "callback"
    elif mutation == "escaped_binding": binding["path"] = "../outside.py"
    elif mutation == "fake_pass": rows[0]["status"] = "PASS"
    elif mutation == "axis_pass": rows[0]["evidence_axes"]["observed_data_integration"] = "PASS"
    elif mutation == "promote": broken["release_capability_matrix.json"]["rows"][0]["promotion"] = "PROMOTED"
    elif mutation == "missing_wp": broken["work_package_tracker.json"]["rows"].pop()
    assert validate_manifests(ROOT, broken)


def test_issue_intake_preserves_five_open_two_closed_and_title_only72():
    intake = issue_intake(ROOT / "upgrade" / GUIDE)
    rows = {row["number"]: row for row in intake["records"]}
    assert {n for n, row in rows.items() if row["snapshot_state"] == "open"} == {68, 69, 70, 71, 72}
    assert not rows[72]["body_present"]
    assert rows[41]["comments_in_export"] == 1
    assert not intake["comment41_body_reviewed"]
    assert not intake["standalone_original_bytes_verified"]
    assert not intake["live_github_checked"]


def test_phase_ranges_expand_without_losing_original_ownership():
    assert phases_for({"id": "ECO-04", "guide_cells": ["04–07,11,12"]}) == [4, 5, 6, 7, 11, 12]
    with pytest.raises(ValueError, match="phase mapping"):
        phases_for({"id": "ECO-04", "guide_cells": ["99"]})


def test_private_absolute_environment_paths_are_portable():
    assert portable({"origin": str(ROOT / "src/quantbt/__init__.py"), "env": "/synthetic-env/lib"}, ROOT, "/synthetic-env") == {
        "origin": "${CHECKOUT}/src/quantbt/__init__.py", "env": "${PRIMARY_ENV}/lib"}


def test_future_phase_work_and_measures_stay_unrun(documents):
    assert documents["baseline_manifest.json"]["evidence_admission"]["status"] == "SYNTHETIC_ASSEMBLY_ONLY_NOT_QUALIFIED"
    assert all(row["status"] == "PLANNED" for row in documents["work_package_tracker.json"]["rows"] if row["phase"] != "Q121-01")
    assert all(row["status"] == "NOT_MEASURED" for row in documents["benchmark_plan.json"]["workloads"])
    assert documents["benchmark_plan.json"]["policy"]["existing_fast_path_median_ratio_max"] == 1.05
    assert documents["benchmark_plan.json"]["policy"]["p95_ratio_max"] == 1.10
    assert documents["semantic_change_register.json"]["implemented_financial_changes"] == []


@pytest.mark.parametrize("mutation", ["no_canonical_members", "traversal", "absolute", "backslash", "duplicate", "symlink"])
def test_malformed_wheel_inventory_is_not_a_passing_zero_member_proof(mutation):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as writer:
        if mutation != "no_canonical_members":
            writer.writestr("quantbt/__init__.py", "VERSION = 'synthetic'\n")
        if mutation == "traversal": writer.writestr("quantbt/../../outside", "not read")
        elif mutation == "absolute": writer.writestr("/outside", "not read")
        elif mutation == "backslash": writer.writestr("quantbt/..\\outside", "not read")
        elif mutation == "duplicate":
            with pytest.warns(UserWarning, match="Duplicate"):
                writer.writestr("quantbt/__init__.py", "duplicate")
        elif mutation == "symlink":
            link = zipfile.ZipInfo("quantbt/link")
            link.external_attr = (stat.S_IFLNK | 0o777) << 16
            writer.writestr(link, "/outside")
    stream.seek(0)
    with zipfile.ZipFile(stream) as reader, pytest.raises(ValueError):
        validate_wheel_members(reader)


@pytest.mark.parametrize("mutation", ["empty_release", "demoted_scope", "dropped_tuple", "empty_certification",
                                     "certification_pass", "certification_scope", "future_wp_approved"])
def test_review_scope_counterexamples_now_fail_closed(documents, mutation):
    d = deepcopy(documents)
    if mutation == "empty_release": d["release_capability_matrix.json"]["rows"] = []
    elif mutation == "demoted_scope": d["release_capability_matrix.json"]["rows"][4]["scope"] = "EXTENSION_GUARDED"
    elif mutation == "dropped_tuple": d["release_capability_matrix.json"]["required_contract_tuples"].pop()
    elif mutation == "empty_certification": d["certification_scope_matrix.json"]["rows"] = []
    elif mutation == "certification_pass": d["certification_scope_matrix.json"]["rows"][0]["contract_conformance"] = "PASS"
    elif mutation == "certification_scope": d["certification_scope_matrix.json"]["rows"][0]["scope"] = "EXTENSION_GUARDED"
    elif mutation == "future_wp_approved": d["work_package_tracker.json"]["rows"][6]["status"] = "APPROVED"
    assert validate_manifests(ROOT, d)


@pytest.fixture
def synthetic_admission(monkeypatch):
    # Fabricated unit inputs test admission rules; never become phase receipts.
    monkeypatch.setattr(admission, "source_inventory", lambda root: {"synthetic.py": "a" * 64})
    monkeypatch.setattr(admission, "artifact_hashes", lambda root: {"core.whl": "b" * 64, "native.whl": "c" * 64})
    installed_prefix = Path("/synthetic-b0")
    identity = {"prefix": str(installed_prefix), "modules": {"quantbt": str(installed_prefix / "lib/site-packages/quantbt/__init__.py")},
                "imported_core_version": "1.2.0", "distributions": {"quantbt-engine": {"editable": False}},
                "native": {"available": True, "compatible": True, "executable": True, "version": "0.4.3", "binary_sha256": {"synthetic.so": "d" * 64}}}
    observations = {"results": [{"id": key, "actual": {"unit_fixture": True}, "expected": {"unit_fixture": True}} for key in sorted(admission.CASE_IDS)]}
    capture = {"schema": "quantbt.q121.baseline_capture.v1", "status": "BASELINE_CAPTURED_NO_CAPABILITY_PROMOTION",
               "source_commit": "a" * 40, "fresh_process_identity_repeated": True, "b0_b1_observations_equal": True,
               "protected_runtime_source": {"synthetic.py": "a" * 64}, "b0": deepcopy(identity), "b1": deepcopy(identity),
               "observations": deepcopy(observations),
               "artifacts": [{"filename": name, "sha256": sha, "status": "LOCAL_RETAINED_ARTIFACT_MATCH", "installed_members_checked": 1,
                              "installed_mismatches": [], "source_differences": []} for name, sha in admission.artifact_hashes(ROOT).items()]}
    capture["b1"]["modules"]["quantbt"] = str(ROOT / "src/quantbt/__init__.py")
    receipts = {}
    for label in admission.LABELS:
        script = "identity_probe.py" if "identity" in label else "repros.py"
        receipts[label] = {"label": label, "exit_code": 0, "script_unchanged": True,
                           "script_sha256": digest(ROOT / "tools/q121_baseline" / script), "cwd": "/tmp",
                           "command": probe_command(sys.executable, ROOT, script[:-3], checkout=label.startswith("b1-"), identity="identity" in label),
                           "source_path_injection": "NONE_INSTALLED_B0" if label.startswith("b0-") else "EXPLICIT_B1_ONLY",
                           "stdout": json.dumps(capture[label[:2]] if "identity" in label else observations)}
    return capture, receipts


def test_synthetic_admission_rule_fixture_is_consistent(synthetic_admission):
    capture, receipts = synthetic_admission
    assert admission.admit_capture(ROOT, capture, receipts)["status"] == "PASS_CAPTURE_PROVENANCE_ONLY"


@pytest.mark.parametrize("mutation", ["empty_artifacts", "empty_results", "false_equality", "stale_source", "stale_script",
                                     "missing_worker", "failed_worker", "altered_actual", "stale_artifact", "zero_members",
                                     "bad_origin", "editable", "incompatible_native", "fake_command", "wrong_b1_origin"])
def test_production_capture_rejects_review_counterexamples(synthetic_admission, mutation):
    capture, receipts = synthetic_admission
    if mutation == "empty_artifacts": capture["artifacts"] = []
    elif mutation == "empty_results":
        receipts["b0-observations"]["stdout"] = receipts["b1-observations"]["stdout"] = '{"results": []}'
    elif mutation == "false_equality": capture["b0_b1_observations_equal"] = False
    elif mutation == "stale_source": capture["protected_runtime_source"]["synthetic.py"] = "x"
    elif mutation == "stale_script": receipts["b0-observations"]["script_sha256"] = "x"
    elif mutation == "missing_worker": receipts.pop("b0-identity-repeat")
    elif mutation == "failed_worker": receipts["b0-identity"]["exit_code"] = 1
    elif mutation == "altered_actual": capture["observations"]["results"][0]["actual"] = {"changed": True}
    elif mutation == "stale_artifact": capture["artifacts"][0]["sha256"] = "x"
    elif mutation == "zero_members": capture["artifacts"][0]["installed_members_checked"] = 0
    elif mutation == "bad_origin": capture["b0"]["modules"]["quantbt"] = str(ROOT / "src/quantbt/__init__.py")
    elif mutation == "editable": capture["b0"]["distributions"]["quantbt-engine"]["editable"] = True
    elif mutation == "incompatible_native": capture["b0"]["native"]["executable"] = False
    elif mutation == "fake_command": receipts["b0-identity"]["command"] = [sys.executable, "-I", "-B"]
    elif mutation == "wrong_b1_origin": capture["b1"]["modules"]["quantbt"] = capture["b0"]["modules"]["quantbt"]
    if mutation in ("bad_origin", "editable", "incompatible_native", "wrong_b1_origin"):
        label = "b1" if mutation == "wrong_b1_origin" else "b0"
        receipts[label + "-identity"]["stdout"] = receipts[label + "-identity-repeat"]["stdout"] = json.dumps(capture[label])
    with pytest.raises(ValueError, match="capture admission"):
        admission.admit_capture(ROOT, capture, receipts)


def test_bounded_package_map_does_not_invent_a_generic_arbitrage_edge():
    row = next(row for row in source_bindings(ROOT) if row["id"] == "bounded_package")
    assert row["public_entry"].endswith("native_portfolio_package.run_bounded_package_market")
    assert row["public_binding"]["path"] == "src/quantbt/backends/native_portfolio_package.py"
    assert row["financial_or_policy_authority"]["path"] == "rust/crates/quantbt-execution/src/lib.rs"
