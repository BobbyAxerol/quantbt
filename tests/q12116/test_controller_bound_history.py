"""Synthetic/source-only history induction checks; never native account runs."""
from copy import deepcopy
import json

import pytest

from tests.q12116.controller_source_fixtures import reviewed_controller_sources
from tools.q121_runtime import controller_bound_history as history
from tools.q121_runtime import controller_output_inventory as inventory
from tools.q121_runtime.limited165.wire_schema import measure


@pytest.fixture(scope="module")
def requests():
    return json.loads((history.ROOT / history.MANIFEST).read_bytes())["requests"]


@pytest.fixture(scope="module")
def reviewed_history_formula(tmp_path_factory):
    return reviewed_controller_sources(
        history.ROOT, history.SOURCE_PINS, tmp_path_factory,
        commit="9e530800eca9cd0714638853dc47d04f18bc1179",
    )


@pytest.mark.parametrize("case_id", [f"B{i:02d}" for i in range(1, 12)])
def test_fixed_requests_close_issues_without_claiming_completion(requests, case_id):
    # Synthetic parent term, deliberately not an observed or golden visit count.
    native, wrapper, proof = history.history_layout(requests[case_id]["request"], dispatch_upper=64)
    request = requests[case_id]["request"]["financial"]
    count = 2 + len(request["observation_plan"]["grid_times"]) + 64
    assert proof["snapshots_upper"] == count < 512
    assert proof["cells_upper"] == 11 * count < 1_000_000
    assert proof["snapshots_fit"] and proof["cells_fit"]
    assert proof["issues_per_snapshot_upper"] == 0
    assert proof["issue_text_domain"] == ()
    assert not proof["price_domain"]["missing_stale_unavailable_reachable"]
    assert proof["capital_preflow_rows"] == 0
    assert proof["schema_version_domain"] == (1,)
    assert proof["flow_count_domain"] == (0,)
    assert proof["key_domains"]["account_ids"] == (0,)
    assert proof["key_domains"]["price_keys"] == ((0, 0), (0, 1), (0, 2), (1, 0), (1, 1))
    assert proof["key_domains"]["kinds"] == (0, 1, 4, 5)
    assert proof["successful_completion_bound"] is False
    assert proof["actual_source_certified"] is False
    assert proof["native_execution_authorized"] is False
    assert case_id in proof["case_ids"]
    assert proof["request_sha256"] == requests[case_id]["request_sha256"]
    assert len(proof["masks"]) == 6
    assert measure(native)[4] == measure(wrapper)[4] == 24


def test_all_getters_and_wrapper_fields_are_retained(requests):
    native, wrapper, proof = history.history_layout(requests["B01"]["request"], dispatch_upper=20)
    nf = dict(native.fields)
    wf = dict(wrapper.fields)
    buffers, header = dict(wf["buffers"].fields), dict(wf["header"].fields)
    source = (history.ROOT / "rust/native_event/src/financial_observations.rs").read_text()
    assert set(nf) == inventory._names(source)
    assert set(buffers) == set(history.ARRAY_DOMAINS)
    assert set(header) == {"schema_version", "complete", "issues"}
    assert nf["issues"] == header["issues"]
    assert nf["issues"].maximum == proof["snapshots_upper"]
    assert nf["issues"].item.maximum == 0
    assert native.nullable and wrapper.nullable and wrapper.tagged
    assert nf["clocks"].shape == (4 * proof["snapshots_upper"],)
    assert buffers["clocks"].shape == (proof["snapshots_upper"], 4)
    assert buffers["wallet_counts"].shape == (3 * proof["snapshots_upper"], 7)
    assert buffers["position_keys"].shape == (2 * proof["snapshots_upper"], 2)
    assert buffers["price_clocks"].shape == (5 * proof["snapshots_upper"], 3)
    assert nf["account_offsets"].shape == (proof["snapshots_upper"] + 1,)
    assert "zero-lot" in proof["numeric_domains"]["position_value"]


def test_missing_parent_induction_holds_named_fields(requests):
    native, wrapper, proof = history.history_layout(requests["B01"]["request"])
    assert proof["status"] == "HELD_DISPATCH_INDUCTION"
    assert proof["snapshots_upper"] is None and proof["snapshots_fit"] is None
    assert proof["cells_upper"] is None and proof["cells_fit"] is None
    assert "native.observation_history.issues" in proof["held_fields"]
    assert "observation_history.buffers.position_valid" in proof["held_fields"]
    assert measure(native) is None and measure(wrapper) is None


@pytest.mark.parametrize("dispatch", [True, -1, 1.0, "20", 2**63])
def test_invalid_parent_count_rejected(requests, dispatch):
    with pytest.raises(ValueError, match="dispatch_upper"):
        history.history_layout(requests["B01"]["request"], dispatch_upper=dispatch)


def test_512_is_not_substituted_for_a_derived_count(requests):
    native, wrapper, proof = history.history_layout(requests["B01"]["request"], dispatch_upper=512)
    assert proof["snapshots_upper"] > 512
    assert proof["status"] == "REJECT_OBSERVATION_CAPACITY"
    assert proof["snapshots_fit"] is False
    assert dict(native.fields)["nav"].shape == (proof["snapshots_upper"],)
    assert dict(dict(wrapper.fields)["header"].fields)["issues"].maximum > 512


