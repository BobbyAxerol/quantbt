"""Independent decimal fixtures for MAC's standalone sizing and ledger gate."""
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from quantbt import AccountConfig, BacktestEngineV2, ExecutionConfig, QuantBTEndpoint


def market(prices):
    index = pd.date_range("2025-01-01T06:00Z", periods=len(prices), freq="h").as_unit("ns")
    return pd.DataFrame({field: prices for field in ("open", "high", "low", "close")}, index=index)


def signal(data, values):
    return pd.Series(values, index=data.index, dtype=float)


@pytest.mark.parametrize("runtime", ["numba", "rust"])
@pytest.mark.parametrize("multiplier", ["0.01", "0.1", "1", "2", "10", "100"])
def test_pct_equity_sizes_both_sides_from_NAV_not_leverage(runtime, multiplier):
    data = market([100.] * 6)
    result = QuantBTEndpoint.pct_equity(
        target_runtime=runtime, contract_size=float(multiplier), initial_capital=1000.,
        alloc_per_trade=.5, leverage=4., qty_step=.001, min_qty=.001,
        fee_rate=0., slippage_bps=0., use_funding=False,
    ).backtest(data=data, signal=signal(data, [0, 1, 1, 0, -1, 0]))
    contracts = float(Decimal(500) / (Decimal(100) * Decimal(multiplier)))
    np.testing.assert_allclose(result.positions.iloc[:, 0], [0, contracts, contracts, 0, -contracts, 0])
    np.testing.assert_array_equal(result.equity, 1000.)


@pytest.mark.parametrize("runtime", ["numba", "rust"])
@pytest.mark.parametrize(("minimum", "accepted"), [(.6, [0, 0, 0, 0]), (.1, [0, .4, .4, 0])])
def test_pct_equity_binds_named_multiplier_lot_minimum_and_funding(runtime, minimum, accepted):
    data = market([100., 100., 110., 130.])
    options = dict(
        target_runtime=runtime, initial_capital=1000., alloc_per_trade=.5, leverage=4.,
        fee_rate=0., slippage_bps=0., use_funding=True,
    )
    named = QuantBTEndpoint.pct_equity(
        contract_size={"E": 10.}, qty_step={"E": .2}, min_qty={"E": minimum},
        funding_rate={"E": .01}, **options,
    ).backtest(data=data, signal=signal(data, [0, 1, 1, 0]), symbols=["E"])
    scalar = QuantBTEndpoint.pct_equity(
        contract_size=10., qty_step=.2, min_qty=minimum, funding_rate=.01, **options,
    ).backtest(data=data, signal=signal(data, [0, 1, 1, 0]))
    assert list(named.positions) == ["Position_DEFAULT"]
    np.testing.assert_allclose(named.positions.iloc[:, 0], accepted)
    # 0.4 contracts × 10 multiplier × 110 fixing × 1% = 4.40.
    expected_nav = [1000., 1000., 1035.6, 1115.6] if minimum == .1 else [1000.] * 4
    np.testing.assert_allclose(named.equity, expected_nav)
    pd.testing.assert_series_equal(named.equity, scalar.equity)
    if runtime == "rust":
        assert named.metadata["pct_equity_transition"]["resolved_input_symbol"] == "E"
        assert named.metadata["pct_equity_transition"]["requested_symbol_ignored_for_legacy_compatibility"] is None
        np.testing.assert_allclose(named.funding, [0, 0, 4.4 if minimum == .1 else 0, 0])


@pytest.mark.parametrize("runtime", ["numba", "rust"])
@pytest.mark.parametrize("sizing", ["unit", "notional", "signal", "signal_notional"])
def test_target_sizing_uses_its_declared_anchor_and_realized_cash(runtime, sizing):
    data = market([125., 100., 125., 100., 125., 125.])
    result = BacktestEngineV2(
        data=data, signals=signal(data, [0, 1, 1, -1, -1, 0]), symbols=["E"],
        backend="native_vectorized", hedge_type=sizing, target_runtime=runtime,
        contract_size=10., alloc_per_trade=100., fee_rate=0., use_funding=False,
        account=AccountConfig(initial_capital=1000., leverage=4.), execution=ExecutionConfig(slippage_bps=0.),
    ).result
    if sizing == "unit":
        expected = [0, .08, .08, -.08, -.08, 0]
        equity = [1000, 1000, 1020, 1000, 980, 980]
    elif sizing == "notional":
        expected = [0, .1, .08, -.1, -.08, 0]
        equity = [1000, 1000, 1025, 1005, 980, 980]
    else:
        expected = [0, .1, .1, -.1, -.1, 0]
        equity = [1000, 1000, 1025, 1000, 975, 975]
    np.testing.assert_allclose(result.positions.iloc[:, 0], expected)
    np.testing.assert_allclose(result.equity, equity)
    assert not result.fills


