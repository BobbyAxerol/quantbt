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


@pytest.mark.parametrize("route", ["orders", "signal"])
@pytest.mark.parametrize("alias", ["ETHUSDT", "eth/usdt", "ETHUSDT-PERP"])
def test_unit_contract_validation_covers_alternate_spelling(route, alias):
    from quantbt.core.schema import InstrumentSpec

    with pytest.raises(ValueError, match="contract_size=1"):
        _simulate(route, contract_size={SYMBOL: 1.0, alias: 10.0})
    with pytest.raises(ValueError, match="contract_size=1"):
        _simulate(route, instruments=[InstrumentSpec(symbol=alias, contract_size=10.0)])


def test_signal_default_uses_nautilus_instrument_for_multiplier_validation():
    from quantbt.adapters.nautilus import NautilusBackendConfig

    times = pd.date_range("2026-01-01", periods=3, freq="h", tz="UTC")
    bars = pd.DataFrame(100., index=times, columns=["open", "high", "low", "close"]).assign(volume=1e6)
    endpoint = QuantBTEndpoint.nautilus_validation(
        alloc_per_trade=500., initial_capital=1000., use_funding=False,
        nautilus_config=NautilusBackendConfig(instrument_id=SYMBOL),
        contract_size={"ETHUSDT": 10.},
    )
    with pytest.raises(ValueError, match="contract_size=1 for ETHUSDT"):
        endpoint.simulate(data=bars, signal=pd.Series([0., 1., 1.], index=times))
