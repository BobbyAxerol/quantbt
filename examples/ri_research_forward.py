"""Read preregistered synthetic Mode 4 origins from original decision and label archives."""

from dataclasses import replace
from pathlib import Path

import pandas as pd

from examples.shared_decision_reporting import example_inputs
from quantbt.diagnostics import AccessPolicy, ResearchDecisionReport, RetainedForwardOrigin
from quantbt.diagnostics import bind_regime_evidence_source, freeze_regime_forward_evidence
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record
from quantbt.optimization.meta_selection.artifacts import dumps_decision, loads_decision
from quantbt.optimization.meta_selection.common import digest
from quantbt.optimization.meta_selection.persistence import dumps_revision, loads_revision
from quantbt.optimization.meta_selection.records import OutcomeStatus


HOUR = pd.Timedelta(hours=1)


def _revise(fold, *, value=None, failed=False, absent=False, delay=0):
    revision = fold.revision
    anchor, target = revision.outcomes
    publication = revision.revision_available_at + delay * HOUR
    if failed:
        target = replace(target, observation=replace(target.observation, status=OutcomeStatus.OUTCOME_FAILED,
                                                     raw_sharpe=None))
    elif value is not None:
        target = replace(target, observation=replace(target.observation, raw_sharpe=value))
    if delay:
        target = replace(target, label_available_at=target.label_available_at + delay * HOUR)
    panel = revision.panel
    outcomes = (anchor, target)
    if absent:
        panel = replace(panel, base_members=(anchor.evaluation_id,), quota_roles=(panel.quota_roles[0],))
        outcomes = (anchor,)
    return replace(fold, revision=replace(revision, outcomes=outcomes, panel=panel, revision_available_at=publication),
                   witness=replace(fold.witness, ready_ns=publication.value))


def forward_inputs(*, future_value=.85, late_delay=7, positive_value=.75):
    source, _, _, _ = example_inputs(count=24)
    names = ("positive", "null", "failed", "missing_operand", "same", "overlap",
             "purged", "embargoed", "missing_observer", "late", "future")
    numbers = (2, 3, 6, 7, 10, 11, 14, 15, 18, 19, 22)
    originals = {name: replace(source[index], fold_id=name) for name, index in zip(names, numbers, strict=True)}
    originals["overlap-alias"] = replace(originals["overlap"], fold_id="overlap-alias")
    origins = []
    for fold_id, fold in originals.items():
        task = fold.revision.task
        origins.append(dict(fold_id=fold_id, group_id="overlap" if fold_id == "overlap-alias" else fold_id,
                            origin_ns=task.origin.value, information_cutoff_ns=task.data_cutoff.value,
                            start_ns=task.forward_start.value, stop_ns=task.forward_end.value + 1,
                            nominal_ns=(task.forward_end + HOUR).value))
    first = origins[0]
    protected = next(row for row in origins if row["fold_id"] == "purged")
    family = originals["positive"].revision.task.family
    roster = dict(schema="quantbt.ri.forward_comparison_roster.v1", mode="MODE4",
                  role="synthetic", family_id=family.family_id, economics_id=family.economics_id,
                  metric_contract_id=family.metric_contract_id, comparison_metric="RAW_SHARPE_LABEL",
                  challenger="APPLIED", horizon_ns=first["stop_ns"] - first["start_ns"],
                  embargo_ns=2 * HOUR.value,
                  protected_windows=[dict(start_ns=protected["start_ns"] + 1, stop_ns=protected["stop_ns"])],
                  origins=origins)
    originals["positive"] = _revise(originals["positive"], value=positive_value)
    originals["null"] = _revise(originals["null"], value=.5)
    originals["failed"] = _revise(originals["failed"], failed=True)
    originals["missing_operand"] = _revise(originals["missing_operand"], absent=True)
    same = originals["same"]
    originals["same"] = replace(same, decision=replace(same.decision, mode="shadow",
                                                       actual_evaluation_id=same.decision.anchor_evaluation_id))
    originals["late"] = _revise(originals["late"], value=.625, delay=late_delay)
    originals["future"] = _revise(originals["future"], value=future_value)
    del originals["missing_observer"]
    return roster, originals


