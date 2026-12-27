from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    CalendarPolicyV2,
    ExecutionConfig,
    InstrumentSpec,
    MissingObservationPolicyV1,
    OrderCommand,
    OrderSide,
    OrderType,
    PreparedMarketCacheV2,
    PricePurposeV2,
    QuantBTEndpoint,
    QuantityPurposeV2,
)
from quantbt.api.event_driven import execute_native_event_lifecycle
from quantbt.backends.native_portfolio_package import (
    run_atomic_package_market,
    run_atomic_package_market_v2,
    run_portfolio_target_market,
    run_portfolio_target_market_v2,
)
from quantbt.core.market_calendar_v2 import prepare_calendar_plan_v2, prepare_market_handle_v2
from quantbt.walkforward import (
    WalkForwardConfig,
    WalkForwardEngine,
    _align_data_to_datetime_index,
    _first_wfo_calendar_divergence,
)
from reference.python.calendar_oracle import build_calendar_plan
from reference.python.instrument_oracle import quantize_price as oracle_price
from reference.python.instrument_oracle import quantize_quantity as oracle_quantity


ROOT = Path(__file__).resolve().parents[1]


def _index(*hours: int) -> pd.DatetimeIndex:
    return pd.to_datetime([f"2024-01-01 {hour:02d}:00:00" for hour in hours], utc=True)


def _frame(index: pd.DatetimeIndex, base: float) -> pd.DataFrame:
    close = np.arange(len(index), dtype=float) + base
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": np.arange(len(index), dtype=float) + 10.0,
            "funding_rate": np.full(len(index), 0.0001),
            "funding_event_mask": [False] * max(len(index) - 1, 0) + [True],
        },
        index=index,
    )


def _two_frames() -> dict[str, pd.DataFrame]:
    return {
        "ETH": _frame(_index(0, 2, 3), 200.0),
        "BTC": _frame(_index(0, 1, 3), 100.0),
    }


@pytest.mark.parametrize("layout", ("microseconds", "timestamp", "Datetime", "Date", "explicit"))
def test_public_holdout_uses_the_same_market_clock_across_representations(layout):
    clock = _index(*range(12))
    bars = _frame(clock, 100.)
    bars.loc[:, ["open", "high", "low", "close"]] = 100.
    bars.loc[clock[-1], ["open", "high", "low", "close"]] = 110.
    explicit_clock = {}
    if layout == "microseconds":
        bars.index = clock.as_unit("us")
    elif layout == "explicit":
        bars = bars.reset_index(drop=True)
        explicit_clock["datetime_index"] = clock
    else:
        bars = bars.reset_index(drop=True).assign(**{layout: clock})

    def strategy(data, params, train_index, test_index, fold):
        assert data.index.equals(clock)
        targets = pd.Series(1., index=test_index)
        targets.iloc[-1] = 0.
        return targets

    bt = QuantBTEndpoint.train_test_split(
        strategy_class=strategy, test_start=clock[5], initial_capital=1000.,
        leverage=2., fee_rate=0., use_funding=False, alloc_per_trade=100.,
    )
    result = bt.simulate(data=bars, symbols=["A"], params={}, **explicit_clock)
    assert result.positions.loc[clock[5], "Position_A"] == 1.
    assert result.positions.loc[clock[-1], "Position_A"] == 0.
    assert result.equity.iloc[-1] == 1010.


def test_public_holdout_refuses_conflicting_row_clocks_before_calling_strategy():
    clock = _index(*range(12))
    bars = _frame(clock, 100.).assign(timestamp=clock - pd.Timedelta("1ns"))

    def strategy(*args, **kwargs):
        pytest.fail("a conflicting OHLC clock reached the strategy")

    bt = QuantBTEndpoint.train_test_split(strategy_class=strategy, test_start=clock[5])
    with pytest.raises(ValueError, match="exactly match the source market calendar"):
        bt.simulate(data=bars, symbols=["A"], params={})


