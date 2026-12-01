"""Qualification of one retained same-task forward-origin comparison."""

from dataclasses import asdict

import pandas as pd

from quantbt.mode5.dossier.records import Record
from quantbt.optimization.meta_selection.common import digest
from quantbt.optimization.meta_selection.history import _available
from quantbt.optimization.meta_selection.records import OutcomeStatus

from ..contracts import require_diagnostic_access
from ..regime_catalog import require_regime_catalog_sources
from .contracts import FoldDecisionEvidence


_REGISTRATION = "quantbt.ri.forward_origin_registration.v1"
_EVIDENCE = "quantbt.ri.forward_origin_evidence.v1"


def freeze_regime_forward_evidence(evidence):
    """Bind the original fold, complete QMS revision and decision to a catalog source."""
    if not isinstance(evidence, FoldDecisionEvidence):
        raise TypeError("original FoldDecisionEvidence required")
    return Record.of(dict(
        schema=_EVIDENCE, fold_id=evidence.fold_id, source_ref=evidence.source_ref,
        witness=asdict(evidence.witness), revision_id=evidence.revision.revision_id,
        decision_id=evidence.decision.decision_id if evidence.decision is not None else None,
    ))


def _require_visible_revision(revision, cutoff_ns, cutoff_order):
    cutoff = pd.Timestamp(cutoff_ns, unit="ns", tz="UTC")
    if not _available(revision.revision_available_at, revision.publication_order, cutoff, cutoff_order):
        raise PermissionError("forward revision was not published before the cutoff")
    if any(not _available(row.label_available_at, row.publication_order, cutoff, cutoff_order)
           for row in revision.outcomes):
        raise PermissionError("forward label was not published before the cutoff")


def _check_registration(registration, evidence):
    task = evidence.revision.task
    expected = dict(
        schema=_REGISTRATION, fold_id=evidence.fold_id, family_id=task.family.family_id,
        origin_ns=task.origin.value, forward_start_ns=task.forward_start.value,
        forward_stop_ns=task.forward_end.value + 1, role=evidence.witness.role,
        comparator="NATIVE_ANCHOR",
    )
    if (type(registration) is not dict or registration.keys() != expected.keys() | {"challenger"}
            or any(type(registration[name]) is not type(value) or registration[name] != value
                   for name, value in expected.items())):
        raise ValueError("forward registration differs from the original origin, window, family, role or comparator")
    challenger = registration["challenger"]
    if challenger not in ("PROPOSED", "APPLIED"):
        raise ValueError("explicit PROPOSED or APPLIED challenger role required")
    return challenger


def _operand(evaluation_id, candidates, outcomes):
    candidate = candidates.get(evaluation_id)
    label = outcomes.get(evaluation_id)
    data = dict(
        evaluation_id=evaluation_id, candidate_id=candidate.candidate_id if candidate else None,
        status="MISSING", reason="FORWARD_LABEL_NOT_RETAINED", observation_id=None, output_ref=None,
        nominal_maturity_ns=None, label_available_ns=None, publication_order=None,
    )
    if label is None:
        return data
    observation = label.observation
    return data | dict(
        status=observation.status.value,
        reason=None if observation.status == OutcomeStatus.VALID else observation.status.value,
        observation_id=digest(observation), output_ref=observation.output_ref,
        nominal_maturity_ns=label.nominal_maturity_at.value,
        label_available_ns=label.label_available_at.value, publication_order=label.publication_order,
    )


