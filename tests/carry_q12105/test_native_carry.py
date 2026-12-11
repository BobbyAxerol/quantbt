"""Actual native economic events, independent expected amounts and prefix views."""
from dataclasses import replace
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
    FinancialReplayRequest, run_financial_replay,
)
from .reference_oracle import load_fixture, verify_case

DAY = 86_400_000_000_000
PACKS = [load_fixture(p) for p in sorted((Path(__file__).parent / "fixtures").glob("*.json"))]
CASES = [case for pack in PACKS for case in pack["cases"]]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["case_id"])
def test_independent_registered_hand_witnesses(case):
    verify_case(case)


def event(i, kind, payload, time, **kwargs):
    return CarryEvent(1000+i, kind, tuple(payload), time, time, 1, i, **kwargs)


def terms(i=0, time=0, rate="0.001", period=DAY, **kwargs):
    return event(i, "borrow_terms", (0, 0, period, 0, 100_000_000_000, 0, 365*DAY), time, rate=rate, **kwargs)


def request(events=(), *, as_of=120*DAY, **changes):
    base = FinancialReplayRequest((0,), (FinancialCurrency("0.01", principal_limit=100_000_000_000),), (), as_of, 0,
        (FinancialPrice(1.0, 0, 0, maximum_age_ns=365*DAY),),
        opening_balances=((0, 0, (15_000, 0, 0, 10_000, 0, 0, 0)),),
        carry_bundle=CarryBundle(tuple(events)), retention="audit")
    return replace(base, **changes)


@pytest.mark.parametrize("capitalize", [False, True])
@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_120_day_native_postings_match_independent_decimal_quantum_oracle(capitalize, retention):
    quantum = Decimal("0.00000001")
    principal, interest = Decimal("100"), Decimal(0)
    events = [terms()]
    for day in range(1, 121):
        expense = (principal * Decimal("0.001") / quantum).quantize(Decimal(1), rounding=ROUND_HALF_EVEN) * quantum
        interest += expense
        if capitalize:
            principal += interest
            interest = Decimal(0)
        events.append(event(day, "accrue", (0, 0, int(capitalize)), day*DAY))
    result = run_financial_replay(request(events, retention=retention,
        currencies=(FinancialCurrency(str(quantum), principal_limit=100_000_000_000),),
        opening_balances=((0, 0, (15_000_000_000, 0, 0, 10_000_000_000, 0, 0, 0)),)))
    assert result.balance_counts.tolist() == [15_000_000_000, 0, 0, int(principal/quantum), int(interest/quantum), 0, 0]
    assert result.nav == pytest.approx(float(Decimal(150)-principal-interest), abs=1e-9, rel=1e-12)
    assert result.carry_visited == 121 and result.carry_pending_events == 0
    assert result.lifecycle_status == "OUTSTANDING_OR_CENSORED"
    if retention == "score":
        assert result.carry_trace.size == 0 and result.audit_posting_rows == 0


def test_round_each_event_not_aggregate_interest_and_no_hidden_terminal_payment():
    events = [terms()] + [event(day, "accrue", (0, 0, 0), day*DAY) for day in range(1, 11)]
    result = run_financial_replay(request(events, as_of=10*DAY, opening_balances=((0, 0, (5400, 0, 0, 400, 0, 0, 0)),)))
    assert result.balance_counts.tolist() == [5400, 0, 0, 400, 0, 0, 0]
    assert result.nav == 50