def test_holdout_wont_infer_a_positional_symbols_clock_from_another_symbol():
    clock = _index(*range(12))
    frames = {"A": _frame(clock, 100.), "B": _frame(clock, 200.).reset_index(drop=True)}
    calls = []

    def strategy(data, params, train_index, test_index, fold):
        calls.append(data["B"].index)
        return pd.DataFrame(0., index=test_index, columns=["A", "B"])

    bt = QuantBTEndpoint.train_test_split(
        strategy_class=strategy, test_start=clock[5], target_mode="portfolio", use_funding=False,
    )
    with pytest.raises(ValueError, match="exact explicit datetime_index"):
        bt.simulate(data=frames, symbols=["A", "B"], params={})
    assert not calls

    result = bt.simulate(data=frames, symbols=["A", "B"], params={}, datetime_index=clock)
    assert calls and all(index.equals(clock) for index in calls)
    pd.testing.assert_index_equal(result.equity.index, clock)


def test_intersection_aligns_naive_source_prices_before_the_strategy_runs():
    clock = _index(*range(12))
    primary = _frame(clock.tz_localize(None), 100.)
    second = _frame(clock[3:].tz_localize(None), 200.)
    primary.loc[:, ["open", "high", "low", "close"]] = 100.
    primary.loc[primary.index[-1], ["open", "high", "low", "close"]] = 110.

    def strategy(data, params, train_index, test_index, fold):
        assert data["A"].index.equals(data["B"].index)
        enabled = data["A"].close.notna().all() and data["B"].close.notna().all()
        out = pd.DataFrame({"A": float(enabled), "B": 0.}, index=test_index)
        out.iloc[-1] = 0.
        return out

    bt = QuantBTEndpoint.train_test_split(
        strategy_class=strategy, calendar_contract="intersection_v2",
        target_mode="portfolio", test_start=clock[5], initial_capital=1000.,
        leverage=2., fee_rate=0., use_funding=False, alloc_per_trade=100.,
    )
    result = bt.simulate(data={"A": primary, "B": second}, symbols=["A", "B"], params={})
    assert result.positions.loc[clock[5], "Position_A"] == 1.
    assert result.equity.iloc[-1] == 1010.


@pytest.mark.parametrize("as_dict", (False, True))
def test_wfo_final_portfolio_uses_only_the_common_market_clock(as_dict):
    clock = _index(*range(12))
    common = clock.delete(8)
    primary = _frame(clock, 100.)
    second = _frame(common, 200.)
    primary.loc[:, ["open", "high", "low", "close"]] = 100.
    primary.loc[clock[-1], ["open", "high", "low", "close"]] = 110.
    rejected_wick = primary.copy()
    rejected_wick.loc[clock[8], "low"] = 20.

    def strategy(data, params, train_index, test_index, fold):
        out = pd.DataFrame({"A": 1., "B": 0.}, index=test_index)
        out.iloc[-1] = 0.
        return {symbol: out[symbol] for symbol in out} if as_dict else out

    def deploy(market):
        bt = QuantBTEndpoint.train_test_split(
            strategy_class=strategy, calendar_contract="intersection_v2",
            target_mode="portfolio", test_start=clock[5], initial_capital=60.,
            leverage=2., fee_rate=0., use_funding=False, alloc_per_trade=100.,
        )
        return bt.simulate(data={"A": market, "B": second}, symbols=["A", "B"], params={})

    control, tested = deploy(primary), deploy(rejected_wick)
    assert not tested.liquidated
    assert tested.equity.iloc[-1] == control.equity.iloc[-1] == 70.
    pd.testing.assert_index_equal(tested.equity.index, common)
    pd.testing.assert_series_equal(tested.equity, control.equity)


@pytest.mark.parametrize("calendar", ("exact_v2", "intersection_v2"))
@pytest.mark.parametrize("scoring", ("proxy", "prepared_account", "uncached_account"))
def test_wfo_binds_split_price_series_for_scoring_and_deployment(calendar, scoring):
    clock = _index(*range(12))
    common = clock.delete(8) if calendar == "intersection_v2" else clock
    first = pd.Series(100., index=clock)
    second = pd.Series(200., index=common)
    second.iloc[-1] = 210.

    def strategy(data, params, train_index, test_index, fold):
        assert data["A"].index.equals(data["B"].index)
        targets = pd.DataFrame({"A": 0., "B": 1.}, index=test_index)
        targets.iloc[-1] = 0.
        return targets

    def deploy(labels):
        prices = {"A": first, "B": second.set_axis(labels)}
        bt = QuantBTEndpoint.train_test_split(
            strategy_class=strategy, calendar_contract=calendar, target_mode="portfolio",
            test_start=clock[5], initial_capital=60., leverage=2., fee_rate=0.,
            use_funding=False, alloc_per_trade=100.,
            optimization_config={
                "scoring_backend": "proxy" if scoring == "proxy" else "endpoint",
                "use_prepared_wfo_context": scoring != "uncached_account",
                "use_prepared_scoring_cache": scoring != "uncached_account",
            },
        )
        return bt.simulate(closes=prices, highs=prices, lows=prices, symbols=["A", "B"], params={})

    control = deploy(common)
    text_labels = common.tz_convert("Asia/Singapore").map(lambda stamp: stamp.isoformat())
    actual = deploy(text_labels)
    pd.testing.assert_index_equal(actual.equity.index, common)
    pd.testing.assert_series_equal(actual.equity, control.equity)
    assert actual.equity.iloc[-1] == 65.
    pd.testing.assert_frame_equal(actual.metadata["walk_forward"]["fold_table"], control.metadata["walk_forward"]["fold_table"])


