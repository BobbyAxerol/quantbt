"""Bounded native financial M01--M05 controls, not empirical alpha evidence.

Label/archive corrections below test generic history rights with deliberately
synthetic labels. Separate mark/FX/funding controls change actual native facts;
the caller's feature frame is not their financial valuation authority.
"""
from dataclasses import dataclass, replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import FinancialInstrument, FinancialPrice
from quantbt.core.financial_wfo import (
    FinancialWfoExecutionV1, FinancialWfoPeriodV1, FinancialWfoPolicyV1,
    FinancialWfoProviderV1,
)
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.order_risk_observations import OrderRiskObservationPlan
from quantbt.core.risk import MarginParameters, RiskFrame, RiskProfile, RiskRequest
from quantbt.optimization.meta_selection.artifacts import dumps_model, loads_model
from quantbt.optimization.meta_selection.common import MetaRecordError
from quantbt.optimization.meta_selection.descriptors import DescriptorSchema
from quantbt.optimization.meta_selection.financial_metrics import FinancialMetricAdapterV1
from quantbt.optimization.meta_selection.history import MetaHistory
from quantbt.optimization.meta_selection.observer import canonical_metric_contract
from quantbt.optimization.meta_selection.panel import freeze_panel
from quantbt.optimization.meta_selection.records import OutcomeStatus
from quantbt.optimization.meta_selection.runtime import PublicISPoolCapture

from .test_meta_public import execute, market
from .test_public_runtime import DAY, HOUR, build


CUTOFF = pd.Timestamp("2022-04-01T00:00Z")
SPLIT = "2022-04-01T01:00Z"
END = "2022-05-01T00:00Z"
RANGES = {"scale": (1, 3)}


def replay_clock(fold, stage, elapsed):
    return fold.train_index[-1]+pd.Timedelta(seconds={"search": 10, "fit": 20, "seal": 30}[stage])


def clone_history(revisions, *, reverse=False):
    history = MetaHistory()
    for revision in reversed(revisions) if reverse else revisions:
        history.append(revision)
    return history


