"""Observation order must not move a price, target, or hedge ratio to an earlier bar."""

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ArbExecutionPolicy,
    ArbitrageLeg,
    BacktestEngineV2,
    BasketLegSpec,
    BasketSpec,
    HedgePolicy,
    HedgePolicyKind,
    PackageExecutionKind,
    QuantBTEndpoint,
    SizingPolicy,
    SizingPolicyKind,
    StatArbPairSpec,
)


SYMBOL, HEDGE = "ETHUSDT", "BTCUSDT"
CLOCK = pd.date_range("2026-02-02", periods=5, freq="h", tz="UTC")
SIGNAL = pd.Series([0., 1., 0.], index=CLOCK[[0, 2, 4]])
ACCOUNT = dict(initial_capital=1_000., leverage=2., use_funding=False, fee_rate=0.)


def market(prices):
    return pd.DataFrame(
        {**dict.fromkeys(("open", "high", "low", "close"), prices), "volume": 10_000.},
        index=CLOCK,
    )


def close_market():
    return market([100., 100., 120., 120., 120.])


def package_market():
    return {SYMBOL: close_market(), HEDGE: market([60.] * len(CLOCK))}


def position(result, symbol, backend):
    names = {"nautilus": f"{symbol}-PERP.BINANCE", "legacy": "DEFAULT"}
    name = names.get(backend, symbol)
    return result.positions[f"Position_{name}"]


def stat_endpoint(backend):
    spec = StatArbPairSpec(
        arb_id="sparse-stat",
        legs=(ArbitrageLeg(symbol=SYMBOL, ratio=1.), ArbitrageLeg(symbol=HEDGE, ratio=-1.)),
        hedge_policy=HedgePolicy(kind=HedgePolicyKind.BETA_NEUTRAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(kind=SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=180.),
        execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind.BEST_EFFORT),
    )
    return QuantBTEndpoint.arbitrage(arb_type="stat_arb_pair", spec=spec, backend=backend, **ACCOUNT)


@pytest.mark.parametrize("route,backend,prepared", (
    ("signal", "native_vectorized", False),
    ("signal", "native_vectorized", True),
    ("signal", "native_event", False),
    ("nautilus_validation", "nautilus", False),
    ("pct_equity", "legacy", False),
    ("portfolio", "native_portfolio", False),
    ("portfolio", "native_portfolio", True),
    ("portfolio", "legacy_portfolio", False),
    ("portfolio", "nautilus", False),
    ("stat", "native_event", False),
    ("stat", "native_vectorized", False),
    ("stat", "nautilus", False),
))
def test_sparse_targets_execute_from_observation_time(route, backend, prepared):
    if backend == "nautilus":
        pytest.importorskip("nautilus_trader")
    signal = SIGNAL.iloc[::-1]
    if route == "stat":
        result = stat_endpoint(backend).simulate(data=package_market(), signal=signal)
    else:
        factory = {
            "signal": QuantBTEndpoint.signal_notional,
            "portfolio": QuantBTEndpoint.portfolio,
            "nautilus_validation": QuantBTEndpoint.nautilus_validation,
            "pct_equity": QuantBTEndpoint.pct_equity,
        }[route]
        backend_option = {"backend": backend} if route in {"signal", "portfolio"} else {}
        endpoint = factory(alloc_per_trade=120., **ACCOUNT, **backend_option)
        data = close_market()
        inputs = {"signal": signal}
        if route == "portfolio":
            data = {SYMBOL: data}
            inputs = {"positions": {SYMBOL: signal}}
        if route == "pct_equity":
            inputs = {"signal": signal * .1}
        if prepared:
            result = endpoint.prepare_service_context(data=data, symbols=[SYMBOL]).simulate(**inputs)
        else:
            result = endpoint.simulate(data=data, symbols=[SYMBOL], **inputs)
    assert position(result, SYMBOL, backend).tolist() == [0., 0., 1., 1., 0.]
    if backend != "nautilus" and route != "pct_equity":
        assert result.equity.tolist() == [1_000.] * len(CLOCK)


