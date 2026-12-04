"""Cold RI-07 controls over original synthetic QMS records."""

from dataclasses import replace
from hashlib import sha256

import pandas as pd
import pytest

from examples.shared_decision_reporting import example_inputs
from quantbt.diagnostics import (
    AccessPolicy, ResearchDecisionReport, bind_regime_evidence_source, freeze_regime_forward_evidence,
)
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record
from quantbt.optimization.meta_selection.common import digest
from quantbt.optimization.meta_selection.history import SealedTaskRevision
from quantbt.optimization.meta_selection.records import OutcomeStatus


@pytest.fixture
def original():
    return example_inputs(count=1)[0][0]


def register(tmp_path, evidence, *, challenger="PROPOSED", plan_changes=None, ready_offset=-1, archive_changes=None):
    task = evidence.revision.task
    registration = dict(
        schema="quantbt.ri.forward_origin_registration.v1", fold_id=evidence.fold_id,
        family_id=task.family.family_id, role=evidence.witness.role, origin_ns=task.origin.value,
        forward_start_ns=task.forward_start.value, forward_stop_ns=task.forward_end.value + 1,
        comparator="NATIVE_ANCHOR", challenger=challenger,
    )
    cutoff = task.data_cutoff.value
    registration_clock = dict(start_ns=cutoff - 3, end_ns=cutoff - 2, ready_ns=cutoff + ready_offset)
    witness = evidence.witness
    archive_clock = dict(start_ns=witness.start_ns, end_ns=witness.end_ns, ready_ns=witness.ready_ns)
    sources = []
    records = (
        ("registration", Record.of(registration | (plan_changes or {})), registration_clock),
        ("evidence", freeze_regime_forward_evidence(evidence), archive_clock | (archive_changes or {})),
    )
    for name, record, clock in records:
        path = tmp_path / (name + ".json")
        content = record.payload.encode()
        path.write_bytes(content)
        checksum = sha256(content).hexdigest()
        grant = bind_regime_evidence_source(checksum, role=witness.role, **clock)
        sources.append(Source(name, str(path), checksum, len(content), grant))
    access = AccessPolicy("registered-readback", (witness.role,),
                          (witness.manifest_id, *(source.witness.manifest_id for source in sources)),
                          max(source.witness.ready_ns for source in sources) + 1, "diagnostic")
    catalog = EvidenceCatalog(sources, access)
    return dict(access=access, catalog=catalog, registration_ref=catalog.ref("registration"),
                evidence_ref=catalog.ref("evidence"))


def qualify(original, **request):
    return ResearchDecisionReport.qualify_forward_origin(original, **request)


def test_exact_origin_vintage_and_label_clocks_without_reduction(tmp_path, original, monkeypatch):
    late = pd.Timedelta(1, unit="ns")
    revision = original.revision
    label = replace(revision.outcomes[1], label_available_at=revision.outcomes[1].label_available_at + late)
    revision = replace(revision, outcomes=(revision.outcomes[0], label),
                       revision_available_at=revision.revision_available_at + 2 * late)
    original = replace(original, revision=revision, witness=replace(original.witness, ready_ns=original.witness.ready_ns + 2))
    request = register(tmp_path, original)
    before = freeze_regime_forward_evidence(original)
    monkeypatch.setattr(SealedTaskRevision, "training_rows", property(lambda _: pytest.fail("training reduction")))
    report = qualify(original, **request)
    assert qualify(original, **request) == report
    assert freeze_regime_forward_evidence(original) == before
    data = report.data
    task, decision = revision.task, original.decision
    assert data["origin"]["forward_start_ns"] == task.forward_start.value
    assert data["origin"]["forward_stop_ns"] == task.forward_end.value + 1
    assert data["origin"]["origin_ns"] == task.origin.value
    assert data["origin"]["information_cutoff_ns"] == task.data_cutoff.value
    assert data["vintage"]["decision_id"] == decision.decision_id
    assert data["vintage"]["decision_ready_ns"] == decision.ready_at.value
    assert data["vintage"]["decision_information_as_of_ns"] == decision.information_as_of.value
    assert data["vintage"]["revision_id"] == revision.revision_id
    assert data["comparison"]["metric_contract_id"] == task.family.metric_contract_id
    assert data["comparison"]["economics_id"] == task.family.economics_id
    assert data["comparison"]["status"] == "MATCHED_RETAINED_LABELS"
    assert data["comparison"]["anchor"]["evaluation_id"] == task.anchor_candidate_evaluation_id
    forward = data["comparison"]["challenger"]
    assert forward["evaluation_id"] == decision.proposed_evaluation_id
    assert forward["observation_id"] == digest(label.observation)
    assert forward["nominal_maturity_ns"] < forward["label_available_ns"] < data["vintage"]["revision_available_ns"]
    assert data["blockers"] == ["FORWARD_RESPONSE_EVIDENCE_REQUIRED", "MATCHED_FULL_POLICY_OUTCOMES_REQUIRED"]


def test_applied_challenger_retains_same_evaluation_disposition(tmp_path, original):
    decision = replace(original.decision, mode="shadow", actual_evaluation_id=original.decision.anchor_evaluation_id)
    original = replace(original, decision=decision)
    result = qualify(original, **register(tmp_path, original, challenger="APPLIED")).data
    assert result["vintage"]["proposed_evaluation_id"] != result["vintage"]["applied_evaluation_id"]
    assert result["comparison"]["anchor"] == result["comparison"]["challenger"]
    assert result["comparison"]["blockers"] == [{"arm": "APPLIED", "reason": "SAME_EVALUATION_AS_ANCHOR"}]


