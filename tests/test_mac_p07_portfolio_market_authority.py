"""Gate P close-target controls with independent quantity and NAV oracles."""

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.schema import AccountConfig, InstrumentSpec


def _calendar():
    return pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC")


def _market(index, close):
    return pd.DataFrame({field: close for field in ("high", "low", "close")}, index=index)


def _run(data, positions, route, **config):
    endpoint = QuantBTEndpoint.portfolio(
        backend="legacy_portfolio" if route == "legacy" else "native_portfolio",
        fee_rate=0., use_funding=False, **config,
    )
    if route == "prepared":
        return endpoint.prepare_service_context(data=data).backtest(positions=positions)
    return endpoint.backtest(data=data, positions=positions)


@pytest.mark.parametrize("route", ["direct", "prepared"])
def test_portfolio_metadata_cannot_make_a_carried_mark_executable(route):
    index = _calendar()
    prices = _market(index, [100., 100., np.nan, 120.])
    target = pd.DataFrame({"A": [0., 0., 1., 0.]}, index=index)
    account = AccountConfig(initial_capital=1000., metadata={"portfolio_max_stale_bars": 1})
    result = _run({"A": prices}, target, route, hedge_type="target_units", account=account)
    np.testing.assert_array_equal(result.positions["Position_A"], [0., 0., 0., 0.])
    np.testing.assert_array_equal(result.equity, [1000.] * 4)
    np.testing.assert_array_equal(result.metadata["turnover_series"], [0.] * 4)


@pytest.mark.parametrize("route", ["direct", "prepared"])
@pytest.mark.parametrize("stale_weight,accepted", [(0.1, 0.), (0.2, 1.)])
def test_equity_sizing_distinguishes_no_stale_delta_from_a_stale_order(route, stale_weight, accepted):
    index = _calendar()
    data = {"A": _market(index, [100., 100., np.nan, 100.]),
            "B": _market(index, [100., 100., 100., 60.])}
    targets = pd.DataFrame({"A": [0., .1, stale_weight, 0.], "B": [0., .1, 0., 0.]}, index=index)
    result = _run(data, targets, route, hedge_type="target_weight", initial_capital=1000.)
    np.testing.assert_array_equal(result.positions["Position_A"], [0., 1., 1., 0.])
    np.testing.assert_array_equal(result.positions["Position_B"], [0., 1., accepted, 0.])
    assert result.equity.iloc[-1] == 1000. - accepted * 40.


@pytest.mark.parametrize("route", ["direct", "prepared", "legacy"])
@pytest.mark.parametrize("representation", ["frame", "mapping"])
@pytest.mark.parametrize("swapped", [False, True])
def test_portfolio_rejects_conflicting_target_rows_at_same_clock(route, representation, swapped):
    index = _calendar()
    target = pd.DataFrame({"A": [0., 1., -1., 0., 0.]}, index=index.insert(1, index[1]))
    if swapped:
        target.iloc[1:3, 0] = [-1., 1.]
    if representation == "mapping":
        target = {"A": target["A"]}
    with pytest.raises(ValueError, match="portfolio target timestamps must be unique"):
        _run({"A": _market(index, [100., 100., 110., 120.])}, target, route,
             hedge_type="signal_notional", alloc_per_trade=100., initial_capital=1000.)


@pytest.mark.parametrize("route", ["direct", "prepared", "legacy"])
@pytest.mark.parametrize("explicit_flat", [True, False])
def test_portfolio_distinguishes_flat_target_from_absent_update(route, explicit_flat):
    index = _calendar()
    target = pd.DataFrame({"A": [0., 1., np.nan, 0.]}, index=index)
    if not explicit_flat:
        target = target.drop(index[2])
    result = _run({"A": _market(index, [100., 100., 110., 120.])}, target, route,
                  hedge_type="signal_notional", alloc_per_trade=100., initial_capital=1000.)
    np.testing.assert_array_equal(result.positions["Position_A"], [0., 1., 0. if explicit_flat else 1., 0.])
    assert result.equity.iloc[-1] == (1010. if explicit_flat else 1020.)


@pytest.mark.parametrize("route", ["direct", "prepared", "legacy"])
@pytest.mark.parametrize("wick,expected", [(np.inf, 200.), (400., 0.)])
def test_only_a_valid_range_can_trigger_short_stress_termination(route, wick, expected):
    index = _calendar()
    bar = _market(index, 100.)
    bar.loc[index[2], "high"] = wick
    target = pd.DataFrame({"A": [0., -1., -1., 0.]}, index=index)
    result = _run({"A": bar}, target, route, hedge_type="signal_notional",
                  alloc_per_trade=100., initial_capital=200., maintenance_ratio=.01)
    assert result.equity.iloc[-1] == expected
    assert bool(result.liquidated) == (expected == 0.)


