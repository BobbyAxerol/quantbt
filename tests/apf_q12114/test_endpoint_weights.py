"""Public synthetic endpoint-priority audit contracts, not weighted inference."""
from ast import literal_eval
from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict, fields, replace
from hashlib import sha256
import json
from math import isfinite
import pickle
from unittest.mock import MagicMock, Mock

import pytest

from quantbt.diagnostics.apf.contracts import APFPlan
from quantbt.diagnostics.apf.endpoint_weights import APFEndpointWeights
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.apf.inference import decision
from quantbt.diagnostics.apf.recipes import APFMandate, APFRecipe
from quantbt.diagnostics.apf.registration import APFResearchRegistration
from quantbt.diagnostics.apf.service import QuantBTDiagnostics
from quantbt.diagnostics.apf.sources import InMemoryEvidenceSource
from .fixtures import DAY
from .test_registration import registration, request, run


ENDPOINTS = ("mean_return", "max_drawdown", "loss_es")
ORIGINAL = dict(mean_return=.6, max_drawdown=.2, loss_es=.2)
CURRENT = dict(mean_return=.2, max_drawdown=.4, loss_es=.4)
WEIGHT_SCHEMA = "quantbt.apf_endpoint_weights.v1"
AUDIT_SCOPE = "CALLER_DECLARED_ENDPOINT_PRIORITIES_AUDIT_ONLY"
MISSING_CURRENT = "explicit current endpoint weights required for weighted registration"


@pytest.mark.parametrize("priorities", [
    pytest.param(ORIGINAL, id="original"),
    pytest.param(CURRENT, id="revised"),
    pytest.param(dict(mean_return=1, max_drawdown=0, loss_es=0), id="mean-only"),
    pytest.param(dict(mean_return=0, max_drawdown=1, loss_es=0), id="drawdown-only"),
    pytest.param(dict(mean_return=0, max_drawdown=0, loss_es=1), id="es-only"),
    pytest.param(dict(mean_return=.6 + 5e-13, max_drawdown=.2, loss_es=.2), id="within-relative-tolerance"),
])
def test_endpoint_weights_are_keyword_only_canonical_immutable_and_roundtrip(priorities):
    weights = APFEndpointWeights(**priorities)
    expected = dict(schema=WEIGHT_SCHEMA, weights={name: float(priorities[name]) for name in ENDPOINTS})
    assert tuple(field.name for field in fields(weights)) == ENDPOINTS
    assert weights.to_dict() == expected
    assert all(type(value) is float for value in weights.to_dict()["weights"].values())
    canonical = json.dumps(expected, sort_keys=True, separators=(",", ":"), allow_nan=False)
    assert weights.identity == sha256(canonical.encode()).hexdigest()
    reordered = {name: priorities[name] for name in reversed(ENDPOINTS)}
    assert APFEndpointWeights(**reordered).identity == weights.identity
    reversed_payload = dict(weights=reordered, schema=WEIGHT_SCHEMA)
    assert APFEndpointWeights.from_dict(reversed_payload).identity == weights.identity
    for copied in (deepcopy(weights), pickle.loads(pickle.dumps(weights)),
                   APFEndpointWeights.from_dict(json.loads(json.dumps(expected)))):
        assert copied == weights
        assert copied.to_dict() == expected
        assert copied.identity == weights.identity
    with pytest.raises(FrozenInstanceError):
        weights.mean_return = .1
    with pytest.raises(TypeError):
        APFEndpointWeights(.6, .2, .2)
    with pytest.raises(TypeError):
        APFEndpointWeights()
    with pytest.raises(TypeError):
        APFEndpointWeights(**priorities, max_weight=1.)
    for name in ENDPOINTS:
        missing = dict(priorities)
        missing.pop(name)
        with pytest.raises(TypeError):
            APFEndpointWeights(**missing)
    detached = weights.to_dict()
    detached["weights"]["mean_return"] = 9.
    supplied = deepcopy(expected)
    admitted = APFEndpointWeights.from_dict(supplied)
    supplied["weights"]["loss_es"] = 9.
    assert weights.to_dict() == admitted.to_dict() == expected


