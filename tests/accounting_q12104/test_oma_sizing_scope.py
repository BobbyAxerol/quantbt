import pandas as pd
import pytest

from quantbt.backends.native_vectorized import NativeVectorizedBackend, NativeVectorizedConfig
from quantbt.core.schema import AccountConfig, ExecutionConfig


def backend(leverage):
    return NativeVectorizedBackend(NativeVectorizedConfig(
        account=AccountConfig(initial_capital=20000., leverage=leverage),
        execution=ExecutionConfig(slippage_bps=0.), fee_rate=0., use_funding=False, target_runtime="rust"))


@pytest.mark.parametrize("cap,leverage,lots", [(0.5, 1., 100.), (0.5, 5., 100.), (2.5, 5., 500.)])
def test_explicit_equity_fraction_sets_notional_before_leverage(cap, leverage, lots):
    times = pd.date_range("2026-01-01", periods=2, freq="min", tz="UTC")
    prices = {"ETH": pd.Series([100., 100.], times)}
    decisions = {"ETH": pd.Series([0., 1.], times)}
    result = backend(leverage).run_equity_fraction_targets(times, decisions, prices, equity_fraction=cap,
        highs=prices, lows=prices, qty_step=1.)
    assert result.positions["Position_ETH"].tolist() == [0., lots]
    assert result.diagnostics["turnover"].tolist() == [0., 20000 * cap]
    assert result.margin["initial_margin"].iloc[1] == (lots * 100) / leverage
    assert result.metadata["native_target_execution"]["direct_target_kind"] == "equity_fraction_v1"


def test_fixed_notional_uses_exact_lot_and_multiplier_once():
    times = pd.date_range("2026-01-01", periods=2, freq="min", tz="UTC")
    prices = {"ETH": pd.Series([130., 130.], times)}
    decisions = {"ETH": pd.Series([0., 25000.], times)}
    result = backend(5.).run_target_notionals(times, decisions, prices, highs=prices, lows=prices,
        contract_size=2., qty_step=3.)
    assert result.positions["Position_ETH"].tolist() == [0., 96.]
    assert result.diagnostics["turnover"].tolist() == [0., 24960.]
    assert result.margin["initial_margin"].iloc[1] == 4992.
    assert result.metadata["native_target_execution"]["direct_target_kind"] == "target_notional_v1"


def test_static_transition_carries_lots_through_marks_with_no_new_sizing_decision():
    times = pd.date_range("2026-01-01", periods=4, freq="min", tz="UTC")
    prices = {"ETH": pd.Series([100., 100., 150., 150.], times)}
    decisions = {"ETH": pd.Series([0., 1., 1., 1.], times)}
    engine = backend(5.)
    inputs = dict(equity_fraction=2.5, highs=prices, lows=prices, qty_step=1.)
    transition = engine.run_pct_equity_transition_targets(times, decisions, prices, **inputs)
    rebalance = engine.run_equity_fraction_targets(times, decisions, prices, **inputs)
    assert transition.positions["Position_ETH"].tolist() == [0., 500., 500., 500.]
    assert transition.diagnostics["turnover"].tolist() == [0., 50000., 0., 0.]
    assert rebalance.positions["Position_ETH"].iloc[2] == 750.
    assert rebalance.diagnostics["turnover"].iloc[2] == 37500.
