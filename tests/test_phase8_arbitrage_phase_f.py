from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ArbExecutionPolicy,
    ArbitrageLeg,
    BacktestResultV2,
    BasisArbitrageSpec,
    HedgePolicy,
    HedgePolicyKind,
    NativeEventBackend,
    NativeEventConfig,
    PackageExecutionKind,
    QuantBTEndpoint,
    SizingPolicy,
    SizingPolicyKind,
    StatArbPairSpec,
    build_arbitrage_order_plan,
)
from quantbt.adapters import nautilus as nautilus_mod
from quantbt.adapters.nautilus import NautilusBackendConfig, NautilusBacktestEngine, build_nautilus_package_order_table
from quantbt.adapters.nautilus._dependency import require_nautilus
from quantbt.contracts._shared import ContractError
from quantbt.core.schema import AccountConfig


BTC = "BTCUSDT-PERP.BINANCE"
ETH = "ETHUSDT-PERP.BINANCE"


def _idx():
    return pd.date_range("2024-01-01", periods=12, freq="1h", tz="UTC")


def _closes(idx):
    return {
        BTC: pd.Series([50_000.0 + i * 10.0 for i in range(len(idx))], index=idx),
        ETH: pd.Series([3_000.0 + i * 2.0 for i in range(len(idx))], index=idx),
    }


def _frames(idx):
    return {
        symbol: pd.DataFrame(
            {"open": close, "high": close, "low": close, "close": close, "volume": 1_000.0},
            index=idx,
        )
        for symbol, close in _closes(idx).items()
    }


def _signal(idx):
    return pd.Series([0.0, 0.0, 1.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0], index=idx)


def _stat_spec():
    return StatArbPairSpec(
        arb_id="BTC_ETH_STAT",
        legs=(
            ArbitrageLeg(symbol=BTC, ratio=1.0, asset_class="crypto"),
            ArbitrageLeg(symbol=ETH, ratio=-0.5, asset_class="crypto"),
        ),
        hedge_policy=HedgePolicy(kind=HedgePolicyKind.BETA_NEUTRAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(kind=SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=20_000.0),
    )


def _best_effort(spec):
    return replace(spec, execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind.BEST_EFFORT))


def test_phase_f_builds_nautilus_package_order_map_from_quantbt_orders():
    idx = _idx()
    spec = _stat_spec()
    plan = build_arbitrage_order_plan(
        datetime_index=idx,
        spec=spec,
        signal=_signal(idx),
        closes=_closes(idx),
    )

    table = build_nautilus_package_order_table(plan.orders)

    assert len(table) == len(plan.orders)
    assert set(table["instrument_id"]) == {BTC, ETH}
    assert set(table["arb_id"]) == {"BTC_ETH_STAT"}
    assert set(table["arb_type"]) == {"stat_arb_pair"}
    assert table.iloc[0]["timestamp"] == idx[2]
    assert table.iloc[0]["target_units"] == plan.orders[0].metadata["target_units"]


def test_phase_f_arbitrage_endpoint_routes_package_orders_to_nautilus_adapter(monkeypatch):
    captured = {}

    class FakeNautilusEngine:
        def __init__(self, config):
            captured["config"] = config

        def run_order_packages(self, data, orders, symbols, params=None, *,
                               _valuation_closes, _resolve_market_targets):
            captured["data"] = data
            captured["orders"] = tuple(orders)
            captured["symbols"] = list(symbols)
            captured["params"] = dict(params or {})
            assert _resolve_market_targets
            idx = _valuation_closes[symbols[0]].index
            close_df = pd.DataFrame({f"Close_{symbol}": _valuation_closes[symbol] for symbol in symbols}, index=idx)
            return BacktestResultV2(
                equity=pd.Series(10_000.0, index=idx, name="equity"),
                returns=pd.Series(0.0, index=idx, name="returns"),
                positions=pd.DataFrame({f"Position_{symbol}": 0.0 for symbol in symbols}, index=idx),
                closes=close_df,
                symbols=list(symbols),
                initial_capital=10_000.0,
                metadata={
                    "backend": "nautilus",
                    "engine": "nautilus_package_orders",
                    "package_order_map": build_nautilus_package_order_table(orders),
                    **(params or {}),
                },
            )

    monkeypatch.setattr(nautilus_mod, "NautilusBacktestEngine", FakeNautilusEngine)
    idx = _idx()
    endpoint = QuantBTEndpoint.arbitrage(
        arb_type="stat_arb_pair",
        spec=_best_effort(_stat_spec()),
        backend="nautilus",
        initial_capital=10_000.0,
        leverage=5.0,
        use_funding=False,
        nautilus_config=NautilusBackendConfig(
            timeframe="1h",
            starting_balance=99_999.0,
            trade_notional=123.0,
            sizing_mode="notional",
        ),
    )

    result = endpoint.simulate(data=_frames(idx), signal=_signal(idx))

    assert captured["config"].starting_balance == 10_000.0
    assert captured["config"].trade_notional == 0.0
    assert captured["symbols"] == [BTC, ETH]
    assert len(captured["orders"]) > 0
    assert captured["params"]["arb_id"] == "BTC_ETH_STAT"
    assert "package_target_units" in captured["params"]
    assert result.metadata["engine"] == "nautilus_arbitrage_package"
    assert result.metadata["package_order_map"].shape[0] == len(captured["orders"])