def test_wfo_intersection_does_not_carry_an_excluded_split_price_to_a_missing_mark():
    clock = _index(*range(12))
    primary = pd.Series(100., index=clock)
    primary.loc[clock[9]] = np.nan
    primary.iloc[-1] = 110.
    second = pd.Series(200., index=clock.delete(8))

    def strategy(data, params, train_index, test_index, fold):
        targets = pd.DataFrame({"A": 1., "B": 0.}, index=test_index)
        targets.iloc[-1] = 0.
        return targets

    def deploy(excluded_close):
        candidate = primary.copy()
        candidate.loc[clock[8]] = excluded_close
        prices = {"A": candidate, "B": second}
        bt = QuantBTEndpoint.train_test_split(
            strategy_class=strategy, calendar_contract="intersection_v2",
            target_mode="portfolio", test_start=clock[5], initial_capital=60.,
            leverage=2., fee_rate=0., use_funding=False, alloc_per_trade=100.,
            optimization_config={"scoring_backend": "endpoint"},
        )
        return bt.simulate(closes=prices, highs=prices, lows=prices, symbols=["A", "B"], params={})

    control, actual = deploy(100.), deploy(80.)
    pd.testing.assert_series_equal(actual.equity, control.equity)
    assert actual.equity.loc[clock[9]] == 60.
    assert actual.equity.iloc[-1] == 70.


@pytest.mark.parametrize("prepared", (False, True))
def test_mode4_temporal_cutoff_applies_to_a_symbol_with_iso_index_labels(prepared):
    clock = pd.date_range("2025-12-14", periods=90, freq="D", tz="UTC")
    cutoff = pd.Timestamp("2026-01-31", tz="UTC")
    first = _frame(clock, 100.)
    second = _frame(clock, 200.)
    observed = []

    def strategy(data, params, train_index, test_index, fold):
        observed.append((pd.Timestamp(data["B"].index[-1]), test_index[-1]))
        trade = float(data["B"].close.iloc[-1] > 500.)
        return pd.DataFrame({"A": trade, "B": 0.}, index=test_index)

    def run(market):
        text_labels = clock.tz_convert("Asia/Singapore").map(lambda ts: ts.isoformat())
        bt = QuantBTEndpoint.walk_forward(
            strategy_class=strategy, split_mode="2026-01-01", split_frequency="monthly",
            target_mode="portfolio", calendar_contract="exact_v2", optuna_trials=2,
            optimization_mode="mode_4_is_only_robust", optimization_schedule="per_fold_causal",
            optimization_config={"use_prepared_wfo_context": prepared}, initial_capital=1000.,
            leverage=2., fee_rate=0., use_funding=False, alloc_per_trade=100.,
        )
        return bt.simulate(
            data={"A": first, "B": market.set_axis(text_labels)}, symbols=["A", "B"],
            param_ranges={"candidate": [1, 2]},
        )

    expected = run(second)
    revised = second.copy()
    revised.loc[clock[-1], ["open", "high", "low", "close"]] = 1000.
    actual = run(revised)
    assert observed and all(latest <= window_end for latest, window_end in observed)
    pd.testing.assert_frame_equal(actual.positions.loc[:cutoff], expected.positions.loc[:cutoff])
    pd.testing.assert_series_equal(actual.equity.loc[:cutoff], expected.equity.loc[:cutoff])
    assert not actual.positions.loc[:cutoff].to_numpy().any()
    assert actual.positions.loc[clock[-1], "Position_A"] > 0.


