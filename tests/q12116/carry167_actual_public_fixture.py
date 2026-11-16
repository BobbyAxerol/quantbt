"""Constructor-valid authored metadata, not fitted models or financial evidence.

Twelve tiny origins satisfy the default RidgeSettings support count. All metric,
scaler, Gram, coefficient and prediction values are authored independently, not
computed by a learner. Constructor-required reviewed_import tags confer no
market/provenance authority on these synthetic records. No WFO facade is loaded.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from quantbt.core.financial_wfo import FinancialWfoProviderV1
from quantbt.optimization.meta_selection.descriptors import (
    DescriptorSchema, OriginBalancedStandardizer,
)
from quantbt.optimization.meta_selection.history import HistorySnapshot, SealedTaskRevision
from quantbt.optimization.meta_selection.model import (
    MetaModelArtifact, RidgeSettings, scaler_payload, schema_payload,
)
from quantbt.optimization.meta_selection.numerics import NumericLimits
from quantbt.optimization.meta_selection.panel import FrozenLabelPanel
from quantbt.optimization.meta_selection.records import (
    CandidateForwardRecord, CandidateISRecord, CandidateRoleRef,
    CompatibilityFamily, MetaTask, MetricContract, MetricObservation, OutcomeStatus,
)
from quantbt.optimization.meta_selection.selection import MetaSelectionDecision


SCOPE = "AUTHORED_CONSTRUCTOR_AND_PUBLIC_TYPE_DISPATCH_ONLY_NOT_FITTED_OR_FINANCIAL"
ECONOMICS = "a" * 64
HOUR = pd.Timedelta(hours=1)


def forbidden_provider_build(*args, **kwargs):
    raise AssertionError("AUTHORED_PROVIDER_BUILD_MUST_NOT_EXECUTE")


def _observation(family, start, end, raw):
    return MetricObservation(
        status=OutcomeStatus.VALID, raw_sharpe=raw, activity_count=2,
        sample_count=4, sample_std=0.25, metric_contract_id=family.metric_contract_id,
        economics_id=family.economics_id, window_start=start, window_end=end,
        input_frontier=end, initial_capital=10000.0, initial_mark_equity=10000.0,
        output_ref="authored-not-an-account", input_signature="authored-input",
        verification="reviewed_import",
    )


def _task(family, origin, ordinal):
    candidates = tuple(
        CandidateISRecord(
            evaluation_id=f"authored-evaluation-{ordinal}-{i}",
            candidate_id=f"authored-candidate-{i}", native_trial_id=i,
            requested_params=dict(funding_lookback=3 + 3 * i),
            effective_params=dict(funding_lookback=3 + 3 * i), objective=1.0 + i,
            observation=_observation(family, origin - 2 * HOUR, origin - HOUR, 1.0 + i),
            resolved_at=origin, optional_is_features=dict(scope=SCOPE, optional=None),
        )
        for i in range(2)
    )
    anchor = candidates[0].evaluation_id
    return MetaTask(
        family=family, corpus_id="authored-corpus", run_id="authored-run",
        origin=origin, is_start=origin - 2 * HOUR, is_end=origin - HOUR,
        forward_start=origin + HOUR, forward_end=origin + 2 * HOUR,
        data_cutoff=origin, resolved_fold_seed=731, candidates=candidates,
        anchor_candidate_evaluation_id=anchor,
        roles=(CandidateRoleRef("native_anchor", "authored-anchor-policy", anchor),),
        search_completed_at=origin, anchor_selected_at=origin,
        decision_sealed_at=origin, first_forward_action_at=origin + HOUR,
        wall_generated_at=pd.Timestamp("2022-01-01", tz="UTC"),
        clock_mode="historical_replay", outcome_origin="authored-forward",
        research_exposure="authored-exposure", sampling_provenance=dict(scope=SCOPE),
    )


def _revision(task):
    members = tuple(c.evaluation_id for c in task.candidates)
    panel = FrozenLabelPanel(
        task_id=task.task_id, base_members=members, required_members=members,
        extra_union_members=(), sealed_at=task.decision_sealed_at,
        quota_roles=(("anchor", members[0]), ("top", members[1])),
    )
    available = task.forward_end + HOUR
    outcomes = tuple(
        CandidateForwardRecord(
            task_id=task.task_id, evaluation_id=c.evaluation_id,
            observation=_observation(task.family, task.forward_start, task.forward_end, 0.5 + i),
            label_available_at=available, reporting_lag_seconds=3600.0,
            publication_order=i,
        )
        for i, c in enumerate(task.candidates)
    )
    return SealedTaskRevision(
        task=task, panel=panel, outcomes=outcomes, revision_available_at=available,
        publication_order=2, verification="reviewed_import",
    )


@dataclass(frozen=True)
class ActualPublicFixture:
    metric: MetricContract
    descriptor: DescriptorSchema
    scaler: OriginBalancedStandardizer
    task: MetaTask
    empty_snapshot: HistorySnapshot
    snapshot: HistorySnapshot
    model: MetaModelArtifact
    decision: MetaSelectionDecision
    provider: FinancialWfoProviderV1
    empty_frame: pd.DataFrame
    frame: pd.DataFrame
    wfo_metadata: dict
    result_metadata: dict


def actual_public_fixture():
    descriptor = DescriptorSchema(
        dict(funding_lookback=(3, 6, 3)), native_policy="reference",
    )
    metric = MetricContract("authored-sharpe", "authored-activity")
    family = CompatibilityFamily(
        strategy_id="authored-carry", parameter_schema_id=descriptor.space.identity,
        descriptor_schema_id=descriptor.schema_id, instrument_id="authored-instrument",
        timeframe="1h", window_policy_id="authored-tiny-window", metric_contract_id=metric.metric_id,
        economics_id=ECONOMICS, scorer_contract_id="authored-score",
        anchor_policy_id="authored-anchor-policy", sampler_policy_id="authored-no-sampler",
        account_policy_id="authored-no-account",
    )
    revisions = tuple(
        _revision(_task(family, pd.Timestamp("2020-01-01", tz="UTC") + pd.Timedelta(days=3 * i), i))
        for i in range(12)
    )
    as_of = pd.Timestamp("2021-01-01", tz="UTC")
    permissions = dict(
        family_id=family.family_id, authorized_corpora=("authored-corpus",),
        outcome_origins=("authored-forward",), research_exposures=("authored-exposure",),
        information_as_of=as_of, snapshot_order=3,
    )
    empty_snapshot = HistorySnapshot(**permissions, revisions=())
    snapshot = HistorySnapshot(**permissions, revisions=revisions)
    d = len(descriptor.feature_names)
    scaler = OriginBalancedStandardizer(
        schema_id=descriptor.schema_id, training_snapshot_id=snapshot.snapshot_id,
        feature_names=descriptor.feature_names, numeric_columns=descriptor.numeric_columns,
        mean=np.zeros(d), scale=np.ones(d), constant=np.zeros(d, dtype=bool),
        observed=np.ones(d, dtype=bool),
    )
    model = MetaModelArtifact(
        family_id=family.family_id, training_snapshot_id=snapshot.snapshot_id,
        information_as_of=as_of, fit_completed_at=as_of + HOUR,
        wall_generated_at=pd.Timestamp("2022-01-01", tz="UTC"), clock_mode="historical_replay",
        history_permissions=dict(
            corpora=snapshot.authorized_corpora, cohorts=snapshot.outcome_origins,
            exposures=snapshot.research_exposures, snapshot_order=snapshot.snapshot_order,
        ),
        revision_references=tuple((r.task.task_id, r.revision_id, r.content_digest) for r in revisions),
        fit_row_references=tuple(
            (r.task.task_id, r.revision_id, r.task.candidates[1].evaluation_id, 1.0)
            for r in revisions
        ),
        origin_count=12, schema=schema_payload(descriptor), scaler=scaler_payload(scaler),
        settings=RidgeSettings(), numeric_limits=NumericLimits(), coefficients=(0.0,) * d,
        reference_gram=tuple(tuple(10.0 if i == j else 0.0 for j in range(d)) for i in range(d)),
        reference_b=(0.0,) * d,
        diagnostics=dict(scope=SCOPE, condition=1.0, relative_residual=0.0),
        backend=dict(scope=SCOPE, ffi_calls=0, fitted=False),
    )
    task = _task(family, as_of + pd.Timedelta(days=1), "current")
    anchor, candidate = task.candidates
    predictions = tuple(
        dict(evaluation_id=c.evaluation_id, candidate_id=c.candidate_id,
             raw_is=c.observation.raw_sharpe, yhat=y, qhat=q, distance=distance, eligible=True)
        for c, y, q, distance in ((anchor, 0.0, 0.0, 0.0), (candidate, -0.25, 1.25, 1.0))
    )
    decision = MetaSelectionDecision(
        task_id=task.task_id, anchor_evaluation_id=anchor.evaluation_id,
        proposed_evaluation_id=candidate.evaluation_id, actual_evaluation_id=candidate.evaluation_id,
        proposed_params=dict(candidate.effective_params), raw_best_evaluation_id=candidate.evaluation_id,
        model_id=model.model_id, training_snapshot_id=snapshot.snapshot_id,
        information_as_of=as_of, fit_completed_at=model.fit_completed_at,
        decision_sealed_at=task.decision_sealed_at, ready_at=task.first_forward_action_at,
        clock_mode="historical_replay", mode="active", status="META_MODEL_PROPOSAL",
        predictions=predictions, tie_set=(candidate.evaluation_id,),
        ranked_ids=(candidate.evaluation_id, anchor.evaluation_id),
        guard=dict(epsilon=0.1, tie_tolerance=1e-10), numeric=dict(scope=SCOPE, ffi_calls=0),
    )
    provider = FinancialWfoProviderV1(
        provider_id="authored-no-execution-provider", economics_id=ECONOMICS,
        build=forbidden_provider_build,
    )
    index = pd.date_range(task.forward_start, periods=2, freq="h", name="observed_at")
    frame = pd.DataFrame({
        "fold_id": pd.array([0, None], dtype="Int64"),
        "status": pd.array(["AUTHORED", None], dtype="string[python]"),
        "score": [-0.0, float("nan")], "risk_schema": [None, None],
    }, index=index)
    frame.columns.name = "authored_fields"
    frame.attrs = dict(scope=SCOPE)
    empty = frame.iloc[:0].copy()
    wfo_metadata = dict(
        params_by_fold={0: dict(funding_lookback=6), 7: dict(funding_lookback=3)},
        fold_selection_table=frame, inner_fold_table=empty,
    )
    result_metadata = dict(
        reporting_numeraire="currency:0", currency_units=((0, "0.01", "half_even"),),
        instrument_units=((0, 0, "0.001", "1", "linear", "positive"),),
        risk_schema=None, risk_execution_status="NOT_REQUESTED", risk_configuration_json=None,
    )
    return ActualPublicFixture(
        metric, descriptor, scaler, task, empty_snapshot, snapshot, model, decision,
        provider, empty, frame, wfo_metadata, result_metadata,
    )


def public_meta_rows(fixture):
    """Same row schemas as export_public; no runtime/tap completion is asserted."""
    return {
        "public_meta_models": [dict(key=fixture.model.model_id, payload=fixture.model)],
        "public_meta_tasks": [dict(ordinal=0, payload=fixture.task)],
        "public_meta_snapshots": [dict(ordinal=0, payload=fixture.empty_snapshot),
                                  dict(ordinal=1, payload=fixture.snapshot)],
        "public_meta_observed_revisions": [dict(ordinal=0, payload=fixture.snapshot.revisions[0])],
        "public_meta_records": [dict(ordinal=0, payload=dict(
            fold_id=0, task_id=fixture.task.task_id, proposal=fixture.decision,
            training_snapshot_id=fixture.snapshot.snapshot_id,
        ))],
        "public_wfo_metadata": [dict(key=k, payload=v) for k, v in fixture.wfo_metadata.items()],
        "public_result_metadata": [dict(key=k, payload=v) for k, v in fixture.result_metadata.items()],
    }