@pytest.mark.parametrize("name,bad", [
    pytest.param("mean_return", True, id="boolean-true"),
    pytest.param("max_drawdown", False, id="boolean-false"),
    pytest.param("loss_es", None, id="null"),
    pytest.param("mean_return", "0.6", id="numeric-string"),
    pytest.param("max_drawdown", [], id="list"),
    pytest.param("loss_es", {}, id="mapping"),
    pytest.param("mean_return", complex(.6, 0), id="complex"),
    pytest.param("max_drawdown", float("nan"), id="nan"),
    pytest.param("loss_es", float("inf"), id="positive-infinity"),
    pytest.param("mean_return", -float("inf"), id="negative-infinity"),
    pytest.param("max_drawdown", -.1, id="negative"),
    pytest.param("loss_es", 1.1, id="above-one"),
])
def test_endpoint_weights_reject_wrong_types_nonfinite_and_out_of_range(name, bad):
    values = dict(ORIGINAL)
    if type(bad) in (bool, int, float) and isfinite(bad):
        # Keep the total at one so boolean/range rejection is not just a sum check.
        values = {endpoint: (1 - bad) / 2 for endpoint in ENDPOINTS}
    values[name] = bad
    with pytest.raises(EvidenceError):
        APFEndpointWeights(**values)
    with pytest.raises(EvidenceError):
        APFEndpointWeights.from_dict(dict(schema=WEIGHT_SCHEMA, weights=values))


@pytest.mark.parametrize("case", [
    "not-mapping", "missing-schema", "unknown-schema", "missing-weights", "null-weights",
    "ordered-vector", "extra-top-field", "missing-endpoint", "extra-endpoint", "wrong-endpoint-name",
    "all-zero", "sum-below-one", "sum-above-one", "outside-relative-tolerance",
])
def test_endpoint_weight_schema_requires_exact_named_fields_and_unit_sum(case):
    payload = dict(schema=WEIGHT_SCHEMA, weights=dict(ORIGINAL))
    if case == "not-mapping":
        payload = []
    elif case == "missing-schema":
        payload.pop("schema")
    elif case == "unknown-schema":
        payload["schema"] = "quantbt.apf_endpoint_weights.v2"
    elif case == "missing-weights":
        payload.pop("weights")
    elif case == "null-weights":
        payload["weights"] = None
    elif case == "ordered-vector":
        payload["weights"] = [.6, .2, .2]
    elif case == "extra-top-field":
        payload["allocator"] = "equal_weight"
    elif case == "missing-endpoint":
        payload["weights"].pop("loss_es")
    elif case == "extra-endpoint":
        payload["weights"]["max_weight"] = 0.
    elif case == "wrong-endpoint-name":
        payload["weights"]["loss_ES"] = payload["weights"].pop("loss_es")
    elif case == "all-zero":
        payload["weights"] = dict.fromkeys(ENDPOINTS, 0.)
    elif case == "sum-below-one":
        payload["weights"]["mean_return"] = .5
    elif case == "sum-above-one":
        payload["weights"]["mean_return"] = .7
    elif case == "outside-relative-tolerance":
        payload["weights"]["mean_return"] += 2e-12
    else:
        raise AssertionError(case)
    with pytest.raises(EvidenceError):
        APFEndpointWeights.from_dict(payload)