def _run_static_lifecycle(
    frame: pd.DataFrame,
    *,
    market=None,
    registry=None,
    contract_size: float = 1.0,
    leverage: float = 3.0,
    fee_rate: float = 0.0005,
    native_backend: str = "python",
):
    return execute_native_event_lifecycle(
        datetime_index=frame.index,
        commands=(
            OrderCommand(
                timestamp=frame.index[0],
                symbol="BTC",
                side=OrderSide.BUY,
                order_type=OrderType.MARKET,
                qty=1.0,
                order_id="entry",
            ),
        ),
        closes={"BTC": frame.close},
        highs={"BTC": frame.high},
        lows={"BTC": frame.low},
        opens={"BTC": frame.open},
        volumes={"BTC": frame.volume},
        symbols=("BTC",),
        account=AccountConfig(initial_capital=10_000.0, leverage=3.0),
        execution=ExecutionConfig(),
        native_backend=native_backend,
        backend_policy="certified_only",
        execution_contract="event_lifecycle_v2_next_bar_close",
        report_level="audit",
        audit_sink="memory",
        audit_sink_path=None,
        funding_rate={"BTC": frame.funding_rate},
        use_funding=True,
        contract_size=contract_size,
        leverage=leverage,
        fee_rate=fee_rate,
        instruments=None,
        qty_step=None,
        lot_size=None,
        slot_size=None,
        min_qty=None,
        min_notional=None,
        market_handle=market,
        instrument_registry=registry,
    )


def test_phase58_exact_rejects_equal_length_timestamp_relabel_with_first_divergence() -> None:
    frames = _two_frames()
    with pytest.raises(ValueError, match=r"Exact mismatch.*row 1") as error:
        QuantBTEndpoint.prepare_market(frames, calendar_policy="exact")
    assert "2024-01-01 01:00:00+00:00" in str(error.value)


def test_phase58_wfo_exact_rejects_equal_length_shift_before_strategy_runs() -> None:
    calls = []

    def strategy(data, params, train_index, test_index, fold):
        calls.append(fold.fold_id)
        return pd.Series(0.0, index=test_index)

    engine = WalkForwardEngine(
        strategy,
        WalkForwardConfig(split_mode="2024-01-01 02:00:00+00:00", split_frequency="single", calendar_contract="exact_v2"),
    )
    with pytest.raises(ValueError, match=r"CalendarPlanV2 Exact mismatch.*row 1"):
        engine.run(_two_frames())
    assert calls == []


def test_phase58_explicit_legacy_wfo_contract_preserves_historical_row_count_adapter() -> None:
    frames = _two_frames()
    canonical = _index(0, 1, 3)
    aligned = _align_data_to_datetime_index(frames, canonical, calendar_contract="legacy_v1")
    assert aligned["ETH"].index.equals(canonical)


def test_phase_next02_calendar_divergence_reports_the_same_first_mismatch() -> None:
    reference = _index(0, 1, 2, 3)
    candidate = _index(0, 1, 4, 3)

    divergence = _first_wfo_calendar_divergence(reference, candidate)

    assert divergence == (2, reference[2], candidate[2])


def test_phase_next02_calendar_divergence_preserves_length_mismatch_surface() -> None:
    reference = _index(0, 1, 2)
    shorter = _index(0, 1)
    longer = _index(0, 1, 2, 3)

    assert _first_wfo_calendar_divergence(reference, shorter) == (2, reference[2], "<end>")
    assert _first_wfo_calendar_divergence(reference, longer) == (3, "<end>", longer[3])


@pytest.mark.parametrize("policy", ["intersection", "union", "primary_clock"])
def test_phase58_calendar_policies_match_independent_oracle(policy: str) -> None:
    frames = _two_frames()
    primary = "BTC" if policy == "primary_clock" else None
    handle = QuantBTEndpoint.prepare_market(
        frames,
        calendar_policy=policy,
        primary_symbol=primary,
        missing_policy="mark_to_last_no_execution",
    )
    source = {symbol: tuple(frame.index.view("int64")) for symbol, frame in frames.items()}
    canonical, maps = build_calendar_plan(
        source,
        policy=policy,
        primary_symbol=primary,
        missing_policy="mark_to_last_no_execution",
    )
    assert tuple(handle.calendar.timestamps_ns) == canonical
    for symbol, oracle in maps.items():
        actual = handle.calendar.map_for(symbol)
        assert tuple(None if item < 0 else int(item) for item in actual.canonical_to_local) == oracle.canonical_to_local
        assert tuple(None if item < 0 else int(item) for item in actual.local_to_canonical) == oracle.local_to_canonical
        assert tuple(actual.observed) == oracle.observed
        assert tuple(actual.stale) == oracle.stale
        assert tuple(actual.tradable) == oracle.tradable


