"""Bounded P-TA recipe checks; no optimizer, real tape, or native qualification."""

import numpy as np
import pandas as pd
import pytest

from examples import q121_public_ta as ta
from quantbt import (
    AccountConfig,
    ExecutionContract,
    IntrabarIntentTape,
    prepare_market_tape,
    run_intrabar_reference,
)
from quantbt.core.intrabar_reference import IntrabarFillReason
from quantbt.endpoint import QuantBTEndpoint
from quantbt.core.wfo_failures import NonPositiveExecutionPrice


PARAMS = {"channel_bars": 24, "stop_atr_mult": 2.0}
NUMERIC = ["entry_signal", "entry_size", "stop_value", "take_profit_value"]


def market(rows):
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"],
        index=pd.date_range("2022-01-01T01:00Z", periods=len(rows), freq="h"))


def breakout(side=1):
    rows = [[100.0, 101.0, 99.0, 100.0] for _ in range(24)]
    rows += [[100.0, 104.0, 99.0, 103.0], [110.0, 111.0, 109.0, 110.0],
             [110.0, 111.0, 109.0, 110.0], [110.0, 113.0, 109.0, 112.0]]
    if side < 0:
        rows = [[200-open_, 200-low, 200-high, 200-close]
                for open_, high, low, close in rows]
    return market(rows)


@pytest.mark.parametrize("side", [1, -1])
def test_literal_lagged_channel_atr_readiness_and_unsigned_size(side):
    frame = breakout(side)
    intent = ta.generate(frame, PARAMS)
    assert intent.index.equals(frame.index)
    assert intent.iloc[:24][NUMERIC].eq(0.0).all().all()
    assert intent.entry_signal.tolist() == [0.0]*24 + [side, side, 0.0, side]
    assert intent.entry_size.tolist() == [0.0]*24 + [1.0, 1.0, 0.0, 1.0]
    # Thirteen ranges of 2 and the completed breakout range of 5.
    close = 103.0 if side > 0 else 97.0
    distance = 2.0 * (13*2.0 + 5.0) / 14 / close
    assert intent.stop_value.iloc[24] == pytest.approx(distance)
    assert intent.take_profit_value.iloc[24] == pytest.approx(2*distance)
    assert not intent[["exit_long", "exit_short"]].any().any()
    assert np.isfinite(intent[NUMERIC].to_numpy()).all()


@pytest.mark.parametrize("close", [101.0, 99.0])
def test_channel_equality_is_not_a_breakout(close):
    frame = breakout().iloc[:25].copy()
    frame.iloc[-1] = [100.0, 102.0, 98.0, close]
    assert ta.generate(frame, PARAMS).entry_signal.iloc[-1] == 0.0


def test_zero_atr_remains_unready_without_fabricated_protection():
    frame = market([[100.0]*4 for _ in range(30)])
    assert ta.generate(frame, PARAMS)[NUMERIC].eq(0.0).all().all()


@pytest.mark.parametrize("channel", [24, 36, 240])
def test_full_channel_window_is_required(channel):
    frame = market([[100.0, 101.0, 99.0, 100.0] for _ in range(channel+1)])
    frame.iloc[-2] = [100.0, 104.0, 99.0, 103.0]
    frame.iloc[-1] = [103.0, 106.0, 102.0, 105.0]
    intent = ta.generate(frame, {**PARAMS, "channel_bars": channel})
    assert intent.entry_signal.iloc[:-1].eq(0.0).all()
    assert intent.entry_signal.iloc[-1] == 1.0


@pytest.mark.parametrize("last", [13, 23, 24, 25, 27])
def test_each_historical_prefix_matches_the_same_rows_of_the_full_result(last):
    frame = breakout()
    expected = ta.generate(frame, PARAMS).iloc[:last+1]
    pd.testing.assert_frame_equal(ta.generate(frame.iloc[:last+1], PARAMS), expected)


def test_requested_window_uses_preload_but_never_future_ohlc():
    frame = breakout()
    index = frame.index[24:25]
    expected = ta.generate(frame.iloc[:25], PARAMS, index)
    assert expected.entry_signal.iloc[0] == 1.0
    # Poison every future OHLC field; even future input validation must not read it.
    frame.iloc[25:] = [np.nan, np.inf, -1.0, 0.0]
    pd.testing.assert_frame_equal(ta.generate(frame, PARAMS, index), expected)