def test_registration_keeps_exact_v1_and_requires_explicit_valid_v2_weights():
    options, _ = request()
    assert isinstance(options["plan"], APFPlan)
    assert isinstance(options["analysis_recipe"], APFRecipe)
    legacy = registration(options)
    explicit_none = registration(options, endpoint_weights=None)
    expected_v1 = dict(schema="quantbt.apf_research_registration.v1",
        registration_id="PRIVATE-PROTOCOL", registered_at_ns=0, reviewed_at_ns=64 * DAY,
        outcomes_accessed_at_ns=63 * DAY, recipe=asdict(options["analysis_recipe"]), mandate=None,
        baseline=None, prior_result_identity=None, revision_reason=None)
    assert legacy.to_dict() == explicit_none.to_dict() == expected_v1
    canonical = json.dumps(expected_v1, sort_keys=True, separators=(",", ":"), allow_nan=False)
    assert legacy.identity == explicit_none.identity == sha256(canonical.encode()).hexdigest()
    original = APFEndpointWeights(**ORIGINAL)
    frozen = replace(legacy, endpoint_weights=original)
    expected_v2 = dict(expected_v1, schema="quantbt.apf_research_registration.v2",
                       endpoint_weights=original.to_dict())
    assert frozen.to_dict() == expected_v2
    assert frozen.identity != legacy.identity
    for value in (legacy, frozen):
        for copied in (deepcopy(value), pickle.loads(pickle.dumps(value)),
                       APFResearchRegistration.from_dict(json.loads(json.dumps(value.to_dict())))):
            assert copied == value
            assert copied.to_dict() == value.to_dict()
            assert copied.identity == value.identity
    with pytest.raises(FrozenInstanceError):
        frozen.endpoint_weights = APFEndpointWeights(**CURRENT)
    detached = frozen.to_dict()
    detached["endpoint_weights"]["weights"]["mean_return"] = .9
    assert frozen.to_dict() == expected_v2
    for bad in ({}, original.to_dict(), [.6, .2, .2], "endpoint_weights"):
        with pytest.raises(TypeError, match="typed registered APFEndpointWeights"):
            replace(legacy, endpoint_weights=bad)
    malformed = [
        dict(expected_v1, endpoint_weights=original.to_dict()),
        dict(expected_v1, endpoint_weights=None),
        dict(expected_v1, schema="quantbt.apf_research_registration.v2"),
        dict(expected_v2, endpoint_weights=None),
        dict(expected_v2, endpoint_weights=dict(schema="unknown", weights=dict(ORIGINAL))),
        dict(expected_v2, schema="quantbt.apf_research_registration.v3"),
        dict(expected_v2, schema={}),
        dict(expected_v2, schema=[]),
        {name: value for name, value in expected_v2.items() if name != "schema"},
        [],
    ]
    for payload in malformed:
        with pytest.raises(EvidenceError):
            APFResearchRegistration.from_dict(payload)


def test_review_binds_literal_endpoint_revision_and_never_retroactively_freezes_v1():
    options, _ = request()
    legacy = registration(options, prior_result_identity="1" * 64, revision_reason="synthetic revision")
    original = APFEndpointWeights(**ORIGINAL)
    current = APFEndpointWeights(**CURRENT)
    frozen = replace(legacy, endpoint_weights=original)
    before = deepcopy(frozen.to_dict())
    review_options = dict(recipe=options["analysis_recipe"], mandate=None, baseline=None,
                          asof_ns=options["plan"].asof_ns)
    inactive = legacy.review(**review_options)
    assert legacy.review(**review_options, endpoint_weights=None) == inactive
    assert inactive["schema"] == "quantbt.apf_registration_review.v1"
    assert "endpoint_weight_review" not in inactive
    assert "endpoint_weights" not in inactive["registered_choice_ids"]
    assert "endpoint_weights" not in inactive["current_choice_ids"]
    matching = frozen.review(**review_options, endpoint_weights=original)
    revised = frozen.review(**review_options, endpoint_weights=current)
    introduced = legacy.review(**review_options, endpoint_weights=current)
    for review, registered_weights, active in ((matching, original, original), (revised, original, current),
                                                (introduced, None, current)):
        assert review["schema"] == "quantbt.apf_registration_review.v2"
        assert review["registered_choice_ids"]["endpoint_weights"] == (
            registered_weights.identity if registered_weights is not None else None)
        assert review["current_choice_ids"]["endpoint_weights"] == active.identity
        assert review["endpoint_weight_review"] == dict(
            registered=registered_weights.to_dict() if registered_weights is not None else None,
            current=active.to_dict(), scope=AUDIT_SCOPE, applied_to_estimator=False,
            applied_to_intervals=False, applied_to_canonical_verdict=False)
        assert review["independent_oos_certified"] is review["automatic_approval"] is False
    assert matching["changed_components"] == []
    assert matching["status"] == "REGISTERED_CHOICES_MATCH_NOT_CONFIRMATORY"
    for review in (revised, introduced):
        assert review["changed_components"] == ["endpoint_weights"]
        assert review["status"] == "EXPLORATORY_POST_OUTCOME_REVISION"
    assert introduced["registration"] == legacy.to_dict()
    assert introduced["registration"]["schema"] == "quantbt.apf_research_registration.v1"
    assert "endpoint_weights" not in introduced["registration"]
    with pytest.raises(EvidenceError, match=MISSING_CURRENT):
        frozen.review(**review_options)
    with pytest.raises(EvidenceError, match=MISSING_CURRENT):
        frozen.review(**review_options, endpoint_weights=None)
    with pytest.raises(TypeError, match="typed current APFEndpointWeights"):
        frozen.review(**review_options, endpoint_weights=current.to_dict())
    assert frozen.to_dict() == before
    assert original.to_dict()["weights"] == ORIGINAL
    assert current.to_dict()["weights"] == CURRENT