@pytest.mark.parametrize("law,elapsed,expected", (
    ("effective_apy", 0, 0),
    ("effective_apy", 50, 1),
    ("effective_apy", 100, 2),
    ("effective_apy", 200, 3),
    ("effective_apy", 1_000, 15),
    ("effective_apy", 1_000_000, 15_471),
    ("nominal_apr", 50, 1),
    ("nominal_apr", 1_000, 16),
))
def test_small_growth_is_preserved_until_interest_quantum_booking(law, elapsed, expected):
    year = 365 * DAY
    principal = 10**16
    rate = "0.05"
    with localcontext() as context:
        context.prec = 90
        span = Decimal(elapsed) / year
        growth = ((1 + Decimal(rate)) ** span - 1 if law == "effective_apy" else Decimal(rate) * span)
        assert int((principal * growth).to_integral_value(rounding=ROUND_HALF_EVEN)) == expected
    profile = event(0, "borrow_terms", (0, 0, year, 0, principal, 0, year), 0, rate=rate, law=law)
    accrue = event(1, "accrue", (0, 0, 0), elapsed)
    body = request([profile, accrue], as_of=elapsed,
        currencies=(FinancialCurrency("0.00000001", principal_limit=principal),),
        opening_balances=((0, 0, (2 * principal, 0, 0, principal, 0, 0, 0)),))
    result = run_financial_replay(body)
    assert result.balance_counts.tolist() == [2 * principal, 0, 0, principal, expected, 0, 0]
    if expected:
        repay = event(2, "repay", (0, 0, expected, 1, 0), elapsed)
        paid = run_financial_replay(replace(body, carry_bundle=CarryBundle((profile, accrue, repay))))
        assert paid.balance_counts.tolist() == [2 * principal - expected, 0, 0, principal, 0, 0, 0]


@pytest.mark.parametrize("rounding,rate,expected", (
    ("floor", "0.17", 17), ("ceiling", "0.07", 7), ("exact", "0.20", 20),
    ("half_even", "0.065", 6), ("half_even", "0.075", 8),
    ("exact", "0.065", None),
))
def test_full_effective_period_books_the_declared_exact_rate(rounding, rate, expected):
    year = 365 * DAY
    profile = event(0, "borrow_terms", (0, 0, year, 0, 100, 0, year), 0,
                    rate=rate, law="effective_apy")
    accrue = event(1, "accrue", (0, 0, 0), year)
    body = request((profile, accrue), as_of=year,
                   currencies=(FinancialCurrency("0.01", rounding=rounding, principal_limit=100),),
                   opening_balances=((0, 0, (200, 0, 0, 100, 0, 0, 0)),))
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    if expected is None:
        with pytest.raises(ValueError, match="OFF_GRID"):
            endpoint.simulate(financial_request=body)
        return
    result = endpoint.simulate(financial_request=body)
    assert result.native.balance_counts.tolist() == [200, 0, 0, 100, expected, 0, 0]


@pytest.mark.parametrize("period", (1_000, 365 * DAY))
def test_large_full_apy_period_cancels_time_ratio_before_multiplying(period):
    principal = 1_000_000_000_000_000_003
    rate = "0.210000000000000001"
    expected = round(principal * Fraction(rate))
    assert expected == 210_000_000_000_000_002
    profile = event(0, "borrow_terms", (0, 0, period, 0, principal, 0, period), 0,
                    rate=rate, law="effective_apy")
    accrue = event(1, "accrue", (0, 0, 0), period)
    body = request((profile, accrue), as_of=period,
                   currencies=(FinancialCurrency("1e-8", rounding="half_even", principal_limit=principal),),
                   opening_balances=((0, 0, (2 * principal, 0, 0, principal, 0, 0, 0)),))
    result = run_financial_replay(body)
    assert result.balance_counts.tolist() == [2 * principal, 0, 0, principal, expected, 0, 0]


