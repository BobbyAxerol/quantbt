"""Fixed input/source witnesses; no financial run or source mutation."""
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
from types import SimpleNamespace

import pytest

from tests.q12116.controller_source_fixtures import reviewed_controller_sources
from tools.q121_runtime import controller_fixed_profile as fixed
from tools.q121_runtime.controller_controls import pilot_roster


@pytest.fixture(scope="module")
def roster():
    return pilot_roster()


@pytest.fixture(scope="module")
def fixed_source_root(tmp_path_factory):
    root = fixed.inventory.ROOT
    review_bytes = (root / fixed.REVIEW).read_bytes()
    assert sha256(review_bytes).hexdigest() == fixed.REVIEW_SHA256
    pins = {row["path"]: row["sha256"] for row in json.loads(review_bytes)["sources"].values()}
    staged = reviewed_controller_sources(root, pins, tmp_path_factory)
    if staged != root:
        path = staged / fixed.REVIEW
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(review_bytes)
    return staged


@pytest.fixture(scope="module")
def review(fixed_source_root):
    return fixed._review(fixed_source_root)


@pytest.mark.parametrize("case_id", [f"B{i:02d}" for i in range(1,12)])
def test_exact_case_witness_preserves_all47_sites_and_holds(case_id, roster):
    result = fixed.profile(case_id, roster[case_id])
    assert result["case_id"] == case_id and len(result["sites"]) == 47
    assert len(result["exclusions"]) == 15
    assert result["argument_witnesses"]["initial_risk_present"]
    assert result["argument_witnesses"]["observation_plan_present"]
    assert len(result["observation_witness"]["getter_dtypes"]) == 24
    assert result["converter_references"]
    assert not result["complete_output_bound"] and not result["native_execution_authorized"]
    assert len(result["remaining"]) == 2


@pytest.mark.parametrize("site", ["H01","H02","H03","H15","H21","H22","H28","H30",
    "H31","H32","H33","H34","H35","H36","H37"])
def test_each_exclusion_rejects_changed_input_predicate(site, roster):
    request = deepcopy(roster["B01"])
    f, b = request.financial, request.financial.order_bundle
    if site in ("H01","H02","H03"):
        object.__setattr__(f.carry_bundle.events[0], "kind", {"H01":"fx","H02":"fx_invalidate","H03":"mark"}[site])
    elif site == "H15":
        object.__setattr__(f, "operations", (object(),))
    elif site in ("H21","H22","H28","H30"):
        name = {"H21":"algorithm_bundle","H22":"business_response_plan",
                "H28":"package_bundle","H30":"fee_profiles"}[site]
        object.__setattr__(b, name, (object(),) if site == "H30" else object())
    elif site in {f"H{i:02}" for i in range(31,36)}:
        object.__setattr__(f, "product_bundle", object())
    else:
        object.__setattr__(b.initial_risk, "planner", object())
    with pytest.raises(fixed.Uncertified, match="exclusion"):
        fixed.exclusions(request)


@pytest.mark.parametrize("value", [True, False, -1, 1 << 32, 1.0, "1", None])
def test_uint32_arguments_reject_bool_negative_overflow_and_foreign_types(value):
    with pytest.raises(fixed.Uncertified, match="typed integer"):
        fixed.exact_integer(value, 0, (1 << 32)-1, "account")


@pytest.mark.parametrize("value", ["NaN", "Infinity", "0.0000000000000000001", "9"*40, 0.1])
def test_decimal_argument_domain_rejects_nonfinite_scale_and_coefficient(value):
    with pytest.raises(fixed.Uncertified):
        fixed.exact_decimal(value)


def test_full_typed_identity_rejects_boolean_alias_and_json_list_shortcut(roster):
    request = deepcopy(roster["B01"])
    object.__setattr__(request.financial, "accounts", (False,))
    with pytest.raises(fixed.Uncertified, match="typed identity"):
        fixed.same_typed(request, roster["B01"])
    with pytest.raises(fixed.Uncertified, match="typed identity"):
        fixed.same_typed(asdict(roster["B01"]), roster["B01"])


@pytest.mark.parametrize("field,value", [("quantum","0"),("rounding","up")])
def test_currency_constructor_argument_mutations_fail(field, value, roster):
    request = deepcopy(roster["B01"])
    object.__setattr__(request.financial.currencies[0], field, value)
    with pytest.raises(fixed.Uncertified):
        fixed.argument_witnesses(request)


@pytest.mark.parametrize("change", ["fee_currency", "domain", "quantity", "price", "horizon", "risk"])
def test_active_validation_arguments_are_not_excluded(change, roster):
    request = deepcopy(roster["B01"])
    f, b = request.financial, request.financial.order_bundle
    if change == "fee_currency":
        object.__setattr__(b.instruments[2].maker_fees[0], "currency", 65536)
    elif change == "domain":
        object.__setattr__(f.instruments[0], "price_domain", "signed")
    elif change == "quantity":
        object.__setattr__(b.instruments[0], "maximum_lots", 100001)
    elif change == "price":
        object.__setattr__(b.instruments[2], "upper_price_ticks", 12501)
    elif change == "horizon":
        object.__setattr__(f.observation_plan, "grid_times", (f.as_of+1,))
    else:
        object.__setattr__(b, "initial_risk", None)
    with pytest.raises(fixed.Uncertified):
        fixed.exclusions(request) if change == "risk" else fixed.argument_witnesses(request)


def test_negative_controller_signal_and_shared_prefix_identity_are_preserved(roster):
    assert roster["B05"].financial.carry_bundle.events[-1].payload[3] == -1
    assert fixed.argument_witnesses(roster["B05"])["signed_signal_preserved"]
    from tools.q121_runtime.controller_controls import request_sha256
    assert request_sha256(roster["B10"]) == request_sha256(roster["B11"])
    assert tuple(roster)[-2:] == ("B10", "B11")


@pytest.mark.parametrize("change", ["dtype", "readonly", "mapping"])
def test_observation_source_witness_rejects_changed_getter_or_caller(change, review):
    _, sources = review
    changed = dict(sources)
    if change == "dtype":
        changed["observation_ingress"] = changed["observation_ingress"].replace("clocks:i64", "clocks:u64")
    elif change == "readonly":
        changed["observation_ingress"] = changed["observation_ingress"].replace("make_nonwriteable", "make_writeable")
    else:
        changed["observation_adapter"] = changed["observation_adapter"].replace('_named_mapping(value, "header")', '_named_mapping(value, external_name)')
    with pytest.raises(fixed.Uncertified):
        fixed.observation_witness(changed)


def test_pinned_source_changes_invalidate_before_witness(monkeypatch, fixed_source_root):
    assert fixed._review(fixed_source_root)[1]
    digest = fixed.inventory.digest
    monkeypatch.setattr(fixed.inventory, "digest", lambda path:
        "0"*64 if str(path).endswith("carry_request.rs") else digest(path))
    with pytest.raises(fixed.Uncertified, match="source drift"):
        fixed._review(fixed_source_root)


def test_observation_contract_keeps_dtype_masks_chain_and_actual_proof_limits(review):
    result = fixed.observation_witness(review[1])
    assert result["getter_dtypes"]["valid"] == "bool"
    assert result["validity_names"] == ("nav", "account_nav", "position_value")
    assert len(result["offset_names"]) == 4
    assert "EXACT_CLASS" in result["missing_getter_chain"]
    assert not result["runtime_getter_values_checked"] and not result["actual_ownership_checked"]
