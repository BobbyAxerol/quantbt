"""Source-only composition over retained anchors/FX and authored prices."""
from pathlib import Path

import pandas as pd
import pytest

from examples._q121_carry_inputs import CarryFacts
from tools.q121_runtime.joint166_facts import JointFacts
from tools.q121_runtime.joint166_inputs import make_case

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/".maturin/q121-16-6/attempt-001"
DAY, HOUR = 86_400_000_000_000, 3_600_000_000_000
OPENING, CLOSING = 1641168000000000000, 1641772800000000000


@pytest.fixture(scope="module")
def facts():
    start, stop = OPENING-30*DAY, CLOSING+DAY
    rows = tuple((at, "100.00", "100.00") for at in range(start, stop, HOUR))
    funding = tuple((at, "0.0001") for at in range(start, stop, 8*HOUR))
    carry = CarryFacts(rows, rows, funding, "a"*64)
    ohlc = tuple((at, "100.00", "101.00", "99.00", "100.00") for at in range(start, stop, HOUR))
    return JointFacts(carry, ohlc, (BASE/"packet-b-fx-f1-01/reference-pack.json").read_bytes(),
        (BASE/"packet-b-native-schedules-02/schedules.json").read_bytes(), "b"*64, "c"*64)


def generate(frame, params, index):
    return pd.DataFrame(dict(entry_signal=1., entry_size=1., stop_value=.03,
        take_profit_value=.06, exit_long=False, exit_short=False), index=index)


@pytest.mark.parametrize("name", ("P0", "Pcash5", "Pnew5", "Pcash10", "Pnew10"))
def test_full_composition_validates_without_an_account_and_owns_fresh_policy(facts, name):
    inputs = make_case(facts, name, opening_at_ns=OPENING, closing_at_ns=CLOSING, generate=generate)
    inputs.request.validate_components()
    request = inputs.request.financial
    assert request.accounts == (0,) and request.reporting_currency == 0
    assert request.opening_balances == ((0, 0, (20_000*10**8, 0, 0, 0, 0, 0, 0)),)
    assert request.observation_plan.capture_events is True
    assert request.order_bundle.initial_risk.frame.risk_currency == 0
    assert request.as_of == CLOSING
    assert inputs.schedules.period.opening_at_ns == OPENING
    assert inputs.source_counts.maximum_orders == 4096
    left, right = inputs.strategy(), inputs.strategy()
    assert left is not right and left.policies[0][1] is not right.policies[0][1]
    assert left.policies[0][0].budget_count == inputs.case.entry_caps["carry_usdt"]*10**8
    if name.startswith("Pnew"):
        assert inputs.tape.opening_bars == 167 and inputs.tape.completed_ranges == 166
        assert request.carry_bundle.events[-len(inputs.tape.events):] == inputs.tape.events
    else:
        assert inputs.tape is None


def test_matched_cash_new_conversion_and_only_explicit_ta_difference(facts):
    from dataclasses import replace
    from tools.q121_runtime.apf166_funding import funding_events
    cash = make_case(facts, "Pcash10", opening_at_ns=OPENING, closing_at_ns=CLOSING, generate=generate)
    new = make_case(facts, "Pnew10", opening_at_ns=OPENING, closing_at_ns=CLOSING, generate=generate)
    left, right = funding_events(cash.case), funding_events(new.case)
    assert len(left) == len(right) == 3
    assert left[0].event_id == 900_000_048 and right[0].event_id == 900_000_064
    for events in (left, right):
        assert tuple(e.event_id for e in events) == tuple(range(events[0].event_id, events[0].event_id+3))
        assert events[1].payload[0] == events[2].payload[0] == events[0].event_id
    normalized = tuple(replace(event, event_id=left[i].event_id,
        payload=event.payload if i == 0 else (left[0].event_id, *event.payload[1:]))
        for i,event in enumerate(right))
    assert left == normalized
    assert cash.schedules.carry_policies == new.schedules.carry_policies
    assert cash.request.financial.order_bundle.opportunities == new.request.financial.order_bundle.opportunities
    assert cash.case.entry_caps["carry_usdt"] == new.case.entry_caps["carry_usdt"] == 1800
    assert new.case.entry_caps["ta_usd"] == 200


def test_generator_is_not_called_for_cash_or_base_arms(facts):
    def forbidden(*args):
        raise AssertionError("cash/base must not generate TA intents")
    for name in ("P0", "Pcash5", "Pcash10"):
        assert make_case(facts, name, opening_at_ns=OPENING, closing_at_ns=CLOSING,
                         generate=forbidden).tape is None
