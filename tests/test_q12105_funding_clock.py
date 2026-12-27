"""Independent legacy funding oracles; no native carry/lifecycle qualification."""

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ArbitrageLeg,
    BacktestEngineV2,
    CarryModel,
    FundingArbitrageSpec,
    HedgePolicy,
    HedgePolicyKind,
    NativeEventBackend,
    PortfolioBacktestEngine,
    QuantBTEndpoint,
    SizingPolicy,
    SizingPolicyKind,
)
from quantbt.backends.native_event import NativeEventConfig
from quantbt.core.funding_clock import FundingEventRates
from quantbt.core.orders import OrderIntent
from quantbt.core.preprocessor import make_funding_mask, prepare_funding
from quantbt.core.schema import OrderSide, OrderType


def _portfolio(index, targets, rates, *, symbol="RENAMED-PERP", backend="native_portfolio",
               hedge_type="target_units", use_funding=True, **kwargs):
    prices = {symbol: pd.Series(100.0, index=index)}
    return PortfolioBacktestEngine(
        datetime_index=index,
        positions={symbol: pd.Series(targets, index=index, dtype=float)},
        closes=prices,
        highs=prices,
        lows=prices,
        backend=backend,
        account=AccountConfig(initial_capital=1000.0, leverage=1.0),
        hedge_type=hedge_type,
        contract_size=1.0,
        fee_rate=0.0,
        use_funding=use_funding,
        funding_rate=rates,
        **kwargs,
    ).result


def _funding_package(backend, rates, *, use_funding=True, frequency="8h"):
    index = pd.date_range("2024-01-01", periods=4, freq=frequency, tz="UTC")
    spec = FundingArbitrageSpec(
        arb_id="Q12105_PUBLIC_BINDING",
        legs=(ArbitrageLeg("REFERENCE", 1.0, role="primary"),
              ArbitrageLeg("CARRY-RENAMED", -1.0, role="hedge", funding_enabled=True)),
        hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_NOTIONAL_TO_BASE_QTY,
                                   notional=100.0, reference_symbol="REFERENCE"),
        carry_model=CarryModel(kind="funding", funding_interval_hours=8),
    )
    prices = {leg.symbol: pd.Series(100.0, index=index) for leg in spec.legs}
    endpoint = QuantBTEndpoint.arbitrage(
        arb_type=spec.arb_type.value, spec=spec, backend=backend, native_backend="python",
        initial_capital=1000.0, leverage=1.0, fee_rate=0.0,
        use_funding=use_funding, funding_rate=rates,
    )
    return endpoint.backtest(
        datetime_index=index, closes=prices, highs=prices, lows=prices,
        signal=pd.Series([0.0, 1.0, 1.0, 0.0], index=index),
    )


@pytest.mark.parametrize("backend", ["native_vectorized", "native_event"])
@pytest.mark.parametrize("rates", [{}, {"WRONG-ALIAS": 0.01}, {"REFERENCE": 0.01}])
def test_public_issue68_package_rejects_missing_enabled_binding(backend, rates):
    with pytest.raises(KeyError, match="missing funding-enabled symbol.*CARRY-RENAMED"):
        _funding_package(backend, rates)


@pytest.mark.parametrize("backend", ["native_vectorized", "native_event"])
@pytest.mark.parametrize("rate", [0.0, 0.01])
@pytest.mark.parametrize("include_disabled", [False, True])
def test_public_issue68_package_binds_enabled_only_and_preserves_explicit_zero(backend, rate, include_disabled):
    rates = {"CARRY-RENAMED": rate}
    if include_disabled:
        rates["REFERENCE"] = 0.99
    result = _funding_package(backend, rates)
    np.testing.assert_allclose(result.positions.iloc[1], [1, -1])
    np.testing.assert_allclose(result.funding, [0, 0, -100 * rate, -100 * rate])
    np.testing.assert_allclose(result.equity, [1000, 1000, 1000 + 100 * rate, 1000 + 200 * rate])
    carry = result.metadata["carry_report"]
    np.testing.assert_array_equal(carry.loc[carry["symbol"] == "REFERENCE", "funding_cost"], 0.0)