@pytest.mark.parametrize("updates,changed,status,chronology", [
    ({}, True, "EXPLORATORY_CHANGED_CHOICES", "DECLARED_ACCESS_NOT_AUTHENTICATED"),
    (dict(outcomes_accessed_at_ns=None), True, "EXPLORATORY_CHANGED_CHOICES", "CHRONOLOGY_UNVERIFIED"),
    (dict(outcomes_accessed_at_ns=None), False, "CHRONOLOGY_UNVERIFIED", "CHRONOLOGY_UNVERIFIED"),
    ({}, False, "REGISTERED_CHOICES_MATCH_NOT_CONFIRMATORY", "DECLARED_ACCESS_NOT_AUTHENTICATED"),
    (dict(registered_at_ns=63 * DAY), False, "EXPLORATORY_POST_OUTCOME_REGISTRATION", "DECLARED_ACCESS_NOT_AUTHENTICATED"),
    (dict(registered_at_ns=64 * DAY), False, "EXPLORATORY_POST_OUTCOME_REGISTRATION", "DECLARED_ACCESS_NOT_AUTHENTICATED"),
])
def test_endpoint_revision_without_prior_or_known_clock_never_invents_history(updates, changed, status, chronology):
    options, _ = request()
    original = APFEndpointWeights(**ORIGINAL)
    current = APFEndpointWeights(**CURRENT) if changed else original
    frozen = replace(registration(options, endpoint_weights=original), **updates)
    snapshot = frozen.to_dict()
    review = frozen.review(recipe=options["analysis_recipe"], mandate=None, baseline=None,
                           asof_ns=options["plan"].asof_ns, endpoint_weights=current)
    assert review["status"] == status
    assert review["chronology_status"] == chronology
    assert review["chronology_basis"] == "CALLER_DECLARED_ACCESS_NOT_EXTERNAL_AUTHENTICATION"
    assert review["changed_components"] == (["endpoint_weights"] if changed else [])
    assert review["registration"]["prior_result_identity"] is None
    assert review["registration"]["outcomes_accessed_at_ns"] == frozen.outcomes_accessed_at_ns
    assert review["independent_oos_certified"] is review["automatic_approval"] is False
    assert frozen.to_dict() == snapshot


def test_absent_and_explicit_none_preserve_default_and_registered_v1_outputs():
    options, bundles = request()
    plain = run(options, bundles)
    explicit_none = run(dict(options, endpoint_weights=None), bundles)
    legacy = registration(options)
    registered = run(dict(options, research_registration=legacy), bundles)
    registered_none = run(dict(options, research_registration=replace(legacy, endpoint_weights=None),
                               endpoint_weights=None), bundles)
    for omitted, explicit in ((plain, explicit_none), (registered, registered_none)):
        assert omitted.identity == explicit.identity
        assert omitted.to_dict() == explicit.to_dict()
        assert omitted.to_json() == explicit.to_json()
        assert omitted.to_json(public=True) == explicit.to_json(public=True)
        assert omitted.markdown() == explicit.markdown()
        assert "endpoint_weight_review" not in omitted.to_json()
        assert "Endpoint weights registered/current:" not in omitted.markdown()
    data = registered.to_dict()
    review = data["analysis"].pop("research_registration")
    assert review["schema"] == "quantbt.apf_registration_review.v1"
    assert review["registration"]["schema"] == "quantbt.apf_research_registration.v1"
    assert data == plain.to_dict()


