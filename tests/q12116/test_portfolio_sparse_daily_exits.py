"""Keep observed exits on local daily clocks even when each market drops rows."""

from itertools import permutations

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from tests.test_mac_p07_portfolio_market_authority import _market


@pytest.mark.parametrize("route", ["direct", "prepared"])
@pytest.mark.parametrize("order", list(permutations("ABC")))
@pytest.mark.parametrize("last", [60.0, 120.0])
@pytest.mark.parametrize("tz", ["UTC", "Asia/Ho_Chi_Minh"])
def test_exit_before_later_price_change(route, order, last, tz):
    idx = pd.date_range("2025-01-01", periods=5, freq="D", tz=tz)
    weights = pd.DataFrame(
        {
            "A": [0, 0.1, 0.1, 0.1, 0],
            "B": [0, 0.1, 0, 0, 0],
            "C": [0, 0.1, 0.1, 0, 0],
        },
        index=idx,
    )
    missing = {"A": [2, 3], "B": [3], "C": [2]}
    sparse = {
        key: _market(idx, [100] * 4 + [100 if key == "A" else last]).drop(
            idx[missing[key]]
        )
        for key in order
    }
    for supplied in (False, True):
        ep = QuantBTEndpoint.portfolio(
            backend="native_portfolio",
            hedge_type="target_weight",
            qty_step=1.0,
            fee_rate=0.0,
            initial_capital=1000.0,
            use_funding=False,
        )
        args = dict(data=sparse, symbols=order)
        if supplied:
            args["datetime_index"] = idx
        if route == "prepared":
            result = ep.prepare_service_context(**args).backtest(positions=weights)
        else:
            result = ep.backtest(**args, positions=weights)
        assert result.equity.index.equals(idx.tz_convert("UTC").as_unit("ns"))
        assert result.equity.tolist() == [1000] * 5
        assert result.metadata["turnover_series"].tolist() == [0, 300, 100, 100, 100]
        for key in order:
            assert result.positions["Position_" + key].tolist() == [
                int(weight > 0) for weight in weights[key]
            ]
