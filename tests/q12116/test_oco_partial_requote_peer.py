"""The remaining live leg owns a failed FOK replace, even with a namesake OCO."""

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from quantbt.core.event_contracts import REJECT_FOK_INSUFFICIENT_QUANTITY
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run
from tests.q12116.test_triggered_replace_contention import RATE, _ledger


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("route", ["orders", "strategy"])
@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("prior", [1, 2])
@pytest.mark.parametrize("peer_first", [True, False])
@pytest.mark.parametrize("difference", [-1, 0, 1])
def test_failed_requote_keeps_only_the_living_remainder(
    version, backend, route, sign, prior, peer_first, difference
):
    side = OrderSide.BUY if sign > 0 else OrderSide.SELL
    first, deeper, last = (100 - sign * n for n in (4, 6, 8))
    frame = _market(FLAT, FLAT, (first,) * 4, FLAT, (deeper,) * 4, (last,) * 4, FLAT)

    def linked(owner):
        return dict(
            side=side, kind=OrderType.LIMIT, oco_group_id="local", strategy_id=owner
        )

    initial = [
        _command(frame, 1, "a", qty=4, price=first, **linked("Alice")),
        _command(frame, 1, "dead", qty=4, price=last, **linked("Alice")),
        _command(frame, 1, "b", qty=2, price=deeper, **linked("Bob")),
        _command(frame, 1, "b2", qty=2, price=last, **linked("Bob")),
    ]
    remaining = 4 - prior
    replace = _command(
        frame,
        3,
        "try",
        qty=remaining,
        action=OrderAction.REPLACE,
        target_order_id="a",
        side=side,
        strategy_id="Alice",
        oco_group_id="local",
        tif=TimeInForce.FOK,
    )
    peer = _command(
        frame, 3, "ioc", side=side, strategy_id="Bob", qty=1, tif=TimeInForce.IOC
    )
    burst = [peer, replace] if peer_first else [replace, peer]
    budget = remaining + difference
    out = _run(
        frame,
        initial + burst,
        version,
        backend,
        route=route,
        capacity=(0, 0, prior, budget, 6, 6, 0),
        fee=RATE,
    )
    expected = [(2, "a", sign * prior, first)]
    accepted = budget - int(peer_first) >= remaining
    for order in burst:
        if order is peer and (peer_first or not accepted or budget > remaining):
            expected.append((3, "ioc", sign, 100))
        if order is replace and accepted:
            expected.append((3, "try", sign * remaining, 100))
    if not accepted:
        expected.append((4, "a", sign * remaining, deeper))
    expected.append((4, "b", sign * 2, deeper))
    _ledger(out, frame, expected)
    audit = _commands(out)
    assert audit.loc["try", "reject_code"] == (
        0 if accepted else REJECT_FOK_INSUFFICIENT_QUANTITY
    )
    assert not audit["working_qty"].any()
    assert [r.metadata["strategy_id"] for r in out.fills] == [
        "Alice" if oid in ("a", "try") else "Bob" for _, oid, _, _ in expected
    ]