@pytest.mark.parametrize("case,reason", [
    ("absent_decision", "DECISION_NOT_RETAINED"),
    ("unapplied_proposal", "APPLIED_EVALUATION_NOT_RETAINED"),
    ("failed", "OUTCOME_FAILED"),
    ("unobserved", "FORWARD_LABEL_NOT_RETAINED"),
])
def test_missing_or_failed_operands_preserve_scope(tmp_path, original, case, reason):
    challenger = "PROPOSED"
    if case == "absent_decision":
        original = replace(original, decision=None)
    elif case == "unapplied_proposal":
        challenger = "APPLIED"
        original = replace(original, decision=replace(original.decision, mode="proposal", actual_evaluation_id=None))
    else:
        revision = original.revision
        anchor, target = revision.outcomes
        if case == "failed":
            obs = replace(target.observation, status=OutcomeStatus.OUTCOME_FAILED, raw_sharpe=None)
            revision = replace(revision, outcomes=(anchor, replace(target, observation=obs)))
        else:
            panel = replace(revision.panel, base_members=(anchor.evaluation_id,),
                            quota_roles=(revision.panel.quota_roles[0],))
            revision = replace(revision, panel=panel, outcomes=(anchor,))
        original = replace(original, revision=revision)
    result = qualify(original, **register(tmp_path, original, challenger=challenger)).data
    comparison = result["comparison"]
    assert comparison["status"] == "BLOCKED" and comparison["anchor"]["status"] == "VALID"
    assert comparison["challenger"]["reason"] == reason


@pytest.mark.parametrize("changes", [
    {"role": "development"}, {"origin_ns": 12}, {"forward_stop_ns": 21},
    {"family_id": "other"}, {"comparator": "CASH"}, {"challenger": "THE_BEST"},
])
def test_registration_cannot_change_origin_scope_or_pair(tmp_path, original, changes):
    with pytest.raises(ValueError, match="registration differs|challenger role"):
        qualify(original, **register(tmp_path, original, plan_changes=changes))


@pytest.mark.parametrize("gate", ["post_cutoff", "plan_grant", "archive_grant", "role", "late_registration", "archive_window"])
def test_current_rights_and_plan_clock_precede_catalog_lookup(tmp_path, original, monkeypatch, gate):
    request = register(tmp_path, original, ready_offset=0 if gate == "late_registration" else -1,
                       archive_changes={"start_ns": original.witness.start_ns + 1} if gate == "archive_window" else None)
    policy = request["access"]
    if gate == "post_cutoff":
        policy = replace(policy, cutoff_ns=original.witness.ready_ns - 1)
    elif gate == "plan_grant":
        policy = replace(policy, manifests=(policy.manifests[0], policy.manifests[2]))
    elif gate == "archive_grant":
        policy = replace(policy, manifests=policy.manifests[:2])
    elif gate == "role":
        policy = replace(policy, roles=("development",))
    request["access"] = policy
    monkeypatch.setattr(request["catalog"], "require_ref", lambda *_: pytest.fail("lookup before current grant"))
    with pytest.raises(PermissionError):
        qualify(original, **request)


@pytest.mark.parametrize("order,passed,reason", [
    (None, False, "revision"), (1, False, "revision"), (2, False, "label"), (3, True, None),
])
def test_same_timestamp_requires_publication_before_cutoff_microstep(tmp_path, original, order, passed, reason):
    revision = original.revision
    first, second = revision.outcomes
    revision = replace(revision, publication_order=1,
                       outcomes=(replace(first, publication_order=1), replace(second, publication_order=2)))
    evidence = replace(original, revision=revision)
    request = register(tmp_path, evidence)
    request["access"] = replace(request["access"], cutoff_ns=evidence.witness.ready_ns)
    if passed:
        assert qualify(evidence, cutoff_order=order, **request).data["comparison"]["status"] == "MATCHED_RETAINED_LABELS"
    else:
        with pytest.raises(PermissionError, match=reason + " was not published"):
            qualify(evidence, cutoff_order=order, **request)


@pytest.mark.parametrize("change", ["decision", "revision", "artifact_file"])
def test_reuse_requires_exact_original_vintage_and_current_bytes(tmp_path, original, change):
    request = register(tmp_path, original)
    qualify(original, **request)
    if change == "decision":
        original = replace(original, decision=replace(original.decision, numeric={"different_vintage": 1}))
    elif change == "revision":
        revision = original.revision
        original = replace(original, revision=replace(revision, parent_revision_id=revision.revision_id,
                                                      correction_reason="explicit correction"))
    else:
        (tmp_path / "evidence.json").write_text("{}")
    with pytest.raises(ValueError, match="differs from the registered evidence|changed since"):
        qualify(original, **request)


def test_independent_validation_and_unbounded_report_stay_outside_the_admitted_reader(tmp_path, original):
    request = register(tmp_path, original)
    with pytest.raises(PermissionError, match="development diagnostic access"):
        qualify(original, **(request | {"access": replace(request["access"], purpose="independent_validation")}))
    with pytest.raises(ValueError, match="report byte budget"):
        qualify(original, max_report_bytes=32, **request)