def _comparison(evidence, challenger):
    revision, decision = evidence.revision, evidence.decision
    task = revision.task
    candidates = {row.evaluation_id: row for row in task.candidates}
    outcomes = {row.evaluation_id: row for row in revision.outcomes}
    anchor = _operand(task.anchor_candidate_evaluation_id, candidates, outcomes)
    challenger_id = None
    if decision is not None:
        challenger_id = decision.proposed_evaluation_id if challenger == "PROPOSED" else decision.actual_evaluation_id
    selected = _operand(challenger_id, candidates, outcomes)
    if challenger_id is None:
        selected["reason"] = "DECISION_NOT_RETAINED" if decision is None else "APPLIED_EVALUATION_NOT_RETAINED"
    blockers = [
        dict(arm=arm, reason=value["reason"])
        for arm, value in (("NATIVE_ANCHOR", anchor), (challenger, selected))
        if value["reason"] is not None
    ]
    if challenger_id == anchor["evaluation_id"]:
        blockers.append(dict(arm=challenger, reason="SAME_EVALUATION_AS_ANCHOR"))
    return dict(status="BLOCKED" if blockers else "MATCHED_RETAINED_LABELS",
                scope="SAME_TASK_FORWARD_WINDOW", metric_contract_id=task.family.metric_contract_id,
                economics_id=task.family.economics_id, anchor=anchor,
                challenger=selected, challenger_role=challenger, blockers=blockers)


def qualify_forward_origin(evidence, *, access, catalog, registration_ref, evidence_ref,
                           cutoff_order, max_report_bytes):
    require_diagnostic_access(access)
    if not isinstance(evidence, FoldDecisionEvidence):
        raise TypeError("original FoldDecisionEvidence required")
    if cutoff_order is not None and (type(cutoff_order) is not int or cutoff_order < 0):
        raise ValueError("cutoff event order must be a nonnegative integer")
    if type(max_report_bytes) is not int or max_report_bytes < 1:
        raise ValueError("positive forward preflight report budget required")

    witness = evidence.witness
    access.require(witness)
    plan_witness, archive_witness = require_regime_catalog_sources(catalog, access, registration_ref, evidence_ref)
    revision, decision = evidence.revision, evidence.decision
    task = revision.task
    if plan_witness.ready_ns >= task.data_cutoff.value:
        raise PermissionError("forward comparison must be registered before the origin information cutoff")
    if (archive_witness.role != witness.role or archive_witness.start_ns > witness.start_ns
            or archive_witness.end_ns < witness.end_ns or archive_witness.ready_ns < witness.ready_ns):
        raise PermissionError("catalog source must cover the retained role, window and readiness")
    _require_visible_revision(revision, access.cutoff_ns, cutoff_order)

    registration = catalog.require_ref(registration_ref)
    challenger = _check_registration(registration, evidence)
    if catalog.require_ref(evidence_ref) != freeze_regime_forward_evidence(evidence).data:
        raise ValueError("retained revision or decision differs from the registered evidence")

    result = Record.of(dict(
        schema="quantbt.ri.forward_origin_preflight.v1", status="READ_ONLY_EVIDENCE",
        access_id=access.identity, cutoff_ns=access.cutoff_ns, cutoff_order=cutoff_order, role=witness.role,
        refs=dict(registration=registration_ref, evidence=evidence_ref),
        origin=dict(
            fold_id=evidence.fold_id, task_id=task.task_id, family_id=task.family.family_id,
            origin_ns=task.origin.value, forward_start_ns=task.forward_start.value,
            forward_stop_ns=task.forward_end.value + 1, information_cutoff_ns=task.data_cutoff.value,
            clock_mode=task.clock_mode, first_forward_action_ns=task.first_forward_action_at.value,
        ),
        vintage=dict(
            revision_id=revision.revision_id, parent_revision_id=revision.parent_revision_id,
            revision_available_ns=revision.revision_available_at.value, publication_order=revision.publication_order,
            decision_id=decision.decision_id if decision is not None else None,
            decision_sealed_ns=task.decision_sealed_at.value,
            decision_ready_ns=decision.ready_at.value if decision is not None else None,
            decision_information_as_of_ns=decision.information_as_of.value if decision is not None else None,
            proposed_evaluation_id=decision.proposed_evaluation_id if decision is not None else None,
            applied_evaluation_id=decision.actual_evaluation_id if decision is not None else None,
        ),
        comparison=_comparison(evidence, challenger),
        blockers=["FORWARD_RESPONSE_EVIDENCE_REQUIRED", "MATCHED_FULL_POLICY_OUTCOMES_REQUIRED"],
    ))
    if len(result.payload.encode()) > max_report_bytes:
        raise ValueError("forward preflight report byte budget exceeded; evidence not truncated")
    catalog.verify_current()
    return result
