"""P0-09. Generic validation must never report unit economics for non-unit contracts."""

import pandas as pd
import pytest

from quantbt import OrderIntent, OrderSide, OrderType, QuantBTEndpoint, TimeInForce

SYMBOL = "ETHUSDT-PERP.BINANCE"


def _simulate(route, **kwargs):
    times = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    bars = pd.DataFrame(
        [(100,) * 4, (100,) * 4, (100, 100, 60, 60), (60,) * 4, (60,) * 4],
        columns=["open", "high", "low", "close"], index=times, dtype=float,
    ).assign(volume=1e6)
    account = dict(initial_capital=1000., leverage=10., maintenance_ratio=.05, use_funding=False)
    if route == "orders":
        order = OrderIntent(
            timestamp=times[1], symbol=SYMBOL, side=OrderSide.BUY, order_type=OrderType.MARKET,
            qty=50., tif=TimeInForce.IOC, tag="p0",
        )
        endpoint = QuantBTEndpoint.orders(backend="nautilus", **account, **kwargs)
        return endpoint.simulate(data=bars, symbols=[SYMBOL], orders=[order])

    endpoint = QuantBTEndpoint.nautilus_validation(alloc_per_trade=5000., **account, **kwargs)
    return endpoint.simulate(
        data=bars, symbols=[SYMBOL], signal=pd.Series([0., 1., 1., 1., 1.], index=times),
    )


@pytest.mark.parametrize("route", ["orders", "signal"])
@pytest.mark.parametrize("size", [0.1, 10., {SYMBOL: 10.}, {SYMBOL: 0.1, "OTHER": 1.}])
def test_generic_nautilus_rejects_ignored_multiplier(route, size):
    with pytest.raises(ValueError, match="contract_size"):
        _simulate(route, contract_size=size)


@pytest.mark.parametrize("route", ["orders", "signal"])
@pytest.mark.parametrize("options", [{}, {"contract_size": 1.}, {"contract_size": {SYMBOL: 1., "OTHER": 10.}}])
def test_generic_nautilus_preserves_unit_ledger(route, options):
    pytest.importorskip("nautilus_trader")
    result = _simulate(route, **options)
    assert result.positions.iloc[-1, 0] == 50
    # Generic validation has no forced close. 50 lots lose 40 each and entry fee is 2.
    assert result.equity.iloc[-1] == pytest.approx(1000 - 50 * 40 - 2)


@pytest.mark.parametrize("route", ["orders", "signal"])
def test_default_unit_size_cannot_mask_non_unit_instrument(route):
    from quantbt.core.schema import InstrumentSpec

    with pytest.raises(ValueError, match="contract_size"):
        _simulate(route, instruments=[InstrumentSpec(symbol=SYMBOL, contract_size=10.)])