def test_endpoint_priorities_leave_all_canonical_result_numerics_unchanged():
    options, bundles = request()
    original = APFEndpointWeights(**ORIGINAL)
    current = APFEndpointWeights(**CURRENT)
    frozen = registration(options, endpoint_weights=original, prior_result_identity="2" * 64,
                          revision_reason="synthetic priority revision")
    registration_before = frozen.to_dict()
    plain = run(options, bundles)
    plain_before = plain.to_json()
    matching = run(dict(options, research_registration=frozen, endpoint_weights=original), bundles)
    revised = run(dict(options, research_registration=frozen, endpoint_weights=current), bundles)
    public_reference = plain.to_dict(public=True)
    public_reference.pop("result_id")
    for result, status in ((matching, "REGISTERED_CHOICES_MATCH_NOT_CONFIRMATORY"),
                           (revised, "EXPLORATORY_POST_OUTCOME_REVISION")):
        data = result.to_dict()
        review = data["analysis"].pop("research_registration")
        assert review["status"] == status
        assert data == plain.to_dict()
        assert data["analysis"]["score_or_capital_mutation"] is False
        public = result.to_dict(public=True)
        public.pop("result_id")
        public["analysis"].pop("research_registration")
        assert public == public_reference
    assert plain.to_json() == plain_before
    assert frozen.to_dict() == registration_before
    assert original.to_dict()["weights"] == ORIGINAL
    assert current.to_dict()["weights"] == CURRENT


@pytest.mark.parametrize("freeze_endpoint", [False, True], ids=["v1-registration", "weighted-registration"])
def test_cache_binds_current_endpoint_independently_and_rejects_before_warm_lookup(freeze_endpoint):
    options, bundles = request()
    original = APFEndpointWeights(**ORIGINAL)
    current = APFEndpointWeights(**CURRENT)
    frozen = registration(options, endpoint_weights=original if freeze_endpoint else None,
                          prior_result_identity="3" * 64, revision_reason="synthetic cache revision")
    registration_before = frozen.to_dict()
    service = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    if not freeze_endpoint:
        inactive = service.apf(**options, research_registration=frozen)
        assert inactive.to_dict()["analysis"]["research_registration"]["schema"] == "quantbt.apf_registration_review.v1"
    first = service.apf(**options, research_registration=frozen, endpoint_weights=original)
    first_json = first.to_json()
    assert service.apf(**options, research_registration=frozen, endpoint_weights=original).identity == first.identity
    changed = service.apf(**options, research_registration=frozen, endpoint_weights=current)
    assert changed.identity != first.identity
    assert service.apf(**options, research_registration=frozen, endpoint_weights=current).identity == changed.identity
    assert service.apf(**options, research_registration=frozen, endpoint_weights=deepcopy(original)).identity == first.identity
    if not freeze_endpoint:
        assert inactive.identity != first.identity
        review = first.to_dict()["analysis"]["research_registration"]
        assert review["registered_choice_ids"]["endpoint_weights"] is None
        assert review["endpoint_weight_review"]["registered"] is None
    assert changed.to_dict()["analysis"]["research_registration"]["changed_components"] == ["endpoint_weights"]
    assert service.work["analysis_runs"] == (2 if freeze_endpoint else 3)
    assert service.work["analysis_cache_hits"] == 3
    assert service.work["normalizations"] == 2
    assert service.work["financial_replays"] == 0
    assert first.to_json() == first_json
    assert frozen.to_dict() == registration_before
    before = dict(service.work)
    retained = service.retained_cache_bytes
    catalog = Mock(side_effect=AssertionError("invalid request reached source catalog"))
    service.source.catalog = catalog
    cache = MagicMock(wraps=service._cache)
    service._cache = cache
    with pytest.raises(TypeError, match="typed current APFEndpointWeights"):
        service.apf(**options, research_registration=frozen, endpoint_weights=current.to_dict())
    if freeze_endpoint:
        with pytest.raises(EvidenceError, match=MISSING_CURRENT):
            service.apf(**options, research_registration=frozen)
    else:
        with pytest.raises(TypeError, match="explicit research_registration"):
            service.apf(**options, endpoint_weights=original)
    catalog.assert_not_called()
    assert cache.mock_calls == []
    assert service.work == before
    assert service.retained_cache_bytes == retained