def test_phase_f_nautilus_package_orders_optional_smoke_matches_native_event_targets():
    try:
        require_nautilus()
    except ImportError:
        pytest.skip("nautilus_trader not installed")

    idx = _idx()
    spec = _best_effort(_stat_spec())
    native = NativeEventBackend(
        NativeEventConfig(
            account=AccountConfig(initial_capital=20_000.0, leverage=5.0),
            fee_rate=0.0,
            use_funding=False,
        )
    ).run_stat_arb_pair_arbitrage(
        datetime_index=idx,
        spec=spec,
        signal=_signal(idx),
        closes=_closes(idx),
    )
    result = NautilusBacktestEngine(
        NautilusBackendConfig(
            timeframe="1h",
            starting_balance=20_000.0,
            trade_notional=0.0,
            sizing_mode="notional",
            bypass_risk=True,
        )
    ).run_order_packages(
        data=_frames(idx),
        orders=native.metadata["arbitrage_plan"].orders,
        symbols=[BTC, ETH],
        params={
            "arb_id": spec.arb_id,
            "arb_type": spec.arb_type.value,
            "package_target_units": native.metadata["package_target_units"],
        },
    )

    assert result.metadata["engine"] == "nautilus_package_orders"
    assert result.metadata["package_orders_count"] == len(native.metadata["arbitrage_plan"].orders)
    assert result.metadata["package_order_map"].shape[0] == len(native.metadata["arbitrage_plan"].orders)
    assert np.isfinite(result.equity.iloc[-1])


def _nautilus_arb_fixture(family):
    index = pd.date_range("2024-01-01", periods=5, freq="1h", tz="UTC")
    frame = pd.DataFrame(
        {"open": 100., "high": 100., "low": 100., "close": 100., "volume": 1000.}, index=index,
    )
    legs = (ArbitrageLeg(BTC, 1., role="perp"), ArbitrageLeg(ETH, -1., role="quarterly"))
    if family == "basis":
        spec = BasisArbitrageSpec(
            "volume-basis", legs=legs, hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL),
            sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_BASE_QTY, base_qty=11.),
        )
    else:
        spec = replace(_stat_spec(), legs=legs,
                       sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=2200.))
    config = NautilusBackendConfig(timeframe="1h", starting_balance=5000., bypass_risk=True)
    endpoint = QuantBTEndpoint.arbitrage(spec.arb_type.value, _best_effort(spec), backend="nautilus", use_funding=False,
                                        initial_capital=5000., nautilus_config=config)
    return index, {BTC: frame, ETH: frame.copy()}, endpoint, config


@pytest.mark.parametrize("family", ("basis", "stat"))
def test_nautilus_arbitrage_keeps_observed_volume_and_matches_direct_adapter(family):
    pytest.importorskip("nautilus_trader")
    index, data, endpoint, config = _nautilus_arb_fixture(family)
    result = endpoint.simulate(data=data, signal=pd.Series([0., 1., 1., 0., 0.], index=index))
    orders = result.metadata["arbitrage_plan"].orders
    direct = NautilusBacktestEngine(config).run_order_packages(data, orders, symbols=(BTC, ETH))
    assert result.metadata["nautilus_bar_volume_source"] == {BTC: "observed", ETH: "observed"}
    assert result.positions.iloc[1].tolist() == [11., -11.]
    assert result.positions.iloc[-1].tolist() == [0., 0.]
    pd.testing.assert_frame_equal(result.positions, direct.positions)
    pd.testing.assert_series_equal(result.equity, direct.equity)
    pd.testing.assert_series_equal(result.fees, direct.fees)
    assert result.fees.sum() > 0.


@pytest.mark.parametrize("family", ("basis", "stat"))
@pytest.mark.parametrize(("field", "threshold"), (("qty_step", 20.), ("min_qty", 12.), ("min_notional", 1200.)))
def test_nautilus_arbitrage_keeps_the_eligible_leg_when_quantity_is_filtered(family, field, threshold):
    pytest.importorskip("nautilus_trader")
    index, data, original, config = _nautilus_arb_fixture(family)
    spec = original.config.arbitrage_spec
    endpoint = QuantBTEndpoint.arbitrage(
        spec.arb_type.value, spec, backend="nautilus", initial_capital=5000., use_funding=False,
        nautilus_config=config, **{field: {BTC: threshold}},
    )
    result = endpoint.backtest(data=data, signal=pd.Series([0., 1., 1., 0., 0.], index=index))
    assert [(fill.symbol, fill.signed_qty) for fill in result.fills] == [(ETH, -11.), (ETH, 11.)]
    assert result.positions.iloc[-1].tolist() == [0., 0.]
    assert result.equity.iloc[-1] == pytest.approx(5000. - result.fees.sum())


