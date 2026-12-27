"""Liquidation must see the carried fee before the candle recovers."""

from fractions import Fraction as F

import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint

from .test_chronological_input_funding_replacement import IDX, frame


@pytest.mark.parametrize("backend", ["reference", "numba", "rust"])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("gap", [True, False])
def test_risk_preview_includes_carried_entry_fee(backend, path, offset, gap):
    rate = F(1, 1024) + offset * F(1, 2**55)
    capital = F(72) + F(128, 1024)
    low = capital - rate * 128 - 64
    prices = frame([128.0] * 5)
    prices.loc[IDX[2], "low"] = 64.0
    if gap:
        prices.loc[IDX[2], "open"] = 64.0
    ep = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path,
        backend=backend,
        initial_capital=float(capital),
        leverage=4.0,
        maintenance_ratio=0.125,
        fee_rate=float(rate),
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
        tick_size=1.0,
    )
    result = ep.simulate(
        data=prices,
        symbols=["A"],
        intent=IntrabarIntentTape.from_arrays(
            entry_side=[1, 0, 0, 0, 0], entry_size=[1, 0, 0, 0, 0]
        ),
    )
    assert result.fills[0].fee == 128 * rate
    assert result.positions.iloc[-1, 0] == int(float(low) > 8)
    assert result.equity.iloc[-1] == (72 if float(low) > 8 else 0)
