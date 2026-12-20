"""Amending a triggered, partly executed stop across a session break."""

import pandas as pd
import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from quantbt.core.event import REJECT_UNKNOWN_ORDER
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run
from tests.q12116.test_triggered_replace_contention import RATE, _ledger


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("deadline_kind", ["later", "same", "break"])
@pytest.mark.parametrize("amend", [False, True])
def test_repriced_stop_cannot_trade_before_amendment(
    backend, version, side, path, deadline_kind, amend
):
    frame = _market(
        FLAT,
        FLAT,
        candle(side, -10, -2, -11, -6),
        candle(side, -5, -4, -7, -6),
        FLAT,
        FLAT,
    )
    frame.index = frame.index[:3].append(frame.index[3:] + pd.Timedelta(days=1))
    expire = deadline_kind != "later"
    if deadline_kind == "break":
        frame.index = frame.index[:4].append(frame.index[4:] + pd.Timedelta(hours=1))
    deadline = frame.index[4] - pd.Timedelta(hours=4) if expire else frame.index[5]
    enter, leave = (
        (OrderSide.BUY, OrderSide.SELL) if side > 0 else (OrderSide.SELL, OrderSide.BUY)
    )
    common = dict(
        side=leave,
        kind=OrderType.STOP_LIMIT,
        trigger_price=100 - 4 * side,
        reduce_only=True,
        tif=TimeInForce.GTD,
        expires_at=deadline,
    )
    orders = [
        _command(frame, 1, "entry", side=enter, qty=3),
        _command(frame, 1, "stop", qty=3, price=100 - 3 * side, **common),
    ]
    if amend:
        orders.append(
            _command(
                frame,
                3,
                "edit",
                action=OrderAction.AMEND,
                target_order_id="stop",
                qty=2,
                price=100 - 5 * side,
                **common,
            )
        )
    out = _run(
        frame, orders, version, backend, path, capacity=(0, 3, 1, 2, 2, 2), fee=RATE
    )
    # A rebound fills one lot at the original limit. The next open
    # reaches only the edited price and the bar closes behind it.
    expected = [(1, "entry", 3 * side, 100), (2, "stop", -side, 100 - 3 * side)]
    if amend and version == 4:
        expected.append((3, "stop", -2 * side, 100 - 5 * side))
    elif not expire:
        expected.append((4, "stop", -2 * side, 100))
    _ledger(out, frame, expected)
    if amend:
        # When close 3 equals open 4 the GTD retires before V5 ingress.
        dead = version == 5 and deadline_kind == "same"
        assert _commands(out).loc["edit", "reject_code"] == (
            REJECT_UNKNOWN_ORDER if dead else 0
        )
    journal = out.metadata["chronology_lifecycle_v1"]
    assert journal.loc[journal.event_name == "trigger", "bar"].tolist() == [2]
