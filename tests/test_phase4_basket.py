from __future__ import annotations

import pandas as pd
import pytest

from quantbt import NativeEventBackend, NativeEventConfig, QuantBTEndpoint
from quantbt.core.basket import build_frozen_basket_orders
from quantbt.core.schema import AccountConfig, BasketExecutionPolicy, BasketLegSpec, BasketSpec, OrderSide


def _basket():
    return BasketSpec(
        basket_id="PAIR-001",
        legs=(
            BasketLegSpec(symbol="BASE", ratio=1.0),
            BasketLegSpec(symbol="HEDGE", ratio=-0.5),
        ),
        gross_notional=600.0,
    )


def _data():
    idx = pd.date_range("2024-01-01", periods=4, freq="1D", tz="UTC")
    closes = {
        "BASE": pd.Series([10.0, 10.0, 20.0, 20.0], index=idx),
        "HEDGE": pd.Series([100.0, 100.0, 120.0, 120.0], index=idx),
    }
    return idx, closes


def test_frozen_basket_plan_enters_holds_and_exits_exact_units():
    idx, closes = _data()
    signal = pd.Series([0.0, 1.0, 1.0, 0.0], index=idx)

    plan = build_frozen_basket_orders(
        datetime_index=idx,
        basket=_basket(),
        signal=signal,
        closes=closes,
    )

    assert len(plan.orders) == 4
    assert plan.orders[0].symbol == "BASE"
    assert plan.orders[0].side is OrderSide.BUY
    assert plan.orders[0].qty == 10.0
    assert plan.orders[1].symbol == "HEDGE"
    assert plan.orders[1].side is OrderSide.SELL
    assert plan.orders[1].qty == 5.0

    assert plan.target_units.loc[idx[1], "BASE"] == 10.0
    assert plan.target_units.loc[idx[1], "HEDGE"] == -5.0
    assert plan.target_units.loc[idx[2], "BASE"] == 10.0
    assert plan.target_units.loc[idx[2], "HEDGE"] == -5.0
    assert plan.target_units.loc[idx[3], "BASE"] == 0.0
    assert plan.target_units.loc[idx[3], "HEDGE"] == 0.0

    assert plan.orders[2].symbol == "BASE"
    assert plan.orders[2].side is OrderSide.SELL
    assert plan.orders[2].qty == 10.0
    assert plan.orders[3].symbol == "HEDGE"
    assert plan.orders[3].side is OrderSide.BUY
    assert plan.orders[3].qty == 5.0


def test_frozen_basket_ignores_dynamic_ratio_drift_until_signal_change():
    idx, closes = _data()
    signal = pd.Series([0.0, 1.0, 1.0, 0.0], index=idx)
    hedge_ratios = {
        "BASE": pd.Series([1.0, 1.0, 1.0, 1.0], index=idx),
        "HEDGE": pd.Series([-0.5, -0.5, -2.0, -2.0], index=idx),
    }

    plan = build_frozen_basket_orders(
        datetime_index=idx,
        basket=_basket(),
        signal=signal,
        closes=closes,
        hedge_ratios=hedge_ratios,
    )

    assert plan.target_units.loc[idx[1], "HEDGE"] == -5.0
    assert plan.target_units.loc[idx[2], "HEDGE"] == -5.0
    assert len(plan.orders) == 4


def test_native_event_backend_runs_frozen_basket_orders():
    idx, closes = _data()
    signal = pd.Series([0.0, 1.0, 1.0, 0.0], index=idx)
    backend = NativeEventBackend(
        NativeEventConfig(account=AccountConfig(initial_capital=10_000.0, leverage=10.0), use_funding=False)
    )

    result = backend.run_basket(
        datetime_index=idx,
        basket=_basket(),
        signal=signal,
        closes=closes,
        highs=closes,
        lows=closes,
    )

    assert len(result.fills) == 4
    assert result.positions["Position_BASE"].iloc[1] == 10.0
    assert result.positions["Position_HEDGE"].iloc[1] == -5.0
    assert result.positions["Position_BASE"].iloc[2] == 10.0
    assert result.positions["Position_HEDGE"].iloc[2] == -5.0
    assert result.positions["Position_BASE"].iloc[3] == 0.0
    assert result.positions["Position_HEDGE"].iloc[3] == 0.0
    assert result.equity.iloc[3] == 10_000.0
    assert result.metadata["basket_target_units"].loc[idx[2], "HEDGE"] == -5.0


def _basket_market(index, values, volume=1000.0):
    return pd.DataFrame({column: values for column in ("open", "high", "low", "close")}, index=index).assign(
        volume=volume,
    )


def _endpoint_basket(symbols, gross, **config):
    return QuantBTEndpoint.basket(
        basket=BasketSpec("boundary", tuple(BasketLegSpec(s, 1. if i == 0 else -1.)
                                            for i, s in enumerate(symbols)), gross),
        use_funding=False, **config,
    )