def test_phase58_union_never_fabricates_ohlc_and_marking_is_separate() -> None:
    handle = QuantBTEndpoint.prepare_market(
        _two_frames(),
        calendar_policy=CalendarPolicyV2.UNION,
        missing_policy=MissingObservationPolicyV1.MARK_TO_LAST_NO_EXECUTION,
    )
    eth = handle.symbols.index("ETH")
    missing_row = 1
    assert not handle.observed[missing_row, eth]
    assert handle.stale[missing_row, eth]
    assert not handle.tradable[missing_row, eth]
    assert np.isnan(handle.opens[missing_row, eth])
    assert np.isnan(handle.closes[missing_row, eth])
    assert np.isfinite(handle.mark_closes[missing_row, eth])
    with pytest.raises(NotImplementedError, match="every symbol observation"):
        handle.execution_view()


def test_phase58_reorder_future_cutoff_cache_and_close_are_deterministic() -> None:
    frames = _two_frames()
    cache = PreparedMarketCacheV2(max_entries=2, max_bytes=10_000_000)
    first = QuantBTEndpoint.prepare_market(frames, calendar_policy="intersection", cache=cache)
    reversed_frames = {"BTC": frames["BTC"], "ETH": frames["ETH"]}
    second = QuantBTEndpoint.prepare_market(reversed_frames, calendar_policy="intersection", cache=cache)
    assert first is second
    assert cache.stats["hits"] == 1
    future = {symbol: pd.concat([frame, _frame(_index(5), float(frame.close.iloc[-1] + 1.0))]) for symbol, frame in frames.items()}
    cut_a = QuantBTEndpoint.prepare_market(frames, calendar_policy="intersection", cutoff_timestamp="2024-01-01 03:00:00+00:00")
    cut_b = QuantBTEndpoint.prepare_market(future, calendar_policy="intersection", cutoff_timestamp="2024-01-01 03:00:00+00:00")
    assert cut_a.fingerprint == cut_b.fingerprint
    view = cut_a.execution_view()
    assert np.shares_memory(view.closes, cut_a.closes)
    assert np.shares_memory(view.funding_event_mask, cut_a.shared_funding_event_mask)
    cut_a.close()
    with pytest.raises(RuntimeError, match="closed"):
        cut_a.execution_view()


def test_prepared_calendar_normalizes_timestamp_units_before_mapping_and_cache_lookup() -> None:
    nanos = _index(0, 1, 2).as_unit("ns")
    millis = nanos.as_unit("ms")
    different = pd.to_datetime(millis.asi8, unit="ns", utc=True)
    cache = PreparedMarketCacheV2(max_entries=3, max_bytes=10_000_000)
    base = QuantBTEndpoint.prepare_market(_frame(nanos, 100.0), cache=cache)
    same = QuantBTEndpoint.prepare_market(_frame(millis, 100.0), cache=cache)
    other = QuantBTEndpoint.prepare_market(_frame(different, 100.0), cache=cache)
    assert same is base
    assert other.fingerprint != base.fingerprint
    assert other.datetime_index.equals(different)

    plan = prepare_calendar_plan_v2({"A": millis, "B": nanos})
    assert plan.datetime_index.equals(nanos)
    assert plan.map_for("A").canonical_to_local.tolist() == [0, 1, 2]
    assert plan.map_for("B").canonical_to_local.tolist() == [0, 1, 2]


def test_prepared_calendar_refuses_colliding_normalized_input_names() -> None:
    index = _index(0, 1)
    frame = _frame(index, 100.0)
    with pytest.raises(ValueError, match="unique normalized symbols"):
        prepare_calendar_plan_v2({1: index, "1": index})
    with pytest.raises(ValueError, match="unique normalized symbols"):
        QuantBTEndpoint.prepare_market({1: frame, "1": _frame(index, 120.0)})
    with pytest.raises(ValueError, match="match the supplied market-data mapping exactly"):
        QuantBTEndpoint.prepare_market({"AAA": frame}, symbols=["AAA", "AAA"])
    with pytest.raises(ValueError, match="unique case-insensitive columns"):
        QuantBTEndpoint.prepare_market(frame.assign(CLOSE=frame["open"]))


