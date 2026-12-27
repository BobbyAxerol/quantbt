"""AG192. Amending an armed order must not require a second trigger."""

import pytest

from quantbt import OrderAction, OrderCommand, OrderSide, OrderType
from quantbt.core.event import REJECT_INVALID_AMEND
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run
from tests.q12116.test_triggered_replace_contention import RATE, _ledger


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("amended", [0.5, 1, 3])
@pytest.mark.parametrize("peer_first", [False, True])
def test_armed_limit_at_a_shared_touch(version, backend, side, amended, peer_first):
    def price(x):
        return 100 + side * (x - 100)

    # Both orders wait at 95. A gap to 112 arms the stop at 110.
    # The amendment happens on a flat bar, with no subsequent price near 110.
    frame = _market(FLAT, FLAT, (price(112),) * 4, FLAT, (price(94),) * 4, FLAT)
    direction = OrderSide.BUY if side > 0 else OrderSide.SELL
    common = dict(qty=2, side=direction, price=price(95))
    stop = _command(
        frame, 1, "armed", kind=OrderType.STOP_LIMIT, trigger_price=price(110), **common
    )
    peer = _command(frame, 1, "peer", kind=OrderType.LIMIT, **common)
    edit = OrderCommand(
        timestamp=frame.index[3],
        order_id="edit",
        action=OrderAction.AMEND,
        target_order_id="armed",
        qty=amended,
    )
    tape = (peer, stop, edit) if peer_first else (stop, peer, edit)
    out = _run(frame, tape, version, backend, capacity=(0, 4, 4, 4, 3, 4), fee=RATE)
    audit = _commands(out)
    assert audit.loc["edit", "reject_code"] == (
        REJECT_INVALID_AMEND if amended < 1 else 0
    )
    journal = out.metadata["chronology_lifecycle_v1"]
    assert journal.loc[journal.event_name == "trigger", "bar"].tolist() == [2]
    # A chronological candle keeps tape priority. It has no venue queue.
    demand = 2 if amended < 1 else int(amended)
    armed = min(demand, 1 if peer_first else 3)
    other = min(2, 3 - armed)
    expected = [(4, "armed", side * armed, price(94))]
    if other:
        expected.append((4, "peer", side * other, price(94)))
    if peer_first:
        expected.reverse()
    _ledger(out, frame, expected)
    assert audit.loc["armed", "working_qty"] == demand - armed
    assert audit.loc["peer", "working_qty"] == 2 - other
    with pytest.raises(AssertionError):
        _ledger(out, frame, [row for row in expected if row[1] != "armed"])