@pytest.mark.parametrize("rounding", ("exact", "floor", "ceiling", "half_even"))
@pytest.mark.parametrize("rate,elapsed,bookings", (
    ("0.20", 2000, (44, 44, 44, 44)),
    ("0.01", 2000, (None, 2, 3, 2)),
    ("0.17", 1000, (17, 17, 17, 17)),
    ("0.21", 500, (10, 10, 10, 10)),
    ("0.05", 3000, (None, 15, 16, 16)),
    ("0.20", 1000, (20, 20, 20, 20)),
    ("0.21", 1500, (None, 33, 34, 33)),
    ("0.209999999999999999", 500, (None, 9, 10, 10)),
    ("0.210000000000000001", 500, (None, 10, 11, 10)),
    ("0.221025", 500, (None, 10, 11, 10)),
    ("0.221025000000000001", 500, (None, 10, 11, 11)),
))
def test_effective_apy_rounding_uses_the_exact_reduced_power_when_available(rounding, rate, elapsed, bookings):
    principal = 100
    expected = dict(zip(("exact", "floor", "ceiling", "half_even"), bookings, strict=True))[rounding]
    profile = event(0, "borrow_terms", (0, 0, 1000, 0, principal, 0, 5000), 0,
                    rate=rate, law="effective_apy")
    accrue = event(1, "accrue", (0, 0, 0), elapsed)
    body = request((profile, accrue), as_of=elapsed,
                   currencies=(FinancialCurrency("0.01", rounding=rounding, principal_limit=principal),),
                   opening_balances=((0, 0, (200, 0, 0, principal, 0, 0, 0)),))
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    if expected is None:
        with pytest.raises(ValueError, match="OFF_GRID"):
            endpoint.simulate(financial_request=body)
        return
    result = endpoint.simulate(financial_request=body)
    assert result.native.balance_counts.tolist() == [200, 0, 0, principal, expected, 0, 0]
    if rate == "0.21" and elapsed == 500:
        repay = event(2, "repay", (0, 0, expected, 1, 0), elapsed)
        paid = endpoint.simulate(financial_request=replace(body, carry_bundle=CarryBundle((profile, accrue, repay))))
        assert paid.native.balance_counts.tolist() == [190, 0, 0, principal, 0, 0, 0]


@pytest.mark.parametrize("rounding", ("floor", "ceiling", "half_even", "exact"))
@pytest.mark.parametrize("principal,quantum,rate,lower", (
    pytest.param(100, "0.01", "0.209999999999999999", 9, id="small-below"),
    pytest.param(100, "0.01", "0.210000000000000001", 10, id="small-above"),
    pytest.param(10**16, "1e-8", "0.209999999999999999", 10**15 - 1, id="large-below"),
    pytest.param(10**16, "1e-8", "0.210000000000000001", 10**15, id="large-above"),
    pytest.param(10**16, "1e-8", "0.21", 10**15, id="large-exact"),
    pytest.param(10**16 + 100, "1e-8", "0.221025", 1_050_000_000_000_010, id="large-half-tie"),
    pytest.param(10**16 + 100, "1e-8", "0.221025000000000001", 1_050_000_000_000_010, id="large-half-above"),
    pytest.param(2**63 - 16, "1e-8", "1e-18", 4, id="near-i64-principal"),
))
def test_effective_apy_half_period_boundary_survives_cross_product_overflow(principal, quantum, rate, lower, rounding):
    base = 1 + Fraction(rate)
    lower_base = (1 + Fraction(lower, principal)) ** 2
    midpoint_base = (1 + Fraction(2 * lower + 1, 2 * principal)) ** 2
    assert lower_base <= base < (1 + Fraction(lower + 1, principal)) ** 2
    if rounding == "floor":
        expected = lower
    elif rounding == "ceiling":
        expected = lower + int(base != lower_base)
    elif rounding == "half_even":
        expected = lower + int(base > midpoint_base or (base == midpoint_base and lower % 2 == 1))
    else:
        expected = lower if base == lower_base else None

    cash = max(100, 2 * lower + 2)
    profile = event(0, "borrow_terms", (0, 0, 1000, 0, principal, 0, 5000), 0,
                    rate=rate, law="effective_apy")
    accrue = event(1, "accrue", (0, 0, 0), 500)
    body = request((profile, accrue), as_of=500,
                   currencies=(FinancialCurrency(quantum, rounding=rounding, principal_limit=principal),),
                   opening_balances=((0, 0, (cash, 0, 0, principal, 0, 0, 0)),))
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    if expected is None:
        with pytest.raises(ValueError, match="OFF_GRID"):
            endpoint.simulate(financial_request=body)
        return
    result = endpoint.simulate(financial_request=body)
    assert result.native.balance_counts.tolist() == [cash, 0, 0, principal, expected, 0, 0]
    repay = event(2, "repay", (0, 0, expected, 1, 0), 500)
    paid = endpoint.simulate(financial_request=replace(body, carry_bundle=CarryBundle((profile, accrue, repay))))
    assert paid.native.balance_counts.tolist() == [cash - expected, 0, 0, principal, 0, 0, 0]


