"""A held bracket on minute data. The high precedes the exit only on OHLC."""

from dataclasses import replace

import numpy as np
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    IntrabarIntentTape,
    OrderSide,
    QuantBTEndpoint,
)
from quantbt.core.intrabar_reference import IntrabarLevelMode
from tests.q12116.test_intrabar_literal_dual_touch import (
    OPENINGS,
    SYMBOL,
    bracket,
    market_frame,
)

ROUTES = ["reference", "numba", "rust", "V4-python", "V4-rust", "V5-python", "V5-rust"]


def replay(data, route, *, path="OHLC", long=False, qty=200.0):
    account = dict(
        initial_capital=20_000.0,
        leverage=4.0,
        maintenance_ratio=0.05,
        fee_rate=0.0,
        slippage_bps=0.0,
        use_funding=False,
    )
    stop, target = (80.0, 150.0) if long else (130.0, 90.0)
    if route.startswith("V"):
        clock = ChronologicalOHLCV1 if route.startswith("V4") else CloseIngressOHLCV1
        spec = replace(
            bracket(bar=1),
            side=OrderSide.BUY if long else OrderSide.SELL,
            qty=qty,
            stop_loss_price=stop,
            take_profit_price=target,
        )
        bt = QuantBTEndpoint.native_event_bracket_orders(
            spec=spec,
            execution_contract=clock(OPENINGS, path),
            native_backend=route[3:],
            report_level="audit",
            **account,
        )
        result = bt.simulate(data=data)
    else:
        levels = IntrabarLevelMode.ABSOLUTE_PRICE
        intent = IntrabarIntentTape.from_arrays(
            entry_side=[1 if long else -1, 0, 0, 0],
            entry_size=[qty, 0, 0, 0],
            stop_value=[stop, np.nan, np.nan, np.nan],
            take_profit_value=[target, np.nan, np.nan, np.nan],
            level_mode=levels,
        )
        bt = QuantBTEndpoint.intrabar_bracket_chronological(
            path=path, backend=route, level_mode=levels, **account
        )
        result = bt.simulate(data=data, symbols=[SYMBOL], intent=intent)
    return result, bt.metrics["max_drawdown_pct"]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("tradable", [None, True])
def test_unlisted_gap_cannot_execute_a_held_stop(route, tradable):
    data = market_frame()
    data.iloc[2, :4] = 50.0
    if tradable is not None:
        data["tradable"] = tradable
    data["listed_mask"] = [True, True, False, True]
    with pytest.raises(ValueError, match="listed_mask.*row 2"):
        replay(data, route, long=True)
    result, _ = replay(data.assign(listed_mask=True), route, long=True)
    assert [(f.price, f.qty) for f in result.fills] == [(100.0, 200.0), (50.0, 200.0)]
    assert result.equity.iloc[-1] == 10_000.0


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("long,qty,gap", [(False, 200.0, 230.0), (True, 400.0, 20.0)])
def test_gap_insolvency_cannot_disappear_into_a_stop(route, long, qty, gap):
    data = market_frame()
    data.iloc[2, :4] = gap
    result, drawdown = replay(data, route, long=long, qty=qty)
    assert result.liquidated and result.liquidation_bar == 2
    assert result.equity.tolist() == [20_000.0, 20_000.0, 0.0, 0.0]
    assert result.positions.iloc[-1, 0] == 0.0
    assert drawdown == 100.0


@pytest.mark.parametrize("route", ROUTES)
def test_report_drawdown_uses_samples_even_when_risk_checks_wick(route):
    data = market_frame()
    data.iloc[2, :4] = (100.0, 120.0, 89.0, 100.0)
    result, sampled = replay(data, route)
    assert [f.price for f in result.fills] == [100.0, 90.0]
    assert result.equity.tolist() == [20_000.0, 20_000.0, 22_000.0, 22_000.0]
    assert sampled == 0.0
    # Observe the same adverse price at a reporting boundary before TP.
    split = data.copy()
    split.iloc[2, :4] = (100.0, 120.0, 100.0, 120.0)
    split.iloc[3, :4] = (120.0, 120.0, 89.0, 100.0)
    marked, drawdown = replay(split, route)
    assert marked.equity.tolist() == [20_000.0, 20_000.0, 16_000.0, 22_000.0]
    assert drawdown == 20.0
    # Move the high past the stop. A low-first TP releases the position first.
    data.iloc[2, 1] = 142.0
    for path, price, final in [("OHLC", 130.0, 14_000.0), ("OLHC", 90.0, 22_000.0)]:
        stopped, _ = replay(data, route, path=path)
        assert [f.price for f in stopped.fills] == [100.0, price]
        assert stopped.equity.iloc[-1] == final


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("reverse", (True, False))
def test_five_simultaneous_gaps_keep_pre_closeout_deficit(side, path, reverse):
    import pandas as pd

    from quantbt import AccountConfig, LiquidationCloseoutV1
    from quantbt.core.owned_protection import OwnedProtectionV2
    from quantbt.core.portfolio_conditional import PortfolioConditionalV1
    from tests.q12116.test_intrabar_literal_dual_touch import INDEX

    names = list("ABCDE")[:: -1 if reverse else 1]
    # 58 x 5 x 100 = 1.45 times opening equity. Move 88 points against each leg.
    gap = 100.0 - side * 88.0
    data = {}
    for name in names:
        prices = market_frame()
        prices.iloc[2, :4] = gap
        data[name] = prices
    positions = pd.DataFrame({name: 58.0 * side for name in names}, index=INDEX)
    engine = QuantBTEndpoint.portfolio(
        backend="native_event",
        native_backend="rust",
        portfolio_execution=PortfolioConditionalV1(
            ChronologicalOHLCV1(OPENINGS, path),
            OwnedProtectionV2(0.2, 0.2, adopt_inventory=True, allow_reversal=True),
        ),
        account=AccountConfig(
            20_000.0,
            leverage=5.0,
            maintenance_ratio=0.05,
            liquidation_execution=LiquidationCloseoutV1(),
        ),
        fee_rate=0.0,
        slippage_bps=0.0,
        use_funding=False,
        report_level="audit",
    )
    result = engine.simulate(data=data, positions=positions)
    assert result.liquidated and result.liquidation_bar == 2
    assert result.equity.tolist() == [20_000.0, 20_000.0, 0.0, 0.0]
    assert len(result.fills) == 10
    assert all(
        f.price == gap and f.signed_qty == -side * 58.0 for f in result.fills[5:]
    )
    assert (result.positions.iloc[2:] == 0).all().all()
    witness = result.metadata["chronological_liquidation_v1"]
    assert witness["pre_liquidation_equity"] == -5520.0
    assert witness["maintenance_margin"] == pytest.approx(gap * 290 * 0.05)
    assert witness["actual_closeout_fills"] == 5
