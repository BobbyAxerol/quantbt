"""AG148 regression extended to shorts and one-nanosecond expiry changes."""

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.candle_capacity import CandleFillCapacityV1
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market
from tests.q12116.test_triggered_replace_contention import RATE, _ledger


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("expiry", ["close", "reopen", "later"])
@pytest.mark.parametrize("ns", [-1, 0, 1])
def test_gtd_partial_stop_at_session_boundary(version, backend, side, expiry, ns):
    def px(p):
        return 100 + side * (p - 100)

    def bar(o, h, low, c):
        return (px(o), max(px(h), px(low)), min(px(h), px(low)), px(c))

    frame = _market(FLAT, FLAT, bar(95, 97, 94, 95), bar(98, 100, 97, 99))
    # Each one-hour session ends at its label. No prices inside the gaps.
    openings = frame.index - pd.Timedelta(hours=1)
    until = {"close": frame.index[2], "reopen": openings[3], "later": frame.index[3]}[
        expiry
    ]
    buy, sell = OrderSide.BUY, OrderSide.SELL
    enter, leave = (buy, sell) if side > 0 else (sell, buy)
    commands = (
        _command(frame, 1, "entry", side=enter, qty=4),
        _command(
            frame,
            1,
            "stop",
            side=leave,
            qty=4,
            kind=OrderType.STOP_LIMIT,
            trigger_price=px(96),
            price=px(95),
            reduce_only=True,
            oco_group_id="pair",
            tif=TimeInForce.GTD,
            expires_at=until + pd.Timedelta(ns, unit="ns"),
        ),
        _command(
            frame,
            1,
            "target",
            side=leave,
            qty=4,
            kind=OrderType.LIMIT,
            price=px(112),
            reduce_only=True,
            oco_group_id="pair",
        ),
    )
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    profile = cls(
        tuple(t.value for t in openings),
        "OHLC",
        fill_capacity=CandleFillCapacityV1(((0.0,), (4.0,), (2.0,), (4.0,))),
    )
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=profile,
        input_mode="orders",
        profile="audit",
        backend=backend,
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=RATE,
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
    )
    if ns:
        with pytest.raises(ValueError, match="explicit opening or closing boundary"):
            ep.simulate(data=frame, symbols=["X"], order_commands=commands)
        return
    out = ep.simulate(data=frame, symbols=["X"], order_commands=commands)
    assert out.metadata["native_event_backend_resolved"] == backend
    expected = [(1, "entry", 4 * side, 100), (2, "stop", -2 * side, px(95))]
    if expiry == "later":
        expected.append((3, "stop", -2 * side, px(98)))
    _ledger(out, frame, expected)
    states = _commands(out)
    assert states.loc["target", "lifecycle_order_status"] == "CANCELED"
    expired = out.metadata["chronology_lifecycle_v1"].query(
        "order_id == 'stop' and event_name == 'expire'"
    )
    if expiry == "later":
        assert expired.empty
        assert states.loc["stop", "lifecycle_order_status"] == "FILLED"
    else:
        assert states.loc["stop", "lifecycle_order_status"] == "EXPIRED"
        assert expired["phase"].tolist() == ["CLOSE" if expiry == "close" else "OPEN"]
