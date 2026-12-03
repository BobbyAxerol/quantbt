"""Public Q121 funding controls on an authored weekly tape.

The original U02 attempt is retained with its posting-key failure. Its
separate cold money receipt and the saved U03 packets have their own custody.
These hosted controls use newly authored facts and exact account expectations.
"""
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256

import pytest

from examples._q121_carry_inputs import CarryFacts
from quantbt.contracts._shared import canonical_json
from quantbt.core.carry import CarryEvent
from tests.final_q121164 import test_public_causality as causal
from tests.final_q121164.public_score_projection import run_score
from tools.q121_runtime import final164_units as units
from tools.q121_runtime import final164_units_trace as trace
from tools.q121_runtime.final164.u02_successor import FixedLotsWeeklyPolicy, successor_request
from tools.q121_runtime.pilot164_policy import ENTRY, EXIT, HOUR, START, decision_view
from tools.q121_runtime.pilot164_request import family_spec, make_request


BOUNDARY = ENTRY + HOUR + 13_000_000
CORRECTION_AT = BOUNDARY + 1
LOTS = -200_000
RATES = ("0.00005084000196", "0.00015084000196", "0.00025084000204")
ABSOLUTE_PAYMENTS = (12_710_000, 37_710_000, 62_710_001)
CORRECTION_AMOUNT = 25_000_001
FEES = (80_000_000, 72_000_000)
REALIZED = 20_000_000_000
TERMINAL_CASH = (2_019_860_710_000, 2_019_885_710_000, 2_019_910_710_001)


@pytest.fixture
def modeled_funding_facts():
    hours = range(START - HOUR, EXIT + HOUR, HOUR)
    spot = tuple((at, "100.00", "100.00") for at in hours)
    perpetual = tuple(
        (at, "100.00", "100.00") if at < ENTRY else
        (at, "100.00", "125.00") if at == ENTRY else
        (at, "90.00", "90.00") if at == EXIT else
        (at, "125.00", "125.00")
        for at in hours
    )
    funding = tuple((START - offset * HOUR, "0.001") for offset in (24, 16, 8))
    funding += ((BOUNDARY, RATES[0]),)
    payload = canonical_json(("Q121164_MODELED_WEEK", spot, perpetual, funding))
    return CarryFacts(spot, perpetual, funding, sha256(payload.encode()).hexdigest())


def _funding_arms(facts):
    baseline = make_request(facts, "funding", retention="audit")
    events = baseline.carry_bundle.events
    entitlement, = [event for event in events if event.kind == "funding_entitlement"]
    payment, = [event for event in events if event.kind == "funding_payment"]
    assert entitlement.reference == "125.00"
    assert entitlement.payload == (0, 0, 0)
    assert entitlement.economic_at == entitlement.available_at == entitlement.received_at == BOUNDARY
    assert payment.payload == (entitlement.event_id,) and payment.rate == RATES[0]
    assert payment.economic_at == payment.available_at == payment.received_at == BOUNDARY
    assert entitlement.revision == payment.revision == 0
    assert baseline.currencies[0].rounding == "half_even"

    changed = tuple(replace(event, rate=RATES[1]) if event == payment else event for event in events)
    correction = CarryEvent(
        event_id=900_164, kind="funding_correction", payload=(payment.event_id,),
        economic_at=CORRECTION_AT, available_at=CORRECTION_AT, received_at=CORRECTION_AT,
        source_id=12116402, source_sequence=1, revision=1, causes=(payment.event_id,),
        rate=RATES[2],
    )
    grids = tuple(sorted(set(baseline.observation_plan.grid_times) |
                         {ENTRY, BOUNDARY - 1, BOUNDARY, CORRECTION_AT}))
    observation = replace(baseline.observation_plan, grid_times=grids)
    arms = tuple(successor_request(replace(
        baseline, observation_plan=observation, carry_bundle=replace(baseline.carry_bundle, events=arm),
    ), facts) for arm in (events, changed, (*changed, correction)))
    return arms, dict(boundary=BOUNDARY, entitlement=entitlement, payment=payment, correction=correction,
                      lots=LOTS, amounts=ABSOLUTE_PAYMENTS)


