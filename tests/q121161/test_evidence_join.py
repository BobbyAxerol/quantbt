import hashlib
import json

import pytest

from tools.q121_runtime import acceptance161 as acceptance
from tools.q121_runtime.evidence161 import EvidenceIndex
from tools.q121_runtime.current_source import ROOT


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def retained(tmp_path):
    files = {
        "src/core.py": b"original\n",
        "tests/test_control.py": b"def test_amount():\n    assert 40 - 3 == 37\n",
        "run/command.log": b"1 passed\n",
        "run/source-pins.json": json.dumps({"src/core.py": digest(b"original\n"),
            "tests/test_control.py": digest(b"def test_amount():\n    assert 40 - 3 == 37\n")}).encode(),
        "run/junit.xml": b'<testsuites><testsuite><testcase classname="tests.test_control" name="test_amount"/></testsuite></testsuites>',
    }
    files["run/receipt.json"] = json.dumps(dict(status="PASS", exit_code=0,
        source_unchanged=True, stop_reason=None, log_sha256=digest(files["run/command.log"]),
        source_pins_sha256=digest(files["run/source-pins.json"]))).encode()
    for name, raw in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    group = dict(command=dict(path="run/receipt.json", sha256=digest(files["run/receipt.json"])),
        junit=dict(path="run/junit.xml", sha256=digest(files["run/junit.xml"])))
    return tmp_path, files, group


def load(retained):
    root, files, group = retained
    index = EvidenceIndex(root, {"src/core.py": digest(files["src/core.py"])})
    index.add_group(group)
    return index


def test_exact_case_and_assertion_join_reuses_parses_not_pass_counts(retained):
    index = load(retained)
    a = index.witness("tests/test_control.py::test_amount")
    assert a[0]["assertion_lines"] == [2]
    assert a[0]["original_command_status"] == "PASS"
    for _ in range(310):
        assert index.witness("tests/test_control.py::test_amount") == a
    assert index.counts["junit_parses"] == index.counts["ast_parses"] == 1
    with pytest.raises(ValueError, match="duplicate"):
        index.add_group(retained[2])


@pytest.mark.parametrize("member", ["run/receipt.json", "run/junit.xml", "run/source-pins.json", "run/command.log"])
def test_tampered_receipt_junit_pin_or_log_cannot_supply_pass(retained, member):
    root, _, _ = retained
    path = root / member
    path.write_bytes(path.read_bytes() + b"tampered")
    with pytest.raises(ValueError, match="hash mismatch"):
        load(retained)


def test_missing_receipt_rejects_instead_of_treating_suite_name_as_pass(retained):
    (retained[0] / "run/receipt.json").unlink()
    with pytest.raises(ValueError, match="missing"):
        load(retained)


def test_changed_test_definition_or_unexecuted_node_is_not_reused(retained):
    index = load(retained)
    with pytest.raises(ValueError, match="unknown"):
        index.witness("tests/test_control.py::test_missing")
    (retained[0] / "tests/test_control.py").write_text("def test_amount():\n    assert 40 == 40\n")
    with pytest.raises(ValueError, match="source-bound"):
        index.witness("tests/test_control.py::test_amount")


def test_stale_production_pins_reject_and_cached_inputs_are_revalidated(retained):
    root, _, group = retained
    with pytest.raises(ValueError, match="production source"):
        EvidenceIndex(root, {"src/core.py": "0" * 64}).add_group(group)
    index = load(retained)
    (root / "run/command.log").write_text("different\n")
    with pytest.raises(ValueError, match="mutated during"):
        index.verify_unchanged()


def test_changed_imported_fixture_is_not_a_standalone_test_exemption(retained):
    root, files, group = retained
    helper = root / "tests/test_helpers.py"
    helper.write_text("amount = 37\n")
    pins = json.loads(files["run/source-pins.json"])
    pins["tests/test_helpers.py"] = digest(helper.read_bytes())
    test = b"from . import test_helpers\ndef test_amount():\n    assert test_helpers.amount == 37\n"
    (root / "tests/test_control.py").write_bytes(test)
    pins["tests/test_control.py"] = digest(test)
    raw_pins = json.dumps(pins).encode()
    (root / "run/source-pins.json").write_bytes(raw_pins)
    receipt = json.loads(files["run/receipt.json"])
    receipt["source_pins_sha256"] = digest(raw_pins)
    raw_receipt = json.dumps(receipt).encode()
    (root / "run/receipt.json").write_bytes(raw_receipt)
    group["command"]["sha256"] = digest(raw_receipt)
    helper.write_text("amount = 99\n")
    with pytest.raises(ValueError, match="hash mismatch"):
        load(retained)


def test_new_implicit_conftest_invalidates_retained_fixture_context(retained):
    root, _, _ = retained
    index = load(retained)
    (root / "tests/conftest.py").write_text("def pytest_configure(config):\n    pass\n")
    with pytest.raises(ValueError, match="hash mismatch"):
        index.witness("tests/test_control.py::test_amount")


def test_late_implicit_conftest_cannot_enter_after_witness_join(retained):
    root, _, _ = retained
    index = load(retained)
    assert index.witness("tests/test_control.py::test_amount")
    (root / "conftest.py").write_text("# new implicit fixture context\n")
    with pytest.raises(ValueError, match="inventory changed"):
        index.verify_unchanged()


