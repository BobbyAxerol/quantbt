"""Public development response controls with independent loss and ranking oracles."""

from copy import deepcopy
from hashlib import sha256
from itertools import product

import numpy as np
import pytest

from quantbt.diagnostics import AccessPolicy, ResearchDecisionReport, bind_regime_evidence_source
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record


A = "A_NO_CONTEXT"
B = "B_FULL_SOURCE_FEATURES"
C = "C_LABELS_ONLY"
D = "D_FEATURES_AND_LABELS"
ARMS = (A, B, C, D)


def response_inputs():
    slots = []
    for i, (x, y) in enumerate(list(product((-1, 1), repeat=2)) * 12):
        origin = (i + 1) * 10 + (20 if i >= 24 else 0)
        slots.append(dict(
            group_id=f"group-{i:02d}", role="train" if i < 24 else "development_evaluation",
            origin_ns=origin, cutoff_ns=origin - 1, start_ns=origin + 1, end_ns=origin + 9,
            maturity_ns=origin + 9, features_ready_ns=origin - 2, source_features={"x": x, "y": y},
            positive_outcome=0.02 * x * y, null_outcome=0.02 * (-1) ** (i // 4), anchor=0.0,
        ))
    return dict(slots=slots, fit_cutoff_ns=250, fit_ready_ns=251,
                full_source_features=["x", "y"], response_penalty=0.25, report_seed=7311906,
                min_train=16, min_evaluate=20, confidence=0.9, bootstrap_draws=256, block_size=4,
                scenarios={"PINNED_BASE_COST": 0.002, "HIGH_COST_STRESS": -0.003,
                           "UNOBSERVED_EXECUTION": None})


def report_inputs(fixture, outcome):
    slots = fixture["slots"]
    groups = [{key: slot[key] for key in ("group_id", "role", "origin_ns", "cutoff_ns", "start_ns", "end_ns")}
              for slot in slots]
    plan = dict(
        schema="quantbt.ri.response_study_plan.v1", family_id="registered-interaction-development-v1",
        economics_id="synthetic-matched-additive-target-v1", unit="decimal_return",
        feature_ids=fixture["full_source_features"],
        representation=dict(transform="SIGNED_PAIR_PRODUCT_V1", axes=["x", "y"], labels=["joint_sign"]),
        fit_cutoff_ns=fixture["fit_cutoff_ns"], fit_ready_ns=fixture["fit_ready_ns"], horizon_ns=8,
        min_train=fixture["min_train"], min_evaluate=fixture["min_evaluate"],
        ridge_penalty=fixture["response_penalty"], seed=fixture["report_seed"], draws=fixture["bootstrap_draws"],
        block_size=fixture["block_size"], confidence=fixture["confidence"], groups=groups,
        scenarios=list(fixture["scenarios"]),
    )
    rows = [dict(group_id=slot["group_id"], features=slot["source_features"],
                 feature_ready_ns=slot["features_ready_ns"], target="OBSERVED", candidate_return=slot[outcome],
                 anchor_return=slot["anchor"], label_ready_ns=slot["maturity_ns"]) for slot in slots]
    scenarios = {
        name: dict(ready_ns=groups[-1]["end_ns"] + 1,
                   by_group={group["group_id"]: value for group in groups
                             if group["role"] == "development_evaluation"}) if value is not None else None
        for name, value in fixture["scenarios"].items()
    }
    return plan, rows, scenarios


def request(tmp_path, plan, rows, scenarios, *, asof=None, witness_shift=0):
    tmp_path.mkdir(parents=True, exist_ok=True)
    groups = plan["groups"]
    plan_record = Record.of(plan)
    archive_record = Record.of(dict(schema="quantbt.ri.response_study_labels.v1", plan_id=plan_record.identity,
                                    rows=rows, scenario_deltas=scenarios))
    seal = groups[-1]["end_ns"] + 30
    sources = []
    for name, record, start, end, ready in (
        ("plan", plan_record, 0, 1, 1),
        ("archive", archive_record, groups[0]["origin_ns"] + witness_shift, groups[-1]["end_ns"], seal),
    ):
        content = record.payload.encode()
        path = tmp_path / f"{name}.json"
        path.write_bytes(content)
        witness = bind_regime_evidence_source(record.identity, role="synthetic", start_ns=start, end_ns=end,
                                              ready_ns=ready)
        sources.append(Source(name, str(path), record.identity, len(content), witness))
    access = AccessPolicy("development-response-review", ("synthetic",),
                          tuple(item.witness.manifest_id for item in sources), seal + 10, "diagnostic")
    catalog = EvidenceCatalog(sources, access)
    return dict(catalog=catalog, plan_ref=catalog.ref("plan"), evidence_ref=catalog.ref("archive"),
                access=access, asof_ns=seal if asof is None else asof)


def read_report(tmp_path, plan, rows, scenarios, **kwargs):
    return ResearchDecisionReport.compare_regime_representations(
        **request(tmp_path, plan, rows, scenarios, **kwargs),
    )


def assert_positive(report):
    assert tuple(report["arm_order"]) == ARMS
    train = [row["group_id"] for row in report["training"] if row["admitted"]]
    assert len(train) == 24
    assert all(model["ids"] == train for model in report["models"].values())
    assert len(report["evaluation"]) == 24
    assert all(row["paired"] for row in report["evaluation"])
    assert all(set(row["predictions"]) == set(ARMS) for row in report["evaluation"])

    score = report["comparison"]
    assert score["paired_groups"] == 24
    assert score["ranking"]["comparable_pairs"] == 144
    assert score["ranking"]["concordance"] == {A: 0.5, B: 0.5, C: 1., D: 1.}
    residual = 0.02 - (24 * 0.02) / (24 + 0.25)
    assert score["mean_squared_error"] == pytest.approx({A: 0.0004, B: 0.0004, C: residual**2, D: residual**2})
    intervals = score["uncertainty"]
    assert intervals["status"] == "CONDITIONAL_FIXED_FIT"
    assert intervals["whole_blocks"] == 6
    assert intervals["intervals"]["labels_minus_full_source"][1] < 0
    assert report["financial_executions"] == report["holdout_looks"] == 0


def assert_null(report):
    score = report["comparison"]
    assert score["ranking"]["concordance"] == {arm: 0.5 for arm in ARMS}
    assert score["mean_squared_error"] == pytest.approx({arm: 0.0004 for arm in ARMS})
    assert score["loss_differences"] == {key: 0.0 for key in score["loss_differences"]}


def test_four_arms_positive_control_and_scenario_sign_reversal(tmp_path):
    report = read_report(tmp_path, *report_inputs(response_inputs(), "positive_outcome")).data
    assert_positive(report)
    sensitivity = report["model_sensitivity"]
    assert sensitivity["model_range"] == [-0.003, 0.002]
    assert sensitivity["uncertainty_kind"] == "SCENARIO_SENSITIVITY"
    assert sensitivity["coverage"] == 2 and sensitivity["declared"] == 3
    assert sensitivity["scenarios"]["UNOBSERVED_EXECUTION"]["status"] == "UNAVAILABLE"


def test_response_bootstrap_gathers_every_draw_in_bounded_batches(tmp_path, monkeypatch):
    plan, rows, scenarios = report_inputs(response_inputs(), "positive_outcome")
    plan.update(draws=40_000, block_size=5)
    gathered_bytes = []
    original_stack = np.column_stack

    class TracedContrasts(np.ndarray):
        def __getitem__(self, key):
            result = super().__getitem__(key)
            if isinstance(key, np.ndarray) and result.ndim == 3:
                gathered_bytes.append(result.nbytes)
            return result

    def traced_stack(values):
        return original_stack(values).view(TracedContrasts)

    monkeypatch.setattr(np, "column_stack", traced_stack)
    comparison = read_report(tmp_path, plan, rows, scenarios).data["comparison"]
    assert comparison["uncertainty"]["status"] == "CONDITIONAL_FIXED_FIT"
    assert comparison["uncertainty"]["draws"] == 40_000
    assert sum(gathered_bytes) == 40_000 * 24 * 3 * 8
    assert max(gathered_bytes) <= 2 * 1024**2


def test_no_gain_on_block_shift_null_and_presentation_aliases(tmp_path):
    inputs = response_inputs()
    assert_null(read_report(tmp_path / "null", *report_inputs(inputs, "null_outcome")).data)
    plan, rows, scenarios = report_inputs(inputs, "positive_outcome")
    original = read_report(tmp_path / "original", plan, rows, scenarios).data
    for aliases in (["renamed_joint_sign"], ["joint_sign", "duplicate_name_same_coordinate"]):
        changed = deepcopy(plan)
        changed["representation"]["labels"] = aliases
        report = read_report(tmp_path / "-".join(aliases), changed, rows, scenarios).data
        assert report["representation"]["aliases"] == aliases
        assert report["representation"]["semantic_id"] == original["representation"]["semantic_id"]
        assert report["representation"]["information_scope"] == "SAME_SUPPLIED_SOURCE_INFORMATION"
        for key in ("models", "evaluation", "comparison", "model_sensitivity"):
            assert report[key] == original[key]


def test_future_targets_features_and_failure_rows_preserve_known_prefix(tmp_path):
    plan, rows, scenarios = report_inputs(response_inputs(), "positive_outcome")
    rows[23]["label_ready_ns"] = 252
    rows[26].update(target="FAILED", candidate_return=None)
    rows[27].update(target="NOT_SUPPLIED", candidate_return=None, label_ready_ns=None)
    rows[28]["feature_ready_ns"] = plan["groups"][28]["origin_ns"] + 1
    prefix = read_report(tmp_path / "prefix", plan, rows, scenarios, asof=316).data
    mutated = deepcopy(rows)
    mutated[23]["candidate_return"] = 7.
    mutated[27].update(target="OBSERVED", candidate_return=.025, label_ready_ns=320)
    for row in mutated[29:]:
        row.update(features={"not_known": 99.}, candidate_return=17.)
    changed = read_report(tmp_path / "mutated", plan, mutated, scenarios, asof=316).data
    for key in ("training", "models", "evaluation", "comparison", "model_sensitivity"):
        assert prefix[key] == changed[key]
    assert prefix["training"][-1] == dict(group_id="group-23", admitted=False, reason="IMMATURE_TARGET")
    assert prefix["evaluation"][2]["target_reason"] == "FAILED_TARGET"
    assert prefix["evaluation"][3]["target_reason"] == "IMMATURE_TARGET"
    assert prefix["evaluation"][4]["feature_reason"] == "FEATURES_UNAVAILABLE_AT_ORIGIN"
    assert prefix["evaluation"][4]["target_reason"] == "IMMATURE_TARGET"
    assert prefix["evaluation"][5]["target_reason"] == "ORIGIN_PENDING_AT_CUTOFF"
    assert prefix["evaluation"][5]["predictions"] == {}
    assert prefix["comparison"]["uncertainty"]["status"] == "INSUFFICIENT"
    assert prefix["model_sensitivity"]["coverage"] == 0
    sealed = read_report(tmp_path / "sealed", plan, rows, scenarios).data
    assert sealed["evaluation"][3]["target_reason"] == "TARGET_NOT_SUPPLIED"


def test_fail_closed_on_role_source_clock_and_budget(tmp_path):
    plan, rows, scenarios = report_inputs(response_inputs(), "positive_outcome")
    inputs = request(tmp_path / "tight-budget", plan, rows, scenarios)
    outside_policy = AccessPolicy("role-control", ("holdout",), ("unused-fixture-id",), 600, "independent_validation")
    with pytest.raises(PermissionError, match="development policy"):
        ResearchDecisionReport.compare_regime_representations(**(inputs | {"access": outside_policy}))
    with pytest.raises(PermissionError, match="model readiness"):
        read_report(tmp_path / "early", plan, rows, scenarios, asof=250)
    with pytest.raises(ValueError, match="exact registered origin"):
        read_report(tmp_path / "wrong-clock", plan, rows, scenarios, witness_shift=-1)
    with pytest.raises(ValueError, match="bounded registered origin groups"):
        ResearchDecisionReport.compare_regime_representations(**inputs, max_groups=47)
    with pytest.raises(ValueError, match="input budget"):
        ResearchDecisionReport.compare_regime_representations(**inputs, max_report_bytes=8)
    plan["draws"] = 1_000_000
    with pytest.raises(ValueError, match="work budget"):
        read_report(tmp_path / "work-budget", plan, rows, scenarios)


def test_catalog_limits_stop_before_read_and_keep_canonical_snapshots(tmp_path, monkeypatch):
    from quantbt.mode5.dossier import evidence

    sources = []
    for name, raw in (("plan", b'{"z":[2,1],"a":1}'), ("outcomes", b'{"y":2,"b":3}')):
        path = tmp_path / (name + ".json")
        path.write_bytes(raw)
        digest = sha256(raw).hexdigest()
        witness = bind_regime_evidence_source(digest,role="synthetic",start_ns=0,end_ns=1,ready_ns=1)
        sources.append(Source(name,str(path),digest,len(raw),witness))
    access = AccessPolicy("catalog-budget",("synthetic",),tuple(s.witness.manifest_id for s in sources),2,"diagnostic")

    def unexpected_read(*args, **kwargs):
        pytest.fail("catalog budget must reject before reading any source bytes")

    maximum = max(source.bytes for source in sources)
    total = sum(source.bytes for source in sources)
    with monkeypatch.context() as patch:
        patch.setattr(evidence,"_source_bytes",unexpected_read)
        with pytest.raises(evidence.EvidenceCatalogLimit, match="source byte cap"):
            EvidenceCatalog(sources,access,max_source_bytes=maximum-1)
        with pytest.raises(evidence.EvidenceCatalogLimit, match="aggregate byte cap"):
            EvidenceCatalog(sources,access,max_source_bytes=maximum,max_total_bytes=total-1)
    catalog = EvidenceCatalog(sources,access,max_source_bytes=maximum,max_total_bytes=total)
    data = catalog.require_ref(catalog.ref("plan"))
    assert list(data) == ["a","z"]
    data["z"].append(99)
    assert catalog.read("plan","/z") == [2,1]
    assert catalog.manifest.data["sources"][0]["sha256"] == sources[0].sha256
    with (tmp_path/"plan.json").open("ab") as stream:
        stream.write(b" ")
    with pytest.raises(ValueError,match="source changed since the verified snapshot"):
        catalog.verify_current()