@pytest.mark.parametrize("backend", ["native_vectorized", "native_event"])
def test_public_issue68_daily_package_preserves_all_carried_settlements(backend):
    result = _funding_package(backend, {"CARRY-RENAMED": 0.01}, frequency="D")
    np.testing.assert_allclose(result.positions.iloc[1], [1, -1])
    np.testing.assert_allclose(result.funding, [0, 0, -3, -3])
    np.testing.assert_allclose(result.equity, [1000, 1000, 1003, 1006])


@pytest.mark.parametrize("backend", ["native_vectorized", "native_event"])
def test_public_package_inactive_funding_keeps_unused_binding_compatibility(backend):
    result = _funding_package(backend, {"WRONG-ALIAS": None}, use_funding=False)
    np.testing.assert_array_equal(result.funding, 0.0)
    np.testing.assert_array_equal(result.equity, 1000.0)


@pytest.mark.parametrize("form", ["scalar", "series", "mapping_scalar", "mapping_series", "events"])
def test_public_vectorized_portfolio_facade_forwards_supported_funding_input(form):
    index = pd.date_range("2024-01-01", periods=4, freq="8h", tz="UTC")
    rates = pd.Series(0.001, index=index) if "series" in form else 0.001
    if form == "events":
        rates = FundingEventRates(pd.Series([0.001, 0.001], index=index[2:]))
    if form.startswith("mapping"):
        rates = {"RENAMED-PERP": rates}
    result = _portfolio(index, [0, -3, -1, 0], rates, backend="native_vectorized",
                        hedge_type="unit", alloc_per_trade=100.0)
    np.testing.assert_allclose(result.positions.iloc[:, 0], [0, -3, -1, 0])
    np.testing.assert_allclose(result.funding, [0, 0, -0.3, -0.1])
    np.testing.assert_allclose(result.equity, [1000, 1000, 1000.3, 1000.4])


@pytest.mark.parametrize("rate_options", [{}, {"funding_rate": None}])
def test_public_vectorized_portfolio_facade_keeps_omitted_rate_default_zero(rate_options):
    index = pd.date_range("2024-01-01", periods=4, freq="8h", tz="UTC")
    prices = {"RENAMED": pd.Series(100.0, index=index)}
    result = PortfolioBacktestEngine(
        datetime_index=index, positions={"RENAMED": pd.Series([0, -3, -1, 0], index=index)},
        closes=prices, highs=prices, lows=prices, backend="native_vectorized",
        account=AccountConfig(initial_capital=1000.0), hedge_type="unit", contract_size=1.0,
        alloc_per_trade=100.0,
        fee_rate=0.0, use_funding=True, **rate_options,
    ).result
    np.testing.assert_allclose(result.positions.iloc[:, 0], [0, -3, -1, 0])
    np.testing.assert_array_equal(result.funding, 0.0)
    np.testing.assert_array_equal(result.equity, 1000.0)


def test_public_vectorized_portfolio_facade_can_disable_unused_funding_stream():
    index = pd.date_range("2024-01-01", periods=4, freq="8h", tz="UTC")
    result = _portfolio(index, [0, -3, -1, 0], {"WRONG-ALIAS": None},
                        backend="native_vectorized", hedge_type="unit", alloc_per_trade=100.0,
                        use_funding=False)
    np.testing.assert_allclose(result.positions.iloc[:, 0], [0, -3, -1, 0])
    np.testing.assert_array_equal(result.funding, 0.0)
    np.testing.assert_array_equal(result.equity, 1000.0)