def _source(root, name, record, clocks, role):
    content = record.payload.encode("utf-8")
    path = root / (name + ".json")
    path.write_bytes(content)
    start, end, ready = clocks
    witness = bind_regime_evidence_source(record.identity, role=role, start_ns=start, end_ns=end, ready_ns=ready)
    return Source(name, str(path), record.identity, len(content), witness)


def _original_artifacts(root, fold):
    revision, decision = fold.revision, fold.decision
    observations = [candidate.observation for candidate in revision.task.candidates]
    observations.extend(outcome.observation for outcome in revision.outcomes)
    pins = {observation.output_ref: digest(observation) for observation in observations}
    revision_path = root / "original-revision.json"
    decision_path = root / "original-decision.json"
    revision_path.write_text(dumps_revision(revision), encoding="utf-8")
    decision_path.write_text(dumps_decision(decision), encoding="utf-8")
    return replace(fold, revision=loads_revision(revision_path.read_text(encoding="utf-8"),
                    verified_output_witnesses=pins, reviewed_revision_ids=(revision.revision_id,)),
                   decision=loads_decision(decision_path.read_text(encoding="utf-8"),
                    expected_decision_id=decision.decision_id, available_as_of=revision.revision_available_at))


def seal_forward(destination, roster, folds):
    root = Path(destination)
    root.mkdir()
    preregistered = min(row["information_cutoff_ns"] for row in roster["origins"])
    roster_source = _source(root, "roster", Record.of(roster),
                            (preregistered - 3, preregistered - 2, preregistered - 1), roster["role"])
    prepared = []
    for name, fold in folds.items():
        folder = root / name
        folder.mkdir()
        fold = _original_artifacts(folder, fold)
        task, witness = fold.revision.task, fold.witness
        cutoff = task.data_cutoff.value
        registration = Record.of(dict(
            schema="quantbt.ri.forward_origin_registration.v1", fold_id=fold.fold_id,
            family_id=task.family.family_id, role=witness.role, origin_ns=task.origin.value,
            forward_start_ns=task.forward_start.value, forward_stop_ns=task.forward_end.value + 1,
            comparator="NATIVE_ANCHOR", challenger=roster["challenger"],
        ))
        sources = (
            _source(folder, f"{name}-registration", registration, (cutoff - 3, cutoff - 2, cutoff - 1), witness.role),
            _source(folder, f"{name}-evidence", freeze_regime_forward_evidence(fold),
                    (witness.start_ns, witness.end_ns, witness.ready_ns), witness.role),
        )
        prepared.append((fold, sources))
    manifests = tuple(dict.fromkeys((roster_source.witness.manifest_id,
            *(fold.witness.manifest_id for fold, sources in prepared),
            *(source.witness.manifest_id for _, sources in prepared for source in sources))))
    policy = AccessPolicy("retained-forward-review", ("synthetic",), manifests,
                          max(fold.witness.ready_ns for fold in folds.values()) + 1, "diagnostic")
    roster_catalog = EvidenceCatalog((roster_source,), policy)
    archives = []
    for fold, sources in prepared:
        catalog = EvidenceCatalog(sources, policy)
        archives.append(RetainedForwardOrigin(fold, catalog, *(Record.of(catalog.ref(source.source_id))
                                                               for source in sources)))
    return tuple(archives), dict(access=policy, roster_catalog=roster_catalog,
                                 roster_ref=roster_catalog.ref("roster"))


def forward_example(destination):
    roster, folds = forward_inputs()
    archives, request = seal_forward(destination, roster, folds)
    return ResearchDecisionReport.compare_forward_origins(archives, **request)