def financial_facts(frame):
    return tuple((int(at.value)-HOUR, str(float(frame.loc[at-pd.Timedelta(hours=1), "close"])),
        str(10+int(at.value)//DAY % 3), ".01" if int(at.value)//DAY % 2 else "-.02")
        for at in frame.index if at.hour == 0)


def facts_provider(facts):
    """Existing native carry/risk sources, with literal opening exposures.

    There is no matching/fill-feedback claim: the independent account starts
    with two linear lots and ten foreign-currency units. Daily income is the
    existing scale fixture; mark, FX and funding remain distinct native events.
    """
    def prepare(value):
        request = build(value).request
        start, end = value.period.opening_at_ns, value.period.closing_at_ns
        fx = (FinancialPrice(1., start, start, maximum_age_ns=3650*DAY),
              FinancialPrice(10., start, start, maximum_age_ns=DAY))
        marks = (FinancialPrice(100., start, start, maximum_age_ns=DAY),)
        risk = RiskRequest(frame=RiskFrame(start, 0, fx, marks), profiles=(
            RiskProfile(0, 121163, 1, start, start, 3650*DAY, "gross", (),
                MarginParameters(1., .005)),))
        events = []

        def event(kind, payload, at, **fields):
            identifier = 1_000_000+len(events)
            events.append(CarryEvent(identifier, kind, payload, at, at, 17, len(events)+1,
                received_at=at, **fields))
            return identifier

        for at, mark, conversion, rate in facts:
            if start < at <= end:
                event("mark", (0, DAY), at, reference=mark)
                event("fx", (1, DAY), at, reference=conversion)
                entitlement = event("funding_entitlement", (0, 0, 0), at, reference=mark)
                event("funding_payment", (entitlement,), at, rate=rate)
        request = replace(request, fx=fx, marks=marks,
            instruments=(FinancialInstrument(0, "1"),),
            opening_positions=((0, 0, 2, 100., 0),),
            opening_balances=(*request.opening_balances, (0, 1, (10, 0, 0, 0, 0, 0, 0))),
            order_bundle=replace(request.order_bundle, initial_risk=risk,
                risk_observation_plan=OrderRiskObservationPlan()),
            carry_bundle=CarryBundle(tuple(events)))
        return FinancialWfoExecutionV1(request=request)

    period = FinancialWfoPeriodV1(opening_at_ns=0, closing_at_ns=2*DAY,
        first_action_at_ns=HOUR, interval_ns=HOUR)
    reference = prepare(SimpleNamespace(period=period, policies=(
        FinancialWfoPolicyV1(period=period, params={"scale": 1}),), retention="score")).request
    return FinancialWfoProviderV1(provider_id="q121163-mature-native-facts-v1",
        economics_id=financial_wfo_economics_identity(reference), build=prepare)


@dataclass(frozen=True)
class IsolationCase:
    frame: pd.DataFrame
    facts: tuple
    history: tuple
    mature: tuple


@pytest.fixture(scope="module")
def isolation():
    # Fifteen bounded monthly origins, eight attempts each. Future archive
    # entries remain physically present in memory, not prefiltered away.
    frame = market().loc[:"2022-06-01T00:00Z"].copy()
    facts = financial_facts(frame)
    historical = execute("shadow", frame, clock=replay_clock,
        financial_provider=facts_provider(facts))
    revisions = tuple(historical[2].history._revisions.values())
    mature = execute("active", frame.loc[:END].copy(), history=clone_history(revisions),
        split=SPLIT, clock=replay_clock, financial_provider=facts_provider(facts))
    return IsolationCase(frame, facts, revisions, mature)


def replay(case, *, history=None, frame=None, facts=None, clock=None):
    return execute("active", case.frame.loc[:END].copy() if frame is None else frame,
        history=clone_history(case.history) if history is None else history, split=SPLIT,
        clock=replay_clock if clock is None else clock,
        financial_provider=facts_provider(case.facts if facts is None else facts))


def meta(run):
    return run[1].metadata["walk_forward"]["meta_selection"]


def fitted_model(run):
    values = meta(run)
    record = values["records"][0]
    assert record["final_selection_reason"] == "META_MODEL_PROPOSAL", record
    model_id = record["proposal"].model_id
    assert model_id in values["models"], record
    return values["models"][model_id]


def current_revision(run):
    task = meta(run)["tasks"][0]
    return next(r for r in run[2].history._revisions.values() if r.task.task_id == task.task_id)


def assert_account_equal(left, right):
    for name in ("balance_keys", "balance_counts", "position_keys", "position_lots", "position_basis"):
        np.testing.assert_array_equal(getattr(left[1].native, name), getattr(right[1].native, name),
            err_msg=name)
    for name in ("nav", "returns", "unit_nav", "end_times_ns", "valid"):
        np.testing.assert_array_equal(getattr(left[1].score, name), getattr(right[1].score, name),
            err_msg=name)


def assert_decision_equal(left, right, *, reordered_pool=False):
    a, b = meta(left), meta(right)
    assert a["snapshots"][0] == b["snapshots"][0]
    for name in ("family_id", "training_snapshot_id", "training_revision_ids", "matured_origins",
            "eligible_is_pool_size", "native_selected_evaluation_id", "selected_evaluation_id",
            "selected_params", "panel_members", "final_selection_reason", "search_completed_at",
            "fit_completed_at", "decision_sealed_at", "effective_at"):
        assert a["records"][0][name] == b["records"][0][name], name
    x, y = (values["records"][0]["proposal"] for values in (a, b))
    for name in ("predictions", "ranked_ids", "tie_set", "guard"):
        assert getattr(x, name) == getattr(y, name), name
    x, y = a["tasks"][0], b["tasks"][0]
    assert x.anchor_candidate_evaluation_id == y.anchor_candidate_evaluation_id
    if reordered_pool:
        assert {c.evaluation_id: c for c in x.candidates} == {c.evaluation_id: c for c in y.candidates}
    else:
        assert x.candidates == y.candidates
    x, y = fitted_model(left), fitted_model(right)
    assert replace(x, wall_generated_at=y.wall_generated_at) == y


def corrected_outcomes(revision, amount):
    # Nonuniform, non-anchor changes cannot cancel in the relative Y target.
    return tuple(replace(outcome, observation=replace(outcome.observation,
        raw_sharpe=outcome.observation.raw_sharpe+amount*(i+1)))
        if outcome.evaluation_id != revision.task.anchor_candidate_evaluation_id
        and outcome.observation.status is OutcomeStatus.VALID else outcome
        for i, outcome in enumerate(revision.outcomes))


def test_real_financial_fit_has_twelve_valid_origins_and_ranks_the_full_pool(isolation):
    run = isolation.mature
    values = meta(run)
    task, record, snapshot = values["tasks"][0], values["records"][0], values["snapshots"][0]
    proposal, model = record["proposal"], fitted_model(run)
    assert task.data_cutoff == CUTOFF
    assert snapshot.origin_count >= 12
    assert len({r.task.origin for r in snapshot.revisions if r.training_rows}) == snapshot.origin_count
    assert model.origin_count == snapshot.origin_count == record["matured_origins"]
    assert model.settings.min_matured_origins == 12 and model.settings.lambda_reg == 10.
    assert not model.diagnostics["support_override"]
    assert record["final_selection_reason"] == "META_MODEL_PROPOSAL"
    assert record["past_matured_forward_used_for_selection"]
    assert not record["current_outer_oos_used_for_selection"]
    pool_ids = {c.evaluation_id for c in task.candidates}
    assert len(pool_ids) > 1
    assert {p["evaluation_id"] for p in proposal.predictions} == pool_ids
    assert set(proposal.ranked_ids) == pool_ids and len(proposal.ranked_ids) == len(pool_ids)
    assert proposal.ranked_ids[0] == record["selected_evaluation_id"]
    assert all(p["yhat"] is not None for p in proposal.predictions)
    assert task.data_cutoff < task.search_completed_at < model.fit_completed_at
    assert model.fit_completed_at < task.decision_sealed_at < task.first_forward_action_at
    selected = next(c for c in task.candidates if c.evaluation_id == record["selected_evaluation_id"])
    assert run[1].metadata["walk_forward"]["params_by_fold"][0] == dict(selected.effective_params)
    assert values["observer_failures"] == 0
    assert values["domain_adapter"]["domain"] == "financial"
    assert values["domain_adapter"]["metric_authority"] == "original_native_financial_daily_nav_v1"
    assert task.family.metric_contract_id == FinancialMetricAdapterV1().contract.metric_id
    assert task.family.metric_contract_id != canonical_metric_contract().metric_id
    assert run[1].metadata["backend"] == "rust"
    assert run[1].score.status.value == "VALID"
    assert run[1].native.position_lots.tolist() == [2]
    assert run[1].metadata["walk_forward"]["prepared_scoring_cache"]["financial_delegate_calls"] > 0
    assert all(c.observation.verification == "original_result" for c in task.candidates)
    assert all(r.task.task_id != task.task_id for r in snapshot.revisions)
    for revision in snapshot.revisions:
        assert revision.revision_available_at < CUTOFF
        assert all(o.label_available_at < CUTOFF for o in revision.outcomes)
        assert all(row.candidate_evaluation_id != row.anchor_evaluation_id for row in revision.training_rows)
        if revision.training_rows:
            assert sum(row.origin_weight for row in revision.training_rows) == pytest.approx(1.)


@pytest.mark.parametrize("change_archive", [False, True], ids=["labels", "anchors-and-candidates"])
def test_unavailable_labels_and_archive_cannot_enter_real_fit(isolation, change_archive):
    revisions, unavailable_ids = [], set()
    for revision in isolation.history:
        if revision.revision_available_at >= CUTOFF:
            outcomes = corrected_outcomes(revision, 1000.)
            if change_archive:
                anchor = next(c for c in revision.task.candidates
                    if c.evaluation_id != revision.task.anchor_candidate_evaluation_id)
                candidates = tuple(replace(c, objective=c.objective+100.,
                    observation=replace(c.observation, raw_sharpe=c.observation.raw_sharpe+100.))
                    for c in reversed(revision.task.candidates))
                task = replace(revision.task, candidates=candidates,
                    anchor_candidate_evaluation_id=anchor.evaluation_id,
                    roles=tuple(replace(role, evaluation_id=anchor.evaluation_id)
                        if role.role == "native_anchor" else role for role in revision.task.roles))
                panel = freeze_panel(task, DescriptorSchema(RANGES), sealed_at=task.decision_sealed_at)
                by_id = {o.evaluation_id: replace(o, task_id=task.task_id) for o in outcomes}
                revision = replace(revision, task=task, panel=panel,
                    outcomes=tuple(by_id[eid] for eid in panel.members))
            else:
                revision = replace(revision, outcomes=outcomes)
            unavailable_ids.add(revision.revision_id)
        revisions.append(revision)
    assert unavailable_ids
    changed = replay(isolation, history=clone_history(revisions))
    assert unavailable_ids.isdisjoint(meta(changed)["records"][0]["training_revision_ids"])
    assert_decision_equal(isolation.mature, changed)
    assert_account_equal(isolation.mature, changed)


def test_actual_fitted_financial_model_is_unavailable_before_fit_completion(isolation):
    model = fitted_model(isolation.mature)
    encoded = dumps_model(model)
    assert model.origin_count >= 12 and model.fit_completed_at > CUTOFF
    for frontier in (CUTOFF, model.fit_completed_at-pd.Timedelta(nanoseconds=1)):
        with pytest.raises(MetaRecordError, match="NOT_YET_AVAILABLE"):
            loads_model(encoded, expected_model_id=model.model_id, available_as_of=frontier)
    assert loads_model(encoded, expected_model_id=model.model_id,
        available_as_of=model.fit_completed_at) == model


def test_correction_published_during_search_cannot_change_frozen_fit(isolation):
    history = clone_history(isolation.history)
    parent = next(r for r in isolation.history if r.training_rows and r.revision_available_at < CUTOFF)
    correction = replace(parent, outcomes=corrected_outcomes(parent, 4.),
        revision_available_at=CUTOFF+pd.Timedelta(seconds=5), parent_revision_id=parent.revision_id,
        correction_reason="synthetic late reconciliation, not a new measured financial label")
    added = []

    def clock(fold, stage, elapsed):
        if stage == "search" and not added:
            history.append(correction)
            added.append(correction.revision_id)
        return replay_clock(fold, stage, elapsed)

    changed = replay(isolation, history=history, clock=clock)
    assert added == [correction.revision_id]
    captured = meta(changed)["snapshots"][0]
    assert parent.revision_id in {r.revision_id for r in captured.revisions}
    assert correction.revision_id not in meta(changed)["records"][0]["training_revision_ids"]
    assert_decision_equal(isolation.mature, changed)
    assert_account_equal(isolation.mature, changed)
    later = history.snapshot(family_id=captured.family_id,
        authorized_corpora=captured.authorized_corpora, outcome_origins=captured.outcome_origins,
        research_exposures=captured.research_exposures,
        information_as_of=CUTOFF+pd.Timedelta(seconds=6))
    # The ordinary one-second reporting lag can also mature another origin in
    # these six seconds. Compare replacement against the same later frontier.
    uncorrected_later = clone_history(isolation.history).snapshot(family_id=captured.family_id,
        authorized_corpora=captured.authorized_corpora, outcome_origins=captured.outcome_origins,
        research_exposures=captured.research_exposures,
        information_as_of=later.information_as_of)
    assert correction.revision_id in {r.revision_id for r in later.revisions}
    assert parent.revision_id not in {r.revision_id for r in later.revisions}
    assert later.origin_count == uncorrected_later.origin_count
    assert len(later.training_rows) == len(uncorrected_later.training_rows)
    assert sum(r.task.origin == parent.task.origin for r in later.revisions) == 1
    assert sum(row.origin_weight for row in correction.training_rows) == pytest.approx(1.)


def test_permitted_correction_changes_real_fit_without_double_counting_origin(isolation):
    history = clone_history(isolation.history)
    parent = next(r for r in isolation.history if r.training_rows
        and r.revision_available_at < CUTOFF-pd.Timedelta(days=1))
    correction = replace(parent, outcomes=corrected_outcomes(parent, 5.),
        revision_available_at=CUTOFF-pd.Timedelta(days=1), parent_revision_id=parent.revision_id,
        correction_reason="synthetic permitted reconciliation, not financial outcome evidence")
    assert correction.training_rows != parent.training_rows
    history.append(correction)
    changed = replay(isolation, history=history)
    original, updated = meta(isolation.mature), meta(changed)
    before, after = original["snapshots"][0], updated["snapshots"][0]
    assert updated["records"][0]["final_selection_reason"] == "META_MODEL_PROPOSAL"
    assert correction.revision_id in updated["records"][0]["training_revision_ids"]
    assert parent.revision_id not in updated["records"][0]["training_revision_ids"]
    assert after.origin_count == before.origin_count >= 12
    assert len(after.training_rows) == len(before.training_rows)
    assert sum(r.task.origin == parent.task.origin for r in after.revisions) == 1
    assert sum(row.origin_weight for row in correction.training_rows) == pytest.approx(1.)
    assert fitted_model(isolation.mature).coefficients != fitted_model(changed).coefficients
    assert original["records"][0]["proposal"].predictions != updated["records"][0]["proposal"].predictions
    assert original["tasks"][0].candidates == updated["tasks"][0].candidates


@pytest.mark.parametrize("equal_labels", [False, True], ids=["revision", "labels-and-revision"])
def test_equal_clock_correction_has_no_proven_publication_order(isolation, equal_labels):
    history = clone_history(isolation.history)
    parent = next(r for r in isolation.history if r.training_rows and r.revision_available_at < CUTOFF)
    outcomes = corrected_outcomes(parent, 1000.)
    if equal_labels:
        outcomes = tuple(replace(outcome, label_available_at=CUTOFF) for outcome in outcomes)
    correction = replace(parent, outcomes=outcomes,
        revision_available_at=CUTOFF, parent_revision_id=parent.revision_id,
        correction_reason="synthetic equal-clock publication")
    assert correction.publication_order is None
    history.append(correction)
    changed = replay(isolation, history=history)
    assert correction.revision_id not in meta(changed)["records"][0]["training_revision_ids"]
    assert_decision_equal(isolation.mature, changed)
    assert_account_equal(isolation.mature, changed)


def test_physical_history_order_preserves_fitted_model_and_full_ranking(isolation):
    changed = replay(isolation, history=clone_history(isolation.history, reverse=True))
    assert_decision_equal(isolation.mature, changed)
    assert_account_equal(isolation.mature, changed)


def test_physical_current_pool_order_preserves_explicit_anchor_and_ranking(isolation, monkeypatch):
    original = PublicISPoolCapture.capture
    captured = []

    def reverse_pool(self, **kwargs):
        original(self, **kwargs)
        pool = self.pools[-1]
        captured.append(tuple(c.evaluation_id for c in pool.candidates))
        self.pools[-1] = replace(pool, candidates=tuple(reversed(pool.candidates)))

    monkeypatch.setattr(PublicISPoolCapture, "capture", reverse_pool)
    changed = replay(isolation)
    assert captured and len(captured[0]) > 1
    assert tuple(c.evaluation_id for c in meta(changed)["tasks"][0].candidates) == tuple(reversed(captured[0]))
    assert_decision_equal(isolation.mature, changed, reordered_pool=True)
    assert_account_equal(isolation.mature, changed)


def test_future_caller_frame_is_separate_from_native_financial_facts(isolation):
    frame = isolation.frame.loc[:END].copy()
    frame.loc[frame.index > CUTOFF, "close"] += 17.
    changed = replay(isolation, frame=frame)
    assert_decision_equal(isolation.mature, changed)
    before, after = current_revision(isolation.mature), current_revision(changed)
    assert {o.observation.input_signature for o in before.outcomes} != {
        o.observation.input_signature for o in after.outcomes}
    # This provider deliberately holds native facts fixed. Feature-frame changes
    # alone must not be advertised as mark/FX/funding sensitivity.
    assert_account_equal(isolation.mature, changed)


@pytest.mark.parametrize("field,value", [(1, "140"), (2, "30"), (3, ".03")],
    ids=["native-mark", "native-fx", "native-funding"])
def test_future_financial_facts_preserve_earlier_mature_decision_but_change_real_nav(isolation, field, value):
    facts = tuple(tuple(value if i == field and row[0] > CUTOFF.value else item
        for i, item in enumerate(row)) for row in isolation.facts)
    assert facts != isolation.facts
    changed = replay(isolation, facts=facts)
    assert_decision_equal(isolation.mature, changed)
    before, after = current_revision(isolation.mature), current_revision(changed)
    assert {o.observation.output_ref for o in before.outcomes} != {
        o.observation.output_ref for o in after.outcomes}
    assert {o.observation.input_signature for o in before.outcomes} == {
        o.observation.input_signature for o in after.outcomes}
    assert changed[1].score.status.value == "VALID"
    assert not np.array_equal(isolation.mature[1].score.nav, changed[1].score.nav)
    assert isolation.mature[1].score.opening_nav == changed[1].score.opening_nav
    assert isolation.mature[1].native.position_lots.tolist() == changed[1].native.position_lots.tolist() == [2]


@pytest.mark.parametrize("field,value", [(1, "140"), (2, "30"), (3, ".03")],
    ids=["permitted-mark", "permitted-fx", "permitted-funding"])
def test_permitted_financial_fact_changes_invalidate_actual_is_witness(isolation, field, value):
    at = CUTOFF.value-HOUR
    facts = tuple(tuple(value if i == field and row[0] == at else item
        for i, item in enumerate(row)) for row in isolation.facts)
    assert facts != isolation.facts
    changed = replay(isolation, facts=facts)
    left, right = meta(isolation.mature), meta(changed)
    assert left["snapshots"][0] == right["snapshots"][0]
    assert fitted_model(isolation.mature).coefficients == fitted_model(changed).coefficients
    assert left["tasks"][0].family == right["tasks"][0].family
    a = {dict(c.effective_params)["scale"]: c.observation for c in left["tasks"][0].candidates}
    b = {dict(c.effective_params)["scale"]: c.observation for c in right["tasks"][0].candidates}
    assert a.keys() == b.keys()
    assert all(a[key].input_signature == b[key].input_signature for key in a)
    assert all(a[key].output_ref != b[key].output_ref for key in a)
    assert any(a[key].raw_sharpe != b[key].raw_sharpe for key in a)
