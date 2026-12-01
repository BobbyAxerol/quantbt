"""Independent scientific and sparse-calendar controls for the registered local RI scope."""

from copy import deepcopy
from dataclasses import replace
from itertools import product
from random import Random

import pytest

from quantbt.diagnostics import EvidenceBudget, InMemoryEvidenceSource, QuantBTDiagnostics
from tests.apf_q12113.fixtures import bundle, manifest, plan
from tests.diagnostics.test_quick_preflight import HOUR, inputs, state
from tests.diagnostics.test_regime_geometry_robustness import geometry, resolved, view
from tests.diagnostics.test_regime_response_study import A, B, C, D, read_report, report_inputs, response_inputs


def test_origin_similarity_uses_features_and_separates_injected_response_error(tmp_path):
    study, rows, scenarios = report_inputs(response_inputs(), "positive_outcome")
    study.update(schema="quantbt.ri.response_study_plan.v2",
                 origin_similarity=dict(bandwidth=1.0, minimum_neighbors=4))
    rows[24]["features"] = {"x": -.75, "y": -1.}
    args = study, rows, scenarios
    before = read_report(tmp_path / "original", *args).data
    assert before["schema"] == "quantbt.ri.response_study_report.v2"
    assert before["origin_similarity"]["feature_ids"] == ["x", "y"]
    baseline = before["evaluation"][0]["origin_similarity"]
    expected = [{"group_id": f"group-{i:02d}", "weight": .75} for i in range(0, 24, 4)]
    assert baseline["neighbors"] == expected
    assert baseline["prediction"] == pytest.approx(.02)
    assert baseline["residual"] == pytest.approx(0.)
    assert before["evaluation"][0]["paired"]

    after = deepcopy(rows)
    after[24]["candidate_return"] += .07
    target_error = read_report(tmp_path / "error", study, after, scenarios).data
    observed = target_error["evaluation"][0]["origin_similarity"]
    assert target_error["models"] == before["models"]
    assert observed | {"residual": baseline["residual"]} == baseline
    assert observed["residual"] == pytest.approx(.07)

    after[24]["features"] = {"x": -.75, "y": 1.}
    known_change = read_report(tmp_path / "known", study, after, scenarios).data["evaluation"][0]["origin_similarity"]
    assert known_change["neighbors"] == [{"group_id": f"group-{i:02d}", "weight": .75} for i in range(1, 24, 4)]
    assert known_change["prediction"] == pytest.approx(-.02)
    assert known_change["residual"] == pytest.approx(.11)

    after[24]["feature_ready_ns"] = study["groups"][24]["origin_ns"] + 1
    late = read_report(tmp_path / "late", study, after, scenarios).data["evaluation"][0]["origin_similarity"]
    assert late == dict(status="UNAVAILABLE", reason="FEATURES_UNAVAILABLE_AT_ORIGIN",
                        neighbors=[], prediction=None, residual=None)
    immature = read_report(tmp_path / "immature", *args, asof=study["groups"][24]["origin_ns"]).data
    immature = immature["evaluation"][0]["origin_similarity"]
    assert immature == baseline | {"residual": None}


def test_origin_similarity_support_budget_and_version_validation(tmp_path):
    study, rows, scenarios = report_inputs(response_inputs(), "positive_outcome")
    invalid_recipe = study | {"origin_similarity": dict(bandwidth=1., minimum_neighbors=7)}
    with pytest.raises(ValueError, match="unexpected response plan"):
        read_report(tmp_path / "legacy", invalid_recipe, rows, scenarios)
    strict = invalid_recipe | {"schema": "quantbt.ri.response_study_plan.v2"}
    reduced = read_report(tmp_path / "support", strict, rows, scenarios).data["evaluation"][0]["origin_similarity"]
    assert len(reduced["neighbors"]) == 6
    assert reduced["reason"] == "INSUFFICIENT_ORIGIN_NEIGHBORS"
    assert reduced["prediction"] is reduced["residual"] is None
    with pytest.raises(ValueError, match="finite origin similarity bandwidth"):
        read_report(tmp_path / "invalid", strict | {
            "origin_similarity": dict(bandwidth=0., minimum_neighbors=1),
        }, rows, scenarios)


