"""Small literal financial WFO integration witnesses, not empirical studies."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_wfo_runtime import _PermittedFinancialCallbacks
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_wfo import FinancialWfoExecutionV1, FinancialWfoProviderV1
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionInstrument, OrderExecutionProfile
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.wfo_execution import execute_window

DAY, HOUR = 86_400_000_000_000, 3_600_000_000_000
BUILDS = []


def build(value):
    BUILDS.append(value)
    start, end = value.period.opening_at_ns, value.period.closing_at_ns
    operations = []
    for policy in value.policies:
        for at in policy.period.daily_grid:
            day = at//DAY
            amount = (3, -2, 4, -1, 2)[day % 5]*policy.params.get("scale", 1)
            operations.append(FinancialOperation(len(operations)+1, len(operations)+1,
                "accrue_receivable" if amount > 0 else "accrue_interest", (0, 0, abs(amount)),
                at-HOUR, at-HOUR))
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1, maximum_orders=128,
        maximum_reports_per_order=64, maximum_commands_per_callback=4, submit_latency_ns=0,
        cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0),
        instruments=(OrderExecutionInstrument(symbol=0, definition_revision=1, kind="spot", base=1,
            quote=0, price_quantum="1", quantity_quantum="1", minimum_lots=1,
            maximum_lots=100, minimum_quote_notional_count=0),), started_at=start)
    return FinancialWfoExecutionV1(request=FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("1"), FinancialCurrency("1")), operations=tuple(operations),
        as_of=end, reporting_currency=0, fx=(FinancialPrice(1., start, start, maximum_age_ns=end-start),
            FinancialPrice(10., start, start, maximum_age_ns=end-start)),
        opening_balances=((0, 0, (20000, 0, 0, 0, 0, 0, 0)),), retention=value.retention,
        order_bundle=bundle, observation_plan=FinancialObservationPlan(opening_at=start,
            grid_times=value.period.daily_grid, capture_events=True)))


def provider():
    from quantbt.core.financial_wfo import FinancialWfoPeriodV1, FinancialWfoPolicyV1
    period = FinancialWfoPeriodV1(opening_at_ns=0, closing_at_ns=2*DAY,
        first_action_at_ns=HOUR, interval_ns=HOUR)
    reference = build(SimpleNamespace(period=period,
        policies=(FinancialWfoPolicyV1(period=period, params={}),), retention="score")).request
    return FinancialWfoProviderV1(provider_id="literal-financial-v1",
        economics_id=financial_wfo_economics_identity(reference), build=build)


class LiteralStrategy:
    owner = None

    def build_signal(self, *, data, params, train_index, test_index, fold):
        from quantbt.optimization.meta_selection.observer import market_signature
        return FinancialWfoWindowV1(route="event_driven", index=test_index,
            provider=self.owner, params=params, interval_ns=HOUR,
            source_signature=market_signature(data, test_index))


def run(*, mode="none", retention="score", subperiods=1):
    owner = provider()
    class Bound(LiteralStrategy):
        pass
    Bound.owner = owner
    index = pd.date_range("2021-01-01T01:00Z", "2021-04-01T00:00Z", freq="h")
    frame = pd.DataFrame({"close": np.arange(len(index), dtype=float)+100.}, index=index)
    execution = QuantBTEndpoint.event_driven(input_mode="orders", profile={"score":"optimize",
        "compact":"research", "audit":"audit"}[retention], backend="rust", accounting_backend="native_currency_v1")
    endpoint = QuantBTEndpoint.walk_forward(Bound, split_mode=pd.Timestamp("2021-02-01T01:00Z"),
        split_frequency="monthly", target_mode="event_driven", execution_endpoint=execution,
        financial_wfo_provider=owner, optimization_mode=mode,
        optimization_schedule="per_fold_causal" if mode == "mode_4_is_only_robust" else "global",
        optuna_trials=4 if mode != "none" else 0,
        optimization_config=dict(is_subperiods=subperiods, flat_min_samples=1,
            financial_retention=retention, research_retention="full_trial_ledger"))
    result = endpoint.backtest(data=frame, **({"params":{"scale":1}} if mode == "none"
        else {"param_ranges":{"scale":(1,3)}}))
    return endpoint, result


@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_public_fixed_params_one_continuous_account_not_stitched_independent_nav(retention):
    BUILDS.clear()
    endpoint, result = run(retention=retention)
    final = [value for value in BUILDS if getattr(value, "account_role", "") == "continuous_deployment"]
    assert len(final) == 1 and len(final[0].policies) == 2
    assert result.score.sample_count == 59
    expected = 20000+sum((3,-2,4,-1,2)[at//DAY % 5] for at in final[0].period.daily_grid)
    assert result.nav == expected
    assert result.metadata["wfo_execution_window"]["opening_at_ns"] == pd.Timestamp("2021-02-01T00:00Z").value
    assert endpoint.full_report()["daily_observations"] == 59
    artifact = result.metadata["walk_forward"]["research_audit"]
    assert "original_native_financial_account" in artifact.to_pandas("financial").financial_completion.iloc[0]
    repeated = execute_window(endpoint.config.wfo_execution_config, None,
        result.metadata["walk_forward_result"].oos_output)
    np.testing.assert_array_equal(repeated.score.nav, result.score.nav)
    assert repeated.native.balance_counts.tolist() == result.native.balance_counts.tolist()


def test_optimization_scores_original_daily_financial_account_not_bar_proxy():
    endpoint, result = run(mode="mode_4_is_only_robust")
    assert len(result.metadata["walk_forward"]["trial_table"]) == 8
    assert result.metadata["walk_forward"]["n_folds"] == 2
    assert result.metadata["walk_forward"]["prepared_scoring_cache"]["financial_delegate_calls"] > 0
    assert endpoint.full_report()["raw_sharpe"] == result.score.raw_sharpe


def test_incomplete_day_shards_reject_before_any_candidate_account():
    BUILDS.clear()
    with pytest.raises(ValueError, match="complete UTC days"):
        run(mode="mode_4_is_only_robust", subperiods=7)
    assert len(BUILDS) == 1  # Reference construction only, not a candidate.


def test_runtime_clock_gate_does_not_invoke_user_at_close_or_before_first_action():
    from quantbt.core.financial_wfo import FinancialWfoPeriodV1
    times = []
    class Strategy:
        def on_order_event(self, context):
            times.append(context.received_at)
            return (context.received_at,)
    p = FinancialWfoPeriodV1(opening_at_ns=0, closing_at_ns=2*DAY,
        first_action_at_ns=HOUR, interval_ns=HOUR)
    guarded = _PermittedFinancialCallbacks(Strategy(), (p,))
    assert guarded.on_order_event(SimpleNamespace(received_at=0)) == ()
    assert guarded.on_order_event(SimpleNamespace(received_at=HOUR)) == (HOUR,)
    assert guarded.on_order_event(SimpleNamespace(received_at=2*DAY)) == ()
    assert times == [HOUR]


def test_false_declared_economics_rejected_before_native_execution():
    owner = provider()
    window = FinancialWfoWindowV1(route="event_driven",
        index=pd.date_range("2021-01-01T01:00Z", "2021-01-03T00:00Z", freq="h"),
        provider=replace(owner, economics_id="a"*64), params={}, source_signature="b"*64, interval_ns=HOUR)
    with pytest.raises(ValueError, match="actual request economics"):
        window.prepare("score")


def test_native_fill_at_closing_is_committed_without_a_new_callback_decision():
    from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionOpportunity
    seen = []
    class EnterOnce:
        def on_order_event(self, context):
            seen.append(context.received_at)
            if len(seen) == 1:
                return (OrderExecutionCommand(command_id=100, action="place", order_id=100,
                    task_id=100, revision_id=1, account=0, symbol=0, side=1, style="limit",
                    price_ticks=10, tif="gtc", demand_unit="lots", demand_count=1,
                    reduce_only=False, post_only=False),)
            return ()
    def prepare(value):
        request = build(value).request
        at = value.period.closing_at_ns
        bundle = replace(request.order_bundle, decision_times=(value.period.first_action_at_ns,),
            opportunities=(OrderExecutionOpportunity(event_id=1000, source_id=10, source_sequence=1,
                economic_at=at, available_at=at, received_at=at, liquidity_id=1000,
                symbol=0, side=1, price_ticks=10, lots=1, role="taker", maximum_age_ns=0),))
        return FinancialWfoExecutionV1(request=replace(request, order_bundle=bundle), strategy_factory=EnterOnce)
    owner = replace(provider(), build=prepare)
    window = FinancialWfoWindowV1(route="event_driven",
        index=pd.date_range("2021-01-01T01:00Z", "2021-01-03T00:00Z", freq="h"),
        provider=owner, params={}, source_signature="b"*64, interval_ns=HOUR)
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", profile="audit", backend="rust",
        accounting_backend="native_currency_v1")
    result = execute_window(endpoint.config, None, window)
    assert result.native.order_execution.original_fill_count == 1
    assert seen and max(seen) < window.period.closing_at_ns
    assert result.native.balance_counts.reshape(-1, 7)[-1, 0] == 1
    assert window.period.closing_at_ns in result.score.physical_times_ns
