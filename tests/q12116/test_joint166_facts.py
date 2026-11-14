"""Retained-reference and source-clock preparation; no native/account execution."""
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from examples._q121_carry_inputs import CarryFacts
from tools.q121_runtime.apf166_fx_binding import QualifiedReference, MAX_AGE
from tools.q121_runtime.joint166_facts import JointFacts, fx_inputs, initial_ta_mark

HOUR, MS = 3_600_000_000_000, 1_000_000
ROOT = Path(__file__).resolve().parents[2]
FX = ROOT/".maturin/q121-16-6/attempt-001/packet-b-fx-f1-01/reference-pack.json"


def test_retained_fx_inputs_keep_direction_source_age_and_exact_availability():
    opening, closing = 1641168000000000000, 1641772800000000000
    raw = FX.read_bytes()
    reference = QualifiedReference(raw)
    case, initial, events = fx_inputs(raw, name="Pnew10", opening_at_ns=opening, closing_at_ns=closing)
    point = reference.at(economic_at_ns=opening, received_at_ns=opening)
    assert case.quote.usd_per_usdt == point.source_text
    assert initial == point.native_risk_price() and initial.available_at < opening
    assert initial.value != 1.0 and initial.value == float(point.usdt_per_usd)
    expected = tuple(p for p in reference.points if opening < p.available_at_ns <= closing)
    assert len(events) == len(expected) == 168
    for number, (event, source) in enumerate(zip(events, expected, strict=True), 1):
        assert event.kind == "fx" and event.payload == (2, MAX_AGE)
        assert event.source_sequence == number and event.event_id == 700_000_000+number
        assert event.economic_at == source.economic_at_ns
        assert event.available_at == event.received_at == source.available_at_ns
        assert event.available_at == event.economic_at+MS
        assert float(event.reference) == source.native_risk_price().value
        assert event.rate == "0" and not event.fees
    assert events[0].available_at == opening+MS
    assert events[-1].available_at == closing-HOUR+MS


def test_cash_and_ta_pilot_have_matched_reserve_quote_not_a_hidden_peg():
    raw, opening, closing = FX.read_bytes(), 1641168000000000000, 1641772800000000000
    cash = fx_inputs(raw, name="Pcash10", opening_at_ns=opening, closing_at_ns=closing)
    new = fx_inputs(raw, name="Pnew10", opening_at_ns=opening, closing_at_ns=closing)
    assert cash[0].quote == new[0].quote and cash[0].reserve_input_count == new[0].reserve_input_count
    assert cash[1:] == new[1:]
    reference = QualifiedReference(raw)
    assert type(reference.points) is tuple
    with pytest.raises(FrozenInstanceError):
        reference.points[0].available_at_ns = opening


def test_opening_mark_uses_last_available_prior_close_not_opening_close():
    rows = ((-3*HOUR, "90.00", "92.00", "89.00", "91.00"),
            (-2*HOUR, "91.00", "101.00", "90.00", "100.00"),
            (-HOUR, "100.00", "201.00", "99.00", "200.00"),
            (0, "200.00", "301.00", "199.00", "300.00"))
    mark = initial_ta_mark(rows, 0)
    assert mark.value == 100. and mark.economic_at == -HOUR and mark.available_at == -HOUR+MS
    assert mark.maximum_age_ns == 8*HOUR


@pytest.mark.parametrize("rows", [(), ((0, "100", "101", "99", "100"),),
    ((-10*HOUR, "100", "101", "99", "100"),)])
def test_missing_future_or_stale_initial_mark_is_not_refreshed(rows):
    with pytest.raises(ValueError, match="pre-opening TA mark"):
        initial_ta_mark(rows, 0)


def test_signal_frame_is_fresh_and_does_not_mutate_original_decimal_facts():
    carry = CarryFacts(((0, "100.00", "101.00"),), ((0, "100.00", "101.00"),),
                       ((0, "0.0001"),), "a"*64)
    original = ((0, "100.00", "102.00", "99.00", "101.00"),)
    facts = JointFacts(carry, original, b"fx fixture", b"schedule fixture", "b"*64, "c"*64)
    first, second = facts.frame(), facts.frame()
    assert first.index[0].value == HOUR
    first.loc[:, "close"] = 999.
    assert second.close.iloc[0] == 101.
    assert facts.ohlc_rows == original and carry.perpetual[0][2] == "101.00"