def test_future_changes_inside_the_output_window_cannot_change_earlier_intents():
    frame = breakout()
    expected = ta.generate(frame, PARAMS).iloc[:25]
    frame.iloc[25:] *= 1.5
    pd.testing.assert_frame_equal(ta.generate(frame, PARAMS).iloc[:25], expected)
    frame.iloc[24, frame.columns.get_loc("close")] = 100.0
    assert ta.generate(frame, PARAMS).entry_signal.iloc[24] == 0.0


def test_generate_and_strategy_return_fresh_payloads_without_mutating_inputs():
    frame = breakout()
    original, params = frame.copy(deep=True), dict(PARAMS)
    index = frame.index[24:]
    first = ta.strategy(frame, params, frame.index[:24], index, None)
    second = ta.strategy(frame, params, frame.index[:24], index, None)
    assert first.route == "intrabar" and first.index.equals(index)
    assert not first.commands and first.strategy_factory is None and first.session is None
    assert not np.shares_memory(first.intent[NUMERIC].to_numpy(),
                                second.intent[NUMERIC].to_numpy())
    first.intent.loc[index[0], NUMERIC] = 0.0
    pd.testing.assert_frame_equal(second.intent, ta.generate(frame, params, index))
    pd.testing.assert_frame_equal(frame, original)
    assert params == PARAMS


@pytest.mark.parametrize("side,fill_price", [(1, 110.0), (-1, 90.0)])
def test_literal_fixed_notional_fill_phase_and_no_closing_action(side, fill_price):
    frame = breakout(side)
    intent_frame = ta.generate(frame, PARAMS)
    financial = QuantBTEndpoint(ta.make_endpoint().config.wfo_execution_config)
    tape, intent, symbol = financial._prepare_intrabar_run(
        frame.join(intent_frame), None, "entry_signal", None, None, None,
        {c: c for c in intent_frame if c != "entry_signal"})
    kwargs = financial._intrabar_execution_kwargs(symbol)
    contract = ExecutionContract.from_metadata(financial.config.metadata["execution_contract"])
    assert kwargs["sizing_mode"].value == "fixed_notional"
    assert kwargs["fixed_notional"] == 2000.0
    assert contract.signal_phase.value == "bar_close"
    assert contract.entry_fill_phase.value == "next_open"
    assert contract.market_fill_policy.value == "next_open"
    assert not contract.close_on_last_bar
    np.testing.assert_array_equal(intent.entry_side, intent_frame.entry_signal)
    np.testing.assert_array_equal(intent.entry_size, intent_frame.entry_size)
    assert intent.trailing_value is None
    result = run_intrabar_reference(tape=tape, intent=intent,
        account=AccountConfig(initial_capital=20_000.0, leverage=1.0,
                              maintenance_ratio=0.005),
        contract=contract, fee_rate=financial.config.fee_rate,
        slippage_rate=financial.config.execution.slippage_rate,
        contract_size=financial.config.contract_size, **kwargs)
    assert len(result.fills) == 1
    fill = result.fills[0]
    assert fill.reason is IntrabarFillReason.ENTRY
    assert fill.bar_index == 25 and fill.timestamp == frame.index[25]
    assert fill.side == side and fill.price == fill_price
    assert fill.qty == pytest.approx(2000.0/fill_price)
    assert fill.qty * fill.price == pytest.approx(2000.0)
    assert fill.fee == pytest.approx(0.8)
    assert result.position.iloc[:25].eq(0.0).all()
    np.testing.assert_allclose(result.position.iloc[25:], side*2000.0/fill_price)
    d = 2.0 * (13*2.0 + 5.0) / 14 / (103.0 if side > 0 else 97.0)
    np.testing.assert_allclose(result.active_stop.iloc[25:], fill_price*(1-side*d))
    np.testing.assert_allclose(result.active_take_profit.iloc[25:], fill_price*(1+side*2*d))
    assert result.equity.iloc[-1] == pytest.approx(
        20_000.0 - 0.8 + side*2000.0/fill_price*(frame.close.iloc[-1]-fill_price))
    assert result.funding.eq(0.0).all()
    # A final-row signal cannot fill, and neither a neutral row nor the horizon flattens.
    assert intent.entry_side[-1] == side and result.position.iloc[-1] != 0.0


