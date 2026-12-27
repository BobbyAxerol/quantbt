"""The only observed exit bar must not depend on which portfolio symbol sorts first."""

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from tests.test_mac_p07_portfolio_market_authority import _calendar, _market


@pytest.mark.parametrize("route", ["direct", "prepared"])
@pytest.mark.parametrize("clock", ["implicit", "full", "restricted"])
@pytest.mark.parametrize("order", [None, ("A", "B"), ("B", "A")])
@pytest.mark.parametrize("stale", ["A", "B"])
@pytest.mark.parametrize("source", ["data", "closes"])
def test_one_missing_clock_does_not_hide_another_symbols_exit(
    route, clock, order, stale, source
):
    idx = _calendar()
    live = "B" if stale == "A" else "A"
    data = {
        stale: _market(idx, 100.0).drop(idx[2]),
        live: _market(idx, [100.0, 100.0, 100.0, 60.0]),
    }
    args = {"symbols": order}
    if source == "data":
        args["data"] = data
    else:
        prices = {k: v.close for k, v in data.items()}
        args.update(closes=prices, highs=prices, lows=prices)
    if clock != "implicit":
        args["datetime_index"] = idx if clock == "full" else idx.delete(2)
    targets = pd.DataFrame(
        {stale: [0.0, 0.1, 0.1, 0.0], live: [0.0, 0.1, 0.0, 0.0]}, index=idx
    )
    ep = QuantBTEndpoint.portfolio(
        backend="native_portfolio",
        hedge_type="target_weight",
        fee_rate=0.0,
        use_funding=False,
        initial_capital=1000.0,
    )
    if route == "direct":
        res = ep.backtest(positions=targets, **args)
    else:
        res = ep.prepare_service_context(**args).backtest(positions=targets)
    restricted = clock == "restricted"
    assert res.equity.iloc[-1] == (960 if restricted else 1000)
    assert res.equity.index.equals(idx.delete(2) if restricted else idx)
    assert res.positions["Position_" + live].tolist() == (
        [0, 1, 0] if restricted else [0, 1, 0, 0]
    )
    assert res.positions["Position_" + stale].tolist() == (
        [0, 1, 0] if restricted else [0, 1, 1, 0]
    )
    assert res.metadata["turnover_series"].tolist() == (
        [0, 200, 160] if restricted else [0, 200, 100, 100]
    )
