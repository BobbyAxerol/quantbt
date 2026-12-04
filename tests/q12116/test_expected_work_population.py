"""Caller-declared logical census, not execution or whole-study qualification."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import pickle

import pytest

from quantbt.optimization.source_work_plan import WorkPlanSnapshotV1
from quantbt.optimization.work_capture import CapturedSpan
from quantbt.optimization.work_lineage import LogicalTask
from quantbt.optimization.work_population import (
    ExpectedWorkTaskV1, WorkPopulationManifestV1, reconcile_work_population,
)

REV, REG, REQUEST = "a" * 64, "b" * 64, "c" * 64
ROLES = ("candidate_is", "counterfactual_forward", "history_label",
         "observer_forward", "deployment", "selected_replay")
# Registration is authored before observations; the class cannot attest independence.
EXPECTED = ExpectedWorkTaskV1("root", "candidate_is", (("slot", 0),))
DECLARED = WorkPopulationManifestV1("census", REV, REG, (EXPECTED,))


def actual(task_id=1, **changes):
    fields = dict(role="candidate_is", labels=(("slot", 0),),
                  generation_ids=(), outcome="COMPLETE")
    fields.update(changes)
    return LogicalTask(id=task_id, **fields)


def plan(*tasks, **changes):
    fields = dict(run_id="census", producer_revision=REV, logical_tasks=tasks,
                  source_spans=(CapturedSpan(1, None, "strategy_evaluation",
                                            "authored.generation", (), outcome="COMPLETE"),),
                  capture_closed=True)
    fields.update(changes)
    return WorkPlanSnapshotV1(**fields)


def reuse_manifest(disposition):
    reused = ExpectedWorkTaskV1("reuse", "selected_replay", (("replay", 1),),
                               disposition, "root")
    return replace(DECLARED, tasks=(EXPECTED, reused))


def reused(disposition, **changes):
    return replace(actual(2, role="selected_replay", labels=(("replay", 1),),
                          disposition=disposition, outcome="REUSED", source_task_id=1), **changes)


@pytest.mark.parametrize("role", ROLES)
def test_all_roles_match_only_declared_projection(role):
    manifest = replace(DECLARED, tasks=(replace(EXPECTED, role=role),))
    snapshot = plan(actual(role=role, labels=(("route", "opaque"), ("slot", 0))))
    data = reconcile_work_population(manifest, snapshot).metadata()
    assert data["matches"] == [{"expected_key": "root", "task_id": 1}]
    assert data["population_complete"] is True and data["all_physical_tasks_terminal"] is True
    assert data["expected_tasks"] == data["observed_tasks"] == 1
    assert data["expectation_registration_sha256"] == REG
    assert data["scope"] == "DECLARED_LOGICAL_TASK_CENSUS_NOT_EXECUTION_OR_SCORE_QUALIFICATION"
    assert data["whole_study_qualified"] is False
    assert data["source_plan"]["full_study_qualified"] is False
    assert data["financial_qualification"] == "NOT_ESTABLISHED_BY_TASK_CENSUS"
    assert data["counter_qualification"] == "ROUTE_LEDGER_AND_MEASUREMENT_JOIN_REQUIRED"
    assert data["producer_attestation"] == "REQUIRES_SEPARATE_EXPECTATION_AND_SOURCE_QUALIFICATION"


@pytest.mark.parametrize("disposition", ["PHYSICAL", "ALIAS", "CACHE_HIT"])
def test_valid_dispositions_preserve_optional_omission(disposition):
    manifest = DECLARED if disposition == "PHYSICAL" else reuse_manifest(disposition)
    tasks = (actual(),) if disposition == "PHYSICAL" else (actual(), reused(disposition))
    data = reconcile_work_population(manifest, plan(*tasks)).metadata()
    assert data["population_complete"] is True and data["reasons"] == []
    assert len(data["matches"]) == len(manifest.tasks)
    assert all(row["execution_attempt_id"] is None for row in data["source_plan"]["logical_tasks"])


@pytest.mark.parametrize("case", ["missing", "extra", "role", "disposition"])
def test_census_disagreements_are_not_learned_away(case):
    tasks = {"missing": (), "extra": (actual(), actual(2, labels=(("slot", 1),))),
             "role": (actual(role="deployment"),),
             "disposition": (actual(disposition="ALIAS", outcome="REUSED"),)}[case]
    data = reconcile_work_population(DECLARED, plan(*tasks)).metadata()
    assert data["missing_expected_keys"] == ([] if case == "extra" else ["root"])
    assert data["unexpected_task_ids"] == ([] if case == "missing" else [2 if case == "extra" else 1])
    assert data["population_complete"] is False and data["all_physical_tasks_terminal"] is False
    assert data["expectations"] == DECLARED.metadata()


@pytest.mark.parametrize("disposition", ["ALIAS", "CACHE_HIT"])
@pytest.mark.parametrize("field,value", [("execution_key", "foreign"),
    ("reused_from_execution_attempt_id", "foreign"), ("request_contract", "d" * 64)])
def test_supplied_foreign_reuse_claims_reject(disposition, field, value):
    manifest = reuse_manifest(disposition)
    origin = actual(execution_key="key", execution_attempt_id="attempt", request_contract=REQUEST)
    reuse = reused(disposition, execution_key="key", reused_from_execution_attempt_id="attempt",
                   request_contract=REQUEST)
    with pytest.raises(ValueError, match="identity mismatch"):
        reconcile_work_population(manifest, plan(origin, replace(reuse, **{field: value})))


def test_supplied_consistent_reuse_claims_and_distinct_attempts():
    for disposition in ("ALIAS", "CACHE_HIT"):
        manifest = reuse_manifest(disposition)
        origin = actual(execution_key="key", execution_attempt_id="origin", request_contract=REQUEST)
        supplied = reused(disposition, execution_key="key", execution_attempt_id="lookup",
                          reused_from_execution_attempt_id="origin", request_contract=REQUEST)
        for reuse in (reused(disposition), supplied):
            assert reconcile_work_population(manifest, plan(origin, reuse)).metadata()["population_complete"] is True


def test_physical_cannot_claim_a_reused_execution_attempt():
    data = reconcile_work_population(DECLARED,
        plan(actual(reused_from_execution_attempt_id="foreign"))).metadata()
    assert data["population_complete"] is False
    assert data["reasons"] == ["physical_disposition_mismatch:root"]


@pytest.mark.parametrize("outcome", ["FAILED", "CANCELLED", "NOT_STARTED", "PARTIAL"])
def test_reuse_does_not_qualify_an_unfinished_or_failed_origin(outcome):
    data = reconcile_work_population(reuse_manifest("CACHE_HIT"),
        plan(actual(outcome=outcome), reused("CACHE_HIT"))).metadata()
    assert data["population_complete"] is False
    assert data["reasons"] == ["reuse_origin_not_complete:reuse"]
    assert data["source_plan"]["logical_tasks"][0]["outcome"] == outcome


@pytest.mark.parametrize("case", ["key", "identity", "projection"])
def test_duplicate_or_ambiguous_expectations_reject(case):
    second = {"key": replace(EXPECTED, labels=(("slot", 1),)),
              "identity": replace(EXPECTED, key="other"),
              "projection": replace(EXPECTED, key="other", labels=(("other", 1),))}[case]
    with pytest.raises(ValueError, match="duplicate expected|ambiguous expected|label projection"):
        replace(DECLARED, tasks=(EXPECTED, second))


@pytest.mark.parametrize("extra_labels", [(), (("route", "other"),)])
def test_duplicate_observed_projected_identity_rejects(extra_labels):
    with pytest.raises(ValueError, match="duplicate observed task population identity"):
        reconcile_work_population(DECLARED, plan(actual(), actual(2, labels=extra_labels + (("slot", 0),))))


@pytest.mark.parametrize("include_second", [True, False])
def test_duplicate_present_physical_attempt_rejects_even_on_extra_rows(include_second):
    second_expected = replace(EXPECTED, key="second", labels=(("slot", 1),))
    manifest = replace(DECLARED, tasks=(EXPECTED, second_expected) if include_second else (EXPECTED,))
    first, second = actual(), actual(2, labels=(("slot", 1),))
    assert reconcile_work_population(manifest, plan(first, second)).metadata()["population_complete"] is include_second
    with pytest.raises(ValueError, match="duplicate physical execution attempt"):
        reconcile_work_population(manifest, plan(replace(first, execution_attempt_id="same"),
                                                replace(second, execution_attempt_id="same")))


def test_reuse_manifest_requires_an_earlier_physical_source():
    alias = reuse_manifest("ALIAS").tasks[1]
    for tasks in ((alias, EXPECTED), (replace(alias, source_key="absent"),),
                  (EXPECTED, alias, replace(alias, key="third", labels=(("replay", 2),), source_key="reuse"))):
        with pytest.raises(ValueError, match="earlier physical key"):
            replace(DECLARED, tasks=tasks)


@pytest.mark.parametrize("case,reason", [("request", "request_identity_mismatch:root"),
    ("source", "reuse_source_mismatch:reuse"), ("forward", "reuse_source_mismatch:reuse"),
    ("physical", "physical_disposition_mismatch:root"), ("reuse", "reuse_outcome_mismatch:reuse")])
def test_matched_rows_preserve_contract_conflicts(case, reason):
    manifest = replace(DECLARED, tasks=(replace(EXPECTED, request_contract=REQUEST),)) if case == "request" else (
        DECLARED if case == "physical" else reuse_manifest("ALIAS"))
    tasks = {"request": (actual(),), "physical": (actual(source_task_id=1, outcome="REUSED"),),
             "source": (actual(), reused("ALIAS", source_task_id=99)),
             "forward": (replace(reused("ALIAS", source_task_id=2), id=1), actual(2)),
             "reuse": (actual(), reused("ALIAS", outcome="COMPLETE"))}[case]
    data = reconcile_work_population(manifest, plan(*tasks)).metadata()
    assert data["reasons"] == [reason] and data["population_complete"] is False
    assert data["missing_expected_keys"] == data["unexpected_task_ids"] == []


def test_strict_scalar_identities_and_missing_versus_none():
    tasks = tuple(replace(EXPECTED, key=key, labels=(("slot", value),))
                  for key, value in (("bool", False), ("int", 0), ("none", None)))
    manifest = replace(DECLARED, tasks=tasks)
    snapshot = plan(actual(labels=(("slot", None),)), actual(2, labels=(("slot", 0),)),
                    actual(3, labels=(("slot", False),)), actual(4, labels=()))
    data = reconcile_work_population(manifest, snapshot).metadata()
    assert data["matches"] == [{"expected_key": key, "task_id": i}
                               for key, i in (("none", 1), ("int", 2), ("bool", 3))]
    assert data["missing_expected_keys"] == [] and data["unexpected_task_ids"] == [4]
    missing_none = reconcile_work_population(replace(manifest, tasks=(tasks[2],)), plan(actual(labels=()))).metadata()
    assert missing_none["missing_expected_keys"] == ["none"]


def test_declared_request_contract_is_checked_only_when_declared():
    manifest = replace(DECLARED, tasks=(replace(EXPECTED, request_contract=REQUEST),))
    for request in (REQUEST, "d" * 64, None):
        snapshot = plan(actual(request_contract=request))
        data = reconcile_work_population(manifest, snapshot).metadata()
        assert data["population_complete"] is (request == REQUEST)
        assert data["reasons"] == ([] if request == REQUEST else ["request_identity_mismatch:root"])
        assert reconcile_work_population(DECLARED, snapshot).metadata()["population_complete"] is True


@pytest.mark.parametrize("outcome,field,terminal", [("FAILED", "failed_tasks", True),
    ("CANCELLED", "canceled_tasks", True), ("NOT_STARTED", "unstarted_tasks", False),
    ("PARTIAL", "partial_tasks", False)])
def test_non_success_outcomes_remain_in_census(outcome, field, terminal):
    data = reconcile_work_population(DECLARED, plan(actual(outcome=outcome))).metadata()
    assert data["population_complete"] is True and data[field] == [1]
    assert data["all_physical_tasks_terminal"] is terminal
    assert data["source_plan"]["logical_tasks"][0]["outcome"] == outcome


@pytest.mark.parametrize("closed,reasons,expected", [(False, (), ["source_capture_open"]),
    (True, ("z_issue", "a_issue"), ["a_issue", "z_issue"]),
    (False, ("source_capture_open",), ["source_capture_open"])])
def test_open_capture_and_source_reasons_remain_visible(closed, reasons, expected):
    data = reconcile_work_population(DECLARED, plan(actual(), capture_closed=closed, reasons=reasons)).metadata()
    assert data["population_complete"] is False and data["reasons"] == expected
    assert data["capture_closed"] is closed
    if not closed:
        assert data["all_physical_tasks_terminal"] is False


def test_mixed_role_disposition_projections_are_independent():
    alias = replace(reuse_manifest("ALIAS").tasks[1], role="candidate_is")
    other = replace(EXPECTED, key="deploy", role="deployment", labels=(("window", "today"),))
    manifest = replace(DECLARED, tasks=(EXPECTED, alias, other))
    snapshot = plan(actual(), replace(reused("ALIAS"), role="candidate_is"),
                    actual(3, role="deployment", labels=(("window", "today"),)))
    assert reconcile_work_population(manifest, snapshot).metadata()["population_complete"] is True


def test_canonical_task_fields_reject_mutable_or_noncanonical_values():
    changes = [dict(labels=[]), dict(labels=(["slot", 0],)), dict(labels=(("z", 0), ("a", 1))),
               dict(labels=(("slot", 0), ("slot", 1))), dict(labels=(("slot", 1.0),)),
               dict(labels=(("slot", " bad"),)), dict(key=""), dict(key=" bad"), dict(key="bad\nkey"),
               dict(role=None), dict(role="unknown"), dict(disposition="physical"), dict(source_key="root"),
               dict(disposition="ALIAS"), dict(disposition="CACHE_HIT", source_key=" bad"),
               dict(request_contract="C" * 64)]
    for fields in changes:
        with pytest.raises(ValueError):
            replace(EXPECTED, **fields)


def test_manifest_schema_hash_text_tuple_and_limits_are_strict():
    for fields in (dict(run_id=" bad"), dict(run_id=True), dict(producer_revision="short"),
                   dict(registration_sha256="B" * 64), dict(schema="wrong"), dict(schema=True),
                   dict(tasks=[]), dict(tasks=(object(),)),
                   *(dict(maximum_tasks=value) for value in (True, 0, -1, 100001, 1.0))):
        with pytest.raises(ValueError):
            replace(DECLARED, **fields)
    for limit in (1, 100000):
        assert replace(DECLARED, maximum_tasks=limit).maximum_tasks == limit
    with pytest.raises(ValueError, match="bounded immutable"):
        replace(DECLARED, maximum_tasks=1, tasks=(EXPECTED, replace(EXPECTED, key="two", labels=(("slot", 2),))))


def test_join_requires_explicit_typed_manifest_and_matching_run_revision():
    for manifest, snapshot in ((None, plan(actual())), (DECLARED.metadata(), plan(actual())),
                               (DECLARED, None), (DECLARED, plan(actual(), run_id="foreign")),
                               (DECLARED, plan(actual(), producer_revision="d" * 64))):
        with pytest.raises(ValueError):
            reconcile_work_population(manifest, snapshot)


@pytest.mark.parametrize("observed", [False, True])
def test_empty_declared_population_is_not_auto_populated(observed):
    manifest = replace(DECLARED, tasks=())
    data = reconcile_work_population(manifest, plan(*((actual(),) if observed else ()))).metadata()
    assert data["expected_tasks"] == 0 and data["matches"] == []
    assert data["population_complete"] is (not observed)
    assert data["all_physical_tasks_terminal"] is (not observed)
    assert data["unexpected_task_ids"] == ([1] if observed else [])
    assert data["whole_study_qualified"] is False


def test_join_is_frozen_copyable_pickleable_and_metadata_is_detached():
    join = reconcile_work_population(DECLARED, plan(actual()))
    assert deepcopy(join) == pickle.loads(pickle.dumps(join)) == join
    before = join.metadata()
    changed = join.metadata()
    changed["expectations"]["tasks"][0]["labels"][0][1] = "tampered"
    changed["source_plan"]["logical_tasks"][0]["role"] = "tampered"
    changed["source_plan"]["source_spans"].clear()
    changed["matches"].clear()
    assert join.metadata() == before and DECLARED.metadata() == before["expectations"]
    for instance, field, value in ((EXPECTED, "key", "other"), (DECLARED, "tasks", ()),
                                   (join, "manifest", None), (join.plan, "logical_tasks", ())):
        with pytest.raises(FrozenInstanceError):
            setattr(instance, field, value)