@pytest.mark.parametrize("last,stop", [([100.0, 1529.0, 99.0, 104.0], 1.0),
                                     ([100.0, 741.0, 95.0, 96.0], 1.0)])
def test_nonpositive_requested_long_stop_or_short_take_profit_is_rejected(last, stop):
    frame = breakout().iloc[:25].copy()
    frame.iloc[-1] = last
    with pytest.raises(NonPositiveExecutionPrice):
        ta.generate(frame, {**PARAMS, "stop_atr_mult": stop})


def test_preload_only_breakout_does_not_request_an_infeasible_historical_entry():
    frame = breakout().iloc[:26].copy()
    frame.iloc[24] = [100.0, 1529.0, 99.0, 104.0]
    frame.iloc[25] = [100.0, 101.0, 99.0, 100.0]
    params = {**PARAMS, "stop_atr_mult": 1.0}
    with pytest.raises(NonPositiveExecutionPrice):
        ta.generate(frame, params)
    intent = ta.generate(frame, params, frame.index[25:])
    assert intent.index.equals(frame.index[25:])
    assert intent.entry_signal.eq(0.0).all()
    assert np.isfinite(intent[NUMERIC].to_numpy()).all()


def test_last_bar_breakout_does_not_open_an_account_position():
    frame = breakout().iloc[:25]
    intent = IntrabarIntentTape.from_frame(ta.generate(frame, PARAMS),
                                           signal_col="entry_signal")
    config = ta.make_endpoint().config.wfo_execution_config
    result = run_intrabar_reference(
        tape=prepare_market_tape(data=frame, symbols=["ETHUSDT"], use_funding=False),
        intent=intent, account=config.account,
        contract=ExecutionContract.from_metadata(config.metadata["execution_contract"]),
        fee_rate=config.fee_rate, sizing_mode="fixed_notional", fixed_notional=2000.0)
    assert intent.entry_side[-1] == 1
    assert not result.fills and result.position.eq(0.0).all()
    assert result.equity.eq(20_000.0).all()


@pytest.mark.parametrize("stop", [1.0, 4.0])
def test_finite_ohlc_cannot_produce_infinite_neutral_protection(stop):
    frame = market([[1.0, 1e308, 0.5, 1.0] for _ in range(25)])
    with np.errstate(over="ignore", invalid="ignore"):
        with pytest.raises(ValueError, match="finite"):
            ta.generate(frame, {**PARAMS, "stop_atr_mult": stop})


def test_overflowed_full_atr_window_is_not_silently_treated_as_warmup():
    frame = market([[1.0, 1e308 if i % 2 else 9e307, 0.5, 1.0] for i in range(25)])
    with pytest.raises(ValueError, match="finite"):
        ta.generate(frame, PARAMS)


@pytest.mark.parametrize("change", [
    {"channel_bars": True}, {"channel_bars": 24.0}, {"channel_bars": 25},
    {"channel_bars": 12}, {"channel_bars": 252}, {"stop_atr_mult": True},
    {"stop_atr_mult": 0.75}, {"stop_atr_mult": 4.25}, {"stop_atr_mult": 1.1},
    {"stop_atr_mult": np.nan}, {"stop_atr_mult": np.inf}, {"extra": 1},
])
def test_unapproved_parameters_are_rejected(change):
    with pytest.raises(ValueError):
        ta.generate(breakout(), {**PARAMS, **change})


def test_approved_grid_is_literal_and_all_247_dictionaries_are_valid():
    assert ta.PARAM_RANGES == {"channel_bars": (24, 240, 12),
                              "stop_atr_mult": (1.0, 4.0, 0.25)}
    frame = market([[100.0, 101.0, 99.0, 100.0] for _ in range(241)])
    count = 0
    for channel in range(24, 241, 12):
        for quarter in range(4, 17):
            intent = ta.generate(frame, {"channel_bars": channel,
                                         "stop_atr_mult": quarter/4})
            assert np.isfinite(intent[NUMERIC].to_numpy()).all()
            assert intent.entry_signal.eq(0.0).all()
            count += 1
    assert count == 247


