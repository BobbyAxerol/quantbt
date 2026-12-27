"""A policy change belongs to one book. Activated market exits must survive it."""

import pytest

from quantbt import OrderAction, OrderCommand, OrderSide
from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids

from .test_gap_stop_competition import candle
from .test_r3_b_chronology import FLAT, _command, _endpoint, _market, _run


def base(frame, side):
    return _command(
        frame,
        1,
        "base",
        qty=5,
        side=OrderSide.BUY if side > 0 else OrderSide.SELL,
        strategy_id="alpha",
        group_id="grid",
        owned_protection=OwnedProtectionV2(0.10, 0.05),
    )


def amend(frame, entry, leg, *, symbol="X", owner="alpha", stop=None, bar=3):
    return OrderCommand(
        timestamp=frame.index[bar],
        action=OrderAction.AMEND,
        symbol=symbol,
        target_order_id=protection_ids(entry)[leg],
        strategy_id=owner,
        group_id="grid",
        owned_protection=OwnedProtectionV2(0.04, stop),
    )


def check(out, side, expected, *, rejected):
    assert [(f.order_id, f.signed_qty, f.price) for f in out.fills] == expected
    assert all(f.metadata["strategy_id"] == "alpha" for f in out.fills)
    assert out.positions.iloc[-1].sum() == sum(q for _, q, _ in expected)
    fees = sum(abs(q) * px for _, q, px in expected) / 256
    assert out.fees.sum() == fees
    assert (
        out.equity.iloc[-1]
        == 1000 + sum((100 - px) * q for _, q, px in expected) - fees
    )
    assert out.metadata["chronology_lifecycle_v1"]["event_name"].tolist().count(
        "reject"
    ) == int(rejected)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("leg", [0, 1])
@pytest.mark.parametrize(
    "symbol,owner", [("X", "alpha"), ("Y", "alpha"), ("X", "beta")]
)
def test_wrong_book_must_not_reprice_protection(
    backend, version, side, leg, symbol, owner
):
    frame = _market(FLAT, FLAT, FLAT, FLAT, candle(side, 0, 4, 0), FLAT)
    entry = base(frame, side)
    cmd = amend(frame, entry, leg, symbol=symbol, owner=owner, stop=0.09)
    ep = _endpoint(frame, version, backend, fee=1 / 256)
    out = ep.simulate(
        data={"X": frame, "Y": frame}, symbols=["X", "Y"], order_commands=[entry, cmd]
    )
    expected = [("base", 5 * side, 100)]
    valid = (symbol, owner) == ("X", "alpha")
    if valid:
        expected.append((protection_ids(entry)[0], -5 * side, 100 + side * 4))
    check(out, side, expected, rejected=not valid)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("leg", [0, 1])
@pytest.mark.parametrize("depth", [0, 2, 4])
@pytest.mark.parametrize("distance", [4, 5, 6])
def test_disabling_stop_cannot_withdraw_an_already_triggered_exit(
    backend, version, side, leg, depth, distance
):
    frame = _market(
        FLAT, FLAT, candle(side, -distance), FLAT, FLAT, candle(side, 0, 4, 0)
    )
    entry = base(frame, side)
    tp, sl, _ = protection_ids(entry)
    out = _run(
        frame,
        [entry, amend(frame, entry, leg)],
        version,
        backend,
        capacity=(0, 5, depth, 0, 5, 5),
        fee=1 / 256,
    )
    expected = [("base", 5 * side, 100)]
    if distance >= 5:
        if depth:
            expected.append((sl, -depth * side, 100 - distance * side))
        expected.append((sl, -(5 - depth) * side, 100))
    else:
        expected.append((tp, -5 * side, 100 + side * 4))
    check(out, side, expected, rejected=distance >= 5)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("leg", [0, 1])
@pytest.mark.parametrize("depth", [0, 2])
def test_armed_market_exit_and_peer_policy_change_are_independent(
    backend, version, side, leg, depth
):
    frame = _market(FLAT, FLAT, candle(side, -6), FLAT, FLAT, candle(side, 0, 4, 0))
    first = base(frame, side)
    peer = _command(
        frame,
        1,
        "peer",
        qty=3,
        side=first.side,
        strategy_id="beta",
        group_id="grid",
        owned_protection=OwnedProtectionV2(0.1, 0.08),
    )
    # Widening the trigger cannot convert an existing exit back into a stop.
    widen = amend(frame, first, leg, stop=0.20)
    disable = amend(frame, peer, leg, owner="beta")
    result = _run(
        frame,
        [first, peer, widen, disable],
        version,
        backend,
        capacity=(0, 8, depth, 0, 5, 3),
        fee=1 / 256,
    )
    stop = protection_ids(first)[1]
    expected = [("base", side * 5, 100), ("peer", side * 3, 100)]
    if depth:
        expected.append((stop, -depth * side, 100 - 6 * side))
    expected.extend(
        [
            (stop, -(5 - depth) * side, 100),
            (protection_ids(peer)[0], -3 * side, 100 + 4 * side),
        ]
    )
    assert [(f.order_id, f.signed_qty, f.price) for f in result.fills] == expected
    assert (
        "reject"
        not in result.metadata["chronology_lifecycle_v1"]["event_name"].tolist()
    )
    assert result.positions.iloc[-1, 0] == 0
    assert (
        result.equity.iloc[-1]
        == 1012 - 6 * depth - sum(abs(q) * p for _, q, p in expected) / 256
    )
