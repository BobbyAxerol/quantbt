"""A skipped or weaker close update must leave an existing stop executable."""

import numpy as np
import pytest

from .test_resolution_chronology import COSTS, RUNTIMES, reduced, signal, tape


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("gap", [False, True])
@pytest.mark.parametrize("update", [np.nan, 0.0, -1.0, 14.0, 4.0])
def test_prior_stop_survives_invalid_or_looser_trail(runtime, side, path, gap, update):
    # On the first minute the order is already protected five ticks away.
    # Its favorable wick reaches 110 but the close is only 106. The next
    # minute crosses BOTH stop candidates, or opens beyond both.
    opens = 92 if gap else 106
    frame = reduced(tape(((100, 110, 106), (opens, 90, 94)), side), 60)
    result = signal(
        frame,
        side,
        path,
        runtime,
        stop=5.0,
        target=20.0,
        trail=[np.nan, update, np.nan],
        quantity=4.0,
        costs=dict(COSTS, fee_rate=1 / 256),
    )
    # 106 - 14 would loosen the stop to 92. Only the 4-tick update
    # tightens the old 95 level. The other side mirrors around 100.
    move = -8 if gap else (2 if update == 4 else -5)
    exit_price = 100 + side * move
    assert [(f.timestamp, f.side * f.qty, f.price) for f in result.fills] == [
        (frame.index[1], 4 * side, 100),
        (frame.index[2], -4 * side, exit_price),
    ]
    fees = 4 * (100 + exit_price) / 256
    assert result.positions.iloc[:, 0].tolist() == [0, 4 * side, 0]
    assert result.fees.sum() == fees
    assert result.equity.iloc[-1] == 1000 + 4 * move - fees
