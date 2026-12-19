"""Rejecting a FOK replacement must preserve an armed, possibly partial, stop."""

from itertools import permutations

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from quantbt.core.event import REJECT_UNKNOWN_ORDER
from quantbt.core.event_contracts import REJECT_FOK_INSUFFICIENT_QUANTITY
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run

RATE = 1 / 256
SLIP = 1 / 32


def _ledger(out, frame, fills):
    """Cash flow plus marked inventory, independent of the average-cost reducer."""
    actual = [(f.timestamp, f.order_id, f.signed_qty, f.price) for f in out.fills]
    assert actual == [(frame.index[i], oid, qty, px) for i, oid, qty, px in fills]
    cash, held = 1000, 0
    for bar, mark in enumerate(frame.close):
        fee = 0
        for i, _, qty, price in fills:
            if i == bar:
                held += qty
                fee += abs(qty) * price * RATE
                cash -= qty * price
        cash -= fee
        assert out.fees.iloc[bar] == fee
        assert out.positions.iloc[bar, 0] == held
        assert out.equity.iloc[bar] == cash + held * mark


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("partial", [0, 1])
@pytest.mark.parametrize("ioc_first", [False, True])
@pytest.mark.parametrize("extra", [-1, 0, 1])
def test_latched_stop_after_fok_contention(
    version, backend, side, partial, ioc_first, extra
):
    def px(value):
        return 100 + side * (value - 100)

    def flat(value):
        return (px(value),) * 4

    # A gap arms the stop at 91. The return through 98 may fill one lot.
    # Every subsequent price is above the long trigger (below for shorts).
    frame = _market(
        FLAT,
        FLAT,
        (px(91), max(px(99), px(90)), min(px(99), px(90)), px(96)),
        flat(96),
        flat(99),
        flat(105),
        flat(112),
    )
    enter, leave = (
        (OrderSide.BUY, OrderSide.SELL)
        if side == 1
        else (OrderSide.SELL, OrderSide.BUY)
    )
    exit_args = dict(side=leave, reduce_only=True, oco_group_id="exit")
    standing = (
        _command(frame, 1, "entry", qty=4, side=enter),
        _command(
            frame,
            1,
            "stop",
            qty=4,
            kind=OrderType.STOP_LIMIT,
            price=px(98),
            trigger_price=px(94),
            **exit_args,
        ),
        _command(
            frame, 1, "tp", qty=4, kind=OrderType.LIMIT, price=px(110), **exit_args
        ),
    )
    request = 3 - partial
    budget = request + extra
    ioc = _command(frame, 3, "ioc", side=leave, reduce_only=True, tif=TimeInForce.IOC)
    fok = _command(
        frame,
        3,
        "fok",
        qty=request,
        action=OrderAction.REPLACE,
        target_order_id="stop",
        tif=TimeInForce.FOK,
        **exit_args,
    )

    def run(*contenders):
        return _run(
            frame,
            standing + contenders,
            version,
            backend,
            fee=RATE,
            slippage_bps=10000 * SLIP,
            capacity=(0, 4, partial, budget, 1, 4, 4),
        )

    out = run(ioc, fok) if ioc_first else run(fok, ioc)
    accepted = budget - int(ioc_first) >= request
    fills = [(1, "entry", 4 * side, 100 * (1 + side * SLIP))]
    if partial:
        fills.append((2, "stop", -side, px(98)))
    sale = px(96) * (1 - side * SLIP)
    if ioc_first:
        fills.append((3, "ioc", -side, sale))
    if accepted:
        fills.append((3, "fok", -request * side, sale))
    if not ioc_first and (not accepted or budget > request):
        fills.append((3, "ioc", -side, sale))
    if not accepted:
        # Slippage cannot cross the old limit. The next bar improves the price.
        fills.extend(
            [
                (4, "stop", -side, px(98)),
                (5, "stop", -(request - 1) * side, px(105) * (1 - side * SLIP)),
            ]
        )
        _ledger(run(ioc), frame, fills)
    _ledger(out, frame, fills)
    journal = out.metadata["chronology_lifecycle_v1"]
    triggers = journal[journal.event_name == "trigger"]
    assert list(zip(triggers.bar, triggers.order_id)) == [(2, "stop")]
    audit = _commands(out)
    assert audit.loc["fok", "reject_code"] == (
        0 if accepted else REJECT_FOK_INSUFFICIENT_QUANTITY
    )
    assert audit.loc["fok", "fill_qty"] == (request if accepted else 0)
    assert audit.loc["tp", "fill_qty"] == 0
    assert not audit.working_qty.any()


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("priority", ["".join(p) for p in permutations("abc")])
@pytest.mark.parametrize("budget", [1, 2, 3, 4])
def test_two_successors_share_only_one_target(version, backend, priority, budget):
    # Only the unfilled three lots remain. At 96 the old stop is armed
    # but below its limit. A and B can each replace it, never both.
    frame = _market(FLAT, FLAT, (91, 99, 90, 96), (96,) * 4, (102,) * 4)
    sell = dict(side=OrderSide.SELL, reduce_only=True)
    orders = [
        _command(frame, 1, "entry", qty=4),
        _command(
            frame,
            1,
            "original",
            qty=4,
            kind=OrderType.STOP_LIMIT,
            trigger_price=94,
            price=98,
            **sell,
        ),
    ]
    sizes = {"a": 3, "b": 2, "c": 1}
    for oid in priority:
        policy = (
            dict(tif=TimeInForce.IOC)
            if oid == "c"
            else dict(
                tif=TimeInForce.FOK,
                action=OrderAction.REPLACE,
                target_order_id="original",
            )
        )
        orders.append(_command(frame, 3, oid, qty=sizes[oid], **policy, **sell))
    out = _run(frame, orders, version, backend, fee=RATE, capacity=(0, 4, 1, budget, 4))
    audit = _commands(out)
    expected = [(1, "entry", 4, 100), (2, "original", -1, 98)]
    live = True
    leaves = 3
    for oid in priority:
        qty = sizes[oid]
        if oid != "c":
            refusal = 0
            if not live:
                refusal = REJECT_UNKNOWN_ORDER
            elif qty > min(budget, leaves):
                refusal = REJECT_FOK_INSUFFICIENT_QUANTITY
            assert audit.loc[oid, "reject_code"] == refusal
            if refusal:
                assert audit.loc[oid, "fill_qty"] == 0
                continue
            live = False
        elif min(budget, leaves) == 0:
            continue
        expected.append((3, oid, -qty, 96))
        budget -= qty
        leaves -= qty
    if live:
        expected.append((4, "original", -leaves, 102))
    _ledger(out, frame, expected)
    assert not audit.working_qty.any()
