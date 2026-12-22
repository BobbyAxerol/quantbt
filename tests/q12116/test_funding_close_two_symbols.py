"""Two-symbol cutoff oracle for V4 open and V5 close entitlement."""

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1
from quantbt.core.funding_clock import FundingEventRates
from quantbt.core.schema import OrderSide

from .test_chronological_input_funding_replacement import (
    IDX,
    endpoint,
    frame,
    place,
    prepared_result,
)


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("symbols", [("E", "F"), ("F", "E")])
@pytest.mark.parametrize("rate_e", [-0.01, 0.01])
@pytest.mark.parametrize("future", [175.0, 235.0])
def test_close_at_funding_while_other_symbol_stays_open(
    runtime, clock, symbols, rate_e, future
):
    # Deliberately disagree on order across the rates, input mapping and requested axis.
    rates = {
        s: FundingEventRates(pd.Series(r, index=IDX[2:3]))
        for s, r in [("F", 0.02), ("E", rate_e)]
    }
    market = endpoint(
        runtime, clock, multiplier=10.0, use_funding=True, funding_rate=rates
    )
    data = {
        "E": frame([100.0, 100.0, 110.0, 110.0, 110.0]),
        "F": frame([200.0, 200.0, 190.0, future, future]).iloc[[0, 2, 1, 4, 3]],
    }
    tape = (
        place(1, "long", qty=2.0),
        place(1, "short", OrderSide.SELL, symbol="F"),
        place(2, "flat-e", OrderSide.SELL, qty=2.0),
        place(4, "flat-f", symbol="F"),
    )
    direct = market.simulate(data=data, symbols=symbols, order_commands=tape)
    with pytest.raises(
        ValueError, match="market calendar for .F. must be strictly increasing"
    ):
        prepared_result(market, data, tape, symbols=symbols, multiplier=10.0)
    data = {symbol: bars.sort_index() for symbol, bars in data.items()}
    prepared = prepared_result(market, data, tape, symbols=symbols, multiplier=10.0)
    # The public series reports a positive debit. Only V5 still
    # carries the long into fixing. The short earns 190 * 10 * 2%.
    funding = -38.0 + (2200 * rate_e if clock is CloseIngressOHLCV1 else 0.0)
    at_fixing = 10000 + 200 + 100 - 4 - 2.2 - funding
    later = at_fixing + 10 * (190 - future)
    for result in (direct, prepared):
        assert sorted(
            (f.timestamp, f.symbol, OrderSide(f.side).sign * f.qty, f.price)
            for f in result.fills
        ) == [
            (IDX[1], "E", 2.0, 100.0),
            (IDX[1], "F", -1.0, 200.0),
            (IDX[2], "E", -2.0, 110.0),
            (IDX[4], "F", 1.0, future),
        ]
        assert result.funding.tolist() == pytest.approx(
            [0, 0, funding, 0, 0], rel=0, abs=1e-12
        )
        assert result.fees.tolist() == pytest.approx(
            [0, 4, 2.2, 0, future / 100], rel=0, abs=1e-12
        )
        assert result.equity.tolist() == pytest.approx(
            [10000, 9996, at_fixing, later, later - future / 100], rel=0, abs=1e-9
        )