def test_required_parameter_branch_cannot_be_substituted_with_other_pass(retained):
    root, _, group = retained
    xml = b'<testsuites><testcase classname="tests.test_control" name="test_amount[7]"/></testsuites>'
    (root / "run/junit.xml").write_bytes(xml)
    group["junit"]["sha256"] = digest(xml)
    index = load(retained)
    with pytest.raises(ValueError, match="missing required parameterized"):
        index.witness("tests/test_control.py::test_amount", required_cases={"tests/test_control.py::test_amount[6]"})


@pytest.mark.parametrize("xml,excluded", [
    (b"<testsuites/>", ()),
    (b'<testsuites><testcase classname="tests.test_control" name="test_amount"><skipped/></testcase></testsuites>', ()),
    (b'<testsuites><testcase classname="tests.test_control" name="test_amount"/><testcase classname="tests.test_control" name="test_amount"/></testsuites>', ()),
])
def test_empty_skipped_and_duplicate_selections_never_become_pass(retained, xml, excluded):
    root, _, group = retained
    (root / "run/junit.xml").write_bytes(xml)
    group["junit"]["sha256"] = digest(xml)
    index = EvidenceIndex(root, {})
    with pytest.raises(ValueError, match="empty|unknown|duplicate"):
        index.add_group(group, retained_non_pass=excluded)
    assert not index.cases


def test_skipped_exact_case_stays_non_pass_even_with_reviewed_exclusion(retained):
    root, _, group = retained
    xml = b'<testsuites><testcase classname="tests.test_control" name="test_amount"><skipped/></testcase></testsuites>'
    (root / "run/junit.xml").write_bytes(xml)
    group["junit"]["sha256"] = digest(xml)
    index = EvidenceIndex(root, {})
    index.add_group(group, retained_non_pass=("tests/test_control.py::test_amount",))
    with pytest.raises(ValueError, match="source-bound"):
        index.witness("tests/test_control.py::test_amount")


@pytest.fixture(scope="module")
def actual():
    # This fixture describes the sealed 16.1 projection, not the new source.
    # Rejoining its old receipts against 16.2 must continue to fail closed.
    path=ROOT/".maturin/q121-16-1/attempt-001/projection-final-v4/current_projection.json"
    raw=path.read_bytes()
    assert digest(raw)=="3b3a937beeaa8b9fe1430d4a0a8b8fa7f8b6db95b38cbf00d748eb94098e28f5"
    return json.loads(raw)


def test_historical_join_cannot_certify_the_changed_live_production_profile():
    with pytest.raises(AssertionError, match=r"^unreviewed/missing current source paths:") as caught:
        acceptance.build()
    assert "contracts/native_event_chronology_v1.json" in str(caught.value)


def test_all_310_rows_have_explicit_assertions_or_specific_next_gate(actual):
    assert len(actual["rows"]) == 310
    assert actual["summary"]["formerly_suite_bound_now_with_direct_cases"] >= 91
    assert actual["summary"]["whole_requirement_passes"] == 0
    assert actual["finance_executed_by_this_join"] == actual["tests_executed_by_this_join"] == 0
    for row in actual["rows"]:
        card = row["next_gate"]
        assert card["required_expected"] == row["expected"]
        assert row["id"] in card["action"] and card["specific_unvisited_branch"]
        assert not card["runtime_bug_inferred"] and not row["whole_requirement_pass"]
        assert card["owner"].startswith("Q121-16.")
    for ident in ("ATM-07", "ATM-08", "ATM-12", "LEG-11"):
        assert next(r for r in actual["rows"] if r["id"] == ident)["reviewed_assertion_slices"]


def test_no_orphan_unknown_duplicate_rows_or_empty_inventory(actual):
    rows = actual["rows"]
    for changed in (rows[:-1], rows + [rows[0]], [dict(r, id="UNKNOWN") if i == 0 else r for i,r in enumerate(rows)]):
        with pytest.raises(ValueError, match="orphan|unknown|duplicate"):
            acceptance.validate_ids(rows, changed)
    with pytest.raises(ValueError, match="310"):
        acceptance.validate_ids([], [])


def test_precedence_preserves_history_and_does_not_promote_owner_or_installed_axes(actual):
    assert tuple(actual["precedence"]) == acceptance.PRECEDENCE
    assert actual["snapshot_mutation"] is False
    assert actual["owner_disposition"] == "OWNER_ACCEPTED_SCOPED_LOCAL_DISPOSITION"
    assert actual["performance_27_inconclusive"] == "UNCHANGED"
    for row in actual["rows"]:
        if row["id"] in acceptance.COMPOUND_KEYS:
            assert row["superseded_scope_description"]
        assert row["observed_integration"] == "NOT_QUALIFIED_BY_THIS_JOIN"
        assert row["empirical_calibration"] == "NOT_QUALIFIED_BY_THIS_JOIN"
    assert actual["unexpanded_selectors"]
    assert actual["cost"]["junit_parses"] == 5
    assert len({n for r in actual["rows"] for n in r["direct_case_identities"]}) == actual["summary"]["distinct_case_identities"]