def test_public_vectorized_portfolio_facade_rejects_forwarded_missing_binding():
    index = pd.date_range("2024-01-01", periods=4, freq="8h", tz="UTC")
    with pytest.raises(KeyError, match="missing symbol"):
        _portfolio(index, [0, -3, -1, 0], {"WRONG-ALIAS": 0.001},
                   backend="native_vectorized", hedge_type="unit", alloc_per_trade=100.0)


@pytest.mark.parametrize("frequency", ["min", "h", "D"])
def test_public_legacy_daily_repro_preserves_defaults_and_metadata(frequency):
    index = pd.date_range("2024-01-01", "2024-01-04", freq=frequency, tz="UTC")
    result = _portfolio(index, (index >= pd.Timestamp("2024-01-02T00:00Z")).astype(float), 0.01)
    daily = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
    np.testing.assert_allclose(result.equity.reindex(daily), [1000, 1000, 997, 994], atol=1e-9)
    assert result.funding.sum() == pytest.approx(6.0)
    assert result.metadata["funding_rate_unit"] == "per_event_or_carried_interval_sum"
    assert result.metadata["funding_calendar"] == "utc_8h_events_close_proxy_interval_settlement_v2"
    assert result.metadata["portfolio_contract_report"]["passed"]


@pytest.mark.parametrize("frequency", ["min", "h"])
@pytest.mark.parametrize("symbol", ["RENAMED-PERP", "UNRELATED-INSTRUMENT"])
def test_public_explicit_events_are_once_only_across_reporting_clocks(frequency, symbol):
    index = pd.date_range("2024-01-01", "2024-01-04", freq=frequency, tz="UTC")
    events = pd.Series([0.001, 0.002, -0.0005], index=pd.to_datetime([
        "2024-01-02T08:00Z", "2024-01-02T16:00Z", "2024-01-03T00:00Z",
    ]))
    before = events.copy(deep=True)
    rates = FundingEventRates(events)
    targets = np.where(index >= pd.Timestamp("2024-01-02T00:00Z"), -3.0, 0.0)
    result = _portfolio(index, targets, {symbol: rates}, symbol=symbol)
    # Actual short3 at100 receives .3 + .6 - .15, not requested/future exposure.
    assert result.funding.sum() == pytest.approx(-0.75)
    assert result.equity.iloc[-1] == pytest.approx(1000.75)
    assert result.positions.iloc[-1, 0] == -3.0
    assert result.funding.loc["2024-01-04"].sum() == 0.0
    pd.testing.assert_series_equal(events, before)


def test_public_sparse_interval_counts_every_observed_settlement_not_future_mean():
    index = pd.to_datetime(["2024-01-01T00:00Z", "2024-01-01T01:00Z", "2024-01-02T01:00Z"])
    rates = pd.Series([0.01, 0.02, 0.03, 0.99], index=pd.to_datetime([
        "2024-01-01T08:00Z", "2024-01-01T16:00Z", "2024-01-02T00:00Z", "2024-01-02T01:00Z",
    ]))
    result = _portfolio(index, [0, -3, -3], rates)
    np.testing.assert_allclose(result.funding, [0, 0, -18])
    np.testing.assert_allclose(result.equity, [1000, 1000, 1018])
    changed = rates.copy()
    changed.iloc[-1] = -100.0
    mutated = _portfolio(index, [0, -3, -3], changed)
    pd.testing.assert_series_equal(result.equity, mutated.equity)


@pytest.mark.parametrize("frequency", ["h", "D"])
def test_public_daily_observation_contract_sums_each_rate_on_carried_three(frequency):
    index = pd.date_range("2024-01-01", "2024-01-04", freq=frequency, tz="UTC")
    rates = pd.Series([0.0, 0.001, 0.002, -0.0005, 0.0], index=pd.to_datetime([
        "2024-01-01T00:00Z", "2024-01-02T08:00Z", "2024-01-02T16:00Z",
        "2024-01-03T00:00Z", "2024-01-03T08:00Z",
    ]))
    targets = np.where(index >= pd.Timestamp("2024-01-02T00:00Z"), -3.0, 0.0)
    result = _portfolio(index, targets, rates)
    daily = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
    np.testing.assert_allclose(result.equity.reindex(daily), [1000, 1000, 1000.75, 1000.75])
    assert result.funding.sum() == pytest.approx(-0.75)


