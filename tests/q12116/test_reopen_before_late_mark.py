"""An actual future mark must distinguish the reopened position from a corrected bill."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialOperation, FinancialPrice
from tests.q12116.test_funding_clock_and_identity import _tape, _replay
from tests.q12116.test_ag_funding_cutoff import _rows


@pytest.mark.parametrize("direction", [-1, 1])
@pytest.mark.parametrize("arrival", [22, 25])
@pytest.mark.parametrize("receive", [18, 26])
def test_reopened_position_moves_only_on_the_new_marks_availability(
    direction, arrival, receive
):
    times = (9, 11, 17, 19, 21, 22, 24, 25, 27)
    fills = (
        FinancialOperation(
            1, 1, "position_fill", (0, 0, 4), 2, 2, price="100", fees=((0, 1, 901),)
        ),
        FinancialOperation(
            2, 2, "position_fill", (0, 0, -4), 8, 8, price="102", fees=((0, 1, 902),)
        ),
        FinancialOperation(
            3, 3, "position_fill", (0, 0, 2 * direction), 20, 20, price="100"
        ),
    )
    fixed = (
        CarryEvent(
            101,
            "funding_entitlement",
            (0, 0, 4),
            5,
            5,
            501,
            0,
            reference="100",
            causes=(1,),
        ),
        CarryEvent(
            102, "funding_payment", (101,), 10, 10, 501, 1, rate="0.01", causes=(101,)
        ),
        CarryEvent(
            105,
            "funding_correction",
            (102,),
            18,
            18,
            501,
            2,
            rate="0.025",
            revision=1,
            received_at=receive,
            causes=(102,),
        ),
    )
    observed = []
    for price in (105, 200):
        # Both requests contain the future mark, including the observation
        # grid before publication. The marks must actually move final NAV.
        mark = CarryEvent(
            106,
            "mark",
            (0, 100),
            22,
            arrival,
            502,
            0,
            reference=str(price),
            revision=2,
            received_at=26,
        )
        data = replace(
            _tape(30),
            operations=fills,
            carry_bundle=CarryBundle((*fixed, mark)),
            marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100, revision=1),),
            observation_plan=FinancialObservationPlan(
                opening_at=0, grid_times=times, capture_events=True
            ),
        )
        result = _replay(data)
        b = result.observation_history.buffers
        nav = dict(zip(b["clocks"][:, 0], b["nav"], strict=True))
        # +8 gross, two fees, original bill -4 then -6 correction.
        expected = {9: 1006, 11: 1002, 17: 1002, 19: 996}
        expected.update(
            {
                t: 996 + (2 * direction * (price - 100) if t >= arrival else 0)
                for t in times
                if t >= 21
            }
        )
        assert {t: nav[t] for t in times} == expected
        assert result.nav == expected[27]
        assert [
            row["available"] for row in _rows(result, "account.terminal_balances")
        ] == [996]
        observed.append(
            [
                (int(t), float(n))
                for t, n in zip(b["clocks"][:, 0], b["nav"], strict=True)
                if t < arrival
            ]
        )
    assert observed[0] == observed[1]
