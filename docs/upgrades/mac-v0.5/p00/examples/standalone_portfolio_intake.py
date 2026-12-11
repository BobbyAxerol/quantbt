"""Run the P00 single-symbol multiplier witness with an installed QuantBT wheel."""

from math import isclose
import json

import pandas as pd
import quantbt
from quantbt import QuantBTEndpoint


dates = pd.date_range("2026-01-01T06:00Z", periods=3, freq="h")
prices = [100.0, 100.0, 101.0]
market = {
    "A": pd.DataFrame(
        {**dict.fromkeys(("open", "high", "low", "close"), prices), "volume": 100.0},
        index=dates,
    )
}
targets = pd.DataFrame({"A": [0.0, 1.0, 1.0]}, index=dates)
result = QuantBTEndpoint.portfolio(
    sizing="signal_notional",
    initial_capital=2000.0,
    alloc_per_trade=100.0,
    contract_size=10.0,
    fee_rate=0.0,
    slippage_bps=0.0,
    use_funding=False,
).simulate(data=market, positions=targets)

contracts = float(result.positions.iloc[-1, 0])
nav = float(result.equity.iloc[-1])
assert isclose(contracts, 0.1)
assert isclose(nav, 2001.0)
print(json.dumps({"import_origin": quantbt.__file__, "contracts": contracts, "nav": nav}))
