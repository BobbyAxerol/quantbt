"""Original native accounts keep undefined OOS without fabricating ML labels."""
from dataclasses import replace
import json
import random

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_wfo import FinancialWfoExecutionV1
from quantbt.optimization.meta_selection.config import MetaHistoryContext
from quantbt.optimization.meta_selection.history import MetaHistory
from quantbt.wfo_execution import execute_window

from . import test_public_runtime as literal
from .test_meta_public import market
from tools.q121_runtime.wfo163_study_reporting import report_mode4


FLAT_START = pd.Timestamp("2022-05-01T00:00Z").value
FLAT_STOP = pd.Timestamp("2022-06-01T00:00Z").value


@pytest.fixture(autouse=True)
def preserve_fixture_state():
    python, numpy, builds = random.getstate(), np.random.get_state(), list(literal.BUILDS)
    yield
    random.setstate(python)
    np.random.set_state(numpy)
    literal.BUILDS[:] = builds


def run(mode, frame, *, history=None, split="2021-03-01T01:00Z"):
    def prepare(value):
        reference = literal.build(value).request
        operations = []
        for policy in value.policies:
            for at in policy.period.daily_grid:
                if FLAT_START <= at-literal.HOUR < FLAT_STOP:
                    continue
                source = int(frame.loc[pd.Timestamp(at-literal.HOUR, tz="UTC"), "close"]-100.)
                amount = ((3, -2, 4, -1, 2)[at//literal.DAY % 5]+source)*policy.params["scale"]
                if amount:
                    operations.append(FinancialOperation(len(operations)+1, len(operations)+1,
                        "accrue_receivable" if amount > 0 else "accrue_interest",
                        (0, 0, abs(amount)), at-literal.HOUR, at-literal.HOUR))
        return FinancialWfoExecutionV1(request=replace(reference, operations=tuple(operations)))

    owner = replace(literal.provider(), provider_id="undefined-oos-native-v1", build=prepare)

    class Bound(literal.LiteralStrategy):
        pass

    Bound.owner = owner
    execution = QuantBTEndpoint.event_driven(input_mode="orders", profile="optimize",
        backend="rust", accounting_backend="native_currency_v1")
    options = dict(is_subperiods=1, top_is_fraction=.5, flat_min_samples=1,
        use_scalar_trial_scoring=False, financial_retention="score",
        research_retention="full_trial_ledger", metadata=dict(
            deterministic_is_shard_reuse="no_rng_v1",
            financial_undefined_oos_policy="preserve_undefined_v1"))
    if mode != "off":
        options["meta_selection"] = dict(mode=mode, label_observer=True, full_ranking=True,
            min_matured_origins=12, native_batch_policy="require")
    endpoint = QuantBTEndpoint.walk_forward(Bound, split_mode=pd.Timestamp(split),
        split_frequency="monthly", window_mode="rolling", train_window="90D",
        target_mode="event_driven", execution_endpoint=execution, financial_wfo_provider=owner,
        optimization_mode="mode_4_is_only_robust", optimization_schedule="per_fold_causal",
        optuna_trials=4, random_seed=731, optimization_config=options)
    context = MetaHistoryContext(MetaHistory() if history is None else history,
        "q121163-undefined-oos-synthetic", "DECLARED-INCOME", "1h", "mature-v1",
        clock=lambda fold, stage, elapsed: fold.train_index[-1]+pd.Timedelta(
            seconds={"search": 10, "fit": 20, "seal": 30}[stage]))
    result = endpoint.backtest(data=frame, param_ranges={"scale": (1, 3)},
        **({"meta_history": context} if mode != "off" else {}))
    return endpoint, result, context


@pytest.fixture(scope="module")
def runs():
    python, numpy, builds = random.getstate(), np.random.get_state(), list(literal.BUILDS)
    try:
        return {mode: run(mode, market()) for mode in ("off", "shadow", "active")}
    finally:
        random.setstate(python)
        np.random.set_state(numpy)
        literal.BUILDS[:] = builds


def test_off_shadow_active_retain_flat_fold_and_continuous_original_account(runs):
    for mode, (endpoint, result, _) in runs.items():
        wf = result.metadata["walk_forward"]
        table = wf["fold_selection_table"]
        missing = table.loc[table.financial_metric_status == "ZERO_VARIANCE"]
        assert len(table) == 25 and len(missing) == 1
        row = missing.iloc[0]
        assert pd.Timestamp(row.test_start) == pd.Timestamp("2022-05-01T01:00Z")
        assert pd.isna(row.candidate_oos_metric) and pd.isna(row.candidate_decay)
        assert row.selected_params == wf["params_by_fold"][row.fold_id]
        evidence = row.financial_undefined_oos_measurement
        assert evidence["raw_sharpe"] is None and evidence["outcome_status"] == "NO_VARIANCE"
        assert len(evidence["nav"]) == 31 and evidence["returns"] == [0.] * 31
        assert all(evidence["valid"]) and evidence["context"] == "post-selection outer OOS realization"
        json.dumps(evidence, allow_nan=False)
        output = result.metadata["walk_forward_result"].oos_output
        assert len(output.parts) == len(table) and len(wf["params_by_fold"]) == len(table)
        assert all(dict(part.params) == wf["params_by_fold"][fold.fold_id]
            for part, fold in zip(output.parts, result.metadata["walk_forward_result"].folds))
        replay = execute_window(endpoint.config.wfo_execution_config, market(), output)
        np.testing.assert_array_equal(result.score.nav, replay.score.nav)
        np.testing.assert_array_equal(result.native.balance_counts, replay.native.balance_counts)
        if mode != "off":
            meta = wf["meta_selection"]
            flat = [r for r in meta["observed_revisions"] if r.task.origin.value == FLAT_START]
            assert len(flat) == 1 and not flat[0].training_rows
            assert all(o.observation.status.value == "NO_VARIANCE" and o.observation.raw_sharpe is None
                for o in flat[0].outcomes)
            learned = [r for r in meta["records"] if r["meta_proposal_uses_past_matured_forward"]]
            assert learned and min(r["matured_origins"] for r in learned) >= 12
            for snapshot in meta["snapshots"]:
                assert all(row.revision_id != flat[0].revision_id for row in snapshot.training_rows)


def test_shadow_preserves_search_params_and_native_account_with_undefined_fold(runs):
    off, shadow = (runs[mode][1] for mode in ("off", "shadow"))
    wa, wb = (r.metadata["walk_forward"] for r in (off, shadow))
    assert wa["params_by_fold"] == wb["params_by_fold"]
    pd.testing.assert_frame_equal(wa["trial_table"], wb["trial_table"])
    np.testing.assert_array_equal(off.score.nav, shadow.score.nav)


def test_mature_undefined_policy_future_mutation_keeps_prior_decision(runs):
    cutoff = pd.Timestamp("2022-05-01T00:00Z")
    frame = market().loc[:"2022-07-01T00:00Z"].copy()
    historical = tuple(r for r in runs["shadow"][2].history._revisions.values()
        if r.task.origin < cutoff)

    def replay(data):
        history = MetaHistory()
        for revision in historical:
            history.append(revision)
        return run("active", data, history=history, split="2022-05-01T01:00Z")[1]

    original = replay(frame)
    frame.loc[frame.index > cutoff, "close"] += 17.
    changed = replay(frame)
    a, b = (r.metadata["walk_forward"]["meta_selection"] for r in (original, changed))
    assert a["records"][0]["meta_proposal_uses_past_matured_forward"]
    for key in ("family_id", "selected_evaluation_id", "selected_params", "training_snapshot_id"):
        assert a["records"][0][key] == b["records"][0][key]
    assert a["tasks"][0].candidates == b["tasks"][0].candidates
    assert not np.array_equal(original.score.nav, changed.score.nav)


def test_original_report_keeps_undefined_origin_in_support_denominator(runs, tmp_path):
    result = runs["active"][1]
    support = report_mode4(result, tmp_path)
    detail = json.loads((tmp_path/"decision-report.json").read_text())
    rows = detail["payload"]["rows"]
    flat = [r for r in rows if pd.Timestamp(r["origin"]).value == FLAT_START]
    assert len(flat) == 1 and flat[0]["status"] == "OBSERVED"
    assert all(flat[0]["policies"][p]["measurement_status"] != "VALID" for p in ("native", "applied"))
    assert support["paired_origins"] < len(rows)
    assert support["total_calendar_origins"] == len(rows)
    assert flat[0]["fold_id"] in support["missing_paired_fold_ids"]
