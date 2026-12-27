"""Two limit prices, one bar budget. The first eligible cursor wins."""

import pytest

from quantbt import OrderAction, OrderCommand, OrderSide, OrderType, TimeInForce
from quantbt.core.event import ORDER_STATUS_CANCELED
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run
from tests.q12116.test_triggered_replace_contention import RATE, _ledger

pytestmark = [
    pytest.mark.parametrize("version", [4, 5]),
    pytest.mark.parametrize("backend", ["python", "rust"]),
    pytest.mark.parametrize("side", [1, -1]),
]


def _bar(side, o, low):
    prices = [100 + side * (x - 100) for x in (o, 107, low, 99)]
    return prices[0], max(prices), min(prices), prices[-1]


def _rest(frame, side, i, level):
    return _command(
        frame,
        1,
        i,
        side=OrderSide.BUY if side > 0 else OrderSide.SELL,
        qty=3,
        kind=OrderType.LIMIT,
        price=100 + side * (level - 100),
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("gap", [False, True], ids=["c01-sweep", "c02-gap"])
def test_first_eligible_price_vs_same_open(version, backend, side, reverse, path, gap):
    frame = _market(FLAT, FLAT, _bar(side, 91 if gap else 100, 89), FLAT)
    commands = (_rest(frame, side, "far", 93), _rest(frame, side, "near", 97))
    if reverse:
        commands = commands[::-1]
    out = _run(frame, commands, version, backend, path, capacity=(0, 6, 4, 6), fee=RATE)
    # The far order cannot jump ahead of an earlier crossing on the sweep.
    # At the gap both are marketable from the start, and both improve.
    ids = ["far", "near"] if gap and not reverse else ["near", "far"]
    prices = [91, 91] if gap else [97, 93]
    rows = [
        (2, i, side * n, 100 + side * (p - 100))
        for i, n, p in zip(ids, (3, 1), prices, strict=True)
    ]
    _ledger(out, frame, rows)
    assert list(_commands(out).loc[ids, "working_qty"]) == [0, 2]
    with pytest.raises(AssertionError):
        _ledger(out, frame, [(*rows[0][:3], rows[0][3] + side), rows[1]])


@pytest.mark.parametrize("budget", [3, 4, 5, 6, 7, 8])
def test_c03_immediate_then_fok_leave_wick_budget(version, backend, side, budget):
    frame = _market(FLAT, FLAT, _bar(side, 100, 94), FLAT)
    direction = OrderSide.BUY if side > 0 else OrderSide.SELL
    commands = (
        _rest(frame, side, "rest", 97),
        _command(frame, 2, "first", side=direction, qty=2, tif=TimeInForce.IOC),
        _command(frame, 2, "block", side=direction, qty=3, tif=TimeInForce.FOK),
    )
    out = _run(frame, commands, version, backend, fee=RATE, capacity=(0, 3, budget, 3))
    # V5 ingresses both new requests at Close. The resting order
    # already had the whole wick. V4 has the opposite time ordering.
    rest = [(2, "rest", 3 * side, 100 - 3 * side)] if version == 5 else []
    remaining = budget - 3 if rest else budget
    expected = list(rest)
    if remaining:
        expected.append(
            (2, "first", min(2, remaining) * side, 100 if version == 4 else 100 - side)
        )
    complete = remaining >= 5
    if complete:
        expected.append((2, "block", 3 * side, 100 if version == 4 else 100 - side))
    left = remaining - (5 if complete else 2)
    if version == 4 and left:
        expected.append((2, "rest", min(3, left) * side, 100 - 3 * side))
    _ledger(out, frame, expected)
    # Ordinary FOK expires unfilled. Only a rejected replacement
    # uses the precommit rejection code.
    row = _commands(out).loc["block"]
    assert (row.reject_code, row.working_qty, row.fill_qty) == (
        0,
        0,
        3 if complete else 0,
    )
    if not complete:
        assert row.status == ORDER_STATUS_CANCELED
    with pytest.raises(AssertionError):
        _ledger(out, frame, expected[1:])


@pytest.mark.parametrize("cancel", [False, True])
@pytest.mark.parametrize("low", [90, 65])
def test_c04_cancel_senior_before_gap(version, backend, side, cancel, low):
    frame = _market(FLAT, FLAT, _bar(side, 91, low), FLAT)
    commands = [_rest(frame, side, "old", 93), _rest(frame, side, "next", 97)]
    if cancel:
        commands.append(
            OrderCommand(
                timestamp=frame.index[2],
                order_id="pull",
                action=OrderAction.CANCEL,
                target_order_id="old",
            )
        )
    out = _run(frame, commands, version, backend, fee=RATE, capacity=(0, 6, 2, 0))

    def ledger(owner):
        _ledger(out, frame, [(2, owner, side * 2, 100 - 9 * side)])

    pulled = cancel and version == 4
    ledger("next" if pulled else "old")
    with pytest.raises(AssertionError):
        ledger("old" if pulled else "next")