@pytest.mark.parametrize("empty_row", (False, True))
@pytest.mark.parametrize("backend", ("native_event", "nautilus"))
def test_basket_waits_for_each_observed_leg_before_sizing_and_matching(empty_row, backend):
    from quantbt.adapters.nautilus import NautilusBackendConfig

    if backend == "nautilus":
        pytest.importorskip("nautilus_trader")
    symbols = ["BTCUSDT-PERP.BINANCE", "ETHUSDT-PERP.BINANCE"]
    index = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    a = _basket_market(index, 100.)
    b = _basket_market(index, [100., 100., 115., 120., 120.])
    if empty_row:
        b.loc[index[2]] = float("nan")
    else:
        b = b.drop(index[2])
    endpoint = _endpoint_basket(
        symbols, 220., backend=backend, initial_capital=20_000., fee_rate=0.,
        nautilus_config=NautilusBackendConfig(bypass_risk=True),
    )
    result = endpoint.backtest(
        data=dict(zip(symbols, (a, b))), datetime_index=index, symbols=symbols,
        signal=pd.Series([0., 0., 1., 1., 0.], index=index),
    )
    assert result.equity.index.equals(index)
    assert [(fill.timestamp, fill.symbol, fill.signed_qty, fill.price) for fill in result.fills] == [
        (index[3], symbols[0], 1., 100.), (index[3], symbols[1], -1., 120.),
        (index[4], symbols[0], -1., 100.), (index[4], symbols[1], 1., 120.),
    ]
    assert result.closes[f"Close_{symbols[1]}"].loc[index[2]] == 100.
    assert result.positions.iloc[2].tolist() == [0., 0.]
    assert result.positions.iloc[-1].tolist() == [0., 0.]
    assert result.metadata["basket_plan"].metadata["deferred_rebalances"] == ({
        "timestamp_ns": index[2].value, "reason": "missing_observed_close", "missing_symbols": (symbols[1],),
    },)


def test_basket_gross_uses_the_same_multipliers_as_fees_margin_and_pnl():
    index = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    endpoint = _endpoint_basket(["A", "B"], 2200., contract_size={"A": 10., "B": 1.},
                                qty_step=1., leverage=2., fee_rate=.01, initial_capital=20_000.)
    result = endpoint.backtest(
        data={"A": _basket_market(index, [100., 100., 100., 110., 110.]),
              "B": _basket_market(index, 100.)},
        signal=pd.Series([0., 0., 1., 1., 0.], index=index),
    )
    assert [fill.signed_qty for fill in result.fills] == [2., -2., -2., 2.]
    assert result.fees.tolist() == [0., 0., 22., 0., 24.]
    assert result.margin["initial_margin"].loc[index[2]] == 1100.
    assert result.equity.iloc[-1] == 20_154.
    assert result.metadata["basket_execution_authority"] == "numba_event_v1"


def test_best_effort_basket_flatten_uses_actual_inventory_after_a_reject():
    index = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    endpoint = _endpoint_basket(["A", "B"], 200., initial_capital=150., fee_rate=.01, leverage=1.)
    result = endpoint.backtest(
        data={"A": _basket_market(index, 100.), "B": _basket_market(index, 100.)},
        signal=pd.Series([0., 1., 1., 0., 0.], index=index),
    )
    assert [(fill.symbol, fill.signed_qty) for fill in result.fills] == [("A", 1.), ("A", -1.)]
    assert result.diagnostics["rejected_orders"].iloc[1] == 1
    assert result.metadata["order_report"]["resolved_signed_qty"].tolist() == [1., -1., -1., 0.]
    assert result.positions.iloc[-1].tolist() == [0., 0.]
    assert result.fees.sum() == 2.
    assert result.equity.iloc[-1] == 148.


def test_basket_resolves_resize_from_actual_units_after_rejected_entry():
    index = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    endpoint = _endpoint_basket(["A"], 200., initial_capital=150., fee_rate=0., leverage=1.)
    result = endpoint.backtest(
        data={"A": _basket_market(index, 100.)},
        signal=pd.Series([0., 1., .5, .5, 0.], index=index),
    )
    assert [(fill.timestamp, fill.signed_qty) for fill in result.fills] == [(index[2], 1.), (index[4], -1.)]
    assert result.metadata["basket_plan"].orders[1].signed_qty == -1.
    assert result.metadata["order_report"]["resolved_signed_qty"].tolist() == [2., 1., -1.]
    assert result.positions.iloc[:, 0].tolist() == [0., 0., 1., 1., 0.]


