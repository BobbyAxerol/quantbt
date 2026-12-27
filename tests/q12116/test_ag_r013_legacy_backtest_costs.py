"""AG-R013: Unified canonical cost resolution across all legacy BacktestEngine routes.

Every route routed to `BacktestEngine` (backend='legacy', pct_equity, dca_ladder,
signal_notional/notional/unit with backend='legacy', walk_forward targeting
dca_ladder or signal_notional/legacy, and direct EndpointConfig construction)
must:
  1. Preserve legacy defaults bit-for-bit when cost kwargs are omitted
     (fee=0.0004 round-trip -> 0.0002 one-way, slippage=0.0001 -> 1.0 bps).
  2. Honor canonical fee_rate and slippage_bps / ExecutionConfig on WIN & LOSS.
  3. Honor legacy fee and slippage aliases identically.
  4. Reject conflicting legacy vs canonical cost arguments with ValueError.
  5. Record metadata (fee_oneway, fee_round_trip, slippage, slippage_bps)
     matching the costs actually executed.

Hand arithmetic (50 units @ 100 -> end_price -> close 50 @ end_price, initial=10,000):
  - default (fee_oneway=0.0002, slip=0.0001):
      WIN (120): bar 1 slip 0.5 + fee 1.0001 = 1.5001 -> 9,998.4999
                 bar 2 mark +1,000 -> 10,998.4999
                 bar 3 slip 0.6 + fee 1.19988 = 1.79988 -> 10,996.70002
  - fee_rate=0.001, slippage_bps=0:
      WIN (120): [10000.0, 9995.0, 10995.0, 10989.0]
      LOSS (80): [10000.0, 9995.0, 8995.0, 8991.0]
  - fee_rate=0.001, slippage_bps=10 (slip=0.001):
      WIN (120): buy 50 @ 100.1 (slip 5.0, fee 5.005) -> 9,989.995
                 mark 120 (+1,000) -> 10,989.995
                 sell 50 @ 119.88 (slip 6.0, fee 5.994) -> 10,978.001
      LOSS (80): buy 50 @ 100.1 -> 9,989.995
                 mark 80 (-1,000) -> 8,989.995
                 sell 50 @ 79.92 (slip 4.0, fee 3.996) -> 8,981.999
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantbt import AccountConfig, EndpointConfig, ExecutionConfig, QuantBTEndpoint


def _market(end_price: float) -> pd.DataFrame:
    idx = pd.date_range("2026-01-01", periods=4, freq="1D", tz="UTC")
    c = np.array([100.0, 100.0, end_price, end_price])
    return pd.DataFrame(
        {"open": c, "high": c, "low": c, "close": c, "volume": 1_000.0}, index=idx
    )


def _sig(df: pd.DataFrame, scale: float = 1.0) -> pd.Series:
    return pd.Series([0.0, 1.0, 1.0, 0.0], index=df.index) * scale


LEGACY_ROUTES = [
    ("dca_ladder", lambda **k: QuantBTEndpoint.dca_ladder(alloc_per_trade=5_000.0, **k), 1.0, False),
    ("pct_equity", lambda **k: QuantBTEndpoint.pct_equity(alloc_per_trade=0.5, **k), 1.0, False),
    (
        "signal_notional_legacy",
        lambda **k: QuantBTEndpoint.signal_notional(alloc_per_trade=5_000.0, backend="legacy", **k),
        1.0, False,
    ),
    (
        "single_notional_legacy",
        lambda **k: QuantBTEndpoint(
            mode="single_signal", sizing="notional", alloc_per_trade=5_000.0, backend="legacy", **k
        ),
        1.0, True,
    ),
    (
        "single_unit_legacy",
        lambda **k: QuantBTEndpoint(
            mode="single_signal", sizing="unit", alloc_per_trade=5_000.0, backend="legacy", **k
        ),
        1.0, False,
    ),
]

BASE = dict(initial_capital=10_000.0, leverage=1.0, use_funding=False)


@pytest.mark.parametrize("name,factory,scale,rebalances", LEGACY_ROUTES)
def test_legacy_default_costs_preserved_bit_for_bit(name, factory, scale, rebalances):
    df = _market(120.0)
    res = factory(**BASE).backtest(data=df, signal=_sig(df, scale))
    expected_pos = [0.0, 50.0, 5_000.0 / 120.0, 0.0] if rebalances else [0.0, 50.0, 50.0, 0.0]
    expected_eq = (
        [10_000.0, 9_998.4999, 10_998.19992, 10_996.70002]
        if rebalances
        else [10_000.0, 9_998.4999, 10_998.4999, 10_996.70002]
    )
    assert res.positions.iloc[:, 0].tolist() == pytest.approx(expected_pos, abs=1e-9)
    assert res.equity.tolist() == pytest.approx(expected_eq, abs=1e-9)
    assert res.metadata["fee_oneway"] == pytest.approx(0.0002, abs=1e-15)
    assert res.metadata["fee_round_trip"] == pytest.approx(0.0004, abs=1e-15)
    assert res.metadata["slippage"] == pytest.approx(0.0001, abs=1e-15)
    assert res.metadata["slippage_bps"] == pytest.approx(1.0, abs=1e-12)


@pytest.mark.parametrize("name,factory,scale,rebalances", LEGACY_ROUTES)
@pytest.mark.parametrize(
    "costs,expected_fee_oneway,expected_slip,expected_bps,win_eq,loss_eq",
    [
        (
            dict(fee_rate=0.001, slippage_bps=0.0),
            0.001, 0.0, 0.0,
            [10_000.0, 9_995.0, 10_995.0, 10_989.0],
            [10_000.0, 9_995.0, 8_995.0, 8_991.0],
        ),
        (
            dict(fee_rate=0.001, slippage_bps=10.0),
            0.001, 0.001, 10.0,
            [10_000.0, 9_989.995, 10_989.995, 10_978.001],
            [10_000.0, 9_989.995, 8_989.995, 8_981.999],
        ),
        (
            dict(fee_rate=0.001, execution=ExecutionConfig(slippage_bps=10.0)),
            0.001, 0.001, 10.0,
            [10_000.0, 9_989.995, 10_989.995, 10_978.001],
            [10_000.0, 9_989.995, 8_989.995, 8_981.999],
        ),
        (
            dict(fee=0.002, slippage=0.0),
            0.001, 0.0, 0.0,
            [10_000.0, 9_995.0, 10_995.0, 10_989.0],
            [10_000.0, 9_995.0, 8_995.0, 8_991.0],
        ),
        (
            dict(fee=0.002, slippage=0.001),
            0.001, 0.001, 10.0,
            [10_000.0, 9_989.995, 10_989.995, 10_978.001],
            [10_000.0, 9_989.995, 8_989.995, 8_981.999],
        ),
    ],
)
def test_legacy_cost_aliases_win_and_loss(
    name, factory, scale, rebalances, costs, expected_fee_oneway, expected_slip, expected_bps, win_eq, loss_eq
):
    for end_price, expected_eq in ((120.0, win_eq), (80.0, loss_eq)):
        df = _market(end_price)
        res = factory(**BASE, **costs).backtest(data=df, signal=_sig(df, scale))
        expected_pos = [0.0, 50.0, 5_000.0 / end_price, 0.0] if rebalances else [0.0, 50.0, 50.0, 0.0]
        if rebalances:
            # notional sizing rebalances bar 2 back to 5,000 notional (delta = 5000 - 50*end_price),
            # so bar 3 closes 5,000 notional instead of 50*end_price.
            rebal_notional = abs(5_000.0 - 50.0 * end_price)
            rebal_side_mult = 1.0 - expected_fee_oneway if end_price > 100.0 else 1.0 + expected_fee_oneway
            rebal_cost = rebal_notional * (expected_fee_oneway + expected_slip * rebal_side_mult)
            exit_cost_5000 = 5_000.0 * (expected_fee_oneway + expected_slip * (1.0 - expected_fee_oneway))
            exit_cost_50u = 50.0 * end_price * (expected_fee_oneway + expected_slip * (1.0 - expected_fee_oneway))
            expected_eq = list(expected_eq)
            expected_eq[2] = expected_eq[2] - rebal_cost
            expected_eq[3] = expected_eq[2] - exit_cost_5000
            _ = exit_cost_50u
        assert res.positions.iloc[:, 0].tolist() == pytest.approx(expected_pos, abs=1e-9)
        assert res.equity.tolist() == pytest.approx(expected_eq, abs=1e-6)
        assert res.metadata["fee_oneway"] == pytest.approx(expected_fee_oneway, abs=1e-15)
        assert res.metadata["fee_round_trip"] == pytest.approx(expected_fee_oneway * 2.0, abs=1e-15)
        assert res.metadata["slippage"] == pytest.approx(expected_slip, abs=1e-15)
        assert res.metadata["slippage_bps"] == pytest.approx(expected_bps, abs=1e-12)


@pytest.mark.parametrize("name,factory,scale,rebalances", LEGACY_ROUTES)
def test_legacy_routes_reject_conflicting_cost_fields(name, factory, scale, rebalances):
    with pytest.raises(ValueError, match="fee_rate to equal legacy fee / 2"):
        factory(**BASE, fee=0.0004, fee_rate=0.001)
    with pytest.raises(ValueError, match="slippage_bps to equal legacy slippage"):
        factory(**BASE, slippage=0.0, execution=ExecutionConfig(slippage_bps=10.0))
    with pytest.raises(ValueError, match="either slippage_bps or legacy slippage"):
        factory(**BASE, slippage=0.0, slippage_bps=10.0)


@pytest.mark.parametrize("mode,sizing", [("dca_ladder", "dca_ladder"), ("signal_notional", "signal_notional")])
def test_direct_endpoint_config_validates_and_honors_legacy_costs(mode, sizing):
    df = _market(120.0)
    acct = AccountConfig(initial_capital=10_000.0, leverage=1.0)
    # Default fee=0.0004 conflicts with explicit fee_rate=0.001
    with pytest.raises(ValueError, match="fee_rate to equal legacy fee / 2"):
        QuantBTEndpoint(
            EndpointConfig(
                mode=mode, sizing=sizing, backend="legacy", account=acct,
                alloc_per_trade=5_000.0, use_funding=False, fee_rate=0.001,
            )
        )
    # Matching fee/fee_rate and slippage/execution succeeds identically
    ep = QuantBTEndpoint(
        EndpointConfig(
            mode=mode, sizing=sizing, backend="legacy", account=acct,
            alloc_per_trade=5_000.0, use_funding=False,
            fee=0.002, fee_rate=0.001, slippage=0.001,
            execution=ExecutionConfig(slippage_bps=10.0),
        )
    )
    res = ep.backtest(data=df, signal=_sig(df))
    assert res.equity.tolist() == pytest.approx(
        [10_000.0, 9_989.995, 10_989.995, 10_978.001], abs=1e-6
    )
    assert res.metadata["fee_oneway"] == pytest.approx(0.001, abs=1e-15)
    assert res.metadata["slippage_bps"] == pytest.approx(10.0, abs=1e-12)


def _hold_first_half(data, params=None, train_index=None, test_index=None, **kwargs):
    idx = test_index if test_index is not None else data.index
    out = pd.Series(0.0, index=idx)
    if len(idx) >= 3:
        out.iloc[1] = 1.0
        out.iloc[2] = 1.0
    return out


@pytest.mark.parametrize(
    "target_mode,backend",
    [("dca_ladder", "auto"), ("signal_notional", "legacy")],
)
def test_walk_forward_legacy_targets_honor_canonical_costs(target_mode, backend):
    idx = pd.date_range("2026-01-01", periods=10, freq="1D", tz="UTC")
    closes = np.array([100.0] * 6 + [100.0, 100.0, 120.0, 120.0])
    df = pd.DataFrame(
        {"open": closes, "high": closes, "low": closes, "close": closes, "volume": 1_000.0},
        index=idx,
    )
    ep = QuantBTEndpoint.walk_forward(
        strategy_class=_hold_first_half,
        split_mode=idx[6],
        split_frequency="single",
        target_mode=target_mode,
        backend=backend,
        optimization_mode="none",
        alloc_per_trade=5_000.0,
        fee_rate=0.001,
        slippage_bps=10.0,
        **BASE,
    )
    res = ep.backtest(data=df)
    assert res.equity.iloc[6:].tolist() == pytest.approx(
        [10_000.0, 9_989.995, 10_989.995, 10_978.001], abs=1e-6
    )
    assert res.metadata["fee_oneway"] == pytest.approx(0.001, abs=1e-15)
    assert res.metadata["slippage_bps"] == pytest.approx(10.0, abs=1e-12)
    with pytest.raises(ValueError, match="fee_rate to equal legacy fee / 2"):
        QuantBTEndpoint.walk_forward(
            strategy_class=_hold_first_half,
            split_mode=idx[6],
            split_frequency="single",
            target_mode=target_mode,
            backend=backend,
            optimization_mode="none",
            fee=0.0004,
            fee_rate=0.001,
            **BASE,
        )


@pytest.mark.parametrize("backend", ("auto", "legacy", "legacy_portfolio", "native_portfolio"))
@pytest.mark.parametrize(
    "costs,expected_eq",
    [
        ({}, [10_000.0, 9_999.0, 10_999.0, 10_997.8]),
        (dict(fee_rate=0.001), [10_000.0, 9_995.0, 10_995.0, 10_989.0]),
        (dict(fee_rate=0.001, slippage_bps=10.0), [10_000.0, 9_989.995, 10_989.995, 10_978.001]),
        (dict(fee_rate=0.001, slippage=0.001), [10_000.0, 9_989.995, 10_989.995, 10_978.001]),
    ],
)
def test_portfolio_backends_keep_a130f4a_cost_semantics(backend, costs, expected_eq):
    df = _market(120.0)
    pos = pd.DataFrame({"A": _sig(df)}, index=df.index)
    ep = QuantBTEndpoint.portfolio(alloc_per_trade=5_000.0, backend=backend, **BASE, **costs)
    res = ep.backtest(data={"A": df}, positions=pos, symbols=["A"])
    assert res.equity.tolist() == pytest.approx(expected_eq, abs=1e-6)


@pytest.mark.parametrize("backend", ("auto", "native_vectorized", "native_event"))
def test_native_signal_notional_warns_on_ignored_nonzero_legacy_slippage(backend):
    import warnings

    df = _market(120.0)
    sig = _sig(df)
    # Nonzero legacy slippage warns UserWarning and leaves execution numbers unchanged.
    with pytest.warns(UserWarning, match=r"ignore legacy `slippage`.*slippage_bps"):
        res = QuantBTEndpoint.signal_notional(
            alloc_per_trade=5_000.0, backend=backend, fee_rate=0.001, slippage=0.001, **BASE
        ).backtest(data=df, signal=sig)
    assert res.equity.tolist() == pytest.approx([10_000.0, 9_995.0, 10_995.0, 10_989.0], abs=1e-6)
    # Omitted slippage and explicit slippage=0.0 emit NO ignored-slippage UserWarning.
    for kw in ({}, dict(slippage=0.0)):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            QuantBTEndpoint.signal_notional(
                alloc_per_trade=5_000.0, backend=backend, fee_rate=0.001, **BASE, **kw
            )
        assert not [w for w in caught if issubclass(w.category, UserWarning) and "ignore legacy" in str(w.message)]


def test_converted_and_legacy_routes_do_not_emit_ignored_slippage_warning():
    import warnings

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        QuantBTEndpoint.portfolio(alloc_per_trade=5_000.0, fee_rate=0.001, slippage=0.001, **BASE)
        QuantBTEndpoint.dca_ladder(alloc_per_trade=5_000.0, fee_rate=0.001, slippage=0.001, **BASE)
        QuantBTEndpoint.signal_notional(
            alloc_per_trade=5_000.0, backend="legacy", fee_rate=0.001, slippage=0.001, **BASE
        )
    assert not [w for w in caught if issubclass(w.category, UserWarning) and "ignore legacy" in str(w.message)]
    assert any(issubclass(w.category, DeprecationWarning) and "converted to slippage_bps" in str(w.message) for w in caught)