@pytest.mark.parametrize("route", ["direct", "prepared"])
@pytest.mark.parametrize("sizing,allocation", [("net_exposure", .1), ("gross_exposure", .3)])
@pytest.mark.parametrize("scale", [1., 5e-13, 6e307])
def test_exposure_normalization_depends_on_relative_signal_size(route, sizing, allocation, scale):
    index = _calendar()
    market = _market(index, 100.)
    targets = pd.DataFrame({"A": np.array([0., 2., 2., 0.]) * scale,
                            "B": np.array([0., -1., -1., 0.]) * scale}, index=index)
    result = _run({"A": market, "B": market}, targets, route,
                  hedge_type=sizing, alloc_per_trade=allocation, initial_capital=1000.)
    np.testing.assert_allclose(result.positions.iloc[1], [2., -1.], rtol=0., atol=1e-12)
    assert result.equity.iloc[-1] == 1000.


@pytest.mark.parametrize("route", ["direct", "prepared", "legacy"])
@pytest.mark.parametrize("override,multiplier", [({}, 10.), ({"contract_size": 2.}, 2.)])
def test_portfolio_uses_instrument_multiplier_unless_explicitly_overridden(route, override, multiplier):
    index = _calendar()
    spec = InstrumentSpec("A", contract_size=10.)
    target = pd.DataFrame({"A": [0., 1., 1., 0.]}, index=index)
    result = _run({"A": _market(index, [100., 100., 101., 101.])}, target, route,
                  hedge_type="signal_notional", alloc_per_trade=100., initial_capital=2000.,
                  instruments={"A": spec}, **override)
    assert result.positions["Position_A"].iloc[1] == pytest.approx(1. / multiplier)
    assert result.equity.iloc[-1] == pytest.approx(2001.)


@pytest.mark.parametrize("route", ["direct", "prepared", "legacy"])
@pytest.mark.parametrize("sizing", ["signal_notional", "signal"])
@pytest.mark.parametrize("multiplier", [.01, .1, 2., 10., 100.])
def test_trust_audit_multiplier_scale_preserves_signed_notional(route, sizing, multiplier):
    index = _calendar()
    spec = {symbol: InstrumentSpec(symbol, contract_size=multiplier) for symbol in ("L", "S")}
    data = {"L": _market(index, [100., 100., 101., 101.]),
            "S": _market(index, [100., 100., 99., 99.])}
    target = pd.DataFrame({"L": [0., 1., 1., 0.], "S": [0., -1., -1., 0.]}, index=index)
    result = _run(data, target, route, hedge_type=sizing, alloc_per_trade=100., initial_capital=2000., instruments=spec)
    np.testing.assert_allclose(result.positions.iloc[1], [1. / multiplier, -1. / multiplier], rtol=0, atol=1e-12)
    assert result.equity.iloc[-1] == pytest.approx(2002., rel=0, abs=1e-10)


@pytest.mark.parametrize("route", ["direct", "prepared", "legacy"])
@pytest.mark.parametrize("has_spec,expected_a", [(False, 1.), (True, .1)])
def test_stock_portfolio_keeps_default_multiplier_for_unconfigured_symbol(route, has_spec, expected_a):
    index = _calendar()
    prices = _market(index, [100., 100., 101., 101.])
    targets = pd.DataFrame({"A": [0., 1., 1., 0.], "B": [0., 1., 1., 0.]}, index=index)
    specs = {"A": InstrumentSpec("A", contract_size=10.)} if has_spec else {}
    result = _run({"A": prices, "B": prices}, targets, route,
                  hedge_type="signal_notional", alloc_per_trade=100., initial_capital=2000.,
                  instruments=specs, asset_type="stock")
    np.testing.assert_allclose(result.positions.iloc[1], [expected_a, 1.], rtol=0., atol=1e-12)
    assert result.equity.iloc[-1] == pytest.approx(2002.)


@pytest.mark.parametrize("backend", ["native_portfolio", "legacy_portfolio"])
def test_one_symbol_portfolio_and_standalone_reconcile_actual_quantity_cost_and_nav(backend):
    index = _calendar()
    bars = _market(index, [125., 100., 125., 125.])
    target = pd.Series([0., 1., 1., 0.], index=index)
    config = dict(initial_capital=2000., leverage=4., contract_size=10., alloc_per_trade=100.,
                  fee_rate=.001, slippage_bps=20., use_funding=False)
    portfolio = QuantBTEndpoint.portfolio(backend=backend, hedge_type="signal_notional", **config)
    scalar = QuantBTEndpoint.signal_notional(**config)
    portfolio_result = portfolio.backtest(data={"A": bars}, positions=target.to_frame("A"))
    scalar_result = scalar.backtest(data=bars, signal=target)
    for result in (portfolio_result, scalar_result):
        np.testing.assert_allclose(result.positions.iloc[:, 0], [0., .1, .1, 0.], rtol=0., atol=1e-12)
        np.testing.assert_allclose(result.fees, [0., .1002, 0., .12475], rtol=0., atol=1e-12)
        np.testing.assert_allclose(result.equity, [2000., 1999.6998, 2024.6998, 2024.32505],
                                   rtol=0., atol=1e-9)
        assert not result.fills