def test_rate_change_and_partial_payments_preserve_expense_once():
    events = [terms(), event(1, "accrue", (0, 0, 0), 30*DAY),
        event(2, "repay", (0, 0, 200, 1, 0), 30*DAY), event(3, "repay", (0, 0, 2100, 1, 0), 30*DAY),
        terms(4, 30*DAY, "0.002"), event(5, "accrue", (0, 0, 0), 60*DAY),
        event(6, "repay", (0, 0, 1480, 1, 0), 60*DAY), event(7, "accrue", (0, 0, 0), 120*DAY)]
    result = run_financial_replay(request(events))
    assert result.balance_counts.tolist() == [11220, 0, 0, 7000, 840, 0, 0]
    assert result.nav == pytest.approx(33.8)
    assert result.capital_flows.size == 0


def test_actual_entitlement_is_frozen_before_later_fills_and_final_rate_payment():
    events = [event(0, "funding_estimate", (0, 0), 1, rate="0.9"),
        event(1, "funding_entitlement", (0, 0, -10), 10, reference="100"),
        event(2, "funding_payment", (1001,), 20, rate="0.001")]
    fill = FinancialOperation(1, 1, "position_fill", (0, 0, 2), 12, 12, price="100")
    base = request(events, as_of=10, currencies=(FinancialCurrency("0.000001"),),
        opening_balances=((0, 0, (1_000_000_000, 0, 0, 0, 0, 0, 0)),),
        instruments=(FinancialInstrument(0, "1"),), opening_positions=((0, 0, -3, 100.0, 0),),
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=365*DAY),), operations=(fill,))
    prefix = run_financial_replay(base)
    assert prefix.nav == 1000 and prefix.position_lots.tolist() == [-3]
    final = run_financial_replay(replace(base, as_of=20))
    assert final.nav == pytest.approx(1000.3)
    assert final.position_lots.tolist() == [-1]
    payment = final.carry_trace.reshape(-1, 9)[-1]
    assert payment[5:8].tolist() == [-3, 300_000, -10]
    mutated = list(events)
    mutated[-1] = replace(mutated[-1], rate="-0.9")
    changed_prefix = run_financial_replay(replace(base, carry_bundle=CarryBundle(tuple(mutated))))
    np.testing.assert_array_equal(prefix.balance_counts, changed_prefix.balance_counts)
    np.testing.assert_array_equal(prefix.carry_trace, changed_prefix.carry_trace)


def test_transfer_partial_refund_keeps_fee_and_blocks_unsettled_destination():
    events = [event(0, "transfer_request", (0, 1, 0, 3000), 1, fees=((0, 200, 1),)),
        event(1, "transfer_credit", (1000, 1500), 2), event(2, "transfer_return", (1000, 1000), 3)]
    result = run_financial_replay(request(events, accounts=(0, 1), as_of=3,
        opening_balances=((0, 0, (10000, 0, 0, 0, 0, 0, 0)),)))
    assert result.nav == 98
    assert result.transfer_claims.tolist() == [1000, 0, 1, 0, 500]
    assert result.balance_counts.reshape(-1, 7).tolist() == [[7800, 0, 0, 0, 0, 500, 0], [1500, 0, 0, 0, 0, 0, 0]]
    assert result.lifecycle_status == "OUTSTANDING_OR_CENSORED"