def test_phase58_market_fingerprint_covers_volume_funding_and_event_clock() -> None:
    frame = _frame(_index(0, 1, 2), 100.0)
    baseline = QuantBTEndpoint.prepare_market({"BTC": frame})
    changed_volume = frame.copy()
    changed_volume.loc[changed_volume.index[1], "volume"] += 1.0
    changed_funding = frame.copy()
    changed_funding.loc[changed_funding.index[1], "funding_rate"] += 0.0001
    changed_event = frame.copy()
    changed_event.loc[changed_event.index[0], "funding_event_mask"] = True
    assert QuantBTEndpoint.prepare_market({"BTC": changed_volume}).fingerprint != baseline.fingerprint
    assert QuantBTEndpoint.prepare_market({"BTC": changed_funding}).fingerprint != baseline.fingerprint
    assert QuantBTEndpoint.prepare_market({"BTC": changed_event}).fingerprint != baseline.fingerprint


def test_phase58_duplicate_unsorted_ohlc_and_invalid_volume_fail_at_preparation() -> None:
    duplicate = _frame(_index(0, 1), 100.0)
    duplicate.index = pd.DatetimeIndex([duplicate.index[0], duplicate.index[0]])
    with pytest.raises(ValueError, match="duplicate"):
        prepare_market_handle_v2({"BTC": duplicate})
    invalid = _frame(_index(0, 1), 100.0)
    invalid.loc[invalid.index[0], "volume"] = -1.0
    with pytest.raises(ValueError, match="invalid volume"):
        prepare_market_handle_v2({"BTC": invalid})


def test_phase58_instrument_registry_quantization_matches_independent_oracle_and_minima() -> None:
    registry = QuantBTEndpoint.prepare_instruments(
        specs={
            "BTC": InstrumentSpec(
                symbol="BTC",
                tick_size=0.1,
                lot_size=0.25,
                min_qty=0.25,
                min_notional=5.0,
                contract_size=2.0,
                metadata={"max_qty": 10.0, "settlement_currency": "USDT", "venue": "BINANCE"},
            )
        },
        leverage=5.0,
        fee_rate=0.0005,
    )
    rule = registry.rule_for("BTC")
    assert rule.quantize_price(10.04, PricePurposeV2.LIMIT_BUY) == oracle_price(10.04, 0.1, side="buy", purpose="limit")
    assert rule.quantize_price(10.04, PricePurposeV2.STOP_SELL) == oracle_price(10.04, 0.1, side="sell", purpose="stop")
    assert rule.quantize_quantity(0.41, QuantityPurposeV2.RISK_INCREASING) == oracle_quantity(0.41, 0.25, purpose="risk_increasing")
    assert rule.quantize_quantity(3.0, QuantityPurposeV2.RISK_REDUCING, current_position=-0.31) == oracle_quantity(
        3.0, 0.25, purpose="risk_reducing", current_position=-0.31
    )
    assert rule.validate(10.0, 0.25).value == "accepted"
    assert rule.validate(1.0, 0.25).value == "min_notional"
    assert rule.contract_multiplier == 2.0
    assert registry.prepared_table().symbols == ("BTC",)


def test_phase58_v2_prepared_plan_rejects_symbol_mismatch_and_binds_matching_handles() -> None:
    market = QuantBTEndpoint.prepare_market({"BTC": _frame(_index(0, 1, 2), 100.0)})
    matching = QuantBTEndpoint.prepare_instruments(symbols=["BTC"], contract_size=1.0)
    plan = QuantBTEndpoint.prepare_execution_plan(market=market, instruments=matching)
    assert plan.timing_contract == "event_lifecycle_v2_next_bar_close"
    assert plan.metadata()["market_fingerprint"] == market.fingerprint
    mismatch = QuantBTEndpoint.prepare_instruments(symbols=["ETH"], contract_size=1.0)
    with pytest.raises(ValueError, match="symbols differ"):
        QuantBTEndpoint.prepare_execution_plan(market=market, instruments=mismatch)


