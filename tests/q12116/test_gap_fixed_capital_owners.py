"""At fixed capital a one-tick gap changes liquidation priority before the wick."""

import pytest

from quantbt import (
    AccountConfig,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    LiquidationCloseoutV2,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from quantbt.core.accounting_contracts import build_native_accounting_audit
from quantbt.core.candle_capacity import CandleFillCapacityV1

from .test_gap_stop_competition import candle
from .test_r3_b_chronology import FLAT, _command, _market


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("move", [-21, -20, -19])
@pytest.mark.parametrize("wick", [-22, -48])
def test_open_exhausts_inventory_before_later_adverse_wick(
    backend, clock, side, move, wick
):
    data = _market(FLAT, FLAT, candle(side, move, wick, 0), FLAT, FLAT)
    at = 100 + side * move
    # Initial capital is constant for each side. After the opening fee
    # equity equals MM at a 20-tick adverse move.
    cash = 200 + (100 - 20 * side) + 1000 / 256
    forced = cash - 1000 / 256 + 10 * move <= at
    capacity = CandleFillCapacityV1(tuple((float(q),) for q in (0, 10, 10, 0, 0)))
    ingress = tuple((data.index - (data.index[1] - data.index[0])).asi8.tolist())
    market = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(ingress, "OHLC", fill_capacity=capacity),
        input_mode="orders",
        profile="audit",
        backend=backend,
        account=AccountConfig(
            cash,
            leverage=8.0,
            maintenance_ratio=0.1,
            liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=1 / 128),
        ),
        fee_rate=1 / 256,
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
    )
    buy, sell = OrderSide.BUY, OrderSide.SELL
    enter, exit_side = (buy, sell) if side == 1 else (sell, buy)
    opening = [("z", 4), ("a", 6)]
    orders = [
        _command(data, 1, k, side=enter, qty=q, strategy_id=k) for k, q in opening
    ]
    orders.extend(
        _command(
            data,
            1,
            "sl" + k,
            side=exit_side,
            qty=q,
            strategy_id=k,
            reduce_only=True,
            kind=OrderType.STOP_MARKET,
            trigger_price=100 - 5 * side,
        )
        for k, q in reversed(opening)
    )
    result = market.simulate(data=data, symbols=["X"], order_commands=orders)
    exits = opening if forced else opening[::-1]
    assert [
        (f.metadata["strategy_id"], f.signed_qty, f.price) for f in result.fills
    ] == [
        *((k, side * q, 100) for k, q in opening),
        *((k, -side * q, at) for k, q in exits),
    ]
    assert result.liquidated == forced
    assert result.positions.iloc[:, 0].tolist() == [0, 10 * side, 0, 0, 0]
    fees = (1000 + 10 * at * (3 if forced else 1)) / 256
    assert result.fees.sum() == fees
    assert result.equity.iloc[2:].tolist() == [cash + 10 * move - fees] * 3
    assert build_native_accounting_audit(result).invariants["passed"]
