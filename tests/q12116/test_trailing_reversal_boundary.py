"""At the outgoing stop boundary, a flat reopening and a reversal differ."""

import numpy as np
import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from quantbt.core.intrabar_reference import IntrabarLevelMode

from .test_resolution_chronology import COSTS, RUNTIMES, SYMBOL, reduced, tape


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("gap", [False, True])
@pytest.mark.parametrize("prior", [111, 112, 113, 114])
def test_stop_one_tick_before_reversal(runtime, path, side, gap, prior):
    # On the long path only the 114 high lets the old trail touch 109.
    # Afterwards open at 110, move to 103 and test a new 4-tick trail.
    last = 109 if gap else 103
    bars = ((100, prior), (prior, 109, 110), (110, 103), (last, 111))
    frame = reduced(tape(bars, side), 60)
    mode = IntrabarLevelMode.PRICE_DISTANCE
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, -side, 0, 0],
        entry_size=[3, 0, 1, 0, 0],
        trailing_value=[np.nan, 5, np.nan, 4, np.nan],
        level_mode=mode,
    )
    out = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path,
        backend=runtime,
        level_mode=mode,
        tick_size=1.0,
        qty_step=1.0,
        maintenance_ratio=0.0,
        slippage_bps=0.0,
        **dict(COSTS, fee_rate=1 / 256),
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
    early = prior == 114
    before = 100 + side * (9 if early else 10)
    after = 100 + side * (9 if gap else 7)
    expected = [
        (3 * side, 100),
        (-3 * side, before),
        (-side, 100 + side * 10),
        (side, after),
    ]
    assert [(f.side * f.qty, f.price) for f in out.fills] == expected
    assert out.positions.iloc[:, 0].tolist() == [
        0, 3 * side, 0 if early else 3 * side, -side, 0
    ]
    fees = sum(abs(q) * p for q, p in expected) / 256
    assert out.fees.sum() == fees
    assert out.equity.iloc[-1] == 1000 - sum(q * p for q, p in expected) - fees