@pytest.mark.parametrize("mode", ["off", "shadow", "active"])
def test_factory_preserves_approved_account_clock_and_search_configuration(mode):
    endpoint = ta.make_endpoint(mode)
    config, wf = endpoint.config.wfo_execution_config, endpoint.config.walkforward_config
    assert config.mode == "intrabar_bracket_rust" and config.backend == "rust_intrabar"
    assert config.symbols == ["ETHUSDT"] and config.report_level == "minimal"
    assert config.account.initial_capital == 20_000.0 and config.account.leverage == 1.0
    assert config.account.maintenance_ratio == 0.005
    assert config.alloc_per_trade == 2000.0 and config.contract_size == 1.0
    assert config.fee_rate == 0.0004 and config.execution.slippage_bps == 0.0
    assert not config.use_funding and config.funding_rate == 0.0
    assert config.qty_step == config.min_qty == config.min_notional == 0.0
    assert config.metadata["tick_size"] == 0.0
    assert config.metadata["intrabar_level_mode"] == "percent_distance"
    assert config.metadata["intrabar_sizing_mode"] == "fixed_notional"
    contract = ExecutionContract.from_metadata(config.metadata["execution_contract"])
    assert not contract.close_on_last_bar and contract.trailing_update_phase.value == "next_bar"
    assert contract.same_bar_policy.value == "conservative"
    assert contract.take_profit_gap_policy.value == "limit_price_conservative"
    assert wf.split_mode == pd.Timestamp("2022-01-01T01:00:00Z")
    assert wf.split_frequency == "monthly" and wf.train_window == "730D"
    assert wf.window_mode == "rolling" and wf.calendar_contract == "exact_v2"
    assert wf.target_mode == "intrabar" and wf.fold_account_policy == "carry_position"
    assert wf.optimization_mode == "mode_4_is_only_robust"
    assert wf.optimization_schedule == "per_fold_causal" and wf.optuna_trials == 128
    assert wf.optuna_early_stopping is None and wf.random_seed == 731
    assert wf.sampler_config is None and not wf.sampler_warm_start
    assert wf.is_subperiods == 1 and wf.candidate_selection_metric == "is_only_robust"
    assert (wf.top_is_fraction, wf.flat_eps, wf.flat_min_samples, wf.flat_selector) == (
        0.10, 0.15, 3, "medoid")
    assert wf.scoring_backend == "endpoint" and wf.scoring_trading_days == 365
    assert wf.metadata["native_prepared_wfo"] == "off"
    assert wf.metadata["use_scalar_trial_scoring"] is False
    meta = wf.meta_selection
    if mode == "off":
        assert meta is None
    else:
        assert meta.mode == mode and meta.learner == "ridge_origin_sum_v1"
        assert meta.lambda_reg == 10.0 and meta.min_matured_origins == 12
        assert meta.q_hat_floor == -0.10 and meta.label_observer
    assert endpoint.config.wfo_financial_provider is None


def test_endpoint_factories_do_not_share_mutable_configuration():
    first, second = ta.make_endpoint(), ta.make_endpoint()
    first.config.wfo_execution_config.metadata["execution_contract"]["close_on_last_bar"] = True
    first.config.walkforward_config.metadata["native_prepared_wfo"] = "require"
    assert not second.config.wfo_execution_config.metadata["execution_contract"]["close_on_last_bar"]
    assert second.config.walkforward_config.metadata["native_prepared_wfo"] == "off"


@pytest.mark.parametrize("column,value", [("open", np.nan), ("high", np.inf),
                                          ("low", 0.0), ("close", -1.0),
                                          ("high", 99.0), ("low", 101.0)])
def test_nonfinite_nonpositive_or_inconsistent_prefix_ohlc_is_rejected(column, value):
    frame = breakout()
    frame.loc[frame.index[0], column] = value
    with pytest.raises(ValueError, match="OHLC"):
        ta.generate(frame, PARAMS)


def test_gapped_prefix_is_rejected_instead_of_backfilled():
    frame = breakout().drop(breakout().index[5])
    with pytest.raises(ValueError, match="contiguous hourly prefix"):
        ta.generate(frame, PARAMS)
