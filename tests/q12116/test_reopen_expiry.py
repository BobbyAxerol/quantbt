"""Atomic protection when a halted market reopens around a GTD frontier."""

from dataclasses import replace

import pandas as pd
import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from .test_r3_b_chronology import _command, _market, _run, _commands


pytestmark = [
    pytest.mark.parametrize("version", [4, 5]),
    pytest.mark.parametrize("backend", ["python", "rust"]),
    pytest.mark.parametrize("side", [-1, 1]),
]


def interrupted(side, kind):
    df = _market(*[(100 + side * d,) * 4 for d in (0, 0, -10, -14, 20, 4)])
    df.index = df.index[:4].append(df.index[4:] + pd.Timedelta(days=1))
    enter, leave = (
        (OrderSide.BUY, OrderSide.SELL)
        if side == 1
        else (OrderSide.SELL, OrderSide.BUY)
    )
    entry = _command(df, 1, "entry", side=enter, qty=5)
    stop = _command(
        df,
        1,
        "stop",
        kind=kind,
        side=leave,
        qty=5,
        price=100 - side * 6 if kind == OrderType.STOP_LIMIT else None,
        trigger_price=100 - side * 4,
        reduce_only=True,
    )
    return df, entry, stop


def reconcile(out, side, exit_id, sold):
    first = min(sold, 3)
    rest = sold - first
    fills = [("entry", 5 * side, 100)]
    if first:
        fills.append((exit_id, -side * first, 100 + side * 20))
    if rest:
        fills.append((exit_id, -side * rest, 100 + side * 4))
    assert [(f.order_id, f.signed_qty, f.price) for f in out.fills] == fills
    assert out.positions.iloc[:, 0].tolist() == [
        0,
        5 * side,
        5 * side,
        5 * side,
        (5 - first) * side,
        (5 - sold) * side,
    ]
    fees = sum(abs(q) * px for _, q, px in fills) / 256
    assert out.fees.sum() == fees
    assert out.equity.iloc[-1] == 1000 + 20 * first + 4 * (5 - first) - fees


@pytest.mark.parametrize("expiry", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("kind", [OrderType.STOP_MARKET, OrderType.STOP_LIMIT])
@pytest.mark.parametrize("route", ["orders", "strategy"])
def test_replacement_cannot_destroy_armed_exit_after_its_own_deadline(
    version, backend, side, expiry, kind, route
):
    df, entry, stop = interrupted(side, kind)
    new = _command(
        df,
        3,
        "new",
        action=OrderAction.REPLACE,
        target_order_id="stop",
        qty=5,
        side=stop.side,
        kind=OrderType.LIMIT,
        price=100 - side * 12,
        reduce_only=True,
        tif=TimeInForce.GTD,
        expires_at=df.index[expiry],
    )
    out = _run(
        df,
        [entry, stop, new],
        version,
        backend,
        route=route,
        capacity=(0, 5, 0, 0, 3, 5),
        fee=1 / 256,
    )
    audit = _commands(out)
    late = expiry <= (2 if version == 4 else 3)
    if late:
        reconcile(out, side, "stop", 5)
        assert audit.loc["stop", "lifecycle_order_status"] == "FILLED"
        assert audit.loc["new", "command_outcome"] == "REJECTED"
        assert audit.loc["new", "reject_reason"] == "REPLACEMENT_EXPIRED_AT_INGRESS"
        ev = out.metadata["order_events"]
        rejected = ev[ev.event_name == "reject"]
        assert list(rejected.target_order_id) == ["stop"]
        assert list(rejected.reject_reason) == ["REPLACEMENT_EXPIRED_AT_INGRESS"]
    else:
        reconcile(out, side, "new", {3: 0, 4: 3, 5: 5}[expiry])
        assert audit.loc["stop", "lifecycle_order_status"] == "CANCELED"
        assert audit.loc["new", "command_outcome"] == "ACCEPTED"


@pytest.mark.parametrize("delta", [-24, -1, 0, 4, 8])
@pytest.mark.parametrize("kind", [OrderType.STOP_MARKET, OrderType.STOP_LIMIT])
def test_deadline_during_discontinuity_or_after_partial_reopening(
    version, backend, side, delta, kind
):
    df, entry, stop = interrupted(side, kind)
    opening = df.index[4] - pd.Timedelta(hours=4)
    stop = replace(
        stop, tif=TimeInForce.GTD, expires_at=opening + pd.Timedelta(hours=delta)
    )

    def run():
        return _run(
            df,
            [entry, stop],
            version,
            backend,
            capacity=(0, 5, 0, 0, 3, 5),
            fee=1 / 256,
        )

    if delta == -1:
        with pytest.raises(ValueError, match="explicit opening or closing boundary"):
            run()
        return
    out = run()
    sold = {-24: 0, 0: 0, 4: 3, 8: 5}[delta]
    reconcile(out, side, "stop", sold)
    state = _commands(out).loc["stop"]
    assert state.lifecycle_order_status == ("FILLED" if sold == 5 else "EXPIRED")
    assert (state.fill_qty, state.cancelled_qty, state.working_qty) == (
        sold,
        5 - sold,
        0,
    )
