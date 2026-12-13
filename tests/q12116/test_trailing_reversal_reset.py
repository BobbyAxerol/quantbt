"""An incoming trade cannot inherit the outgoing trade's trailing stop."""

import numpy as np
import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from quantbt.core.intrabar_reference import IntrabarLevelMode

from .test_resolution_chronology import COSTS, RUNTIMES, SYMBOL, reduced, tape


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("gap", (False, True))
@pytest.mark.parametrize("anchor", (101, 103, 107))
def test_reversal_next_bar_trail_belongs_to_incoming_position(
    runtime, path, side, gap, anchor
):
    # Outgoing stop 105. The reversal candle must trade through it freely.
    stop = anchor + 4
    last = stop + 3 if gap else anchor
    frame = reduced(
        tape(((100, 110), (110, 109, 110), (110, anchor), (last, stop + 4)), side), 60
    )
    mode = IntrabarLevelMode.PRICE_DISTANCE
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, -side, 0, 0],
        entry_size=[4, 0, 2, 0, 0],
        trailing_value=[np.nan, 5, np.nan, 4, np.nan],
        level_mode=mode,
    )
    result = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path,
        backend=runtime,
        level_mode=mode,
        tick_size=1.0,
        qty_step=1.0,
        maintenance_ratio=0.0,
        slippage_bps=0.0,
        **dict(COSTS, fee_rate=1 / 256),
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
    reverse = 100 + 10 * side
    exit_price = 100 + side * (max(last, stop) - 100)
    expected = [
        (side * 4, 100),
        (-side * 4, reverse),
        (-side * 2, reverse),
        (side * 2, exit_price),
    ]
    assert [(f.side * f.qty, f.price) for f in result.fills] == expected
    assert result.positions.iloc[:, 0].tolist() == [0, 4 * side, 4 * side, -2 * side, 0]
    fee = sum(abs(q) * p for q, p in expected) / 256
    assert result.fees.sum() == fee
    assert result.equity.iloc[-1] == 1000 - sum(q * p for q, p in expected) - fee