def test_basket_signal_order_cannot_change_package_size_or_nav():
    basket = BasketSpec(
        basket_id="sparse-basket", gross_notional=180.,
        legs=(BasketLegSpec(SYMBOL, 1.), BasketLegSpec(HEDGE, -1.)),
    )
    result = QuantBTEndpoint.basket(basket, **ACCOUNT).simulate(data=package_market(), signal=SIGNAL.iloc[[2, 0, 1]])
    assert result.positions[f"Position_{SYMBOL}"].tolist() == [0., 0., 1., 1., 0.]
    assert result.positions[f"Position_{HEDGE}"].tolist() == [0., 0., -1., -1., 0.]
    assert result.equity.tolist() == [1_000.] * len(CLOCK)


@pytest.mark.parametrize("backend", ("native_event", "native_vectorized", "nautilus"))
def test_entry_hedge_ratio_uses_the_last_eligible_observation(backend):
    if backend == "nautilus":
        pytest.importorskip("nautilus_trader")
    signal = pd.Series([0., 1., 0.], index=CLOCK[[0, 1, 4]])
    ratios = {HEDGE: pd.Series([-2., -1.], index=CLOCK[[2, 0]])}
    result = stat_endpoint(backend).simulate(data=package_market(), signal=signal, hedge_ratios=ratios)
    # 180 gross at 100 and 60 with one unit on each side of the hedge.
    assert position(result, SYMBOL, backend).iloc[1] == pytest.approx(180. / 160.)
    assert position(result, HEDGE, backend).iloc[1] == pytest.approx(-180. / 160.)


@pytest.mark.parametrize("backend", ("native_event", "native_vectorized", "nautilus"))
@pytest.mark.parametrize("labels", ("frame_index", "explicit", "positional"))
def test_direct_facade_preserves_price_clock_under_row_permutation(backend, labels):
    if backend == "nautilus":
        pytest.importorskip("nautilus_trader")
    data = close_market().iloc[::-1]
    options = {}
    if labels in {"explicit", "positional"}:
        options["datetime_index"] = data.index.tz_convert("Asia/Singapore")
    if labels == "positional":
        data = data.reset_index(drop=True)
    result = BacktestEngineV2(
        data=data, signals=SIGNAL, backend=backend, symbols=[SYMBOL], alloc_per_trade=120.,
        account=AccountConfig(initial_capital=1_000., leverage=2.), use_funding=False, **options,
    ).result
    pd.testing.assert_index_equal(result.equity.index, CLOCK, exact=False)
    assert position(result, SYMBOL, backend).tolist() == [0., 0., 1., 1., 0.]
    if backend != "nautilus":
        assert result.equity.tolist() == [1_000.] * len(CLOCK)


@pytest.mark.parametrize("backend", ("native_vectorized", "native_event", "nautilus"))
def test_direct_facade_rejects_an_override_of_a_labeled_market_clock(backend):
    with pytest.raises(ValueError, match="exactly match the source market calendar"):
        BacktestEngineV2(
            data=close_market(), signals=SIGNAL, backend=backend, symbols=[SYMBOL], use_funding=False,
            datetime_index=CLOCK - pd.Timedelta("1ns"),
        )


def test_direct_reactive_facade_keeps_prices_and_volume_bound_to_the_bar():
    data = close_market().assign(open=[96., 98., 118., 119., 120.], volume=[15., 21., 34., 55., 89.])
    data["low"] = data["open"]
    observed = []

    class Strategy:
        def on_bar_close(self, context):
            observed.append((context.open[0], context.close[0], context.volume[0]))
            return ()

    BacktestEngineV2(
        data=data.iloc[::-1], strategy=Strategy(), backend="native_event", symbols=[SYMBOL],
        account=AccountConfig(initial_capital=1_000., leverage=2.), use_funding=False,
    )
    np.testing.assert_array_equal(observed, data[["open", "close", "volume"]].to_numpy())