@pytest.mark.parametrize("case", [
    "untyped-current", "untyped-registration", "missing-registration", "missing-recipe",
    "return-only-route", "missing-current", "null-current", "review-after-frontier",
])
def test_endpoint_admission_rejects_before_any_source_or_cold_cache_work(case):
    options, _ = request()
    original = APFEndpointWeights(**ORIGINAL)
    frozen = registration(options, endpoint_weights=original)
    call = dict(options, research_registration=frozen, endpoint_weights=original)
    exception, message = TypeError, "typed current APFEndpointWeights"
    if case == "untyped-current":
        call["endpoint_weights"] = original.to_dict()
    elif case == "untyped-registration":
        call["research_registration"] = frozen.to_dict()
        message = "typed research registration"
    elif case == "missing-registration":
        call.pop("research_registration")
        message = "explicit research_registration"
    elif case == "missing-recipe":
        call.pop("analysis_recipe")
        message = "explicit analysis_recipe and research_registration"
    elif case == "return-only-route":
        call.pop("analysis_recipe")
        call.pop("research_registration")
        call.pop("candidate")
        message = "explicit analysis_recipe and research_registration"
    elif case == "missing-current":
        call.pop("endpoint_weights")
        exception, message = EvidenceError, MISSING_CURRENT
    elif case == "null-current":
        call["endpoint_weights"] = None
        exception, message = EvidenceError, MISSING_CURRENT
    elif case == "review-after-frontier":
        call["research_registration"] = replace(frozen, reviewed_at_ns=65 * DAY)
        exception, message = EvidenceError, "knowledge frontier"
    else:
        raise AssertionError(case)
    source = Mock(spec=InMemoryEvidenceSource)
    source.catalog.side_effect = AssertionError("invalid request reached source catalog")
    source.protected_roots = ()
    service = QuantBTDiagnostics(source)
    cache = MagicMock(wraps=service._cache)
    service._cache = cache
    before = dict(service.work)
    with pytest.raises(exception, match=message):
        service.apf(**call)
    assert source.mock_calls == []
    assert cache.mock_calls == []
    assert service.work == before
    assert service.retained_cache_bytes == 0


def test_private_vectors_and_markdown_are_explicit_but_public_summary_redacts_them():
    options, bundles = request()
    original = APFEndpointWeights(**ORIGINAL)
    current = APFEndpointWeights(**CURRENT)
    frozen = registration(options, endpoint_weights=original, prior_result_identity="4" * 64,
                          revision_reason="PRIVATE-ENDPOINT-REASON")
    result = run(dict(options, research_registration=frozen, endpoint_weights=current), bundles)
    before = result.to_json()
    private = result.to_dict()
    review = private["analysis"]["research_registration"]
    assert review["endpoint_weight_review"]["registered"] == original.to_dict()
    assert review["endpoint_weight_review"]["current"] == current.to_dict()
    assert review["registration"]["endpoint_weights"] == original.to_dict()
    assert review["registered_choice_ids"]["endpoint_weights"] == original.identity
    assert review["current_choice_ids"]["endpoint_weights"] == current.identity
    public = result.to_dict(public=True)["analysis"]["research_registration"]
    assert public["status"] == "EXPLORATORY_POST_OUTCOME_REVISION"
    assert public["changed_components"] == ["endpoint_weights"]
    assert public["independent_oos_certified"] is public["automatic_approval"] is False
    assert set(public).isdisjoint({"registration", "registration_identity", "registered_choice_ids",
                                  "current_choice_ids", "endpoint_weight_review", "registered", "current"})
    rendered = result.to_json(public=True)
    for secret in ("PRIVATE-PROTOCOL", "PRIVATE-ENDPOINT-REASON", "4" * 64, frozen.identity,
                   original.identity, current.identity, WEIGHT_SCHEMA):
        assert secret not in rendered
    markdown = result.markdown()
    weight_line = next(line for line in markdown.splitlines() if line.startswith("Endpoint weights registered/current:"))
    registered_text, current_text = weight_line.split(": ", 1)[1].removesuffix(".").split(" / ", 1)
    assert literal_eval(registered_text) == ORIGINAL
    assert literal_eval(current_text) == CURRENT
    assert "Endpoint priorities are audit-only, not capital weights, a weighted estimator, CI allocation or canonical verdict." in markdown
    assert "EXPLORATORY_POST_OUTCOME_REVISION" in markdown
    review["endpoint_weight_review"]["registered"]["weights"]["mean_return"] = .9
    review["endpoint_weight_review"]["current"]["weights"]["loss_es"] = .9
    review["registration"]["endpoint_weights"]["weights"]["max_drawdown"] = .9
    assert result.to_json() == before
    assert frozen.endpoint_weights.to_dict()["weights"] == ORIGINAL
    assert current.to_dict()["weights"] == CURRENT


