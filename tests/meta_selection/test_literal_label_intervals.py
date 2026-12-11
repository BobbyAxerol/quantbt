"""CAU-10 literal clocks; strict known-gap test is not purge certification."""

from dataclasses import replace
import inspect
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt.optimization.meta_selection.common import MetaRecordError, digest, wire
from quantbt.optimization.meta_selection.history import MetaHistory, SealedTaskRevision, _available
from quantbt.optimization.meta_selection.panel import FrozenLabelPanel
from quantbt.optimization.meta_selection.persistence import (
    dumps_revision, loads_revision, retention_chunk, restore_chunk,
)
from quantbt.optimization.meta_selection.records import (
    CandidateForwardRecord,
    CandidateISRecord,
    CandidateRoleRef,
    CompatibilityFamily,
    MetaTask,
    MetricObservation,
)


PROTOCOL = (
    Path(__file__).resolve().parents[2]
    / "tests/q12116/fixtures/causal_labels.json"
)


@pytest.fixture
def evidence_dir(tmp_path):
    destination = os.environ.get("Q121_EVIDENCE_DIR")
    root = Path(destination) if destination else tmp_path / 'label-evidence'
    root.mkdir(parents=True, exist_ok=True)
    return root


def _save(root, name, payload):
    (root / f"labels_{name}.json").write_text(
        json.dumps(wire(payload), indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def _fixture(root, name):
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    _save(root, f"{name}_inputs", protocol)
    fixture = protocol["fixture"]
    family = CompatibilityFamily(**fixture["family"])
    history, revisions = MetaHistory(max_revisions=12), {}
    for spec in fixture["cases"]:
        key = spec["case"]
        start, end = pd.Timestamp(fixture["is_start"]), pd.Timestamp(spec["is_end"])
        resolved = end + pd.Timedelta(
            seconds=fixture["search_and_candidate_resolution_offset_seconds"]
        )
        sealed = end + pd.Timedelta(seconds=fixture["decision_seal_offset_seconds"])
        candidates = []
        for index, role in enumerate(("anchor", "candidate")):
            observation = MetricObservation(
                fixture["status"], fixture["is_sharpes"][index],
                fixture["activity_count"], fixture["sample_count"],
                fixture["sample_std"], family.metric_contract_id, family.economics_id,
                start, end, end, fixture["initial_capital"],
                fixture["initial_mark_equity"], f"is-output-{key}-{role}",
                f"is-market-{key}", fixture["verification"],
            )
            candidates.append(CandidateISRecord(
                f"{key}-{role}-evaluation", f"{key}-{role}", index,
                fixture["candidate_params"][index], fixture["candidate_params"][index],
                fixture["objectives"][index], observation, resolved, {},
            ))
        task = MetaTask(
            family=family, corpus_id=fixture["corpus_id"], run_id=fixture["run_id"],
            origin=end, is_start=start, is_end=end,
            forward_start=pd.Timestamp(spec["forward_start"]),
            forward_end=pd.Timestamp(spec["forward_end"]), data_cutoff=end,
            resolved_fold_seed=fixture["resolved_fold_seed"], candidates=tuple(candidates),
            anchor_candidate_evaluation_id=candidates[0].evaluation_id,
            roles=(CandidateRoleRef("native_anchor", "literal-anchor-v1",
                                    candidates[0].evaluation_id),),
            search_completed_at=resolved, anchor_selected_at=resolved,
            decision_sealed_at=sealed, first_forward_action_at=spec["forward_start"],
            wall_generated_at=fixture["wall_generated_at"], clock_mode=fixture["clock_mode"],
            outcome_origin=fixture["outcome_origin"],
            research_exposure=fixture["research_exposure"],
            sampling_provenance={"fixture": protocol["schema"], "case": key},
        )
        ids = tuple(candidate.evaluation_id for candidate in candidates)
        panel = FrozenLabelPanel(
            task.task_id, ids, ids[:1], (), sealed,
            (("anchor", ids[0]), ("top", ids[1])),
        )
        outcomes = tuple(
            CandidateForwardRecord(
                task.task_id, candidate.evaluation_id,
                replace(candidate.observation, window_start=task.forward_start,
                        window_end=task.forward_end, input_frontier=task.forward_end,
                        raw_sharpe=fixture["forward_sharpes"][index],
                        output_ref=f"forward-output-{key}-{index}",
                        input_signature=f"forward-market-{key}"),
                spec["label_available_at"], spec["reporting_lag_seconds"],
                spec["label_orders"][index],
            )
            for index, candidate in enumerate(candidates)
        )
        revision = SealedTaskRevision(
            task, panel, outcomes, spec["revision_available_at"],
            publication_order=spec["revision_order"],
        )
        revisions[key] = revision
        history.append(revision)
    return fixture, revisions, history


def _snapshot(history, revisions, spec, **scope):
    task = revisions["mature_before_cutoff"].task
    return history.snapshot(
        family_id=task.family.family_id, authorized_corpora=(task.corpus_id,),
        outcome_origins=(task.outcome_origin,), research_exposures=(task.research_exposure,),
        information_as_of=spec["as_of"], snapshot_order=spec["order"], **scope,
    )


def _rows(view):
    return sorted((row.task_id, row.candidate_evaluation_id) for row in view.training_rows)


def _expected(revisions, included):
    return sorted((revisions[key].task.task_id, f"{key}-candidate-evaluation")
                  for key in included)


def _revision_evidence(revision):
    return {
        "record": revision, "task_id": revision.task.task_id,
        "revision_id": revision.revision_id, "panel_id": revision.panel.panel_id,
        "training_rows": revision.training_rows,
        "label_clocks": [
            {"task_id": outcome.task_id, "evaluation_id": outcome.evaluation_id,
             "target_interval": [outcome.observation.window_start,
                                 outcome.observation.window_end],
             "reporting_lag_seconds": outcome.reporting_lag_seconds,
             "nominal_maturity_at": outcome.nominal_maturity_at,
             "label_available_at": outcome.label_available_at,
             "publication_order": outcome.publication_order}
            for outcome in revision.outcomes
        ],
    }


def _view_evidence(view, revisions, expected):
    included = {revision.task.task_id for revision in view.revisions}
    return {
        "snapshot": view, "snapshot_id": view.snapshot_id, "training_rows": view.training_rows,
        "actual_included_rows": _rows(view), "expected_included_rows": _expected(revisions, expected),
        "included_task_evaluations": {
            key: [revision.task.task_id, [outcome.evaluation_id for outcome in revision.outcomes]]
            for key, revision in revisions.items() if revision.task.task_id in included
        },
        "excluded_task_evaluations": {
            key: [revision.task.task_id, [outcome.evaluation_id for outcome in revision.outcomes]]
            for key, revision in revisions.items() if revision.task.task_id not in included
        },
        "expected_excluded_rows": _expected(revisions, [key for key in revisions if key not in expected]),
    }


def _check(view, revisions, included):
    assert _rows(view) == _expected(revisions, included)
    assert {revision.task.task_id for revision in view.revisions} == {
        revisions[key].task.task_id for key in included
    }
    assert view.origin_count == len(included)


def _probe(operation):
    try:
        result = operation()
    except Exception as error:
        return {"error_type": type(error).__name__, "message": str(error)}
    return {"unexpected_acceptance": result}


def test_cau10_literal_intervals_and_publication_cutoffs(evidence_dir):
    fixture, revisions, history = _fixture(evidence_dir, "publication")
    views = [_snapshot(history, revisions, spec) for spec in fixture["snapshots"]]
    boundary = revisions["boundary_ordered"]
    cutoff = pd.Timestamp(fixture["snapshots"][0]["as_of"])
    predicates = [
        {"snapshot_order": spec["snapshot_order"],
         "available_evaluation_ids": [outcome.evaluation_id for outcome in boundary.outcomes
             if _available(outcome.label_available_at, outcome.publication_order,
                           cutoff, spec["snapshot_order"])],
         "revision_available": _available(boundary.revision_available_at, boundary.publication_order,
                                          cutoff, spec["snapshot_order"])}
        for spec in fixture["boundary_predicates"]
    ]
    _save(evidence_dir, "publication", {
        "revisions": {key: _revision_evidence(value) for key, value in revisions.items()},
        "snapshots": {spec["case"]: _view_evidence(view, revisions, spec["included"])
                      for spec, view in zip(fixture["snapshots"], views)},
        "boundary_predicates": predicates,
    })
    assert predicates == fixture["boundary_predicates"]
    for spec, view in zip(fixture["snapshots"], views):
        _check(view, revisions, spec["included"])
    for spec in fixture["cases"]:
        for outcome in revisions[spec["case"]].outcomes:
            assert outcome.nominal_maturity_at == pd.Timestamp(spec["forward_end"]) + pd.Timedelta(
                seconds=spec["reporting_lag_seconds"]
            )


def test_cau10_rejects_early_publication_and_partial_window(evidence_dir):
    _, revisions, _ = _fixture(evidence_dir, "validation")
    revision = revisions["lag_not_mature"]
    outcome = revision.outcomes[1]
    early_label = outcome.nominal_maturity_at - pd.Timedelta(1, unit="ns")
    early_revision = outcome.label_available_at - pd.Timedelta(1, unit="ns")
    partial = replace(outcome, observation=replace(
        outcome.observation, window_start=outcome.observation.window_start + pd.Timedelta(hours=1)
    ))
    probes = [
        {"base": outcome, "changes": {"label_available_at": early_label},
         "result": _probe(lambda: replace(outcome, label_available_at=early_label))},
        {"base": revision, "changes": {"revision_available_at": early_revision},
         "result": _probe(lambda: replace(revision, revision_available_at=early_revision))},
        {"base": revision, "changes": {"outcomes": (revision.outcomes[0], partial)},
         "result": _probe(lambda: replace(revision, outcomes=(revision.outcomes[0], partial)))},
    ]
    _save(evidence_dir, "validation", {
        "revisions": {key: _revision_evidence(value) for key, value in revisions.items()},
        "probes": probes,
    })
    for probe, message in zip(probes, ("reporting lag", "actual label availability", "forward window")):
        assert probe["result"]["error_type"] == "MetaRecordError"
        assert message in probe["result"]["message"]


def test_cau10_future_corrections_preserve_immutable_snapshot(evidence_dir):
    fixture, revisions, history = _fixture(evidence_dir, "immutable")
    spec = fixture["snapshots"][4]
    frozen = _snapshot(history, revisions, spec)
    before, before_id, before_rows = wire(frozen), frozen.snapshot_id, wire(frozen.training_rows)
    correction = fixture["corrections"]
    corrected = {}
    for key, sharpe in zip(correction["cases"], correction["candidate_forward_sharpes"]):
        parent = revisions[key]
        outcome = parent.outcomes[1]
        changed = replace(outcome, label_available_at=correction["available_at"],
                          publication_order=None, observation=replace(
                              outcome.observation, raw_sharpe=sharpe,
                              output_ref=f"future-correction-{key}"))
        corrected[key] = replace(
            parent, outcomes=(parent.outcomes[0], changed),
            revision_available_at=correction["available_at"], publication_order=None,
            parent_revision_id=parent.revision_id, correction_reason=correction["reason"],
        )
        history.append(corrected[key])
    repeated = _snapshot(history, revisions, spec)
    later = _snapshot(history, revisions, {
        "as_of": correction["later_snapshot_at"], "order": None,
    })
    probes = [
        _probe(lambda: setattr(frozen, "revisions", ())),
        _probe(lambda: setattr(revisions["mature_before_cutoff"].task, "decision_sealed_at", None)),
        _probe(lambda: setattr(revisions["mature_before_cutoff"].outcomes[1].observation,
                               "raw_sharpe", 999.0)),
    ]
    _save(evidence_dir, "immutable", {
        "original_revisions": {key: _revision_evidence(value) for key, value in revisions.items()},
        "corrections": {key: _revision_evidence(value) for key, value in corrected.items()},
        "frozen_before": before, "frozen_before_id": before_id, "frozen_before_rows": before_rows,
        "frozen_after": _view_evidence(frozen, revisions, spec["included"]),
        "recomputed_earlier": _view_evidence(repeated, revisions, spec["included"]),
        "later": _view_evidence(later, revisions, list(revisions)), "mutation_probes": probes,
    })
    _check(repeated, revisions, spec["included"])
    assert wire(frozen) == before == wire(repeated)
    assert frozen.snapshot_id == before_id == repeated.snapshot_id
    assert wire(frozen.training_rows) == before_rows == wire(repeated.training_rows)
    assert all(probe.get("error_type") == "FrozenInstanceError" for probe in probes)
    latest = {revision.task.task_id: revision for revision in later.revisions}
    for key, value in corrected.items():
        assert latest[value.task.task_id] is value
        assert value.revision_id != revisions[key].revision_id
        assert value.training_rows != revisions[key].training_rows
    assert later.snapshot_id != frozen.snapshot_id


def _ordered_history_revision(revision, *, order, label_order, candidate_value=None):
    outcomes = tuple(replace(outcome, publication_order=label_order) for outcome in revision.outcomes)
    if candidate_value is not None:
        anchor, candidate = outcomes
        candidate = replace(candidate, observation=replace(candidate.observation,
            raw_sharpe=candidate_value, output_ref=f"correction-{candidate_value}"))
        outcomes = (anchor, candidate)
        return replace(revision, outcomes=outcomes, publication_order=order,
                       parent_revision_id=revision.revision_id, correction_reason="literal revision")
    return replace(revision, outcomes=outcomes, publication_order=order)


def _cold_revision(revision):
    chunk = retention_chunk(revision, chunk_id="literal-ordered-history")
    observations = [candidate.observation for candidate in revision.task.candidates]
    observations.extend(outcome.observation for outcome in revision.outcomes)
    rebound, = restore_chunk(
        chunk, expected_logical_digest=chunk.logical_digest, reviewed_revision_ids=(revision.revision_id,),
        verified_output_witnesses={item.output_ref: digest(item) for item in observations},
    )
    assert rebound.revision_id == revision.revision_id
    return rebound


@pytest.mark.parametrize("archive", ("json", "columnar"))
def test_unreviewed_archive_preserves_correction_lineage_without_training(evidence_dir, archive):
    _, originals, _ = _fixture(evidence_dir, "unreviewed_archive")
    parent = _ordered_history_revision(originals["boundary_ordered"], order=20, label_order=18)
    correction = _ordered_history_revision(parent, order=30, label_order=28, candidate_value=9.)
    latest = _ordered_history_revision(correction, order=40, label_order=38, candidate_value=12.)
    chain = (parent, correction, latest)
    history = MetaHistory(max_revisions=len(chain))
    audit_records = []
    for revision in chain:
        payload = dumps_revision(revision)
        if archive == "json":
            imported = loads_revision(payload)
        else:
            chunk = retention_chunk(revision, chunk_id="literal-unreviewed-history")
            imported, = restore_chunk(chunk, expected_logical_digest=chunk.logical_digest)
            assert retention_chunk(imported, chunk_id=chunk.chunk_id).logical_digest == chunk.logical_digest
        assert imported.revision_id == revision.revision_id
        assert imported.parent_revision_id == revision.parent_revision_id
        assert imported.verification == "unverified" and imported.training_rows == ()
        assert dumps_revision(imported) == payload
        assert loads_revision(dumps_revision(imported)).verification == "unverified"
        assert history.append(imported) == history.append(imported) == revision.revision_id
        audit_records.append(imported)

    lookup = {"mature_before_cutoff": parent}
    cutoff = {"as_of": parent.revision_available_at, "order": 41}
    audit_snapshot = _snapshot(history, lookup, cutoff)
    assert audit_snapshot.revisions == () and audit_snapshot.training_rows == ()
    # Reviewing the tip alone cannot establish its equal-clock ancestry.
    assert history.append(_cold_revision(latest)) == latest.revision_id
    assert _snapshot(history, lookup, cutoff).training_rows == ()
    for revision, imported in zip(chain, audit_records, strict=True):
        assert history.append(_cold_revision(revision)) == revision.revision_id
        # A later unreviewed copy of the same record leaves the review intact.
        assert history.append(imported) == revision.revision_id
    for order, value in ((21, .3), (31, 9.), (41, 12.)):
        reviewed = _snapshot(history, lookup, cutoff | {"order": order})
        assert [row.raw_forward for row in reviewed.training_rows] == [value]
    assert audit_snapshot.revisions == () and audit_snapshot.training_rows == ()


@pytest.mark.parametrize("after", [10, 20], ids=["inverted", "equal"])
def test_cau10_rejects_backdated_same_clock_correction_including_archive_restore(evidence_dir, after):
    _, originals, _ = _fixture(evidence_dir, "inverted_same_tick")
    parent = _ordered_history_revision(originals["boundary_ordered"], order=20, label_order=18)
    correction = _ordered_history_revision(parent, order=after, label_order=after - 2, candidate_value=9.)
    for handle in (lambda revision: revision, _cold_revision):
        history = MetaHistory()
        history.append(handle(parent))
        with pytest.raises(MetaRecordError, match="publication order must follow its parent"):
            history.append(handle(correction))
        lookup = {"mature_before_cutoff": parent}
        snapshot = _snapshot(history, lookup, {"as_of": parent.revision_available_at, "order": 15})
        assert not snapshot.training_rows
        snapshot = _snapshot(history, lookup, {"as_of": parent.revision_available_at, "order": 21})
        assert [row.raw_forward for row in snapshot.training_rows] == [.3]


@pytest.mark.parametrize(
    "missing, expected_orders",
    [(None, (None, .3, 9., 12.)), ("parent-label", (None, None, None, None)),
     ("parent-order", (None, None, None, None)), ("intermediate-order", (None, .3, .3, .3))],
    ids=["fully-ordered", "missing-parent-label", "missing-parent-order", "missing-intermediate-order"],
)
def test_cau10_ordered_snapshot_requires_available_ancestry_through_multiple_corrections(
    evidence_dir, missing, expected_orders,
):
    _, originals, _ = _fixture(evidence_dir, "ordered_ancestry")
    parent = _ordered_history_revision(
        originals["boundary_ordered"],
        order=None if missing == "parent-order" else 20,
        label_order=None if missing == "parent-label" else 18,
    )
    correction = _ordered_history_revision(
        parent, order=None if missing == "intermediate-order" else 30,
        label_order=28, candidate_value=9.,
    )
    final = _ordered_history_revision(correction, order=40, label_order=38, candidate_value=12.)
    hot, cold = MetaHistory(), MetaHistory()
    for revision in (parent, correction, final):
        hot.append(revision)
        cold.append(_cold_revision(revision))

    clock = parent.revision_available_at
    lookup = {"mature_before_cutoff": parent}
    cutoffs = tuple((clock, order, expected)
                    for order, expected in zip((15, 21, 31, 41), expected_orders, strict=True))
    for as_of, order, expected in (*cutoffs, (clock, None, None),
                                  (clock + pd.Timedelta(1, unit="ns"), None, 12.)):
        query = {"as_of": as_of, "order": order}
        original, restored = (_snapshot(history, lookup, query) for history in (hot, cold))
        assert original.snapshot_id == restored.snapshot_id
        assert [row.raw_forward for row in restored.training_rows] == ([] if expected is None else [expected])


def test_cau10_target_interval_purge_gap(evidence_dir):
    fixture, revisions, history = _fixture(evidence_dir, "purge_gap")
    gap, spec = fixture["purge_gap"], fixture["snapshots"][5]
    view = _snapshot(history, revisions, spec)
    interval = tuple(gap["protected_target_interval"])
    protected = _snapshot(history, revisions, spec, protected_target_intervals=(interval,))
    expected = _expected(revisions, gap["expected_purged_included"])
    _save(evidence_dir, "purge_gap", {
        "status": "PROTECTED_TARGET_INTERVAL_VERIFIED", "historical_gap": gap,
        "snapshot_signature": str(inspect.signature(MetaHistory.snapshot)),
        "revisions": {key: _revision_evidence(value) for key, value in revisions.items()},
        "actual": _view_evidence(view, revisions, spec["included"]),
        "protected": _view_evidence(protected, revisions, gap["expected_purged_included"]),
        "required_purged_rows": expected,
        "required_excluded_rows": _expected(revisions, gap["overlapping_cases_expected_excluded"]),
    })
    _check(view, revisions, spec["included"])
    _check(protected, revisions, gap["expected_purged_included"])
    assert _rows(protected) == expected and protected.snapshot_id != view.snapshot_id
    assert protected.history_permissions["protected_target_intervals"] == (
        tuple(pd.Timestamp(value).isoformat() for value in interval),
    )
    cold = MetaHistory()
    for revision in history._revisions.values():
        cold.append(_cold_revision(revision))
    assert _snapshot(cold, revisions, spec, protected_target_intervals=(interval,)) == protected


def test_cau10_protected_interval_endpoint_ties_and_publication(evidence_dir):
    fixture, revisions, history = _fixture(evidence_dir, "protected-boundary-ties")
    task = revisions["overlap_mature"].task
    tick = pd.Timedelta(1, unit="ns")
    spec = fixture["snapshots"][5]
    # Half-open intervals that merely meet a label boundary do not overlap.
    touching = ((task.forward_start - tick, task.forward_start), (task.forward_end, task.forward_end + tick))
    view = _snapshot(history, revisions, spec, protected_target_intervals=touching)
    assert task.task_id in {revision.task.task_id for revision in view.revisions}
    overlap = ((task.forward_end - tick, task.forward_end),)
    purged = _snapshot(history, revisions, spec, protected_target_intervals=overlap)
    assert task.task_id not in {revision.task.task_id for revision in purged.revisions}
    # The explicit filter only removes labels already qualified by the publication clock.
    early = fixture["snapshots"][0]
    early_default = _snapshot(history, revisions, early)
    early_protected = _snapshot(history, revisions, early, protected_target_intervals=touching)
    assert set(_rows(early_protected)).issubset(_rows(early_default))
    assert early_protected.snapshot_id != early_default.snapshot_id
    with pytest.raises(MetaRecordError, match="positive, ordered and disjoint"):
        _snapshot(history, revisions, spec, protected_target_intervals=(*touching[::-1],))
    with pytest.raises(MetaRecordError, match="aware timestamps"):
        _snapshot(history, revisions, spec, protected_target_intervals=(("2021-01-01", "2021-01-02"),))
