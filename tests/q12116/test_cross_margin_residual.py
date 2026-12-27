"""A recoverable wick must test the same balance as the equivalent opening gap."""

from fractions import Fraction as F

import pytest

from quantbt import QuantBTEndpoint

from .test_chronological_input_funding_replacement import IDX, OPENINGS, frame, place
from .test_endpoint_target_equivalence import V4, V5


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [V4, V5])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_marked_equity_and_segment_risk_use_the_same_fee_carry(
    backend, clock, path, reverse, offset
):
    capital = F(80) + F(192, 1024)
    rate = F(1, 1024) + offset * F(1, 2**56)
    net = capital - 192 * rate
    survives = float(net - 64) > 16
    for gap in (True, False):
        prices = frame([128.0] * 5)
        prices.loc[IDX[2], "low"] = 64.0
        if gap:
            prices.loc[IDX[2], "open"] = 64.0
        ep = QuantBTEndpoint.event_driven_chronological(
            chronology=clock(OPENINGS, path),
            backend=backend,
            input_mode="orders",
            profile="audit",
            initial_capital=float(capital),
            leverage=4.0,
            maintenance_ratio=1 / 8,
            fee_rate=float(rate),
            qty_step=1.0,
            slippage_bps=0.0,
            use_funding=False,
        )
        result = ep.simulate(
            data={"A": prices, "B": frame([64.0] * 5)},
            symbols=list("BA" if reverse else "AB"),
            order_commands=[place(1, s, symbol=s) for s in "AB"],
        )
        assert [f.fee for f in result.fills] == [128 * rate, 64 * rate]
        assert result.equity.iloc[1] == float(net)
        assert bool(result.liquidated) == (not survives), (gap, result.equity)
        assert result.equity.iloc[-1] == (float(net) if survives else 0.0)