def test_public_exact_events_use_actual_quantized_carried_quantity_before_rebalance():
    index = pd.date_range("2024-01-01", periods=4, freq="8h", tz="UTC")
    rates = FundingEventRates(pd.Series([0.001, 0.002], index=index[2:]))
    result = _portfolio(index, [0, -3.8, -1.8, 0], rates, qty_step=1.0)
    np.testing.assert_allclose(result.positions.iloc[:, 0], [0, -3, -1, 0])
    np.testing.assert_allclose(result.funding, [0, 0, -0.3, -0.2])
    np.testing.assert_allclose(result.equity, [1000, 1000, 1000.3, 1000.5])


@pytest.mark.parametrize("runtime", ["numba", "rust"])
def test_public_vectorized_target_route_consumes_settled_events_without_repetition(runtime):
    index = pd.date_range("2024-01-01", periods=5, freq="8h", tz="UTC")
    prices = {"RENAMED": pd.Series(100.0, index=index)}
    result = BacktestEngineV2(
        datetime_index=index, target_units={"RENAMED": pd.Series([0, -3, -1, 0, 0], index=index)},
        closes=prices, highs=prices, lows=prices,
        backend="native_vectorized", target_runtime=runtime,
        account=AccountConfig(initial_capital=1000.0), fee_rate=0.0,
        use_funding=True, contract_size=1.0,
        funding_rate={"RENAMED": FundingEventRates(pd.Series([0.001, 0.002], index=index[2:4]))},
    ).result
    np.testing.assert_allclose(result.funding, [0, 0, -0.3, -0.2, 0])
    np.testing.assert_allclose(result.equity, [1000, 1000, 1000.3, 1000.5, 1000.5])


@pytest.mark.parametrize("runtime", ["python", "rust"])
def test_public_event_orders_receive_carry_on_actual_filled_three_not_later_close(runtime):
    index = pd.date_range("2024-01-01", periods=4, freq="8h", tz="UTC")
    prices = {"INSTRUMENT": pd.Series(100.0, index=index)}
    backend = NativeEventBackend(NativeEventConfig(
        account=AccountConfig(initial_capital=1000.0),
        native_backend=runtime, use_funding=True,
    ))
    result = backend.run_orders(
        datetime_index=index, closes=prices, highs=prices, lows=prices,
        funding_rate=FundingEventRates(pd.Series([0.001, 0.002], index=index[2:])),
        orders=[
            OrderIntent(timestamp=index[1], symbol="INSTRUMENT", side=OrderSide.SELL,
                        order_type=OrderType.MARKET, qty=3.0),
            OrderIntent(timestamp=index[2], symbol="INSTRUMENT", side=OrderSide.BUY,
                        order_type=OrderType.MARKET, qty=2.0),
        ],
    )
    np.testing.assert_allclose(result.positions.iloc[:, 0], [0, -3, -1, -1])
    np.testing.assert_allclose(result.funding, [0, 0, -0.3, -0.2])
    assert result.equity.iloc[-1] == pytest.approx(1000.5)


def test_public_independent_symbols_keep_separate_rates_and_entitlements():
    index = pd.date_range("2024-01-01", periods=3, freq="8h", tz="UTC")
    prices = {name: pd.Series(100.0, index=index) for name in ("A", "B")}
    result = PortfolioBacktestEngine(
        datetime_index=index,
        positions={"A": pd.Series([0, -3, -3], index=index),
                   "B": pd.Series([0, 2, 2], index=index)},
        closes=prices, highs=prices, lows=prices,
        account=AccountConfig(initial_capital=1000.0), backend="native_portfolio",
        hedge_type="target_units", contract_size=1.0, fee_rate=0.0, use_funding=True,
        funding_rate={"A": FundingEventRates(pd.Series([0.001], index=index[2:])),
                      "B": FundingEventRates(pd.Series([0.002], index=index[2:]))},
    ).result
    # A receives .3, B pays .4, despite sharing the same settlement instant.
    np.testing.assert_allclose(result.funding, [0, 0, 0.1], atol=1e-12)
    assert result.equity.iloc[-1] == pytest.approx(999.9)


