"""Independent score and cutoff oracles for the public forecast reader."""

from dataclasses import replace
from math import log

import pytest

from quantbt.diagnostics import (
    AccessPolicy, ResearchDecisionReport, bind_regime_evidence_source, regime_provider_capabilities,
)
from quantbt.diagnostics.apf.errors import EvidenceError, ResourceLimit
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record


def _inputs():
    times = (10, 20, 30, 40)
    ids = ("one", "two", "three", "four")
    plan = dict(
        schema="quantbt.ri.regime_forecast_plan.v1", scope="registered-development", axis="observable-market",
        classes=["down", "up"], horizon_ns=5, log_floor=0.01, min_paired=2,
        model=dict(identity="fixed-past-model-v1", fit_cutoff_ns=2, ready_ns=3,
                   emission_kind="RETAINED_POINT_IN_TIME"),
        target=dict(identity="independent-observation-v1", kind="OBSERVABLE_OUTCOME"),
        origins=[dict(id=key, decision=[time, 2], target_end_ns=time + 5) for key, time in zip(ids, times)],
    )
    forecasts = [dict(id=key, probabilities=probabilities, issued=[time, issue],
                      features_ready=[time, 0], state=state, state_ready=[time, 0])
                 for key, time, probabilities, state, issue in zip(
                     ids, times, ([.2, .8], [.75, .25], [0, 1], [.9, .1]), ("down", "down", "up", "down"),
                     (1, 1, 1, 3),
                 )]
    targets = [dict(id=key, **{"class": label}, available_ns=time + 6)
               for key, time, label in zip(ids, times, ("up", "down", "down", "up"))]
    return plan, forecasts, targets


def _request(tmp_path, plan, forecasts, targets, *, asof=60, target_basis=None, role="synthetic"):
    tmp_path.mkdir()
    plan_record = Record.of(plan)
    records = (
        ("plan", plan_record, 0, 1, 1, "synthetic"),
        ("forecasts", Record.of(dict(schema="quantbt.ri.forecast_rows.v1", plan_id=plan_record.identity,
                                    basis=plan["model"]["identity"], rows=forecasts)), 10, 40, 50, "synthetic"),
        ("targets", Record.of(dict(schema="quantbt.ri.forecast_targets.v1", plan_id=plan_record.identity,
                                  basis=target_basis or plan["target"]["identity"], rows=targets)), 15, 45, 55, role),
    )
    sources = []
    for name, record, start, end, ready, record_role in records:
        path = tmp_path / f"{name}.json"
        content = record.payload.encode()
        path.write_bytes(content)
        witness = bind_regime_evidence_source(record.identity, role=record_role, start_ns=start,
                                              end_ns=end, ready_ns=ready)
        sources.append(Source(name, str(path), record.identity, len(content), witness))
    access = AccessPolicy("retained-forecast-review", tuple(sorted({role, "synthetic"})),
                          tuple(source.witness.manifest_id for source in sources), 60, "diagnostic")
    catalog = EvidenceCatalog(sources, access)
    return dict(catalog=catalog, plan_ref=catalog.ref("plan"), forecast_ref=catalog.ref("forecasts"),
                target_ref=catalog.ref("targets"), access=access, asof_ns=asof)


def _review(tmp_path, *inputs, **kwargs):
    return ResearchDecisionReport.review_regime_forecast(**_request(tmp_path, *inputs, **kwargs)).data


def test_scores_use_identical_matured_roster_and_registered_class_order(tmp_path):
    report = _review(tmp_path / "scores", *_inputs())
    first, second, third, late = report["rows"]
    assert report["registered"] == 4
    assert report["holdout_looks"] == report["financial_executions"] == 0
    assert [row["loss"]["forecast"]["brier"] for row in (first, second, third)] == pytest.approx([.08, .125, 2.])
    assert late["forecast_status"] == "FORECAST_UNAVAILABLE_AT_ORIGIN"
    assert late["loss"] is None and late["target_status"] == "OBSERVED"
    comparison = report["comparison"]
    assert comparison["paired"] == 3
    assert comparison["scores"]["forecast"] == pytest.approx(
        dict(brier=.735, log_loss=-(log(.8) + log(.75) + log(.01))/3, log_clipped=1),
    )
    assert comparison["scores"]["persistence"] == pytest.approx(
        dict(brier=4/3, log_loss=-2*log(.01)/3, log_clipped=2),
    )
    assert comparison["reliability"]["forecast"]["up"][3] == pytest.approx(
        dict(lower=.75, upper=1., count=2, mean_probability=.9, observed_frequency=.5),
    )


def test_future_revision_cannot_change_the_semantic_prefix(tmp_path):
    plan, forecasts, targets = _inputs()
    original = _review(tmp_path / "original", plan, forecasts, targets, asof=22)
    targets[1].update({"class": None, "available_ns": None})
    targets[2]["class"] = "up"
    forecasts[2]["probabilities"] = [.4, .6]
    revised = _review(tmp_path / "revised", plan, forecasts, targets, asof=22)
    assert original["target_source"] != revised["target_source"]
    assert original["forecast_source"] != revised["forecast_source"]
    assert original["rows"] == revised["rows"]
    assert original["comparison"] == revised["comparison"] == dict(
        status="INSUFFICIENT_PAIRED_SUPPORT", paired=1, scores=None, reliability=None,
    )
    assert revised["rows"][1]["target_status"] == "TARGET_IMMATURE"
    assert revised["rows"][2]["target_status"] == "ORIGIN_PENDING"
    sealed = _review(tmp_path / "sealed", plan, forecasts, targets)
    assert sealed["rows"][1]["target_status"] == "TARGET_MISSING"


