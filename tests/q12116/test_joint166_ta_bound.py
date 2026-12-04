"""Finite-prefix SELL witness; typed authored inputs and no financial call."""
from dataclasses import asdict, replace
from types import SimpleNamespace as NS

import pytest

from quantbt.core.financial_replay import FinancialPrice
from tools.q121_runtime.joint166_inputs import JointInputs
from tools.q121_runtime.joint166_request import build_joint_request
from tools.q121_runtime.joint166_ta_bound import with_price_witness
from .test_joint166_request import _carry, _inputs


def fixture(name="Pnew5", *, price=100., available=0, age=10**15):
    case, values = _inputs(name)
    values["initial_ta_mark"] = FinancialPrice(price, 0, available, revision=121166, maximum_age_ns=age)
    request = build_joint_request(_carry(), case, **values)
    tape = NS(events=values["ta_events"]) if case.entry_caps["ta_usd"] else None
    return JointInputs(request, None, case, tape, None, None)


def with_events(original, events):
    replacements = {e.event_id:e for e in events}
    financial = original.request.financial
    carry = replace(financial.carry_bundle, events=tuple(replacements.get(e.event_id, e)
                    for e in financial.carry_bundle.events))
    return replace(original, tape=NS(events=events),
                   request=replace(original.request, financial=replace(financial, carry_bundle=carry)))


@pytest.mark.parametrize("name", ["Pnew5", "Pnew10"])
def test_only_upper_price_witness_changes_not_money_fee_clock_or_capacity(name):
    original = fixture(name)
    amended, witness = with_price_witness(original)
    assert witness["upper_price_ticks"] == 12500
    assert witness["source_maximum_ticks"] == 10100
    a, b = original.request.financial, amended.request.financial
    binding = b.order_bundle.instruments[-1]
    assert binding.symbol == 2 and binding.upper_price_ticks == 12500
    restored = replace(b, order_bundle=replace(b.order_bundle,
        instruments=(*b.order_bundle.instruments[:-1], replace(binding, upper_price_ticks=None))))
    assert asdict(restored) == asdict(a)
    assert original.request.financial.order_bundle.instruments[-1].upper_price_ticks is None
    assert amended.tape is original.tape and amended.case is original.case
    assert b.order_bundle.profile.maximum_orders == 4096


@pytest.mark.parametrize("name", ["P0", "Pcash5", "Pcash10"])
def test_inactive_ta_keeps_same_object_and_exact_request_bytes(name):
    original = fixture(name)
    amended, witness = with_price_witness(original)
    assert amended is original and witness is None


def test_bound_rounds_up_on_tick_grid_not_binary_or_truncated():
    _, witness = with_price_witness(fixture(price=100.001))
    assert witness["upper_price_ticks"] == 12501


def test_future_mark_cannot_create_a_prefix_witness():
    original = fixture()
    price = replace(original.request.financial.marks[1], available_at=1)
    altered = replace(original, request=replace(original.request,
        financial=replace(original.request.financial, marks=(original.request.financial.marks[0], price))))
    with pytest.raises(ValueError, match="pre-opening TA mark"):
        with_price_witness(altered)


def test_later_prices_do_not_fit_the_bound_and_outside_band_is_blocked():
    original = fixture()
    events = list(original.tape.events)
    high = replace(events[-1], payload=(*events[-1].payload[:3], 12400, *events[-1].payload[4:]))
    changed = with_events(original, (*events[:-1], high))
    _, witness = with_price_witness(changed)
    assert witness["upper_price_ticks"] == 12500 and witness["source_maximum_ticks"] == 12400
    high = replace(high, payload=(*high.payload[:3], 13000, *high.payload[4:]))
    with pytest.raises(ValueError, match="outside frozen prefix price band"):
        with_price_witness(with_events(original, (*events[:-1], high)))


def test_unrelated_tape_cannot_claim_a_price_witness_for_the_actual_request():
    original = fixture()
    with pytest.raises(ValueError, match="differs from actual financial controller events"):
        with_price_witness(replace(original, tape=NS(events=original.tape.events[:-1])))


def test_no_double_amendment_of_an_already_bounded_binding():
    amended, _ = with_price_witness(fixture())
    with pytest.raises(ValueError, match="unamended original TA position binding"):
        with_price_witness(amended)
