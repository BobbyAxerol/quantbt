"""No individual instrument owns the full observation clock."""

from itertools import permutations
import pandas as pd
import pytest
from quantbt import QuantBTEndpoint
from tests.test_mac_p07_portfolio_market_authority import _market


@pytest.mark.parametrize("order", list(permutations("ABC")))
@pytest.mark.parametrize("prepared", [False, True])
@pytest.mark.parametrize("nan_rows", [False, True])
def test_staggered_closes_keep_only_eligible_exits(order, prepared, nan_rows):
    clock = pd.date_range("2026-02-01", periods=6, freq="h", tz="UTC").as_unit("ns")
    markets = {}
    weights = {}
    for name in order:
        i = "ABC".index(name)
        # A, B and C close successively. A later drop never revalues a closed lot.
        frame = _market(clock[[0, 1, 2 + i, 5]], [100.0, 100.0, 100.0, 50.0])
        if nan_rows:
            frame = frame.reindex(clock)
        frame.index = frame.index.tz_convert("Asia/Singapore").as_unit(
            ("s", "ms", "us")[i]
        )
        markets[name] = frame
        weights[name] = [0.0, 0.1] + [0.1] * i + [0.0] * (4 - i)
    endpoint = QuantBTEndpoint.portfolio(
        backend="native_portfolio",
        hedge_type="target_weight",
        initial_capital=1000.0,
        use_funding=False,
        fee_rate=0.0,
    )
    targets = pd.DataFrame(weights, index=clock)
    if prepared:
        result = endpoint.prepare_service_context(data=markets, symbols=order).backtest(
            positions=targets
        )
    else:
        result = endpoint.backtest(data=markets, symbols=order, positions=targets)
    assert result.equity.index.equals(clock)
    assert result.equity.tolist() == [1000] * 6
    assert result.metadata["turnover_series"].tolist() == [0, 300, 100, 100, 100, 0]
    for name in "ABC":
        assert result.positions["Position_" + name].tolist() == [
            int(w != 0) for w in weights[name]
        ]