@pytest.mark.parametrize("backend", ("native_event", "nautilus"))
def test_signal_basket_refuses_all_or_none_before_account_execution(backend):
    index = pd.date_range("2026-02-01T06:00Z", periods=3, freq="h")
    basket = BasketSpec("atomic", (BasketLegSpec("A", 1.),), 100.,
                        execution_policy=BasketExecutionPolicy.ALL_OR_NONE)
    endpoint = QuantBTEndpoint.basket(basket=basket, backend=backend, use_funding=False)
    with pytest.raises(NotImplementedError, match="native account-atomic package"):
        endpoint.backtest(data={"A": _basket_market(index, 100.)}, signal=pd.Series([0., 1., 0.], index=index))


def test_nautilus_basket_unwinds_its_real_partial_ioc_instead_of_the_forecast():
    from quantbt.adapters.nautilus import NautilusBackendConfig

    pytest.importorskip("nautilus_trader")
    index = pd.date_range("2026-02-01T06:00Z", periods=4, freq="h")
    symbol = "BTCUSDT-PERP.BINANCE"
    data = _basket_market(index, [100., 100., 101., 101.], volume=[0., 0., 1000., 1000.])
    endpoint = _endpoint_basket(
        [symbol], 100., backend="nautilus", initial_capital=20_000.,
        nautilus_config=NautilusBackendConfig(bypass_risk=True),
    )
    result = endpoint.backtest(
        data={symbol: data}, signal=pd.Series([0., 1., 0., 0.], index=index),
    )
    assert [(fill.timestamp, fill.signed_qty, fill.price) for fill in result.fills] == [
        (index[1], .001, 100.), (index[2], -.001, 101.),
    ]
    assert result.positions.iloc[-1, 0] == 0.
    assert [row["submitted_signed_qty"] for row in result.metadata["resolved_market_targets"]] == [1., -.001]
    assert result.fees.sum() == pytest.approx(0.00003618)
    assert result.equity.iloc[-1] == pytest.approx(20_000.00096382, abs=1e-10)


@pytest.mark.parametrize(("field", "threshold"), (("qty_step", 2.), ("lot_size", 2.), ("min_qty", 2.), ("min_notional", 150.)))
def test_nautilus_basket_applies_per_leg_quantity_constraints(field, threshold):
    pytest.importorskip("nautilus_trader")
    from quantbt.adapters.nautilus import NautilusBackendConfig

    index = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    btc, eth = "BTCUSDT-PERP.BINANCE", "ETHUSDT-PERP.BINANCE"
    endpoint = _endpoint_basket(
        (btc, eth), 200., backend="nautilus", initial_capital=1000.,
        nautilus_config=NautilusBackendConfig(bypass_risk=True), **{field: {btc: threshold}},
    )
    result = endpoint.backtest(
        data={btc: _basket_market(index, [100., 100., 100., 130., 130.]), eth: _basket_market(index, 100.)},
        signal=pd.Series([0., 1., 1., 0., 0.], index=index),
    )
    assert [(f.symbol, f.signed_qty) for f in result.fills] == [(eth, -1.), (eth, 1.)]
    assert result.positions.iloc[-1].tolist() == [0., 0.]
    assert result.equity.iloc[-1] == pytest.approx(1000. - result.fees.sum())


@pytest.mark.parametrize("supply", ("scalar", "symbol_map", "embedded_event", "zero", "disabled"))
def test_nautilus_basket_requires_funding_capability_before_dispatch(supply, monkeypatch):
    from quantbt.adapters.nautilus import NautilusBacktestEngine
    from quantbt.contracts._shared import ContractError

    index = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    symbol = "BTCUSDT-PERP.BINANCE"
    data = _basket_market(index, 100.)
    if supply == "embedded_event":
        data["funding_event_mask"] = [False, False, True, False, False]
    funding = {"scalar": .01, "symbol_map": {symbol: .01}, "disabled": .01}.get(supply, 0.)
    endpoint = QuantBTEndpoint.basket(
        basket=BasketSpec("funding", (BasketLegSpec(symbol, 1.),), 100.),
        backend="nautilus", initial_capital=1000., use_funding=supply != "disabled", funding_rate=funding,
    )
    args = dict(data={symbol: data}, signal=pd.Series([0., 1., 1., 0., 0.], index=index))
    if supply in ("zero", "disabled"):
        pytest.importorskip("nautilus_trader")
        result = endpoint.backtest(**args)
        assert len(result.fills) == 2
        assert result.metadata["run_config"]["funding"] == {
            "use_funding": False, "funding_rate": None, "policy": "no_funding_postings",
        }
    else:
        def unexpected(*args, **kwargs):
            pytest.fail("funding request reached the matcher")
        monkeypatch.setattr(NautilusBacktestEngine, "run_order_packages", unexpected)
        with pytest.raises(ContractError, match="NAUTILUS_BASKET_FUNDING_UNSUPPORTED"):
            endpoint.backtest(**args)
