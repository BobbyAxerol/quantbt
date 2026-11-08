"""Actual mature runner controls, not a public-alpha economic experiment."""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_wfo import FinancialWfoExecutionV1
from quantbt.core.financial_replay import FinancialOperation
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.optimization.meta_selection.config import MetaHistoryContext
from quantbt.optimization.meta_selection.history import MetaHistory
from quantbt.optimization.meta_selection.observer import market_signature

from .test_public_runtime import DAY, HOUR, build, provider


def market():
    index = pd.date_range("2019-01-01T01:00Z", "2023-04-01T00:00Z", freq="h")
    return pd.DataFrame({"close": 100.+np.arange(len(index)) % 7}, index=index)


def execute(mode, frame, *, history=None, split="2021-03-01T01:00Z",
            clock=None, financial_provider=None):
    def prepare(value):
        request = build(value).request
        operations = []
        for policy in value.policies:
            for at in policy.period.daily_grid:
                # This fixture posts declared receivable/interest facts; it is
                # deliberately not an alpha or a claim of profitable trading.
                source = float(frame.loc[pd.Timestamp(at-HOUR, tz="UTC"), "close"])
                amount = ((3,-2,4,-1,2)[at//DAY % 5]+int(source-100.))*policy.params.get("scale",1)
                if amount:
                    operations.append(FinancialOperation(len(operations)+1, len(operations)+1,
                        "accrue_receivable" if amount > 0 else "accrue_interest", (0,0,abs(amount)),
                        at-HOUR, at-HOUR))
        return FinancialWfoExecutionV1(request=replace(request, operations=tuple(operations)))
    owner = replace(provider(), build=prepare) if financial_provider is None else financial_provider
    class DeclaredFacts:
        def build_signal(self, *, data, params, train_index, test_index, fold):
            return FinancialWfoWindowV1(route="event_driven", index=test_index, provider=owner,
                params=params, interval_ns=HOUR, source_signature=market_signature(data, test_index))
    execution = QuantBTEndpoint.event_driven(input_mode="orders", profile="optimize", backend="rust",
        accounting_backend="native_currency_v1")
    options = dict(is_subperiods=1, top_is_fraction=.5, flat_min_samples=1,
        use_scalar_trial_scoring=False, financial_retention="score",
        metadata={"deterministic_is_shard_reuse":"no_rng_v1"})
    if mode != "off":
        options["meta_selection"] = dict(mode=mode, label_observer=True, full_ranking=True,
            min_matured_origins=12, native_batch_policy="require")
    endpoint = QuantBTEndpoint.walk_forward(DeclaredFacts, split_mode=pd.Timestamp(split),
        split_frequency="monthly", window_mode="rolling", train_window="90D", target_mode="event_driven",
        execution_endpoint=execution, financial_wfo_provider=owner,
        optimization_mode="mode_4_is_only_robust", optimization_schedule="per_fold_causal",
        optuna_trials=8, random_seed=731, optimization_config=options)
    context = MetaHistoryContext(MetaHistory() if history is None else history,
        "q121163-synthetic", "DECLARED-INCOME", "1h", "mature-v1",
        clock=clock if clock is not None else lambda fold, stage, elapsed: fold.train_index[-1]+pd.Timedelta(
            seconds={"search":10,"fit":20,"seal":30}[stage]))
    result = endpoint.backtest(data=frame, param_ranges={"scale":(1,3)},
        **({"meta_history":context} if mode != "off" else {}))
    return endpoint, result, context


@pytest.fixture(scope="module")
def runs():
    frame = market()
    return {mode:execute(mode, frame) for mode in ("off", "shadow", "active")}


def test_mature_financial_runner_really_fits_and_ranks_without_legacy_label_family(runs):
    for mode in ("shadow", "active"):
        result = runs[mode][1]
        meta = result.metadata["walk_forward"]["meta_selection"]
        learned = [row for row in meta["records"] if row["meta_proposal_uses_past_matured_forward"]]
        assert learned and min(row["matured_origins"] for row in learned) >= 12
        assert all(row["final_selection_reason"] == "META_MODEL_PROPOSAL" for row in learned)
        assert meta["observer_failures"] == 0
        assert meta["domain_adapter"]["domain"] == "financial"
        assert meta["domain_adapter"]["financial_replays"] == 0
        assert all(not row["current_outer_oos_used_for_selection"] for row in meta["records"])


def test_shadow_preserves_original_pools_applied_params_and_continuous_account(runs):
    a, b = (runs[mode][1] for mode in ("off", "shadow"))
    for field in ("balance_counts", "position_lots", "position_basis"):
        np.testing.assert_array_equal(getattr(a.native, field), getattr(b.native, field))
    np.testing.assert_array_equal(a.score.nav, b.score.nav)
    wa, wb = a.metadata["walk_forward"], b.metadata["walk_forward"]
    assert wa["params_by_fold"] == wb["params_by_fold"]
    pd.testing.assert_frame_equal(wa["trial_table"], wb["trial_table"])


def test_future_price_mutation_preserves_earlier_mature_pool_snapshot_and_decision(runs):
    # Compare one mature decision using the SAME sealed historical revisions.
    # Re-running history would create different measured publication receipts,
    # so equality of their content-addressed snapshot IDs would be meaningless.
    cutoff = pd.Timestamp("2022-04-01T00:00Z")
    frame = market().loc[:"2022-05-01T00:00Z"].copy()
    historical = tuple(revision for revision in runs["shadow"][2].history._revisions.values()
        if revision.task.origin < cutoff)
    def replay(data):
        history = MetaHistory()
        for revision in historical:
            history.append(revision)
        return execute("active", data, history=history, split="2022-04-01T01:00Z")[1]
    original = replay(frame)
    frame.loc[frame.index > cutoff,"close"] += 17.
    changed = replay(frame)
    left, right = (result.metadata["walk_forward"]["meta_selection"] for result in (original, changed))
    protected = [0]
    assert any(left["records"][i]["meta_proposal_uses_past_matured_forward"] for i in protected)
    for i in protected:
        for key in ("family_id", "selected_evaluation_id", "selected_params", "training_snapshot_id"):
            assert left["records"][i][key] == right["records"][i][key]
        assert left["tasks"][i].candidates == right["tasks"][i].candidates
    # A mutation in permitted later facts must actually change financial data.
    assert not np.array_equal(original.score.nav, changed.score.nav)


def test_shared_study_report_reads_actual_mature_native_evidence(runs, tmp_path):
    import json
    from tools.q121_runtime.wfo163_study import ArchivedHistory
    from tools.q121_runtime.wfo163_study_archive import StudyEvidenceArchive
    from tools.q121_runtime.wfo163_study_reporting import report_mode4
    archive = StudyEvidenceArchive(tmp_path/"evidence", maximum_bytes=4*1024**2, codec="xz")
    history = ArchivedHistory(archive, tmp_path)
    revision = runs["active"][1].metadata["walk_forward"]["meta_selection"]["observed_revisions"][0]
    history.append(revision)
    assert archive.read("revision:"+revision.revision_id).row_count > 0
    assert json.loads((tmp_path/"origin-00.json").read_text())["revision_id"] == revision.revision_id
    support = report_mode4(runs["active"][1], tmp_path)
    detail = json.loads((tmp_path/"decision-report.json").read_text())
    assert support["learned_origins"] > 0 and support["minimum_actual_matured_before_fit"] >= 12
    assert detail["payload"]["rows"]
    assert (tmp_path/"decision-report.md").stat().st_size > 0
    assert support["uncertainty"] == "NOT_ESTIMATED_NO_REGISTERED_CI_PROTOCOL"