@pytest.mark.parametrize("rates,error,message", [
    ({"WRONG-ALIAS": 0.01}, KeyError, "missing symbol"),
    ({"RENAMED-PERP": 0.01, "WRONG-ALIAS": 0.01}, KeyError, "unknown symbol"),
    ({"RENAMED-PERP": None}, ValueError, "missing funding rate"),
    (pd.Series([0.01], index=pd.to_datetime(["2024-01-01T16:00Z"])), ValueError, "missing funding rate"),
    (pd.Series([np.nan], index=pd.to_datetime(["2024-01-01T00:00Z"])), ValueError, "finite"),
    (pd.Series([np.inf], index=pd.to_datetime(["2024-01-01T00:00Z"])), ValueError, "finite"),
])
def test_public_missing_or_invalid_binding_is_not_zero(rates, error, message):
    index = pd.date_range("2024-01-01", periods=4, freq="8h", tz="UTC")
    with pytest.raises(error, match=message):
        _portfolio(index, [0, -3, -3, -3], rates)


def test_public_explicit_zero_is_valid_and_inactive_funding_ignores_missing_stream():
    index = pd.date_range("2024-01-01", periods=3, freq="8h", tz="UTC")
    result = _portfolio(index, [0, -3, -3], {"RENAMED-PERP": 0.0})
    np.testing.assert_array_equal(result.funding, 0.0)
    np.testing.assert_array_equal(result.equity, 1000.0)
    prices = {"A": pd.Series(100.0, index=index)}
    result = PortfolioBacktestEngine(
        datetime_index=index, positions=prices, closes=prices,
        account=AccountConfig(initial_capital=1000.0), hedge_type="target_units",
        contract_size=1.0, fee_rate=0.0, use_funding=False, funding_rate={"WRONG": None},
    ).result
    np.testing.assert_array_equal(result.funding, 0.0)


def test_public_coarse_events_require_entitlement_aware_caller():
    index = pd.date_range("2024-01-01", periods=3, freq="D", tz="UTC")
    events = pd.Series([0.001], index=pd.to_datetime(["2024-01-02T08:00Z"]))
    with pytest.raises(ValueError, match="require an entitlement-aware event caller"):
        _portfolio(index, [0, -3, -3], FundingEventRates(events))


@pytest.mark.parametrize("when,message", [
    ("2024-01-01T00:00Z", "first bar"),
    ("2024-01-01T09:00Z", "unsupported funding schedule"),
])
def test_public_unrepresentable_event_clock_fails_instead_of_losing_event(when, message):
    index = pd.date_range("2024-01-01", periods=25, freq="h", tz="UTC")
    with pytest.raises(ValueError, match=message):
        _portfolio(index, np.full(len(index), -3.0),
                   FundingEventRates(pd.Series([0.001], index=pd.to_datetime([when]))))


@pytest.mark.parametrize("options", [
    {"data_role": "predicted"}, {"rate_unit": "annual"},
    {"rate_unit": "percent_per_event"}, {"contract_version": "future_mean"},
])
def test_public_event_data_role_units_and_version_are_not_inferred(options):
    index = pd.date_range("2024-01-01", periods=3, freq="8h", tz="UTC")
    with pytest.raises(ValueError, match="requires settled|unsupported funding event contract"):
        _portfolio(index, [0, -3, -3],
                   FundingEventRates(pd.Series([0.001], index=index[2:]), **options))


