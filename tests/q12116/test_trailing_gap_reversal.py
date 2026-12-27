"""A close-set trail must ignore the wick before the update, even after TP1."""

import numpy as np
import pytest

from .test_resolution_chronology import COSTS, reduced, signal, tape


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize(
    "runtime,multi",
    [("rust", True), ("reference", False), ("rust", False), ("numba", False)],
)
@pytest.mark.parametrize("jump", [11, 12, 13])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_prior_close_ratchet_after_first_target_or_retracement(
    side, runtime, multi, jump, path
):
    # The earlier low (98) would violate the stop (112) set by close 117.
    # A trail of 9 at the next close cannot loosen that stop. On the
    # third open either gap below, meet exactly or reach it by reversal.
    prices = tape(
        ((100, 98, 121, 117), (117, 119, 114, 115), (100 + jump, 121, 109, 119)), side
    )
    frame = reduced(prices, 60)
    out = signal(
        frame,
        side,
        path,
        runtime,
        stop=8,
        target=np.nan,
        trail=np.array([np.nan, 5, 9, np.nan]),
        quantity=4,
        costs=dict(COSTS, fee_rate=1 / 256),
        multi=multi,
    )
    exit_price = 100 + side * min(jump, 12)
    expected = [(100, 4)]
    if multi:
        expected.append((100 + side * 20, 1))
    expected.append((exit_price, 4 - int(multi)))
    assert [(f.price, f.qty) for f in out.fills] == expected
    assert out.fills[-1].timestamp == frame.index[3]
    assert out.metadata["fills_report"]["reason"].tolist()[-1] == "stop_loss"
    assert out.positions.iloc[:, 0].tolist() == [
        0,
        (4 - int(multi)) * side,
        (4 - int(multi)) * side,
        0,
    ]
    fees = sum(px * q for px, q in expected) / 256
    assert out.fees.sum() == fees
    assert (
        out.equity.iloc[-1]
        == 1000 + 20 * int(multi) + (4 - int(multi)) * min(jump, 12) - fees
    )
