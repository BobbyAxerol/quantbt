"""Account liquidation competes with owner-specific exit stops at a gap."""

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
@pytest.mark.parametrize("gap", [-1, 0, 1])
@pytest.mark.parametrize("depth", [0, 3, 4, 7, 10])
def test_owner_stops_yield_to_gap_maintenance_only_at_or_below_threshold(
    backend, clock, side, gap, depth
):
    frame = _market(FLAT, FLAT, candle(side, -20), candle(side, 5), FLAT)
    at = 100 - side * 20
    rebound = 100 + side * 5
    # 10 lots. Opening fees exactly 1000/256. MM = one times the open price.
    cash = 200 + at + 1000 / 256 + gap
    cap = CandleFillCapacityV1(tuple((float(q),) for q in (0, 10, depth, 10, 10)))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(
            tuple((frame.index - (frame.index[1] - frame.index[0])).asi8.tolist()),
            "OHLC",
            fill_capacity=cap,
        ),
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
    enter, leave = (
        (OrderSide.BUY, OrderSide.SELL)
        if side == 1
        else (OrderSide.SELL, OrderSide.BUY)
    )
    orders = [
        _command(frame, 1, k, side=enter, qty=n, strategy_id=k)
        for k, n in [("z", 4), ("a", 6)]
    ]
    # Stops were submitted in reverse order relative to inventory acquisition.
    orders += [
        _command(
            frame,
            1,
            "sl" + k,
            side=leave,
            qty=n,
            strategy_id=k,
            reduce_only=True,
            kind=OrderType.STOP_MARKET,
            trigger_price=100 - 5 * side,
        )
        for k, n in [("a", 6), ("z", 4)]
    ]
    out = ep.simulate(data=frame, symbols=["X"], order_commands=orders)
    liquid = gap <= 0
    lots = [4, 6] if liquid else [6, 4]
    first = min(depth, lots[0])
    other = depth - first
    expected = [(4 * side, 100), (6 * side, 100)]
    expected.extend(
        (-side * n, p)
        for p, ns in [
            (at, (first, other)),
            (rebound, (lots[0] - first, lots[1] - other)),
        ]
        for n in ns
        if n
    )
    assert [(f.signed_qty, f.price) for f in out.fills] == expected
    owners = ["z", "a"] if liquid else ["a", "z"]
    assert [f.metadata["strategy_id"] for f in out.fills] == ["z", "a"] + [
        who
        for ns in [(first, other), (lots[0] - first, lots[1] - other)]
        for who, n in zip(owners, ns, strict=True)
        if n
    ]
    assert out.liquidated == liquid
    assert out.positions.iloc[:, 0].tolist() == [
        0,
        10 * side,
        (10 - depth) * side,
        0,
        0,
    ]
    fees = (
        1000 / 256 + (depth * at + (10 - depth) * rebound) * (3 if liquid else 1) / 256
    )
    assert out.fees.sum() == fees
    assert out.equity.iloc[-1] == cash - 20 * depth + 5 * (10 - depth) - fees
    assert build_native_accounting_audit(out).invariants["passed"]
