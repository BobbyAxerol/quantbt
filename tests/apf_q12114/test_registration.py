from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import json
import pickle

import numpy as np
import pytest

from quantbt.diagnostics.apf import (APFPlan, APFRecipe, APFMandate, APFResearchRegistration,
    InMemoryEvidenceSource, PortfolioBaseline, QuantBTDiagnostics, export_evidence)
from quantbt.diagnostics.apf.errors import EvidenceError
from .fixtures import DAY, evidence


def request():
    bundles = (evidence("reference", np.resize([-.125, .0625], 64)),
               evidence("candidate", np.resize([.03125, -.0625], 64)))
    return dict(runs=tuple(b.manifest.key for b in bundles), plan=APFPlan(64 * DAY, "USD", "USD", "UTC_24x7", DAY),
        analysis_recipe=APFRecipe(0, 64 * DAY, "registered-test"), candidate=bundles[-1].manifest.key), bundles


def registration(options, **changes):
    return APFResearchRegistration(registration_id="PRIVATE-PROTOCOL", registered_at_ns=0,
        reviewed_at_ns=64 * DAY, outcomes_accessed_at_ns=63 * DAY,
        recipe=options["analysis_recipe"], **changes)


def run(options, bundles):
    service = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    result = service.apf(**options)
    assert service.work["financial_replays"] == 0
    assert result.to_dict()["analysis"]["allocator"]["status"] == "UNAVAILABLE"
    return result


def test_registration_is_opt_in_and_does_not_change_canonical_numerics():
    options, bundles = request()
    plain = run(options, bundles)
    explicit_none = run(dict(options, research_registration=None), bundles)
    assert plain.to_json() == explicit_none.to_json()
    registered = run(dict(options, research_registration=registration(options)), bundles)
    data = registered.to_dict()
    review = data["analysis"].pop("research_registration")
    assert data == plain.to_dict()
    assert review["status"] == "REGISTERED_CHOICES_MATCH_NOT_CONFIRMATORY"
    assert review["changed_components"] == []
    assert review["independent_oos_certified"] is review["automatic_approval"] is False


@pytest.mark.parametrize("name,value", [("confidence", .90), ("max_weight", .5), ("tail_mass", .2)])
def test_post_outcome_recipe_changes_are_exploratory(name, value):
    options, bundles = request()
    frozen = registration(options, prior_result_identity="1" * 64, revision_reason="declared post-outcome review")
    options["analysis_recipe"] = replace(options["analysis_recipe"], **{name: value})
    result = run(dict(options, research_registration=frozen), bundles)
    review = result.to_dict()["analysis"]["research_registration"]
    assert review["status"] == "EXPLORATORY_POST_OUTCOME_REVISION"
    assert review["changed_components"] == ["recipe"]
    assert name in review["registration"]["recipe"]
    assert "EXPLORATORY_POST_OUTCOME_REVISION" in result.markdown()


@pytest.mark.parametrize("change", [dict(materiality=.0001), dict(sizes=(0., .2))])
def test_materiality_and_allocation_changes_retain_registered_rule(change):
    options, bundles = request()
    mandate = APFMandate("diversifier", "proportional", 20000., (0., .1), 0., 0., .00005, .02, .002)
    frozen = registration(options, mandate=mandate, prior_result_identity="2" * 64, revision_reason="threshold/size revision")
    options["mandate"] = replace(mandate, **change)
    result = run(dict(options, research_registration=frozen), bundles)
    review = result.to_dict()["analysis"]["research_registration"]
    assert review["status"] == "EXPLORATORY_POST_OUTCOME_REVISION"
    assert review["changed_components"] == ["mandate"]
    assert review["registered_materiality"] == .00005
    assert review["current_materiality"] == options["mandate"].materiality
    assert frozen.mandate == mandate


def test_baseline_weight_revision_is_bound_to_immutable_original():
    options, bundles = request()
    original = dict(schema="quantbt.apf_baseline.v1", baseline_id="private", revision="1", available_at_ns=0,
        scope_id="fund", capital_source_digest="a" * 64, constituents=[dict(run_key={
            k: getattr(options["runs"][0], k) for k in ("source_namespace", "producer_id", "run_id", "revision")},
            alpha_family_id="reference", allocated_capital=100.)])
    baseline = PortfolioBaseline.from_dict(original)
    frozen = registration(options, baseline=baseline, prior_result_identity="3" * 64, revision_reason="weight revision")
    changed = deepcopy(original)
    changed["constituents"][0]["allocated_capital"] = 200.
    options["baseline"] = PortfolioBaseline.from_dict(changed)
    review = run(dict(options, research_registration=frozen), bundles).to_dict()["analysis"]["research_registration"]
    assert review["status"] == "EXPLORATORY_POST_OUTCOME_REVISION"
    assert review["changed_components"] == ["baseline"]
    assert frozen.baseline.record.data == original


@pytest.mark.parametrize("updates,status", [
    (dict(outcomes_accessed_at_ns=None), "CHRONOLOGY_UNVERIFIED"),
    (dict(registered_at_ns=63 * DAY), "EXPLORATORY_POST_OUTCOME_REGISTRATION"),
    (dict(registered_at_ns=64 * DAY), "EXPLORATORY_POST_OUTCOME_REGISTRATION"),
])
def test_late_or_unknown_chronology_does_not_gain_confirmatory_status(updates, status):
    options, bundles = request()
    frozen = replace(registration(options), **updates)
    review = run(dict(options, research_registration=frozen), bundles).to_dict()["analysis"]["research_registration"]
    assert review["status"] == status
    assert "CALLER_DECLARED" in review["chronology_basis"]
    assert review["chronology_status"] == ("CHRONOLOGY_UNVERIFIED" if updates.get("outcomes_accessed_at_ns", 1) is None
                                            else "DECLARED_ACCESS_NOT_AUTHENTICATED")