@pytest.mark.parametrize("unit", ["s", "ms", "us", "ns"])
@pytest.mark.parametrize("timezone", [None, "UTC", "Asia/Ho_Chi_Minh"])
def test_default_clock_uses_physical_instants_and_excludes_opening_state(unit, timezone):
    index = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
    index = index.tz_convert(timezone) if timezone else index.tz_localize(None)
    index = index.as_unit(unit)
    np.testing.assert_array_equal(make_funding_mask(index), [False, True, True, True])
    np.testing.assert_allclose(prepare_funding(0.001, ["A"], index)["A"], [0.001, 0.003, 0.003, 0.003])


@pytest.mark.parametrize("defect", ["duplicate", "unordered", "nat"])
def test_shared_clock_rejects_invalid_calendar_in_both_entry_points(defect):
    index = pd.date_range("2024-01-01", periods=3, freq="8h", tz="UTC")
    if defect == "duplicate":
        index = index[[0, 1, 1]]
    elif defect == "unordered":
        index = index[[1, 0, 2]]
    else:
        index = pd.DatetimeIndex([index[0], pd.NaT, index[2]])
    for entry in (make_funding_mask, lambda clock: prepare_funding(0.01, ["A"], clock)):
        with pytest.raises(ValueError, match="unique and increasing|NaT"):
            entry(index)


def test_duplicate_event_instants_need_identity_capable_caller_not_silent_dedupe():
    index = pd.date_range("2024-01-01", periods=3, freq="8h", tz="UTC")
    rates = FundingEventRates(pd.Series([0.001, 0.002], index=index[[2, 2]]))
    with pytest.raises(ValueError, match="unique and increasing"):
        _portfolio(index, [0, -3, -3], rates)


def test_empty_and_single_timestamp_default_clocks_have_no_settlements():
    index = pd.date_range("2024-01-01", periods=1, tz="UTC")
    for clock in (index, index[:0]):
        np.testing.assert_array_equal(make_funding_mask(clock), np.zeros(len(clock), dtype=bool))
        assert len(prepare_funding(0.01, ["A"], clock)["A"]) == len(clock)


@pytest.mark.parametrize("backend", ("native_portfolio", "legacy", "native_vectorized"))
@pytest.mark.parametrize("side", (1, -1), ids=("long", "short"))
@pytest.mark.parametrize("settled", (True, False), ids=("settled", "observations"))
def test_funding_keeps_amounts_when_rate_timestamps_use_mixed_offsets(backend, side, settled):
    clock = pd.date_range("2026-03-08", periods=4, freq="8h", tz="UTC")
    # Rates arrive in reverse order under different offset and precision spellings.
    labels = [
        clock[3].tz_convert("America/New_York").isoformat(),
        f"{clock[2].tz_convert('Asia/Singapore'):%Y-%m-%dT%H:%M:%S}.000000000+08:00",
    ]
    series = pd.Series([-0.00625, 0.0175], index=labels)
    if not settled:
        series.loc[clock[0].isoformat()] = 0.
    rates = FundingEventRates(series) if settled else series
    held = [0., 3. * side, 2. * side, 0.]
    result = _portfolio(clock, held, rates, backend=backend, hedge_type="unit", alloc_per_trade=100.)
    assert result.positions.iloc[:, 0].tolist() == held
    assert result.funding.to_list() == pytest.approx([0., 0., 5.25 * side, -1.25 * side])
    assert result.equity.iloc[-1] == pytest.approx(1000. - 4. * side)


def test_funding_rates_refuse_duplicate_instants_across_offsets():
    clock = pd.date_range("2026-03-08", periods=4, freq="8h", tz="UTC")
    instant = clock[2]
    labels = [instant.isoformat(), instant.tz_convert("America/New_York").isoformat()]
    rates = FundingEventRates(pd.Series([0.02, -0.02], index=labels))
    with pytest.raises(ValueError, match="funding rate timestamps must be unique"):
        _portfolio(clock, [0., 1., 1., 0.], rates)
