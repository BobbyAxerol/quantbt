"""`alloc_per_trade=0.5` and `=50` are the same `%_equity` allocation on every route.

pct_equity_transition_v1: values up to one are fractions of live equity, larger
values are percent. Each expected amount is worked out by hand from that rule.
"""

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.sizing.fractions import pct_equity_fraction

RUNTIMES = ("numba", "rust")
CLOSES = [100.0, 100.0, 101.0, 101.0, 99.0]


def _run(runtime, alloc, side, *, symbols=None):
    index = pd.date_range("2024-01-01", periods=len(CLOSES), freq="D", tz="UTC")
    close = pd.Series(CLOSES, index=index)
    data = pd.DataFrame(dict(open=close, high=close, low=close, close=close, volume=1.0), index=index)
    endpoint = QuantBTEndpoint.pct_equity(
        target_runtime=runtime, initial_capital=200_150.0, leverage=200, maintenance_ratio=0.001,
        contract_size=1.0, qty_step=1.0, alloc_per_trade=alloc, fee=0.0004, fee_rate=0.0002,
        slippage=0.0, use_funding=False, use_pyramiding=True)
    signal = pd.Series([0.0, side, side, 0.0, 0.0], index=index, dtype=float)
    return endpoint.backtest(data=data, signal=signal, symbols=symbols)


def _hand(lots, side):
    """Buy or sell `lots` at 100, close them at 101, 2 bps one way."""
    opened = 200_150.0 - lots * 100.0 * 0.0002
    marked = opened + side * lots * 1.0
    closed = marked - lots * 101.0 * 0.0002
    return [200_150.0, opened, marked, closed, closed]


# 200150 * fraction / 100, rounded down to whole lots.
ALLOCATIONS = [(0.5, 1000), (50.0, 1000), (50, 1000), (0.01, 20), (1.0, 2001), (100.0, 2001),
               (2.0, 40), (150.0, 3002)]


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", (1, -1), ids=("long", "short"))
@pytest.mark.parametrize("alloc,lots", ALLOCATIONS)
def test_fraction_and_percent_size_the_same_account(runtime, side, alloc, lots):
    result = _run(runtime, alloc, side)
    np.testing.assert_allclose(result.equity.to_numpy(), _hand(lots, side), rtol=0.0, atol=1e-6)
    assert result.liquidated is False


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("alloc", (0.5, 50.0))
def test_allocation_named_by_symbol_uses_the_same_rule(runtime, alloc):
    result = _run(runtime, {"E": alloc}, 1, symbols=["E"])
    np.testing.assert_allclose(result.equity.to_numpy(), _hand(1000, 1), rtol=0.0, atol=1e-6)


def _alternating(data, params, train_index, test_index, fold):
    del data, train_index, fold
    side = float(params["direction"])
    return pd.Series(np.where((np.arange(len(test_index)) // 11) % 2 == 0, side, -side), index=test_index)


def _walk_forward(runtime, policy, alloc):
    index = pd.date_range("2020-01-01", periods=400, freq="D", tz="UTC")
    phase = np.arange(400, dtype=float)
    close = 100.0 + np.cumsum(0.13 + np.sin(phase / 8.0))
    data = pd.DataFrame(dict(open=close, high=close + 2.0, low=close - 2.0, close=close, volume=1.0), index=index)
    endpoint = QuantBTEndpoint.walk_forward(
        strategy_class=_alternating, split_mode="2020-07-01", split_frequency="quarterly",
        window_mode="rolling", train_window="90D", target_mode="pct_equity",
        optimization_mode="mode_1_decay", optuna_trials=2, random_seed=71, target_runtime=runtime,
        optimization_config=dict(candidate_selection_metric="robust_decay", scoring_backend="endpoint",
                                 top_is_fraction=1.0, scoring_trading_days=365, native_prepared_wfo=policy),
        initial_capital=20_000.0, leverage=3.0, maintenance_ratio=0.005, contract_size=1.0, fee=0.0004,
        slippage=0.0001, qty_step=0.001, use_funding=False, use_pyramiding=True, alloc_per_trade=alloc)
    return endpoint.backtest(data=data, param_ranges={"direction": [-1.0, 1.0]})


def test_walk_forward_scores_and_deploys_the_same_allocation():
    """The scorer always divided the percent; the deployed account must use the size that was scored."""
    reference = _walk_forward("numba", "off", 0.5)
    assert reference.equity.iloc[-1] != reference.equity.iloc[0]
    for runtime, policy, alloc in (("numba", "off", 50.0), ("rust", "require", 0.5), ("rust", "require", 50.0)):
        result = _walk_forward(runtime, policy, alloc)
        np.testing.assert_allclose(result.equity.to_numpy(), reference.equity.to_numpy(), rtol=0.0, atol=1e-8)
        assert (result.metadata["walk_forward"]["best_trial"]["params"]
                == reference.metadata["walk_forward"]["best_trial"]["params"])


def test_the_shared_rule_keeps_the_boundary_at_one():
    assert [pct_equity_fraction(x) for x in (0, 0.5, 1.0, 1.5, 50, 100.0)] == [0.0, 0.5, 1.0, 0.015, 0.5, 1.0]