def test_changed_choices_without_known_prior_result_do_not_invent_access_history():
    options, bundles = request()
    frozen = replace(registration(options), outcomes_accessed_at_ns=None)
    options["analysis_recipe"] = replace(options["analysis_recipe"], confidence=.9)
    result = run(dict(options, research_registration=frozen), bundles)
    review = result.to_dict()["analysis"]["research_registration"]
    assert review["status"] == "EXPLORATORY_CHANGED_CHOICES"
    assert review["chronology_status"] == "CHRONOLOGY_UNVERIFIED"
    assert review["registration"]["outcomes_accessed_at_ns"] is None
    public = result.to_dict(public=True)["analysis"]["research_registration"]
    assert public["status"] == "EXPLORATORY_CHANGED_CHOICES"
    assert public["chronology_status"] == "CHRONOLOGY_UNVERIFIED"
    assert "CHRONOLOGY_UNVERIFIED" in result.markdown()


def test_cache_binds_chronology_and_validates_before_cache_hit():
    options, bundles = request()
    service = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    frozen = registration(options)
    first = service.apf(**options, research_registration=frozen)
    assert service.apf(**options, research_registration=frozen).identity == first.identity
    assert service.work["analysis_runs"] == 1 and service.work["analysis_cache_hits"] == 1
    late = replace(frozen, registered_at_ns=63 * DAY)
    assert service.apf(**options, research_registration=late).identity != first.identity
    before = dict(service.work)
    with pytest.raises(TypeError, match="typed research registration"):
        service.apf(**options, research_registration={})
    with pytest.raises(EvidenceError, match="knowledge frontier"):
        service.apf(**options, research_registration=replace(frozen, reviewed_at_ns=65 * DAY))
    assert service.work == before


@pytest.mark.parametrize("updates,exception", [
    (dict(registered_at_ns=True), EvidenceError),
    (dict(reviewed_at_ns=-1), EvidenceError),
    (dict(outcomes_accessed_at_ns=65 * DAY), EvidenceError),
    (dict(prior_result_identity="bad", revision_reason="reason"), EvidenceError),
    (dict(prior_result_identity="4" * 64), EvidenceError),
    (dict(prior_result_identity="4" * 64, outcomes_accessed_at_ns=None, revision_reason="reason"), EvidenceError),
    (dict(recipe={}), TypeError), (dict(mandate={}), TypeError), (dict(baseline={}), TypeError),
])
def test_registration_rejects_bad_clocks_identity_and_non_typed_choices(updates, exception):
    options, _ = request()
    with pytest.raises(exception): replace(registration(options), **updates)


def test_registration_is_immutable_json_copy_pickle_and_safe_public_metadata():
    options, bundles = request()
    frozen = registration(options, prior_result_identity="5" * 64, revision_reason="PRIVATE-REASON")
    for copied in (deepcopy(frozen), pickle.loads(pickle.dumps(frozen)),
                   APFResearchRegistration.from_dict(json.loads(json.dumps(frozen.to_dict())))):
        assert copied.identity == frozen.identity
    with pytest.raises(FrozenInstanceError): frozen.registered_at_ns = 5
    result = run(dict(options, research_registration=frozen), bundles)
    private = result.to_dict()
    public = result.to_dict(public=True)
    assert "research_registration" in public["analysis"]
    assert public["analysis"]["research_registration"]["automatic_approval"] is False
    rendered = result.to_json(public=True)
    assert all(s not in rendered for s in ("PRIVATE-PROTOCOL", "PRIVATE-REASON", "5" * 64))
    private["analysis"]["research_registration"]["registration"]["recipe"]["confidence"] = .5
    assert frozen.recipe.confidence == .95


def test_registration_cannot_activate_research_on_return_only_route():
    options, bundles = request()
    frozen = registration(options)
    del options["analysis_recipe"]
    del options["candidate"]
    service = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    with pytest.raises(TypeError, match="requires an explicit analysis_recipe"):
        service.apf(**options, research_registration=frozen)
    assert service.work["normalizations"] == service.work["financial_replays"] == 0


def test_cli_reuses_same_typed_registration_and_classifier(tmp_path, capsys):
    from dataclasses import asdict
    from quantbt.diagnostics.apf.__main__ import main
    options, bundles = request()
    frozen = registration(options, prior_result_identity="6" * 64, revision_reason="declared revision")
    options["analysis_recipe"] = replace(options["analysis_recipe"], confidence=.90)
    source = tmp_path / "source"
    source.mkdir()
    for number, bundle in enumerate(bundles): export_evidence(bundle, source / str(number))
    configs = dict(plan=asdict(options["plan"]), recipe=asdict(options["analysis_recipe"]), registration=frozen.to_dict())
    paths = {}
    for name, value in configs.items():
        paths[name] = tmp_path / (name + ".json")
        paths[name].write_text(json.dumps(value))
    args = ["--root", str(source), "--plan", str(paths["plan"]), "--analysis-recipe", str(paths["recipe"]),
            "--candidate", json.dumps(asdict(options["candidate"])), "--research-registration", str(paths["registration"])]
    for key in options["runs"]: args += ["--run", json.dumps(asdict(key))]
    assert main(args) == 0
    payload = json.loads(capsys.readouterr().out)
    expected = run(dict(options, research_registration=frozen), bundles).to_dict()
    assert payload == expected
    assert payload["analysis"]["research_registration"]["status"] == "EXPLORATORY_POST_OUTCOME_REVISION"