def test_phase58_static_event_v2_adapter_uses_prepared_market_and_registry(monkeypatch) -> None:
    frame = _frame(_index(0, 1, 2, 3), 100.0)
    market = QuantBTEndpoint.prepare_market({"BTC": frame})
    registry = QuantBTEndpoint.prepare_instruments(symbols=["BTC"], contract_size=1.0, leverage=3.0, fee_rate=0.0005)
    outcome = execute_native_event_lifecycle(
        datetime_index=frame.index,
        commands=(
            OrderCommand(timestamp=frame.index[0], symbol="BTC", side=OrderSide.BUY, order_type=OrderType.MARKET, qty=1.0, order_id="entry"),
        ),
        closes={"BTC": frame.close},
        highs={"BTC": frame.high},
        lows={"BTC": frame.low},
        opens={"BTC": frame.open},
        volumes={"BTC": frame.volume},
        symbols=("BTC",),
        account=AccountConfig(initial_capital=10_000.0, leverage=3.0),
        execution=ExecutionConfig(),
        native_backend="python",
        backend_policy="certified_only",
        execution_contract="event_lifecycle_v2_next_bar_close",
        report_level="minimal",
        audit_sink="none",
        audit_sink_path=None,
        funding_rate={"BTC": frame.funding_rate},
        use_funding=True,
        contract_size=1.0,
        leverage=3.0,
        fee_rate=0.0005,
        instruments=None,
        qty_step=None,
        lot_size=None,
        slot_size=None,
        min_qty=None,
        min_notional=None,
        market_handle=market,
        instrument_registry=registry,
        calendar_contract="exact_v2",
    )
    assert outcome.result.metadata["calendar_contract"] == "exact_v2"
    assert outcome.result.metadata["prepared_market_v2"]["fingerprint"] == market.fingerprint
    assert outcome.result.metadata["instrument_registry_v2"]["fingerprint"] == registry.fingerprint

    endpoint = QuantBTEndpoint.event_driven(
        input_mode="orders",
        profile="research",
        backend="python",
        initial_capital=10_000.0,
        leverage=3.0,
        fee_rate=0.0005,
        execution_contract="event_lifecycle_v2_next_bar_close",
    )
    # A prepared V2 execution must not fall back to facade normalization or
    # reconstruct open/volume maps from pandas before entering the kernel.
    def unexpected_legacy_preparation(*args, **kwargs):
        raise AssertionError("prepared V2 route invoked a legacy market preparation helper")

    monkeypatch.setattr("quantbt.endpoint._normalize_single_data", unexpected_legacy_preparation)
    monkeypatch.setattr("quantbt.engines._market_open_volume", unexpected_legacy_preparation)
    public = endpoint.backtest(
        data=None,
        order_commands=(
            OrderCommand(timestamp=frame.index[0], symbol="BTC", side=OrderSide.BUY, order_type=OrderType.MARKET, qty=1.0, order_id="public-entry"),
        ),
        symbols=["BTC"],
        prepared_market=market,
        prepared_instruments=registry,
        calendar_contract="exact_v2",
    )
    assert public.metadata["calendar_contract"] == "exact_v2"
    assert public.metadata["prepared_market_v2"]["fingerprint"] == market.fingerprint


def test_phase58_prepared_static_route_uses_registry_and_matches_legacy_trace() -> None:
    frame = _frame(_index(0, 1, 2, 3), 100.0)
    legacy = _run_static_lifecycle(frame, contract_size=2.0, leverage=5.0, fee_rate=0.001)
    market = QuantBTEndpoint.prepare_market({"BTC": frame})
    registry = QuantBTEndpoint.prepare_instruments(
        symbols=["BTC"],
        contract_size=2.0,
        leverage=5.0,
        fee_rate=0.001,
    )
    # Deliberately contradictory legacy values prove the certified V2 route
    # consumes the registry arrays rather than merely recording them.
    prepared = _run_static_lifecycle(
        frame,
        market=market,
        registry=registry,
        contract_size=1.0,
        leverage=1.0,
        fee_rate=0.0,
    )
    pd.testing.assert_series_equal(legacy.result.equity, prepared.result.equity)
    pd.testing.assert_frame_equal(legacy.result.positions, prepared.result.positions)
    pd.testing.assert_series_equal(legacy.result.fees, prepared.result.fees)
    pd.testing.assert_series_equal(legacy.result.funding, prepared.result.funding)
    pd.testing.assert_frame_equal(
        legacy.result.metadata["command_outcome_report_v1"],
        prepared.result.metadata["command_outcome_report_v1"],
    )
    pd.testing.assert_frame_equal(
        legacy.result.metadata["lifecycle_event_report_v1"],
        prepared.result.metadata["lifecycle_event_report_v1"],
    )
    resolved = prepared.result.metadata["instrument_constraints_resolved"]["BTC"]
    assert resolved["contract_size"] == 2.0
    assert resolved["leverage"] == 5.0
    assert resolved["fee_rate"] == 0.001
    assert prepared.result.metadata["calendar_contract_requested"] == "legacy_v1"
    assert prepared.result.metadata["calendar_contract_resolved"] == "exact_v2"