@pytest.mark.parametrize("family", ("basis", "stat"))
def test_nautilus_arbitrage_defers_sparse_bars_and_returns_a_flat_result(family):
    pytest.importorskip("nautilus_trader")
    index, data, endpoint, _ = _nautilus_arb_fixture(family)
    missing = data[ETH].drop(index[1])
    for frame in (missing, missing.reindex(index)):
        market = {BTC: data[BTC], ETH: frame}
        actual = endpoint.simulate(data=market, signal=pd.Series([0., 1., 1., 0., 0.], index=index))
        assert actual.positions.iloc[1].tolist() == [0., 0.]
        assert actual.positions.iloc[2].tolist() == [11., -11.]
        assert actual.positions.iloc[-1].tolist() == [0., 0.]
        assert actual.closes[f"Close_{ETH}"].iloc[1] == 100.
        flat = endpoint.simulate(data=market, signal=pd.Series(0., index=index))
        assert flat.equity.tolist() == [5000.] * 5
        assert flat.fees.tolist() == flat.funding.tolist() == [0.] * 5
        assert not flat.orders and not flat.fills
        assert not flat.positions.to_numpy().any()


def test_nautilus_arbitrage_exit_after_partial_entries_uses_actual_units():
    pytest.importorskip("nautilus_trader")
    index, data, endpoint, _ = _nautilus_arb_fixture("stat")
    for bar in data.values():
        bar.loc[index[:3], "volume"] = 0.
    result = endpoint.simulate(data=data, signal=pd.Series([0., 1., 1., 0., 0.], index=index))
    assert result.positions.iloc[1].tolist() == [.001, -.001]
    assert result.positions.iloc[3].tolist() == [0., 0.]
    assert result.positions.iloc[-1].tolist() == [0., 0.]
    assert result.fees.iloc[1] > 0. and result.fees.iloc[3] > 0.


@pytest.mark.parametrize("override", (False, True))
def test_nautilus_stat_arb_rejects_a_nonunit_contract_multiplier(override):
    index, data, _, config = _nautilus_arb_fixture("stat")
    spec = _stat_spec()
    settings = {"contract_size": {BTC: 10., ETH: 1.}} if override else {}
    if not override:
        spec = replace(spec, legs=(replace(spec.legs[0], contract_size=10.), spec.legs[1]))
    endpoint = QuantBTEndpoint.arbitrage(spec.arb_type.value, _best_effort(spec), backend="nautilus",
                                        nautilus_config=config, use_funding=False, **settings)
    with pytest.raises(NotImplementedError, match="unit contract multipliers"):
        endpoint.simulate(data=data, signal=pd.Series([0., 1., 1., 0., 0.], index=index))


@pytest.mark.parametrize("family", ["basis", "stat"])
@pytest.mark.parametrize("second_leg", ["enough", "depth", "margin"])
def test_nautilus_arbitrage_refuses_atomic_legs_before_dispatch(family, second_leg, monkeypatch):
    index, data, best_effort, config = _nautilus_arb_fixture(family)
    if second_leg == "depth":
        data[ETH] = data[ETH].assign(volume=.2)
    elif second_leg == "margin":
        data[ETH].loc[:, ["open", "high", "low", "close"]] = 300_000.
    spec = replace(best_effort.config.arbitrage_spec, execution_policy=ArbExecutionPolicy())
    endpoint = QuantBTEndpoint.arbitrage(spec.arb_type.value, spec, backend="nautilus",
                                        nautilus_config=config, initial_capital=1_000., use_funding=False)
    monkeypatch.setattr(NautilusBacktestEngine, "run_order_packages",
                        lambda *args, **kwargs: pytest.fail("atomic intent reached independent legs"))
    with pytest.raises(ContractError) as failure:
        endpoint.simulate(data=data, signal=pd.Series([0., 1., 1., 0., 0.], index=index))
    assert failure.value.code == "NAUTILUS_PACKAGE_EXECUTION_UNSUPPORTED"


def test_nautilus_direct_basis_plan_keeps_the_package_policy_guard(monkeypatch):
    from quantbt.adapters.nautilus import backend

    index, data, best_effort, config = _nautilus_arb_fixture("basis")
    spec = replace(best_effort.config.arbitrage_spec, execution_policy=ArbExecutionPolicy())
    plan = build_arbitrage_order_plan(datetime_index=index, spec=spec, signal=pd.Series([0., 1., 1., 0., 0.], index=index),
                                     closes={symbol: frame["close"] for symbol, frame in data.items()})
    monkeypatch.setattr(backend, "require_nautilus", lambda: pytest.fail("atomic legs reached the native owner"))
    with pytest.raises(ContractError) as failure:
        NautilusBacktestEngine(config).run_order_packages(data, plan.orders)
    assert failure.value.code == "NAUTILUS_PACKAGE_EXECUTION_UNSUPPORTED"
