"""An exact terminal posting must not be lost subtracting rounded cumulative fields."""

import pytest
from tests.q12116.test_executed_position_outcomes import K, completed
from quantbt.core.executed_outcomes import produce_completed_outcomes


@pytest.mark.parametrize("lots", [3, 5, 7, 9, 10, 11, 13, 17, 23, 29, 31])
@pytest.mark.parametrize("direction", [1, -1])
def test_partial_realized_readback(lots, direction):
    q = direction * lots
    delta = -direction
    cumulative = [0.0, 16.0 + 1.0 / lots, 2.0 / lots, 1.0]
    cash = [999.0 + x for x in cumulative]
    positions = [q, q + delta, q + 2 * delta, 0]
    events = [
        (
            0,
            K.FILL_COMMITTED,
            0,
            q,
            1.0,
            0.0,
            q,
            1000.0,
            999.0,
            0.0,
            0.0,
            101.0 - direction / lots,
        )
    ]
    for i, price in enumerate(
        (101.0 + 16 * direction, 101.0 - 16 * direction, 101.0), 1
    ):
        events.append(
            (
                i,
                K.FILL_COMMITTED,
                0,
                positions[i] - positions[i - 1],
                0.0,
                positions[i - 1],
                positions[i],
                cash[i - 1],
                cash[i],
                cumulative[i - 1],
                cumulative[i],
                price,
            )
        )
    result = completed(
        events,
        positions=[[x] for x in positions],
        cash=cash,
        fees=[1.0, 0.0, 0.0, 0.0],
        realized=1.0,
    )
    (r,) = produce_completed_outcomes(result).ledger.records
    assert (r.gross_pnl, r.net_pnl) == (1.0, 0.0)
