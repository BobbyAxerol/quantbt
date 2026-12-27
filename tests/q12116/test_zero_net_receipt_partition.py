"""Net zero does not distinguish two open hedge legs from a realized exit."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from .test_hedge_financial_ledger import replay, request
from .test_hedge_order_lifecycle import (
    SHORT_ENTRY,
    _cash,
    _risk,
    hedge_case,
    hedge_positions,
)
from .test_hedge_position_observers import _receive


def _both(horizon, delay, mark):
    req = hedge_case(horizon=horizon, feedback=delay, mark=float(mark))
    book = req.financial.order_bundle
    cmds = tuple(
        replace(row, command=replace(row.command, demand_count=10))
        if row.command.order_id == SHORT_ENTRY
        else row
        for row in book.scheduled_commands
    )
    opportunities = tuple(
        replace(row, lots=10) if row.side == -1 else row for row in book.opportunities
    )
    updated = replace(book, scheduled_commands=cmds, opportunities=opportunities)
    return replace(req, financial=replace(req.financial, order_bundle=updated))


def _check_open(result, mark):
    # Two fees of 100 cents. A move in mark shifts PnL from one leg to the other.
    assert _cash(result) == (99800, 0)
    assert hedge_positions(result) == {"long": (10, 100, 0), "short": (-10, 110, 0)}
    assert result.nav == 1098
    gross = 20 * mark
    assert _risk(result) == pytest.approx((1098, gross, gross / 20, gross / 100))
    point = result.portfolio_risk_snapshot(account=0, required_profile="gross").actual
    assert point.position_lots == ((0, 0),)
    assert [
        (x.instrument, x.position_side, x.lots) for x in point.position_side_lots
    ] == [(0, "long", 10), (0, "short", -10)]
    assert (point.initial_margin, point.maintenance_margin) == pytest.approx(
        (gross / 20, gross / 100)
    )


@pytest.mark.parametrize("delay", [2, 4])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("mark", [99, 105, 111])
def test_last_receipt_in_exactly_one_checkpoint_partition(delay, offset, mark):
    boundary = 10 + delay
    cut = boundary + offset
    root = _both(cut, delay, mark)
    full = _both(40, delay, mark)
    timeline = [
        (1 + delay, (0, 0, 0), 0),
        (5 + delay, (10, 0, 0), 10),
        (7 + delay, (10, 0, 0), 10),
        (boundary, (10, -10, 0), 0),
    ]
    schema = "audit.receipt.partition.v1"
    with NativeFinancialStreamSessionV2(root) as owner:
        prefix = _receive(owner)
        assert prefix == [row for row in timeline if row[0] <= cut]
        assert owner.result().native.position_lots.tolist() == [10, -10]
        packet = owner.checkpoint(caller_schema=schema, caller_state=b"open")
        owner.append(full, expected_generation=0)
        warm = _receive(owner)
        _check_open(owner.result(finalize=True), mark)
    restored, state = NativeFinancialStreamSessionV2.restore(
        root, packet, caller_schema=schema, expected_sha256=sha256(packet).hexdigest()
    )
    assert state == b"open"
    with restored:
        restored.append(full, expected_generation=0)
        cold = _receive(restored)
        _check_open(restored.result(finalize=True), mark)
    # In particular, a checkpoint at the final receipt must replay no suffix.
    assert cold == warm == [row for row in timeline if row[0] > cut]
    with NativeFinancialStreamSessionV2(full) as fresh:
        assert _receive(fresh) == prefix + cold == timeline
        _check_open(fresh.result(finalize=True), mark)


def test_flat_one_way_matches_hedge_nav_but_has_no_margin():
    raw = request(hedge=False)
    first, last = raw.operations
    close = replace(last, payload=(0, 0, -10))
    result = replay(replace(raw, operations=(first, close)))
    assert _cash(result) == (109800, 0)
    assert result.nav == 1098
    assert _risk(result) == (1098, 0, 0, 0)
    point = result.portfolio_risk_snapshot(account=0, required_profile="gross").actual
    assert not any(lots for _, lots in point.position_lots)
    assert point.initial_margin == point.maintenance_margin == 0