def test_reliability_keeps_each_class_and_exact_bin_edges(tmp_path):
    plan, forecasts, targets = _inputs()
    for row, up in zip(forecasts, (.25, .5, .75, 1.0), strict=True):
        row["probabilities"] = [1.0 - up, up]
        row["issued"][1] = 1
    comparison = _review(tmp_path / "edges", plan, forecasts, targets)["comparison"]
    assert comparison["paired"] == 4

    def bins(arm, label):
        cells = comparison["reliability"][arm][label]
        assert [(cell["lower"], cell["upper"]) for cell in cells] == [
            (0.0, .25), (.25, .5), (.5, .75), (.75, 1.0),
        ]
        return [(cell["count"], cell["mean_probability"], cell["observed_frequency"]) for cell in cells]

    empty = (0, None, None)
    assert bins("forecast", "down") == [(1, 0.0, 0.0), (1, .25, 1.0), (1, .5, 1.0), (1, .75, 0.0)]
    assert bins("forecast", "up") == [empty, (1, .25, 1.0), (1, .5, 0.0), (2, .875, .5)]
    assert bins("persistence", "down") == [(1, 0.0, 1.0), empty, empty, (3, 1.0, 1 / 3)]
    assert bins("persistence", "up") == [(3, 0.0, 2 / 3), empty, empty, (1, 1.0, 0.0)]


def test_fallback_for_unknown_state_and_no_eligible_issue(tmp_path):
    plan, forecasts, targets = _inputs()
    without_issue = _review(tmp_path / "late", plan, forecasts, targets)
    forecasts[3].update(probabilities=None, issued=None, features_ready=None)
    absent = _review(tmp_path / "absent", plan, forecasts, targets)
    assert absent["rows"] == without_issue["rows"]
    forecasts[0]["state"] = "UNKNOWN"
    unknown = _review(tmp_path / "unknown", plan, forecasts, targets)
    first = unknown["rows"][0]
    assert first["forecast_status"] == "AVAILABLE"
    assert first["persistence_status"] == "STATE_UNAVAILABLE_AT_ORIGIN"
    assert first["loss"] is None and unknown["comparison"]["paired"] == 2


@pytest.mark.parametrize(("change", "match"), (
    ("future_fit", "fixed past fit"),
    ("smoothing", "unsupported forecast emission"),
    ("self_label", "latent self-labels"),
    ("too_early", "cannot mature before"),
    ("unbound_target", "exact plan and authority"),
    ("unnormalized", "must sum to one"),
))
def test_refuses_unqualified_forecast_contracts(tmp_path, change, match):
    plan, forecasts, targets = _inputs()
    options = {}
    if change == "future_fit":
        plan["model"].update(fit_cutoff_ns=11, ready_ns=12)
    if change == "smoothing":
        plan["model"]["emission_kind"] = "FULL_SAMPLE_SMOOTHED"
    if change == "self_label":
        plan["target"]["kind"] = "LATENT_SELF_LABEL"
    if change == "too_early":
        targets[0]["available_ns"] = 14
    if change == "unbound_target":
        options["target_basis"] = plan["model"]["identity"]
    if change == "unnormalized":
        forecasts[0]["probabilities"] = [.2, .9]
    with pytest.raises(EvidenceError, match=match):
        _review(tmp_path / "bad", plan, forecasts, targets, **options)


def test_current_grant_cutoff_and_budgets(tmp_path):
    request = _request(tmp_path / "good", *_inputs())
    review = ResearchDecisionReport.review_regime_forecast
    access = request["access"]
    with pytest.raises(PermissionError):
        review(**(request | {"access": replace(access, manifests=access.manifests[:-1])}))
    with pytest.raises(PermissionError, match="exceeds the current grant"):
        review(**(request | {"asof_ns": 61}))
    with pytest.raises(ResourceLimit, match="catalog byte budget"):
        review(**request, max_bytes=64)
    with pytest.raises(ResourceLimit, match="origin row budget"):
        review(**request, max_origins=3)
    with pytest.raises(PermissionError, match="same-role"):
        _review(tmp_path / "mixed", *_inputs(), role="diagnostic_development")


def test_named_capabilities_identify_exact_scopes():
    capabilities = regime_provider_capabilities().data
    assert capabilities["hmm_filter"] == dict(status="DISABLED_ADAPTER", decision_emissions=False)
    assert capabilities["stateful_incremental"]["contract"] == "RegimeConfirmationSession"
    assert capabilities["immutable_tape"]["contract"] == "RegimeAxisTapeV1"
    assert capabilities["observable_forecast"]["status"] == "DEVELOPMENT_REVIEW_ONLY"