@pytest.mark.parametrize("mean_bounds,dd_upper,es_upper,status,reason", [
    ([-.0001, .0001], .01, .001, "INCONCLUSIVE", "PRIMARY_OR_RISK_BOUNDS_DO_NOT_ESTABLISH_MATERIALITY"),
    ([.00001, .00004], .01, .001, "NO_MATERIAL_GAIN_WITHIN_SCOPE", "INTERVAL_WITHIN_REGISTERED_EQUIVALENCE_BAND"),
    ([.00005, .00006], .01, .001, "INCONCLUSIVE", "PRIMARY_OR_RISK_BOUNDS_DO_NOT_ESTABLISH_MATERIALITY"),
    ([.00006, .0001], .02, .002, "MATERIAL_GAIN_WITHIN_SCREEN_SCOPE", "PRIMARY_AND_RISK_NONINFERIORITY_BOUNDS_PASS"),
    ([.00006, .0001], .021, .002, "INCONCLUSIVE", "PRIMARY_OR_RISK_BOUNDS_DO_NOT_ESTABLISH_MATERIALITY"),
    ([.00006, .0001], .02, .0021, "INCONCLUSIVE", "PRIMARY_OR_RISK_BOUNDS_DO_NOT_ESTABLISH_MATERIALITY"),
    ([-.0001, -.00006], .01, .001, "DETRIMENTAL_UNDER_TESTED_POLICY", "PRIMARY_INTERVAL_BELOW_NEGATIVE_MATERIALITY"),
    ([-.00005, .00005], .01, .001, "NO_MATERIAL_GAIN_WITHIN_SCOPE", "INTERVAL_WITHIN_REGISTERED_EQUIVALENCE_BAND"),
])
def test_literal_interval_crossing_and_materiality_gate_survive_endpoint_audit(mean_bounds, dd_upper, es_upper, status, reason):
    options, _ = request()
    mandate = APFMandate("diversifier", "proportional", 20000., (0., .1), 0., 0., .00005, .02, .002)
    original = APFEndpointWeights(**ORIGINAL)
    current = APFEndpointWeights(**CURRENT)
    frozen = registration(options, mandate=mandate, endpoint_weights=original,
                          prior_result_identity="5" * 64, revision_reason="synthetic audit only")
    intervals = dict(status="VALID", reason=None, intervals=dict(
        mean_return=list(mean_bounds), max_drawdown=[0., dd_upper], loss_es=[0., es_upper]))
    before = deepcopy(intervals)
    mandate_before = asdict(mandate)
    for weights in (original, current):
        review = frozen.review(recipe=options["analysis_recipe"], mandate=mandate, baseline=None,
                               asof_ns=options["plan"].asof_ns, endpoint_weights=weights)
        assert review["registered_materiality"] == review["current_materiality"] == .00005
        assert review["endpoint_weight_review"]["applied_to_canonical_verdict"] is False
        assert review["endpoint_weight_review"]["applied_to_intervals"] is False
        # Literal intervals exercise the actual decision function without a fit or bootstrap.
        assert decision(intervals, mandate) == dict(status=status, reason=reason)
    assert review["status"] == "EXPLORATORY_POST_OUTCOME_REVISION"
    assert intervals == before
    assert asdict(mandate) == mandate_before == asdict(frozen.mandate)