@pytest.mark.parametrize("runtime", ["numba", "rust"])
def test_prepared_target_preserves_runtime_nan_flat_reset_and_model_notice(runtime):
    data = market([100., 100., 110., 130.]).assign(stop_loss=80.)
    values = signal(data, [0, 1, np.nan, 0])
    endpoint = QuantBTEndpoint.signal_notional(
        target_runtime=runtime, initial_capital=1000., alloc_per_trade=100., fee_rate=0., use_funding=False,
    )
    context = endpoint.prepare_service_context(data=data, symbols=["E"])
    with pytest.warns(RuntimeWarning, match="does not certify intrabar"):
        first = context.backtest(signal=signal(data, [0, -1, -1, -1]))
    assert first.positions.iloc[-1, 0] == -1.
    with pytest.warns(RuntimeWarning, match="does not certify intrabar"):
        prepared = context.backtest(signal=values)
    with pytest.warns(RuntimeWarning, match="does not certify intrabar"):
        direct = endpoint.backtest(data=data, signal=values, symbols=["E"])
    expected_runtime = "rust_direct_target_v1" if runtime == "rust" else "numba_units_v2"
    for result in (prepared, direct):
        assert result.metadata["target_runtime"] == expected_runtime
        assert result.metadata["certification_status"] == "uncertified_intrabar_columns_on_close_target"
        assert result.metadata["intrabar_misuse_markers"] == ["stop_loss"]
        np.testing.assert_allclose(result.positions.iloc[:, 0], [0, 1, 0, 0])
        np.testing.assert_allclose(result.equity, [1000, 1000, 1010, 1010])


@pytest.mark.parametrize("runtime", ["numba", "rust"])
@pytest.mark.parametrize("route", ["direct", "prepared", "pct_equity"])
def test_infinite_scalar_targets_refused_before_sign_mapping(runtime, route):
    data = market([100., 100., 110., 120.])
    values = signal(data, [0, np.inf, 1, 0])
    factory = QuantBTEndpoint.pct_equity if route == "pct_equity" else QuantBTEndpoint.signal_notional
    endpoint = factory(target_runtime=runtime, use_pyramiding=False, use_funding=False)
    if route == "prepared":
        runner = endpoint.prepare_service_context(data=data)
        with pytest.raises(ValueError, match="must not contain infinite"):
            runner.backtest(signal=values)
        assert runner.runs == 0
    else:
        with pytest.raises(ValueError, match="must not contain infinite"):
            endpoint.backtest(data=data, signal=values)
    assert endpoint.result is None and endpoint.engine is None


def test_prepared_signal_calendar_compares_instants_instead_of_integer_storage():
    data = market([100., 100., 110., 120.])
    data.index = data.index.as_unit("ms")
    wrong = pd.Series([0., 1., 1., 0.], index=pd.to_datetime(data.index.asi8, unit="ns", utc=True))
    endpoint = QuantBTEndpoint.signal_notional(initial_capital=1000., alloc_per_trade=100., use_funding=False)
    context = endpoint.prepare_service_context(data=data)
    direct = endpoint.backtest(data=data, signal=wrong)
    prepared = context.backtest(signal=wrong)
    np.testing.assert_array_equal(prepared.positions, 0.)
    pd.testing.assert_frame_equal(prepared.positions, direct.positions)


@pytest.mark.parametrize("runtime", ["numba", "rust"])
def test_missing_execution_price_and_future_suffix_cannot_create_an_earlier_target_fill(runtime):
    data = market([100., np.nan, 125., 125., 125.])
    future = market([100., np.nan, 125., 80., 220.])
    values = signal(data, [0, 1, 1, 1, 0])
    endpoint = QuantBTEndpoint.signal_notional(
        target_runtime=runtime, initial_capital=1000., alloc_per_trade=100.,
        contract_size=10., fee_rate=0., use_funding=False,
    )
    for observed in (data, future):
        result = endpoint.prepare_service_context(data=observed).backtest(signal=values)
        np.testing.assert_allclose(result.positions.iloc[:3, 0], [0, 0, .08])
        np.testing.assert_array_equal(result.equity.iloc[:3], 1000.)


@pytest.mark.parametrize("split_exit", [False, True])
def test_fill_replay_reversal_cash_and_fee_split_reconcile_an_independent_decimal_oracle(split_exit):
    data = market([100., 100., 110., 110.])
    rows = [(1, 1, 1, "E", 3., 100., .3)]
    exits = [(-3., .33), (-2., .22)] if split_exit else [(-5., .55)]
    rows.extend((2, n, n+1, "E", qty, 110., fee) for n, (qty, fee) in enumerate(exits, 1))
    tape = pd.DataFrame(rows, columns=["bar_index", "sequence", "event_id", "symbol", "signed_qty", "price", "fee"])
    result = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2", initial_capital=1000., leverage=4., use_funding=False,
        report_level="audit",
    ).backtest(data=data, symbols=["E"], fill_replay=tape)
    expected_cash = [1000., 999.70, 1029.15, 1029.15]
    np.testing.assert_allclose(result.positions["Position_E"], [0, 3, -2, -2])
    np.testing.assert_allclose(result.diagnostics["AverageEntry_E"].iloc[1:], [100, 110, 110])
    np.testing.assert_allclose(result.diagnostics["cash"], expected_cash)
    np.testing.assert_allclose(result.equity, expected_cash)
    np.testing.assert_allclose(result.fees, [0, .30, .55, 0])
    assert result.metadata["accepted_fill_count"] == len(rows)
