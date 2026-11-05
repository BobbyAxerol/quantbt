"""Q121-01 manifest/provenance controls, separate from financial qualification."""

from copy import deepcopy
from pathlib import Path
import io
import stat
import zipfile

import pytest

from tools.q121_baseline.bindings import source_bindings
from tools.q121_baseline.capture import validate_wheel_members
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
    return build(ROOT, capture)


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
