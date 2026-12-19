"""One callback delay changes the eligible gap, even on the same V5 tape."""

import pytest

from quantbt import (
    AccountConfig,
    ExecutionConfig,
    NativeEventBackend,
    NativeEventConfig,
    OrderSide,
    OrderType,
    TimeInForce,
)
from tests.q12116.test_r3_b_chronology import _Schedule, _command, _market, _endpoint

RATE = 1 / 256


def _check(result, index, side, when, rebound):
    def px(value):
        return 100 + side * (value - 100)

    entered = px(100 if when == 1 else 97)
    closed = px(95 if when == 1 or rebound else 98)
    end = 2 if when == 1 else 3 if rebound else 4
    assert [(f.order_id, f.signed_qty, f.price) for f in result.fills] == [
        ("enter", 2 * side, entered),
        ("stop", -2 * side, closed),
    ]
    assert result.positions.iloc[:, 0].tolist() == [
        2 * side if when <= i < end else 0 for i in range(len(index))
    ]
    assert result.fees.tolist() == [
        2 * RATE * (entered if i == when else closed if i == end else 0)
        for i in range(len(index))
    ]
    assert result.equity.iloc[-1] == 1000 + 2 * side * (closed - entered) - 2 * RATE * (
        entered + closed
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("rebound", [False, True])
@pytest.mark.parametrize("when", [1, 2])
def test_close_ingress_stop_limit(backend, side, path, rebound, when):
    def px(value):
        return 100 + side * (value - 100)

    def bar(o, h, low, c):
        return px(o), max(px(h), px(low)), min(px(h), px(low)), px(c)

    # At t1 close a new stop must ignore the wick to 89. At t2 close
    # it must ignore the entire opening gap and return to 99 as well.
    frame = _market(
        bar(100, 100, 100, 100),
        bar(100, 110, 89, 100),
        bar(93, 99, 92, 97),
        bar(91, 95 if rebound else 94, 90, 92),
        bar(98, 99, 97, 98),
    )
    buy, sell = (
        (OrderSide.BUY, OrderSide.SELL)
        if side == 1
        else (OrderSide.SELL, OrderSide.BUY)
    )
    commands = (
        _command(frame, when, "enter", side=buy, qty=2.0, tif=TimeInForce.IOC),
        _command(
            frame,
            when,
            "stop",
            side=sell,
            qty=2.0,
            kind=OrderType.STOP_LIMIT,
            trigger_price=px(96),
            price=px(95),
            reduce_only=True,
            tif=TimeInForce.GTC,
        ),
    )
    endpoint = _endpoint(frame, 5, backend, path, fee=RATE)
    direct = endpoint.simulate(data=frame, symbols=["X"], order_commands=commands)
    _check(direct, frame.index, side, when, rebound)

    engine = NativeEventBackend(
        NativeEventConfig(
            account=AccountConfig(1000.0, leverage=10.0),
            execution=ExecutionConfig(slippage_bps=0.0),
            fee_rate=RATE,
            use_funding=False,
            native_backend=backend,
            execution_contract=endpoint.config.execution_contract,
            reactive_kernel_mode="single_pass",
            reactive_runtime="legacy_python_loop",
            audit_mode="native_trace",
            report_level="audit",
        )
    )
    idx = frame.index
    prepared = engine.prepare_market_arrays(
        idx, {"X": frame.close}, highs={"X": frame.high}, lows={"X": frame.low}
    )
    args = dict(
        opens={"X": frame.open}, closes=None, market_arrays=prepared, qty_step=1.0
    )
    static = engine.run_order_commands(idx, commands, **args)
    callback = engine.run_strategy(idx, _Schedule(commands, idx), **args)
    for result in (static, callback):
        _check(result, idx, side, when, rebound)
    proof = callback.metadata["chronological_command_provenance_v1"]
    assert proof["batches"] == (
        ("on_bar_close", idx[when - 1].value, idx[when].value, 0, 2),
    )
