"""AG183b additive amendment (closes Codex REVIEW 17:47:16Z):
Verify exact UTC daily-grid close boundary at 2021-03-01T00:00Z (the 28th close
of Feb 2021!). Pin the calendars of both monthly policies, mutate operations
strictly AFTER the 28th close boundary (> 2021-03-01T00:00Z), and prove all 28
observations of fold 1 remain bit-identical while fold 2 (31 days) changes!

Run under python -I -B (optuna 4.8.0).

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: Both monthly policies pin exact UTC daily closes: total 59 closes = 28 in
  fold 1 (2021-02-02T00:00Z .. 2021-03-01T00:00Z inclusive!) + 31 in fold 2
  (2021-03-02T00:00Z .. 2021-04-01T00:00Z inclusive!).
- H2: Mutating operations strictly AFTER 2021-03-01T00:00Z (> FOLD1_LAST_CLOSE)
  keeps ALL 28 fold-1 daily NAV values bit-identical while shifting terminal NAV
  by exactly +10 * 31 = +310!
- H3: Negative contrast: mutating AT 2021-03-01T00:00Z (the 28th close itself)
  changes index 27 (proving 2021-03-01T00:00Z IS the 28th close of fold 1).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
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
    FinancialWfoExecutionV1,
    FinancialWfoPeriodV1,
    FinancialWfoPolicyV1,
    FinancialWfoProviderV1,
)
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionInstrument,
    OrderExecutionProfile,
)
from quantbt.financial_wfo import FinancialWfoWindowV1

DAY = 86_400_000_000_000
HOUR = 3_600_000_000_000
FOLD1_LAST_CLOSE = pd.Timestamp("2021-03-01T00:00Z").value


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _build_fn(log: list, *, bonus_after: int | None, bonus: int = 0):
    def build(value):
        log.append(value)
        start, end = value.period.opening_at_ns, value.period.closing_at_ns
        operations = []
        for policy in value.policies:
            scale = policy.params.get("scale", 1)
            for at in policy.period.daily_grid:
                amount = (3, -2, 4, -1, 2)[(at // DAY) % 5] * scale
                if bonus and bonus_after is not None and at > bonus_after:
                    amount += bonus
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
                revision=1, maximum_orders=128, maximum_reports_per_order=64,
                maximum_commands_per_callback=4, submit_latency_ns=0,
                cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0,
            ),
            instruments=(
                OrderExecutionInstrument(
                    symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
                    price_quantum="1", quantity_quantum="1", minimum_lots=1,
                    maximum_lots=100, minimum_quote_notional_count=0,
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
                    opening_at=start, grid_times=value.period.daily_grid, capture_events=True
                ),
            )
        )

    return build


def _run(*, bonus_after: int | None = None, bonus: int = 0):
    log = []
    build = _build_fn(log, bonus_after=bonus_after, bonus=bonus)
    period = FinancialWfoPeriodV1(
        opening_at_ns=0, closing_at_ns=2 * DAY, first_action_at_ns=HOUR, interval_ns=HOUR
    )
    ref = build(
        SimpleNamespace(period=period, policies=(FinancialWfoPolicyV1(period=period, params={}),), retention="score")
    ).request
    owner = FinancialWfoProviderV1(
        provider_id="ag183b-boundary-v1",
        economics_id=financial_wfo_economics_identity(ref),
        build=build,
    )

    class _Strat:
        def build_signal(self, *, data, params, train_index, test_index, fold):
            from quantbt.optimization.meta_selection.observer import market_signature
            return FinancialWfoWindowV1(
                route="event_driven", index=test_index, provider=owner,
                params=params, interval_ns=HOUR,
                source_signature=market_signature(data, test_index),
            )

    index = pd.date_range("2021-01-01T01:00Z", "2021-04-01T00:00Z", freq="h")
    frame = pd.DataFrame({"close": np.arange(len(index), dtype=float) + 100.0}, index=index)
    execution = QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    )
    ep = QuantBTEndpoint.walk_forward(
        _Strat, split_mode=pd.Timestamp("2021-02-01T01:00Z"), split_frequency="monthly",
        target_mode="event_driven", execution_endpoint=execution, financial_wfo_provider=owner,
        optimization_mode="none", optimization_schedule="global", optuna_trials=0,
        optimization_config=dict(is_subperiods=1, flat_min_samples=1, financial_retention="audit",
                                 research_retention="full_trial_ledger"),
    )
    res = ep.backtest(data=frame, params={"scale": 1})
    (final,) = [v for v in log if getattr(v, "account_role", "") == "continuous_deployment"]
    return res, final


def test_ag183b_exact_28_day_fold1_close_boundary():
    r0, f0 = _run()
    p1, p2 = f0.policies
    assert len(p1.period.daily_grid) == 28
    assert len(p2.period.daily_grid) == 31
    assert p1.period.daily_grid[-1] == FOLD1_LAST_CLOSE
    assert p2.period.daily_grid[0] == FOLD1_LAST_CLOSE + DAY
    assert len(f0.period.daily_grid) == 59

    # Mutate strictly AFTER 2021-03-01T00:00Z -> ALL 28 fold-1 closes unchanged!
    r_after, f_after = _run(bonus_after=FOLD1_LAST_CLOSE, bonus=10)
    assert f_after.policies[0].period.daily_grid == p1.period.daily_grid
    assert f_after.policies[1].period.daily_grid == p2.period.daily_grid
    np.testing.assert_array_equal(r0.score.nav[:28], r_after.score.nav[:28])
    assert r_after.nav == r0.nav + 10 * 31
    assert r_after.score.nav[28] == r0.score.nav[28] + 10

    # Contrast: mutate strictly > (FOLD1_LAST_CLOSE - DAY) -> index 27 (28th close) CHANGES!
    r_at, _ = _run(bonus_after=FOLD1_LAST_CLOSE - DAY, bonus=10)
    np.testing.assert_array_equal(r0.score.nav[:27], r_at.score.nav[:27])
    assert r_at.score.nav[27] == r0.score.nav[27] + 10
    assert r_at.nav == r0.nav + 10 * 32

    _record({
        "round": "AG183b",
        "fold1_len": len(p1.period.daily_grid),
        "fold2_len": len(p2.period.daily_grid),
        "fold1_last_close_ns": int(p1.period.daily_grid[-1]),
        "nav_base": float(r0.nav),
        "nav_after": float(r_after.nav),
        "nav_at_boundary": float(r_at.nav),
    })