def dense_similarity_inputs(size):
    fixture = response_inputs()
    slots = []
    for i in range(size*2):
        origin = (i+1)*10 + (20 if i>=size else 0)
        x, y = (-1.,1.)[i%2], (-1.,1.)[(i//2)%2]
        slots.append(dict(
            group_id=f"sealed-market-origin-{i:04d}",role="train" if i<size else "development_evaluation",
            origin_ns=origin,cutoff_ns=origin-1,start_ns=origin+1,end_ns=origin+9,maturity_ns=origin+9,
            features_ready_ns=origin-2,source_features={"x":x,"y":y},positive_outcome=.02*x*y,anchor=0.,
        ))
    fixture.update(slots=slots,fit_cutoff_ns=size*10+10,fit_ready_ns=size*10+11)
    study, rows, scenarios = report_inputs(fixture,"positive_outcome")
    study.update(schema="quantbt.ri.response_study_plan.v2",
                 origin_similarity=dict(bandwidth=100.,minimum_neighbors=4))
    return study,rows,scenarios


def test_dense_similarity_refuses_before_reducing_partial_output(tmp_path, monkeypatch):
    from quantbt.diagnostics.apf.errors import ResourceLimit
    from quantbt.diagnostics.decisions import response_study
    from tests.diagnostics.test_regime_response_study import request

    study, rows, scenarios = dense_similarity_inputs(64)
    options = request(tmp_path/"dense",study,rows,scenarios)
    complete = response_study.compare_regime_representations(**options).data
    assert sum(len(row["origin_similarity"]["neighbors"]) for row in complete["evaluation"]) == 64**2
    assert all(row["origin_similarity"]["neighbors"][0]["group_id"] == "sealed-market-origin-0000"
               for row in complete["evaluation"])
    cap = 64*1024
    assert max(row["bytes"] for row in options["catalog"].manifest.data["sources"]) < cap

    def unexpected_reduce(*args, **kwargs):
        pytest.fail("neighbor cap must fail before reducing an oversized report")

    monkeypatch.setattr(response_study,"_comparisons",unexpected_reduce)
    with pytest.raises(ResourceLimit, match="output budget exceeded in retained neighbors"):
        response_study.compare_regime_representations(**options,max_report_bytes=cap)


def test_predictable_state_main_effect_has_zero_candidate_switching_value(tmp_path):
    schema = geometry()
    points = (resolved(schema), resolved(schema, .1))
    matrix = {"up": (.10, .05), "down": (-.10, -.15)}
    result = view(schema, points, matrix)
    assert result["dispersion"]["state"] == pytest.approx(.01)
    assert result["dispersion"]["interaction"] == pytest.approx(0., abs=1e-15)
    assert result["pairs"][0]["reversed_pairs"] == 0
    assert result["gap"]["value"] == 0.
    assert result["gap"]["claim"] == "HINDSIGHT_COMMON_BANK"

    study, rows, scenarios = report_inputs(response_inputs(), "positive_outcome")
    for row in rows:
        state_name = "up" if row["features"]["x"] > 0 else "down"
        row["candidate_return"], row["anchor_return"] = matrix[state_name]
    evaluated = read_report(tmp_path, study, rows, scenarios).data
    assert len(evaluated["evaluation"]) == 24
    for row in evaluated["evaluation"]:
        assert row["target"] == pytest.approx(.05)
        assert all(delta == pytest.approx(.05) for delta in row["predictions"].values())
    assert evaluated["verdict"] == "DEVELOPMENT_CONTROL_ONLY"


@pytest.mark.parametrize("seed", (1108, 7421, 9179))
def test_hindsight_rank_reversal_has_no_seeded_origin_context_signal(tmp_path, seed):
    schema = geometry()
    points = (resolved(schema), resolved(schema, .1))
    matrix = {"up": (.10, .05), "down": (-.15, -.10)}
    retrospective = view(schema, points, matrix)
    assert retrospective["pairs"][0]["fraction"] == 1.
    assert retrospective["gap"]["value"] == pytest.approx(.025)

    study, rows, scenarios = report_inputs(response_inputs(), "null_outcome")
    # Both realized states have exactly the same feature support in each stage.
    # Independent seeded permutations move the rows without changing the null.
    rng = Random(seed)
    for offset in (0, 24):
        cells = list(product((-1, 1), (-1, 1), ("up", "down"))) * 3
        rng.shuffle(cells)
        for row, (x, y, realized) in zip(rows[offset:offset+24], cells, strict=True):
            row["features"] = dict(x=x, y=y)
            row["candidate_return"], row["anchor_return"] = matrix[realized]
    score = read_report(tmp_path, study, rows, scenarios).data["comparison"]
    assert score["paired_groups"] == 24
    assert score["ranking"]["concordance"] == pytest.approx({A: .5, B: .5, C: .5, D: .5})
    assert score["mean_squared_error"] == pytest.approx({A: .0025, B: .0025, C: .0025, D: .0025})


def test_response_first_predicts_relative_outcome_without_future_state(tmp_path):
    study, rows, scenarios = report_inputs(response_inputs(), "positive_outcome")
    # Day-level return shocks are matched within each origin. The relative
    # outcome depends on the known x coordinate. No future state is supplied.
    for index, row in enumerate(rows):
        common_shock = .01 * (-1)**(index // 4)
        row["anchor_return"] = common_shock
        row["candidate_return"] = common_shock + .03 * row["features"]["x"]
    result = read_report(tmp_path, study, rows, scenarios).data
    predictions = result["evaluation"]
    expected_shrunk = 24 * .03 / (24 + .25)
    for row, source in zip(predictions, rows[24:], strict=True):
        assert row["predictions"][B] == pytest.approx(expected_shrunk * source["features"]["x"])
        assert row["target"] == pytest.approx(.03 * source["features"]["x"])
    assert result["comparison"]["ranking"]["concordance"][B] == 1.
    assert result["comparison"]["mean_squared_error"][A] == pytest.approx(.0009)
    assert result["comparison"]["mean_squared_error"][B] == pytest.approx((.03 - expected_shrunk)**2)
    assert result["financial_executions"] == result["holdout_looks"] == 0


def test_sparse_three_year_quick_context_and_warm_rights_invalidation():
    week = 7 * 24
    intervals = 156
    end = intervals * week
    times = tuple(i * week * HOUR for i in range(intervals + 1))
    base = manifest(end=end*HOUR, evidence_role="IS")
    values = [100. + i for i in range(intervals + 1)]
    original = bundle(values, times=times, meta=base)
    revised_manifest = deepcopy(base)
    revised_manifest["key"]["revision"] = "2"
    revised_manifest["source_revisions"][0]["revision"] = "2"
    revised = bundle([*values[:-1], values[-1]+10], times=times, meta=revised_manifest)
    first = state(-week,0,label="A",revision="model-v1",expires=2*week)
    second = state(52*week,53*week,label="B",revision="model-v1",expires=54*week)
    late = state(120*week,121*week,label="C",revision="model-v1",delay=HOUR,expires=123*week)
    states = (first,second,late)
    budget = EvidenceBudget(cache_bytes=1024**2)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((original,revised)), budget=budget)
    request = plan(asof_ns=end*HOUR, frequency_ns=week*HOUR, allowed_roles=("IS",))

    def read(evidence, tape):
        return inputs(evidence,tape,apf=request,outputs=("STATE_NET_PNL", "STATE_PERIOD_RETURNS"))

    initial = read(original, states)
    observed = service.analyze_quick(**initial).data
    original_periods = observed["qualification"]["binding"]["periods"]
    expected = {0:"A", 1:"A", 53:"B", 122:"C"}
    assert [p["label"] for p in original_periods] == [expected.get(i,"UNKNOWN") for i in range(intervals)]
    assert observed["state_net_pnl"]["account"]["net_pnl"] == 156.
    assert service.analyze_quick(**initial).data == observed
    assert service.work["normalizations"] == service.work["cache_hits"] == 1

    model = read(original,(first,replace(second,label="NEW",revision="model-v2"),late))
    fresh = service.analyze_quick(**model).data
    assert fresh["qualification"]["binding"]["periods"][53]["label"] == "NEW"
    assert fresh["canonical"]["panel_id"] == observed["canonical"]["panel_id"]
    assert service.work["normalizations"] == 1 and service.work["cache_hits"] == 2
    with pytest.raises(PermissionError):
        service.analyze_quick(**(model | {"access": initial["access"]}))
    denied = replace(model["access"], roles=("development",))
    with pytest.raises(PermissionError):
        service.analyze_quick(**(model | {"access": denied}))

    source = service.analyze_quick(**read(revised,states)).data
    assert source["canonical"]["panel_id"] != observed["canonical"]["panel_id"]
    assert source["state_net_pnl"]["account"]["net_pnl"] == 166.
    assert service.work["normalizations"] == 2 and service.work["financial_replays"] == 0
    assert service.retained_cache_bytes <= budget.cache_bytes