def test_u02_modeled_fixed_lots_payment_and_correction_preserve_prefix(modeled_funding_facts):
    facts = modeled_funding_facts
    requests, binding = _funding_arms(facts)
    expected = tuple(causal._weekly_expected(request, facts, LOTS) for request in requests)
    assert tuple(oracle["fees"] for oracle in expected) == (FEES,) * 3
    assert tuple(oracle["realized"] for oracle in expected) == (REALIZED,) * 3
    assert tuple(oracle["cash"] for oracle in expected) == TERMINAL_CASH
    assert all(oracle["fills"] == [(ENTRY, 1, LOTS, 10_000), (EXIT, 1, -LOTS, 9_000)]
               for oracle in expected)
    assert causal._count(Decimal("2500") * (Decimal(RATES[2]) - Decimal(RATES[1]))) == 25_000_000
    assert expected[2]["funding"][binding["correction"].event_id] == (LOTS, CORRECTION_AMOUNT)

    cash_before = 1_999_920_000_000
    paid_cash = (1_999_932_710_000, 1_999_957_710_000, 1_999_957_710_000)
    corrected_cash = (1_999_932_710_000, 1_999_957_710_000, 1_999_982_710_001)
    checkpoints = tuple({
        at: (cash, Decimal(cash).scaleb(-8) - Decimal(500))
        for at, cash in ((BOUNDARY - 1, cash_before), (BOUNDARY, paid), (CORRECTION_AT, corrected))
    } for paid, corrected in zip(paid_cash, corrected_cash, strict=True))
    request_seals = tuple(canonical_json(request) for request in requests)
    facts_seal = canonical_json(facts)
    runs = tuple(causal._run_week(request, facts) for request in requests)
    baseline, changed, corrected = runs
    for other in (changed, corrected):
        causal._assert_prefix(*baseline, *other, BOUNDARY)
        assert baseline[1].policy.view == other[1].policy.view == decision_view(facts)
        assert [row for row in baseline[1].policy.decisions if row[0] < BOUNDARY] == [
            row for row in other[1].policy.decisions if row[0] < BOUNDARY
        ]
        assert baseline[1].policy.commands == other[1].policy.commands
    causal._assert_prefix(*changed, *corrected, CORRECTION_AT)
    causal._assert_funding_accounting(runs, expected, requests, checkpoints, binding)
    assert tuple(canonical_json(request) for request in requests) == request_seals
    assert canonical_json(facts) == facts_seal


def test_u03_modeled_score_family_rename_and_generic_visible_economics(modeled_funding_facts):
    facts = modeled_funding_facts
    row, = [value for value in units.RUNNABLE_PROFILES if value.profile == "weekly_score"]
    request = successor_request(make_request(facts, "funding", retention="score"), facts)
    spec = family_spec(request, "funding")

    def strategy():
        return FixedLotsWeeklyPolicy(facts, "funding")

    pilot = units.Pilot(row, request, spec, strategy, facts.source_identity, canonical_json(decision_view(facts)))
    selected = units.arms(pilot)
    assert selected[1].spec.fingerprint != spec.fingerprint
    assert units.inverse_spec(selected[1].spec, selected[1].identities) == spec
    assert selected[2].units.factor == 100
    assert selected[2].request.currencies[0].quantum == "0.000001"
    seals = tuple((canonical_json(arm.request), canonical_json(arm.spec)) for arm in selected)
    baseline_run, renamed_run, generic_run = (
        run_score(pilot, arm, surface)
        for arm, (_name, surface) in zip(selected, units.ARM_SURFACES, strict=True)
    )
    trace.compare_trace(baseline_run, renamed_run, "modeled-score-family-rename")
    trace.compare_trace(baseline_run, generic_run, "modeled-score-family-generic-x100")
    baseline, _validity = baseline_run
    assert baseline["orders"]["original_fill_count"] == 2
    assert baseline["orders"]["rejected_count"] == 0
    visible = baseline["visibility"]
    assert visible["retention"] == "score"
    assert visible["certificate"] == "VISIBLE_ECONOMIC_OUTPUTS_EXPLICIT_OMISSIONS"
    assert visible["reports"] == "OMITTED_BY_RETENTION"
    assert "report_fill_delta_lots" in visible["omitted_order_arrays"]
    assert baseline["order_arrays"]["report_fill_delta_lots"] is None
    assert baseline["native_arrays"]["balance_keys"].values[:2] == (0, 0)
    assert baseline["native_arrays"]["balance_counts"].values[:7] == (TERMINAL_CASH[0], 0, 0, 0, 0, 0, 0)
    assert baseline["native_arrays"]["position_lots"].values == (0,)
    assert baseline["native_arrays"]["position_realized_counts"].values == (REALIZED,)
    trace.compare_trace(baseline["native"]["nav"], trace.Analytic(20_198.6071, 1e-8), "modeled-score-nav")
    assert tuple((canonical_json(arm.request), canonical_json(arm.spec)) for arm in selected) == seals