def test_redeem_partial_claim_not_cash_and_canceled_remainder_remains_owned():
    events = [event(0, "redeem_request", (0, 1, 2, 1000, 100, 1000, 1), 1, rate="1.02"),
        event(1, "redeem_accept", (1000, 400), 2), event(2, "redeem_payment", (1000, 200), 3),
        event(3, "redeem_cancel", (1000,), 4)]
    prices = tuple(FinancialPrice(v, 0, 0, maximum_age_ns=1000) for v in (1.0, 51.0, 50.0))
    result = run_financial_replay(request(events, as_of=4, currencies=(FinancialCurrency("0.01"),)*3,
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)), (0, 1, (1000, 0, 0, 0, 0, 0, 0))), fx=prices))
    assert result.nav == 1510
    balances = dict(zip(map(tuple, result.balance_keys.reshape(-1, 2)), result.balance_counts.reshape(-1, 7)))
    assert balances[(0, 1)].tolist() == [600, 0, 0, 0, 0, 0, 0]
    assert balances[(0, 2)].tolist() == [200, 0, 0, 0, 0, 208, 0]
    assert result.lifecycle_status == "OUTSTANDING_OR_CENSORED"
    with pytest.raises(ValueError):
        result.carry_trace.setflags(write=True)


@pytest.mark.parametrize("field,value", [("rate", "2"), ("law", "effective_apy"), ("reference", "2")])
def test_unused_metadata_is_rejected_not_silently_applied(field, value):
    row = replace(event(0, "accrue", (0, 0, 0), 1), **{field: value})
    with pytest.raises(ValueError, match="unused carry"):
        run_financial_replay(request([row]))


def test_public_financial_replay_facade_uses_native_authority_not_bar_proxy():
    events = [terms(), event(1, "accrue", (0, 0, 0), 120*DAY)]
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    result = endpoint.simulate(financial_request=request(events))
    assert result.nav == 38
    assert result.metadata["backend"] == "rust" and not result.metadata["matching_certified"]
    report = endpoint.full_report()
    assert report["nav"] == 38 and report["carry_events"] == 2
    assert report["performance_status"] == "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL"
    with pytest.raises(ValueError, match="performance-return plot"):
        endpoint.quick_plot()
    with pytest.raises(ValueError, match="sole native-currency"):
        endpoint.simulate(financial_request=request(events), data="not-a-market-tape")


def test_new_financial_facade_never_silently_uses_factory_account_or_report_overrides():
    with pytest.raises(ValueError, match="belong to financial_request"):
        QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", initial_capital=10)
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="score")
    with pytest.raises(ValueError, match="retention"):
        endpoint.simulate(financial_request=request())


def test_late_funding_correction_posts_difference_once_and_never_rewrites_prefix():
    events = [event(0, "funding_entitlement", (0, 0, -10), 10, reference="100"),
        event(1, "funding_payment", (1000,), 20, rate="0.001"),
        event(2, "funding_correction", (1001,), 30, rate="-0.001", revision=1)]
    base = request(events, as_of=20, currencies=(FinancialCurrency("0.000001"),),
        opening_balances=((0, 0, (1_000_000_000, 0, 0, 0, 0, 0, 0)),),
        instruments=(FinancialInstrument(0, "1"),), opening_positions=((0, 0, -3, 100.0, 0),),
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=365*DAY),))
    prefix = run_financial_replay(base)
    assert prefix.nav == pytest.approx(1000.3)
    final = run_financial_replay(replace(base, as_of=30))
    assert final.nav == pytest.approx(999.7)
    assert final.carry_trace.reshape(-1, 9)[:, 6].tolist() == [0, 300000, -600000]
    duplicate = run_financial_replay(replace(base, as_of=30, carry_bundle=CarryBundle(tuple(events + [events[-1]]))))
    assert duplicate.nav == final.nav and duplicate.duplicate_operations == 1


@pytest.mark.parametrize("rate,minimum,expected", [("0.001", 0, 0), ("0.001", 1, 1), ("0", 1, 0)])
def test_explicit_per_accrual_minimum_does_not_create_interest_at_zero_rate(rate, minimum, expected):
    profile = event(0, "borrow_terms", (0, 0, DAY, 0, 10_000, 0, 365*DAY, minimum), 0, rate=rate)
    result = run_financial_replay(request([profile, event(1, "accrue", (0, 0, 0), DAY)], as_of=DAY,
        opening_balances=((0, 0, (5400, 0, 0, 400, 0, 0, 0)),)))
    assert result.balance_counts.tolist() == [5400, 0, 0, 400, expected, 0, 0]


