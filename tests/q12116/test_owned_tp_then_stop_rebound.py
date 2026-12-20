"""A depleted bar may still trigger protection for the remainder after a TP."""

import pytest

from quantbt import OrderSide, TimeInForce
from quantbt.core.owned_protection import protection_ids
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_owned_amend_trigger_boundary import base
from tests.q12116.test_r3_b_chronology import FLAT, _market, _run, _command
from tests.q12116.test_triggered_replace_contention import RATE, _ledger


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("direction", [1, -1])
@pytest.mark.parametrize("clip", [1, 3])
@pytest.mark.parametrize("budget", [1, 3, 4])
@pytest.mark.parametrize("first", ["high", "low"])
def test_owned_remainder_latches_even_after_last_lot_of_capacity(
    backend, clock, direction, clip, budget, first
):
    frame = _market(
        FLAT, FLAT, candle(direction, 0, 12, -7, 0), candle(direction, 15), FLAT, FLAT
    )
    entry = base(frame, direction)
    tp, sl, _ = protection_ids(entry)
    # A separate alpha has an independent one-lot request at the rebound.
    peer = _command(
        frame,
        3,
        "contender",
        qty=1,
        side=OrderSide.BUY if direction > 0 else OrderSide.SELL,
        strategy_id="beta",
        group_id="grid",
        tif=TimeInForce.FOK,
    )
    favorable = (first == "high") == (direction > 0)
    path = "OHLC" if first == "high" else "OLHC"
    result = _run(
        frame,
        [entry, peer],
        clock,
        backend,
        path,
        capacity=(0, 5, clip, budget, 5, 0),
        fee=RATE,
    )
    rebound = 100 + 15 * direction
    forced = min(budget, 5 - clip)
    expected = [
        (1, "base", 5 * direction, 100),
        (
            2,
            tp if favorable else sl,
            -clip * direction,
            100 + direction * (10 if favorable else -5),
        ),
        (3, sl, -forced * direction, rebound),
    ]
    if budget > forced:
        expected.append((3, "contender", direction, rebound))
    if forced + clip < 5:
        expected.append((4, sl, -direction * (5 - clip - forced), 100))
    _ledger(result, frame, expected)
    legs = result.metadata["chronology_lifecycle_v1"]
    assert legs.loc[
        (legs.order_id == sl) & (legs.event_name == "trigger"), "bar"
    ].tolist() == [2]
    assert [r.metadata["strategy_id"] for r in result.fills] == [
        "beta" if oid == "contender" else "alpha" for _, oid, _, _ in expected
    ]
