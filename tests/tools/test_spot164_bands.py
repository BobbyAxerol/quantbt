"""Literal band/affordability witnesses, not a fill or native execution model."""
from dataclasses import replace
from fractions import Fraction

import pytest

from tools.q121_runtime import spot164_bands as bands
from tools.q121_runtime.spot164_policy import make_pilot
from tools.q121_runtime.spot164_facts import START, HOUR, MS
from test_spot164_facts import market, changed


@pytest.fixture(autouse=True)
def original_bytes_are_a_separate_prerequisite(monkeypatch):
    monkeypatch.setattr(bands, "sealed_pilot", lambda m, f, s: (make_pilot(m, f, scenario=s), b"original"))


@pytest.mark.parametrize("family", ["index_basket", "triangular"])
@pytest.mark.parametrize("scenario", ["base", "adverse"])
def test_successor_changes_only_upper_ticks_and_corresponding_family_definition(family, scenario):
    value = market()
    original = make_pilot(value, family, scenario=scenario)
    pilot = bands.make_banded_pilot(value, family, scenario)
    restored = replace(pilot.request, order_bundle=replace(pilot.request.order_bundle,
        instruments=original.request.order_bundle.instruments))
    assert restored == original.request
    assert pilot.decisions == original.decisions
    assert all(a.upper_price_ticks != b.upper_price_ticks for a, b in
               zip(pilot.request.order_bundle.instruments, original.request.order_bundle.instruments, strict=True))
    result = bands.inspect_bands(value, pilot)
    assert result["status"] == "PASS_BOUNDED_BANDS_PURE_NOT_EXECUTED"
    assert result["affordability"]["status"] == result["source_band"]["status"] == "PASS"
    assert result["prefix"]["cutoff"] == START+MS
    assert all(b.definition in pilot.request.order_bundle.instruments for b in pilot.spec.instruments)


def test_exact_125_percent_and_ceil_tick_from_completed_prefix():
    value = changed(market(), at=START-HOUR, field="closing", value="3000.00001")
    pilot = bands.make_banded_pilot(value, "index_basket", "base")
    assert pilot.request.order_bundle.instruments[0].upper_price_ticks == 375001
    row = bands.inspect_bands(value, pilot)["bands"][0]
    assert Fraction(row["upper_price_ticks"])*Fraction(row["price_quantum"]) >= Fraction("3000.00001")*5/4
    assert Fraction(row["upper_price_ticks"]-1)*Fraction(row["price_quantum"]) < Fraction("3000.00001")*5/4


@pytest.mark.parametrize("field", ["opening", "closing"])
def test_future_mutation_does_not_change_band_selection_or_prefix(field):
    value = market()
    original = bands.make_banded_pilot(value, "index_basket", "base")
    mutant = changed(value, field=field, value="5000")
    after = bands.make_banded_pilot(mutant, "index_basket", "base")
    assert after.request.order_bundle.instruments == original.request.order_bundle.instruments
    before = bands.inspect_bands(value, original)
    result = bands.inspect_bands(mutant, after)
    assert result["prefix"] == before["prefix"]
    if field == "opening":
        assert result["status"] == "BLOCKED" and result["source_band"]["violations"]
    else:
        assert result["status"] == "PASS_BOUNDED_BANDS_PURE_NOT_EXECUTED"


@pytest.mark.parametrize("change", ["upper", "fee", "cash", "source", "spec"])
def test_infeasible_or_mismatched_successor_is_blocked_not_repaired(change):
    value = market()
    pilot = bands.make_banded_pilot(value, "index_basket", "base")
    bundle = pilot.request.order_bundle
    binding = bundle.instruments[0]
    if change == "upper":
        binding = replace(binding, upper_price_ticks=10**12)
    elif change == "fee":
        binding = replace(binding, taker_fees=(replace(binding.taker_fees[0], rate="1000"),))
    if change in ("upper", "fee"):
        bundle = replace(bundle, instruments=(binding,)+bundle.instruments[1:])
        pilot = replace(pilot, request=replace(pilot.request, order_bundle=bundle))
    elif change == "cash":
        pilot = replace(pilot, request=replace(pilot.request,
            opening_balances=((0, 0, (10*100_000_000, 0, 0, 0, 0, 0, 0)),)))
    elif change == "source":
        quote = bundle.opportunities[0]
        bundle = replace(bundle, opportunities=(replace(quote, price_ticks=quote.price_ticks+1),)+bundle.opportunities[1:])
        pilot = replace(pilot, request=replace(pilot.request, order_bundle=bundle))
    else:
        original = make_pilot(value, "index_basket")
        pilot = replace(pilot, spec=original.spec)
    result = bands.inspect_bands(value, pilot)
    assert result["status"] == "BLOCKED" and result["reasons"]
    assert pilot.request.order_bundle.instruments[0] == binding if change in ("upper", "fee") else True


def test_fee_inclusive_minimum_and_extra_quote_fee_are_distinct():
    pilot = bands.make_banded_pilot(market(), "index_basket", "base")
    binding = pilot.request.order_bundle.instruments[0]
    command = pilot.request.order_bundle.package_bundle.plans[0].nodes[0].command
    command = replace(command, demand_count=37_500_000, demand_unit="quote_fee_inclusive")
    result = bands._root_role(binding, pilot.request.currencies, command, binding.taker_fees, "taker")
    assert result["status"] == "BLOCKED" and result["minimum_budget_count"] == 37_515_000
    command = replace(command, demand_unit="quote_notional")
    result = bands._root_role(binding, pilot.request.currencies, command, binding.taker_fees, "taker")
    assert result["status"] == "PASS" and result["affordable_lots"] == 1
    assert result["cash_obligations"] == [dict(currency=0, count=37_515_000)]


def test_exact_currency_lattice_is_not_imposed_on_half_even_money():
    pilot = bands.make_banded_pilot(market(), "triangular", "base")
    binding = pilot.request.order_bundle.instruments[1]
    currencies = pilot.request.currencies
    assert bands._lot_terms(binding, currencies, 8_333_333, ())[2] == 1
    exact = tuple(replace(c, rounding="exact") for c in currencies)
    assert bands._lot_terms(binding, exact, 8_333_333, ())[2] == 10_000


def test_constructor_does_not_silently_bypass_original_byte_custody(monkeypatch):
    def denied(*_args):
        raise ValueError("original full bytes differ")
    monkeypatch.setattr(bands, "sealed_pilot", denied)
    with pytest.raises(ValueError, match="original full bytes"):
        bands.make_banded_pilot(market(), "index_basket", "base")