def test_failed_lifecycle_event_returns_committed_financial_and_telemetry_prefix():
    events = [terms(), event(1, "accrue", (0, 0, 0), DAY), event(2, "claim_payment", (9999, 1), 2*DAY)]
    with pytest.raises(ValueError) as failure:
        run_financial_replay(request(events, as_of=2*DAY))
    partial = failure.value.quantbt_financial_partial
    assert partial.balance_counts.tolist() == [15000, 0, 0, 10000, 10, 0, 0]
    assert partial.carry_visited == 2 and partial.lifecycle_status == "CARRY_INCOMPLETE"
    assert failure.value.failed_operation == 1002


def test_direct_financial_borrow_uses_old_principal_for_completed_interval():
    operation = FinancialOperation(1, 1, "borrow", (0, 0, 10000), DAY, DAY)
    result = run_financial_replay(request([terms(), event(1, "accrue", (0, 0, 0), 2*DAY)],
        as_of=2*DAY, operations=(operation,)))
    assert result.balance_counts.tolist() == [25000, 0, 0, 20000, 30, 0, 0]


@pytest.mark.parametrize("kind,payload,rate", [("yield_accrual", (0, 0, 0, 0, 0, 0), "0.1"), ("rebase", (0, 0, 0), "1.1")])
def test_late_yield_fails_without_using_later_inventory(kind, payload, rate):
    row = replace(event(0, kind, payload, 10, rate=rate), available_at=20)
    with pytest.raises(ValueError, match="historical entitlement") as failure:
        run_financial_replay(request([row], as_of=20))
    assert failure.value.quantbt_financial_partial.balance_counts.tolist() == [15000, 0, 0, 10000, 0, 0, 0]


def test_actual_financial_cause_can_reference_a_completed_carry_node():
    rows = [event(0, "yield_accrual", (0, 0, 0, 0, 0, 0), 1, rate="0.1"),
        event(1, "claim_payment", (1000, 1500), 2)]
    operation = FinancialOperation(1, 1, "capital", (0, -1, 0, 500), 3, 3, causation_id=1001)
    result = run_financial_replay(request(rows, as_of=3, operations=(operation,)))
    assert result.balance_counts.tolist() == [16000, 0, 0, 10000, 0, 0, 0]


def test_explicit_funding_schedule_can_change_from_eight_hour_to_hourly_without_bars():
    hour = DAY // 24
    rows = []
    for i, (h, rate) in enumerate(((8, "0.001"), (16, "0.001"), (17, "0.002"), (18, "-0.001"))):
        rows.extend([event(2*i, "funding_entitlement", (0, 0, -10), h*hour, reference="100"),
                     event(2*i+1, "funding_payment", (1000+2*i,), h*hour, rate=rate)])
    base = request(rows, as_of=18*hour, currencies=(FinancialCurrency("0.000001"),),
        opening_balances=((0, 0, (1_000_000_000, 0, 0, 0, 0, 0, 0)),),
        instruments=(FinancialInstrument(0, "1"),), opening_positions=((0, 0, -3, 100.0, 0),),
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=DAY),))
    result = run_financial_replay(base)
    assert result.nav == pytest.approx(1000.9)
    assert result.carry_visited == 8
    assert result.carry_trace.reshape(-1, 9)[1::2, 6].tolist() == [300000, 300000, 600000, -300000]


@pytest.mark.parametrize("advertised", [0, 2])
def test_old_or_incompatible_native_cannot_silently_ignore_carry(monkeypatch, advertised):
    import sys
    from types import SimpleNamespace
    called = []
    fake = SimpleNamespace(FINANCIAL_CARRY_SCHEMA_VERSION=advertised,
                           run_financial_account_v1=lambda req: called.append(req))
    monkeypatch.setitem(sys.modules, "_quantbt_native", fake)
    with pytest.raises(RuntimeError, match="financial-carry schema"):
        run_financial_replay(request([terms()]))
    assert called == []
