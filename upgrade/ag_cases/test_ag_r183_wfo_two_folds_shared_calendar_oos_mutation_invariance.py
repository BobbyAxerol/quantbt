"""AG183 independent audit: Real Optuna-driven QuantBTEndpoint.walk_forward
(2 monthly folds, FinancialWfoProviderV1, rust + native_currency_v1),
continuous-account literal oracle, fold-2 mutation invariance, and guard.

Run under python -I -B (optuna 4.8.0).

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: mode_4_is_only_robust + per_fold_causal with optuna_trials=4 over 2 monthly
  folds produces len(trial_table)==8, n_folds==2, financial_delegate_calls>0,
  full_report()["raw_sharpe"]==result.score.raw_sharpe, daily_observations==59.
- H2: Fixed-params continuous deployment oracle matches literal
  nav = 20000 + sum((3, -2, 4, -1, 2)[at//DAY % 5] for at in daily_grid),
  sample_count=59, cold execute_window matches nav & balance_counts exactly.
  Mutating fold-2 operations (>= 2021-03-01) leaves fold-1 daily NAV prefix
  bit-identical while changing terminal NAV.
- H3: Incomplete day shards (subperiods=7) reject with ValueError('complete UTC days')
  before constructing candidate accounts; real-output mutation fails AssertionError.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import optuna
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_wfo import (
    FinancialWfoPeriodV1,
    FinancialWfoPolicyV1,
    FinancialWfoProviderV1,
    FinancialWfoExecutionV1,
)
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionInstrument,
    OrderExecutionProfile,
)
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.wfo_execution import execute_window

DAY = 86_400_000_000_000
HOUR = 3_600_000_000_000
FOLD2_CUT = pd.Timestamp("2021-03-01T00:00Z").value


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _make_builder(log: list, *, fold2_bonus: int = 0):
    def build(value):
        log.append(value)
        start, end = value.period.opening_at_ns, value.period.closing_at_ns
        operations = []
        for policy in value.policies:
            scale = policy.params.get("scale", 1)
            for at in policy.period.daily_grid:
                day = at // DAY
                amount = (3, -2, 4, -1, 2)[day % 5] * scale
                if fold2_bonus and at >= FOLD2_CUT:
                    amount += fold2_bonus
                operations.append(
                    FinancialOperation(
                        len(operations) + 1,
                        len(operations) + 1,
                        "accrue_receivable" if amount > 0 else "accrue_interest",
                        (0, 0, abs(amount)),
                        at - HOUR,
                        at - HOUR,
                    )
                )
        bundle = OrderExecutionBundle(
            profile=OrderExecutionProfile(
                revision=1,
                maximum_orders=128,
                maximum_reports_per_order=64,
                maximum_commands_per_callback=4,
                submit_latency_ns=0,
                cancel_latency_ns=0,
                amend_latency_ns=0,
                feedback_latency_ns=0,
            ),
            instruments=(
                OrderExecutionInstrument(
                    symbol=0,
                    definition_revision=1,
                    kind="spot",
                    base=1,
                    quote=0,
                    price_quantum="1",
                    quantity_quantum="1",
                    minimum_lots=1,
                    maximum_lots=100,
                    minimum_quote_notional_count=0,
                ),
            ),
            started_at=start,
        )
        return FinancialWfoExecutionV1(
            request=FinancialReplayRequest(
                accounts=(0,),
                currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
                operations=tuple(operations),
                as_of=end,
                reporting_currency=0,
                fx=(
                    FinancialPrice(1.0, start, start, maximum_age_ns=end - start),
                    FinancialPrice(10.0, start, start, maximum_age_ns=end - start),
                ),
                opening_balances=((0, 0, (20_000, 0, 0, 0, 0, 0, 0)),),
                retention=value.retention,
                order_bundle=bundle,
                observation_plan=FinancialObservationPlan(
                    opening_at=start,
                    grid_times=value.period.daily_grid,
                    capture_events=True,
                ),
            )
        )

    return build


def _make_provider(log: list, *, fold2_bonus: int = 0):
    build = _make_builder(log, fold2_bonus=fold2_bonus)
    period = FinancialWfoPeriodV1(
        opening_at_ns=0, closing_at_ns=2 * DAY, first_action_at_ns=HOUR, interval_ns=HOUR
    )
    reference = build(
        SimpleNamespace(
            period=period,
            policies=(FinancialWfoPolicyV1(period=period, params={}),),
            retention="score",
        )
    ).request
    return FinancialWfoProviderV1(
        provider_id="ag183-literal-financial-v1",
        economics_id=financial_wfo_economics_identity(reference),
        build=build,
    )


class _LiteralStrategy:
    owner = None

    def build_signal(self, *, data, params, train_index, test_index, fold):
        from quantbt.optimization.meta_selection.observer import market_signature

        return FinancialWfoWindowV1(
            route="event_driven",
            index=test_index,
            provider=self.owner,
            params=params,
            interval_ns=HOUR,
            source_signature=market_signature(data, test_index),
        )


def _run(*, mode="none", retention="score", subperiods=1, fold2_bonus=0):
    log = []
    owner = _make_provider(log, fold2_bonus=fold2_bonus)

    class _Bound(_LiteralStrategy):
        pass

    _Bound.owner = owner
    index = pd.date_range("2021-01-01T01:00Z", "2021-04-01T00:00Z", freq="h")
    frame = pd.DataFrame({"close": np.arange(len(index), dtype=float) + 100.0}, index=index)
    execution = QuantBTEndpoint.event_driven(
        input_mode="orders",
        profile={"score": "optimize", "compact": "research", "audit": "audit"}[retention],
        backend="rust",
        accounting_backend="native_currency_v1",
    )
    endpoint = QuantBTEndpoint.walk_forward(
        _Bound,
        split_mode=pd.Timestamp("2021-02-01T01:00Z"),
        split_frequency="monthly",
        target_mode="event_driven",
        execution_endpoint=execution,
        financial_wfo_provider=owner,
        optimization_mode=mode,
        optimization_schedule="per_fold_causal" if mode == "mode_4_is_only_robust" else "global",
        optuna_trials=4 if mode != "none" else 0,
        random_seed=18301,
        optimization_config=dict(
            is_subperiods=subperiods,
            flat_min_samples=1,
            financial_retention=retention,
            research_retention="full_trial_ledger",
        ),
    )
    kwargs = {"params": {"scale": 1}} if mode == "none" else {"param_ranges": {"scale": (1, 4)}}
    result = endpoint.backtest(data=frame, **kwargs)
    return endpoint, result, log


def test_ag183_h1_real_optuna_two_folds_financial_wfo():
    assert optuna.__version__
    endpoint, result, _ = _run(mode="mode_4_is_only_robust")
    wf = result.metadata["walk_forward"]
    assert len(wf["trial_table"]) == 8
    assert wf["n_folds"] == 2
    assert wf["prepared_scoring_cache"]["financial_delegate_calls"] > 0
    rep = endpoint.full_report()
    assert rep["raw_sharpe"] == result.score.raw_sharpe
    assert rep["daily_observations"] == 59
    _record({
        "round": "AG183",
        "case": "h1_optuna_two_folds",
        "optuna_version": optuna.__version__,
        "trials": len(wf["trial_table"]),
        "n_folds": wf["n_folds"],
        "delegate_calls": wf["prepared_scoring_cache"]["financial_delegate_calls"],
        "daily_observations": rep["daily_observations"],
    })


def test_ag183_h2_continuous_oracle_cold_replay_and_fold2_mutation_invariance():
    ep0, r0, log0 = _run(mode="none", retention="audit")
    (final0,) = [v for v in log0 if getattr(v, "account_role", "") == "continuous_deployment"]
    assert len(final0.policies) == 2
    assert r0.score.sample_count == 59
    expected0 = 20_000 + sum((3, -2, 4, -1, 2)[at // DAY % 5] for at in final0.period.daily_grid)
    assert r0.nav == expected0
    assert ep0.full_report()["daily_observations"] == 59

    repeated = execute_window(
        ep0.config.wfo_execution_config,
        None,
        r0.metadata["walk_forward_result"].oos_output,
    )
    np.testing.assert_array_equal(repeated.score.nav, r0.score.nav)
    assert repeated.native.balance_counts.tolist() == r0.native.balance_counts.tolist()

    # Mutate ONLY fold-2 (>= 2021-03-01) operations by +10 per day
    _, r1, log1 = _run(mode="none", retention="audit", fold2_bonus=10)
    (final1,) = [v for v in log1 if getattr(v, "account_role", "") == "continuous_deployment"]
    n_fold1 = sum(1 for at in final0.period.daily_grid if at < FOLD2_CUT)
    assert n_fold1 == 27
    np.testing.assert_array_equal(r0.score.nav[:n_fold1], r1.score.nav[:n_fold1])
    assert r1.nav == expected0 + 10 * (len(final1.period.daily_grid) - n_fold1)
    assert r1.nav != r0.nav

    # Negative check on real output
    bad = r1.score.nav[:n_fold1].copy()
    bad[0] += 1.0
    with pytest.raises(AssertionError):
        np.testing.assert_array_equal(r0.score.nav[:n_fold1], bad)

    _record({
        "round": "AG183",
        "case": "h2_continuous_oracle_mutation",
        "nav_base": float(r0.nav),
        "nav_mut": float(r1.nav),
        "fold1_days": n_fold1,
    })


def test_ag183_h3_incomplete_day_shards_reject():
    with pytest.raises(ValueError, match="complete UTC days"):
        _run(mode="mode_4_is_only_robust", subperiods=7)
    _record({
        "round": "AG183",
        "case": "h3_incomplete_day_shards_guard",
        "rejected": "complete UTC days",
    })