def test_derived_count_changes_every_dependent_domain(requests):
    one = history.history_layout(requests["B01"]["request"], dispatch_upper=20)
    two = history.history_layout(requests["B01"]["request"], dispatch_upper=21)
    assert one[0] != two[0] and one[1] != two[1]
    assert two[2]["snapshots_upper"] == one[2]["snapshots_upper"] + 1
    assert two[2]["cells_upper"] == one[2]["cells_upper"] + 11
    assert one[2]["request_sha256"] == two[2]["request_sha256"]


@pytest.mark.parametrize("mutation", ["clock", "missing_fx", "stale_mark", "events", "grid", "capacity"])
def test_request_domain_changes_fail_authentication(requests, mutation):
    value = deepcopy(requests["B01"]["request"])
    request = value["financial"]
    if mutation == "clock":
        request["as_of"] += 1
    elif mutation == "missing_fx":
        request["fx"][0] = None
    elif mutation == "stale_mark":
        request["marks"][0]["maximum_age_ns"] = 0
    elif mutation == "events":
        request["carry_bundle"]["events"][0]["kind"] = "fx_invalidation"
    elif mutation == "grid":
        request["observation_plan"]["grid_times"].append(request["as_of"])
    else:
        request["observation_plan"]["maximum_snapshots"] += 1
    with pytest.raises(ValueError, match="exact registered fixed control"):
        history.history_layout(value, dispatch_upper=20)


@pytest.mark.parametrize("source", list(history.SOURCE_PINS))
def test_every_formula_source_change_rejects(reviewed_history_formula, source):
    history.verify_history_formula_sources(reviewed_history_formula)
    target = reviewed_history_formula / source
    original = target.read_bytes()
    try:
        target.write_bytes(original + b"\n")
        with pytest.raises(ValueError, match="source invalidation") as rejected:
            history.verify_history_formula_sources(reviewed_history_formula)
        assert repr([source]) in str(rejected.value)
    finally:
        target.write_bytes(original)


def test_retained_wheel_identity_is_not_bypassed(monkeypatch):
    real = inventory.digest
    monkeypatch.setattr(inventory, "digest", lambda path: "0" * 64
                        if str(path).endswith(".whl") else real(path))
    with pytest.raises(ValueError, match="build/source invalidation"):
        history.authenticate_history_sources()


def test_both_mask_rosters_include_invalid_position_values(requests):
    _, _, proof = history.history_layout(requests["B01"]["request"], dispatch_upper=20)
    pairs = {(link["value"], link["mask"]) for link in proof["masks"]}
    for prefix in ("native.observation_history", "history.buffers"):
        assert (prefix + ".nav", prefix + ".valid") in pairs
        assert (prefix + ".account_nav", prefix + ".account_valid") in pairs
        assert (prefix + ".position_value", prefix + ".position_valid") in pairs


@pytest.mark.parametrize("issue", ["MissingFx(CurrencyId(0))", "StaleFx(CurrencyId(2))",
    "UnavailableFx(CurrencyId(1))", "MissingMark(InstrumentId(0))",
    "StaleMark(InstrumentId(1))", "UnavailableMark(InstrumentId(1))", "NEW_ISSUE"])
def test_invalid_stale_and_unknown_issue_rows_are_not_silently_dropped(requests, issue):
    _, _, proof = history.history_layout(requests["B01"]["request"], dispatch_upper=20)
    history.validate_history_issues(proof, [[], ()])
    with pytest.raises(ValueError, match="outside source-proved"):
        history.validate_history_issues(proof, [[issue]])


def test_issue_cardinality_mutation_rejects_and_partial_errors_stay_held(requests):
    _, _, proof = history.history_layout(requests["B01"]["request"], dispatch_upper=20)
    with pytest.raises(ValueError, match="cardinality"):
        history.validate_history_issues(proof, [[]] * (proof["snapshots_upper"] + 1))
    assert proof["success_complete_domain"] == (True,)
    assert proof["partial_history"]["complete_domain"] == (False, True)
    assert proof["partial_history"]["exact_prefix_shapes"].startswith("HELD")
    assert proof["partial_history"]["wrapper_presence"].startswith("HELD")
    assert proof["error_domains"].startswith("HELD")


def test_prefix_request_identities_remain_distinct_names(requests):
    _, _, proof = history.history_layout(requests["B10"]["request"], dispatch_upper=20)
    assert set(proof["case_ids"]) == {"B10", "B11"}


def test_proof_is_json_serializable_without_project_objects(requests):
    _, _, proof = history.history_layout(requests["B01"]["request"], dispatch_upper=20)
    assert json.loads(json.dumps(proof))["masks"][0]["width"] == 1


def test_manifest_identity_change_rejects(monkeypatch):
    real = inventory.digest
    monkeypatch.setattr(inventory, "digest", lambda path: "0" * 64
                        if str(path).endswith("fixed-controls.json") else real(path))
    with pytest.raises(ValueError, match="manifest identity"):
        history.authenticate_history_sources()