def test_phase58_prepared_static_registry_arrays_match_rust_when_available() -> None:
    from quantbt.backends._native_event_rust import probe_native_event_rust_extension

    if not probe_native_event_rust_extension().available:
        pytest.skip("optional quantbt-native extension is not installed")
    frame = _frame(_index(0, 1, 2, 3), 100.0)
    market = QuantBTEndpoint.prepare_market({"BTC": frame})
    registry = QuantBTEndpoint.prepare_instruments(
        symbols=["BTC"],
        contract_size=2.0,
        leverage=5.0,
        fee_rate=0.001,
    )
    python = _run_static_lifecycle(
        frame,
        market=market,
        registry=registry,
        contract_size=1.0,
        leverage=1.0,
        fee_rate=0.0,
        native_backend="python",
    )
    rust = _run_static_lifecycle(
        frame,
        market=market,
        registry=registry,
        contract_size=1.0,
        leverage=1.0,
        fee_rate=0.0,
        native_backend="rust",
    )
    pd.testing.assert_series_equal(python.result.equity, rust.result.equity)
    pd.testing.assert_frame_equal(python.result.positions, rust.result.positions)
    pd.testing.assert_series_equal(python.result.fees, rust.result.fees)
    pd.testing.assert_series_equal(python.result.funding, rust.result.funding)


def test_phase58_v2_portfolio_and_package_adapters_are_parity_preserving() -> None:
    index = _index(0, 1, 2, 3)
    frames = {"BTC": _frame(index, 100.0), "ETH": _frame(index, 50.0)}
    market = QuantBTEndpoint.prepare_market(frames, calendar_policy="exact")
    registry = QuantBTEndpoint.prepare_instruments(
        symbols=["BTC", "ETH"], contract_size=1.0, leverage=5.0, fee_rate=0.0002
    )
    view = market.execution_view()
    arrays = registry.arrays()
    common = dict(
        timestamps_ns=view.timestamps_ns,
        opens=view.opens,
        highs=view.highs,
        lows=view.lows,
        closes=view.closes,
        volumes=view.volumes,
        funding=view.funding_rates,
        funding_mask=view.funding_event_mask,
        symbols=view.symbols,
        contract_sizes=arrays["contract_size"],
        leverages=arrays["leverage"],
        fee_rates=arrays["fee_rate"],
        initial_capital=10_000.0,
        maintenance_ratio=0.005,
        slippage_rate=0.0001,
        use_funding=False,
    )
    targets = np.array([[0.0, 0.0], [1.0, -1.0], [1.0, -1.0], [0.0, 0.0]])
    raw = run_portfolio_target_market(target_units=targets, **common)
    adapted = run_portfolio_target_market_v2(
        market=market,
        instruments=registry,
        initial_capital=10_000.0,
        maintenance_ratio=0.005,
        slippage_rate=0.0001,
        use_funding=False,
        target_units=targets,
    )
    np.testing.assert_allclose(raw.payload["equity"], adapted.payload["equity"], rtol=0.0, atol=1e-12)
    package = dict(
        command_bar=1,
        package_id=58,
        order_ids=np.array([581, 582], dtype=np.int64),
        symbol_ids=np.array([0, 1], dtype=np.uint32),
        signed_qty=np.array([1.0, -1.0]),
        source_age_ns=np.zeros(2, dtype=np.int64),
        venue_codes=np.ones(2, dtype=np.uint16),
        venue_sequence=np.array([0, 1], dtype=np.uint32),
    )
    raw_package = run_atomic_package_market(**package, **common)
    adapted_package = run_atomic_package_market_v2(
        market=market,
        instruments=registry,
        initial_capital=10_000.0,
        maintenance_ratio=0.005,
        slippage_rate=0.0001,
        use_funding=False,
        **package,
    )
    np.testing.assert_allclose(raw_package.payload["equity"], adapted_package.payload["equity"], rtol=0.0, atol=1e-12)
