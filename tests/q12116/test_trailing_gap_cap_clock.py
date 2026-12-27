"""A closed bar ratchets the stop. An opening gap gets the executable open."""

import numpy as np
import pytest

from tests.q12116.test_resolution_chronology import (
    COSTS,
    RUNTIMES,
    reduced,
    signal,
    tape,
)


def _check(result, side, bar, distance):
    price = 100 + side * distance
    assert [(f.qty * f.side, f.price) for f in result.fills] == [
        (2 * side, 100),
        (-2 * side, price),
    ]
    assert result.metadata["fills_report"]["reason"].tolist() == ["entry", "stop_loss"]
    assert result.positions.iloc[:, 0].tolist() == [0] + [2 * side] * (bar - 1) + [
        0
    ] * (len(result.positions) - bar)
    fee = 2 * (100 + price) / 256
    assert result.fees.sum() == fee
    assert result.equity.iloc[-1] == 1000 + 2 * distance - fee


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize(
    "opening,trough,exit_bar,exit_distance",
    [
        (105, 103, 2, 5),  # Through the trigger. A rebound to the TP is too late.
        (106, 103, 2, 6),  # Equal at the opening tick.
        (107, 106, 2, 6),  # One tick above it, then an exact touch.
        (107, 107, 3, 4),  # No touch. A looser update must not move the stop back.
    ],
)
def test_trailing_gap_clock(
    runtime, side, path, opening, trough, exit_bar, exit_distance
):
    # In long coordinates, the first minute closes at 110. Its low occurred
    # before the update, and its high must not become the close anchor.
    rebound = 121 if opening <= 106 else 114
    bars = ((100, 115, 99, 110), (opening, rebound, trough, 109), (104, 123, 103, 115))
    frame = reduced(tape(bars, side), 60)
    result = signal(
        frame,
        side,
        path,
        runtime,
        stop=np.nan,
        target=20,
        quantity=2,
        trail=[np.nan, 4.0, 10.0, np.nan],
        costs=dict(COSTS, fee_rate=1 / 256),
    )
    _check(result, side, exit_bar, exit_distance)
