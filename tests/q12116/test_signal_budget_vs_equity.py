"""Separate the sizing budget from account equity near the first lot (AG234)."""

from decimal import Decimal

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint


@pytest.mark.parametrize("capital", [10_000, 20_000])
@pytest.mark.parametrize("direction", [-1, 1])
@pytest.mark.parametrize(
    "allocation,signal",
    [(None, "0.003"), (10_000, "0.003"), (10_000, "0.03"), (100_000, "0.00299")],
)
def test_signal_notional_uses_trade_budget_not_wallet(
    capital, direction, allocation, signal
):
    index = pd.date_range("2026-01-01", periods=4, freq="8h", tz="UTC")
    bars = pd.DataFrame(
        {k: [100.0, 100.0, 102.0, 104.0] for k in ("open", "high", "low", "close")},
        index=index,
    )
    bars["volume"] = 1000.0
    weight = direction * float(signal)
    positions = pd.DataFrame({"A": [0.0, weight, weight, 0.0]}, index=index)
    sizing = {} if allocation is None else {"alloc_per_trade": allocation}
    endpoint = QuantBTEndpoint.portfolio(
        initial_capital=capital,
        sizing="signal_notional",
        leverage=1.0,
        contract_size=3.0,
        qty_step=1.0,
        fee_rate=0.0,
        slippage_bps=0.0,
        use_funding=True,
        funding_rate=0.001,
        **sizing,
    )
    result = endpoint.backtest(data={"A": bars}, positions=positions)
    # The unchanged signal holds the entry units as prices move. Funding
    # applies to inventory carried into each close, including the flat exit.
    budget = 100_000 if allocation is None else allocation
    lots = direction * int(Decimal(signal) * budget / (100 * 3))
    assert result.positions["Position_A"].tolist() == [0, lots, lots, 0]
    nav = Decimal(capital)
    expected = [capital, capital]
    for price in (102, 104):
        nav += lots * 3 * (2 - price * Decimal("0.001"))
        expected.append(float(nav))
    assert result.equity.tolist() == pytest.approx(expected, rel=0.0, abs=1e-10)
