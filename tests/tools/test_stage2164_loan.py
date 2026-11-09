"""Literal cold loan witnesses only. No endpoints, native fixtures or execution."""

from dataclasses import FrozenInstanceError, replace
from fractions import Fraction

import pytest

from tools.q121_runtime.spot164_math import Currency, CurrencyCount, SpotFee, SpotFill, SpotLeg
from tools.q121_runtime.stage2164_loan import (
    DAY_NS, YEAR_NS, CurrencyMark, LoanFact, LoanObservation, LoanPoint,
    LoanTerms, evaluate, net_value, reconcile,
)


BASE = Currency("BTC", ".01")
QUOTE = Currency("USDT", ".01")
LEG = SpotLeg("borrowed-base", BASE, QUOTE, 1, 1)


def wallet(base=0, quote=2_000_000):
    return (CurrencyCount(BASE, base), CurrencyCount(QUOTE, quote))


def terms(**changes):
    return replace(LoanTerms(BASE, 0, 3 * YEAR_NS, 20_000, 20_000), **changes)


def marks(at=0, price=100):
    return (CurrencyMark(BASE, Fraction(price), at, at, 0),
            CurrencyMark(QUOTE, Fraction(1), at, at, 0))


def drawn(principal=10_000):
    return evaluate(LoanPoint(BASE, 0), (
        LoanFact("terms", 0, "terms", terms=terms()),
        LoanFact("draw", 0, "draw", count=principal),
    ), as_of_ns=0)[-1].point


def observe(event_id, at, base, quote, principal, interest, nav, price=100):
    return LoanObservation(event_id, at, wallet(base, quote), principal, interest,
                           Fraction(nav), marks(at, price))


def test_draw_then_actual_short_sale_cash_is_not_income_and_debt_is_base():
    events = evaluate(LoanPoint(BASE, 0), (
        LoanFact("terms", 0, "terms", terms=terms()),
        LoanFact("draw", 0, "draw", count=10_000),
        LoanFact("sale", 1, "fill", fill=SpotFill("sold", LEG, "sell", 100, 100),
                 available=wallet(10_000)),
    ), as_of_ns=1)
    assert events[1].wallet_deltas == (CurrencyCount(BASE, 10_000),)
    assert events[1].point.principal_count == 10_000
    assert events[1].loan_nav_delta.count == 0
    assert events[2].wallet_deltas == (CurrencyCount(BASE, -10_000),
                                      CurrencyCount(QUOTE, 1_000_000))
    assert events[2].point.cursor_ns == 0  # Fill does not create an accrual.
    assert net_value(events[1].point, wallet(10_000), marks(), at_ns=0) == 20_000
    assert net_value(events[2].point, wallet(0, 3_000_000), marks(1), at_ns=1) == 20_000
    assert net_value(events[2].point, wallet(0, 3_000_000), marks(1, 120), at_ns=1) == 18_000


def test_partial_sale_buyback_and_repay_reconcile_every_literal_observation():
    facts = (
        LoanFact("terms", 0, "terms", terms=terms()),
        LoanFact("draw", 0, "draw", count=10_000),
        LoanFact("sale", 1, "fill", fill=SpotFill("sale", LEG, "sell", 60, 100),
                 available=wallet(10_000)),
        LoanFact("accrual", YEAR_NS, "accrue"),
        LoanFact("buyback", YEAR_NS, "fill", fill=SpotFill("buyback", LEG, "buy", 20, 80),
                 available=wallet(4_000, 2_600_000)),
        LoanFact("repay", YEAR_NS, "repay", count=20_000,
                 available=wallet(6_000, 2_440_000)),
    )
    events = evaluate(LoanPoint(BASE, 0), facts, as_of_ns=YEAR_NS)
    opening = observe("opening", 0, 0, 2_000_000, 0, 0, 20_000)
    observations = (
        observe("terms", 0, 0, 2_000_000, 0, 0, 20_000),
        observe("draw", 0, 10_000, 2_000_000, 10_000, 0, 20_000),
        observe("sale", 1, 4_000, 2_600_000, 10_000, 0, 20_000),
        observe("accrual", YEAR_NS, 4_000, 2_600_000, 10_000, 500, 20_800, 80),
        observe("buyback", YEAR_NS, 6_000, 2_440_000, 10_000, 500, 20_800, 80),
        observe("repay", YEAR_NS, 0, 2_440_000, 4_500, 0, 20_800, 80),
    )
    result = reconcile(events, opening=opening, observations=observations)
    assert result.observations_checked == 7
    assert result.terminal == observations[-1]
    assert events[-1].disposition == "SHORTFALL"
    assert events[-1].interest_paid_count == 500
    assert events[-1].principal_paid_count == 5_500
    assert events[-1].wallet_deltas == (CurrencyCount(BASE, -6_000),)
    assert events[-1].loan_nav_delta.count == 0
    assert events[2].point.principal_count == 10_000  # Unsold 40 is still owed.
    assert opening.available == wallet()  # No shared wallet mutation.
    bad = replace(observations[-1], principal_count=0)
    with pytest.raises(AssertionError, match="principal/interest"):
        reconcile(events, opening=opening, observations=(*observations[:-1], bad))
    bad = replace(observations[-1], nav=Fraction(24_400))
    with pytest.raises(AssertionError, match="NAV"):
        reconcile(events, opening=opening, observations=(*observations[:-1], bad))


def test_wholly_unsold_draw_offsets_own_principal_but_interest_is_real_loss():
    point = drawn()
    assert net_value(point, wallet(10_000), marks(), at_ns=0) == 20_000
    accrued = evaluate(point, (LoanFact("year", YEAR_NS, "accrue"),), as_of_ns=YEAR_NS)[0]
    assert accrued.accrued_count == 500
    assert accrued.wallet_deltas == ()
    assert net_value(accrued.point, wallet(10_000), marks(YEAR_NS), at_ns=YEAR_NS) == 19_500


def test_quote_fee_paid_once_and_full_repayment_not_another_interest_expense():
    leg = replace(LEG, fees=(SpotFee(QUOTE, "quote_notional", Fraction(1, 2500)),))
    sale = LoanFact("sale", 0, "fill", fill=SpotFill("sale", leg, "sell", 100, 100),
                    available=wallet(10_000))
    buy = LoanFact("buy", YEAR_NS, "fill", fill=SpotFill("buy", leg, "buy", 105, 100),
                   available=wallet(0, 2_999_600))
    repay = LoanFact("repay", YEAR_NS, "repay", count=20_000,
                     available=wallet(10_500, 1_949_180))
    events = evaluate(drawn(), (sale, LoanFact("year", YEAR_NS, "accrue"), buy, repay),
                      as_of_ns=YEAR_NS)
    assert events[0].wallet_deltas[1].count == 999_600
    assert events[2].wallet_deltas[1].count == -1_050_420
    assert events[-1].interest_paid_count == 500
    assert events[-1].principal_paid_count == 10_000
    assert events[-1].point.debt_count == 0
    assert sum(event.loan_nav_delta.count for event in events) == -500
    assert net_value(events[-1].point, wallet(0, 1_949_180), marks(YEAR_NS),
                     at_ns=YEAR_NS) == Fraction("19491.80")


def test_explicit_rate_cut_accrues_old_terms_first_not_future_average_rate():
    cut = terms(available_at_ns=YEAR_NS // 2, rate=Fraction(1, 100))
    events = evaluate(drawn(), (
        LoanFact("cut", YEAR_NS // 2, "terms", terms=cut),
        LoanFact("end", YEAR_NS, "accrue"),
    ), as_of_ns=YEAR_NS)
    assert events[0].accrued_count == 250
    assert events[0].disposition == "OBSERVATION"
    assert events[1].accrued_count == 50
    assert events[1].point.interest_count == 300
    assert events[1].point.principal_count == 10_000
    assert all(event.wallet_deltas == () for event in events)


@pytest.mark.parametrize("principal,daily,total", [(3650, 0, 1), (10950, 2, 3)])
def test_daily_half_even_dust_not_carried_or_terminal_recomputed(principal, daily, total):
    point = drawn(principal)
    events = evaluate(point, (LoanFact("day1", DAY_NS, "accrue"),
                              LoanFact("day2", 2 * DAY_NS, "accrue")), as_of_ns=2 * DAY_NS)
    combined = evaluate(point, (LoanFact("combined", 2 * DAY_NS, "accrue"),),
                        as_of_ns=2 * DAY_NS)[0]
    assert tuple(event.accrued_count for event in events) == (daily, daily)
    assert events[-1].point.interest_count == daily * 2
    assert combined.accrued_count == total


def test_observation_and_fill_do_not_implicitly_accrue_or_capitalize():
    point = drawn()
    assert net_value(point, wallet(10_000), marks(YEAR_NS), at_ns=YEAR_NS) == 20_000
    assert evaluate(point, (), as_of_ns=YEAR_NS) == ()
    events = evaluate(point, (LoanFact("one", YEAR_NS, "accrue"),
                              LoanFact("two", 2 * YEAR_NS, "accrue")), as_of_ns=2 * YEAR_NS)
    assert tuple(event.accrued_count for event in events) == (500, 500)
    assert events[-1].point.principal_count == 10_000


@pytest.mark.parametrize("interest_first,principal,interest,paid_i,paid_p", [
    (True, 10_000, 400, 100, 0), (False, 9_900, 500, 0, 100),
])
def test_repayment_allocation_is_declared_not_assumed(interest_first, principal, interest,
                                                     paid_i, paid_p):
    event = evaluate(drawn(), (LoanFact("pay", YEAR_NS, "repay", count=100,
        available=wallet(100), interest_first=interest_first),), as_of_ns=YEAR_NS)[0]
    assert (event.point.principal_count, event.point.interest_count) == (principal, interest)
    assert (event.interest_paid_count, event.principal_paid_count) == (paid_i, paid_p)
    assert event.disposition == "APPLIED"  # Budget caps request, not debt forgiveness.
    assert event.requested_count == 100


@pytest.mark.parametrize("partial,paid", [(True, 100), (False, 0)])
def test_shortfall_preserves_accrual_even_when_nonpartial_payment_is_zero(partial, paid):
    event = evaluate(drawn(), (LoanFact("pay", YEAR_NS, "repay", count=20_000,
        available=wallet(100), partial=partial),), as_of_ns=YEAR_NS)[0]
    assert event.accrued_count == 500
    assert event.paid_count == paid
    assert event.point.debt_count == 10_500 - paid
    assert event.disposition == "SHORTFALL"


def test_quote_cash_cannot_repay_base_and_partial_payment_is_not_terminal():
    zero = evaluate(drawn(), (LoanFact("pay", YEAR_NS, "repay", count=20_000,
        available=wallet(0, 99_000_000)),), as_of_ns=YEAR_NS)[0]
    assert zero.paid_count == 0 and zero.point.debt_count == 10_500
    first = evaluate(drawn(), (LoanFact("pay", YEAR_NS, "repay", count=20_000,
        available=wallet(3_000)),), as_of_ns=YEAR_NS)[0]
    assert first.interest_paid_count == 500 and first.principal_paid_count == 2_500
    second = evaluate(first.point, (LoanFact("next", 2 * YEAR_NS, "accrue"),),
                      as_of_ns=2 * YEAR_NS)[0]
    assert second.point.principal_count == 7_500
    assert second.accrued_count == 375


def test_repay_accrues_remaining_explicit_interval_after_callback_accrual():
    # 1000 base with 1e-8 quantum, same source-level daily rounding witness.
    coin = Currency("ETH", "0.00000001")
    contract = LoanTerms(coin, 0, YEAR_NS, 200_000_000_000, 200_000_000_000)
    events = evaluate(LoanPoint(coin, 0), (
        LoanFact("terms", 0, "terms", terms=contract),
        LoanFact("draw", 0, "draw", count=100_000_000_000),
        LoanFact("exit", DAY_NS, "accrue"),
        LoanFact("repay", DAY_NS + 3_000_000, "repay", count=200_000_000_000,
                 available=(CurrencyCount(coin, 200_000_000_000), CurrencyCount(QUOTE, 123))),
    ), as_of_ns=DAY_NS + 3_000_000)
    assert events[2].accrued_count == 13_698_630
    assert events[3].accrued_count == 0  # 0.475646... count rounds down.
    assert events[3].interest_paid_count == 13_698_630
    assert events[3].principal_paid_count == 100_000_000_000


def test_supplied_weekly_schedule_preserves_each_native_interval_rounding():
    coin = Currency("ETH", "0.00000001")
    hour = 3_600_000_000_000
    end = 7 * DAY_NS + hour + 1
    contract = LoanTerms(coin, 0, YEAR_NS, 200_000_000_000, 200_000_000_000)
    prefix = evaluate(LoanPoint(coin, 0), (
        LoanFact("terms", 0, "terms", terms=contract),
        LoanFact("draw", hour, "draw", count=100_000_000_000),
    ), as_of_ns=hour)
    schedule = tuple(LoanFact(f"day-{day}", day * DAY_NS, "accrue")
                     for day in range(1, 8))
    repayment = LoanFact("repay", end, "repay", count=200_000_000_000,
        available=(CurrencyCount(coin, 200_000_000_000), CurrencyCount(QUOTE, 123)))
    events = evaluate(prefix[-1].point, (*schedule, repayment), as_of_ns=end)
    assert tuple(event.accrued_count for event in events) == (
        13_127_854, 13_698_630, 13_698_630, 13_698_630,
        13_698_630, 13_698_630, 13_698_630, 570_776,
    )
    assert events[-1].interest_paid_count == 95_890_410
    assert events[-1].point.debt_count == 0
    terminal_only = evaluate(prefix[-1].point, (repayment,), as_of_ns=end)[0]
    assert terminal_only.interest_paid_count == 95_890_411


def test_grace_free_principal_and_minimum_follow_declared_native_terms():
    contract = terms(grace_until_ns=DAY_NS, free_count=2_700, minimum_accrual_count=3)
    events = evaluate(LoanPoint(BASE, 0), (
        LoanFact("terms", 0, "terms", terms=contract),
        LoanFact("draw", 0, "draw", count=10_000),
        LoanFact("grace", DAY_NS, "accrue"),
        LoanFact("next", DAY_NS + 1, "accrue"),
    ), as_of_ns=DAY_NS + 1)
    assert events[2].accrued_count == 0
    assert events[3].accrued_count == 3


def test_rejected_draw_still_accrues_and_never_creates_credit():
    event = evaluate(drawn(), (LoanFact("excess", YEAR_NS, "draw", count=10_001),),
                     as_of_ns=YEAR_NS)[0]
    assert event.disposition == "REJECTED"
    assert event.drawn_count == 0 and event.wallet_deltas == ()
    assert event.accrued_count == 500 and event.point.principal_count == 10_000
    capped = terms(principal_limit_count=50)
    events = evaluate(LoanPoint(BASE, 0), (LoanFact("terms", 0, "terms", terms=capped),
                      LoanFact("draw", 0, "draw", count=51)), as_of_ns=0)
    assert events[-1].disposition == "REJECTED" and events[-1].point.debt_count == 0


def test_recall_retains_debt_and_terms_revision_does_not_reopen_credit():
    events = evaluate(drawn(), (
        LoanFact("recall", YEAR_NS, "recall", available=wallet()),
        LoanFact("new-terms", YEAR_NS, "terms", terms=terms(available_at_ns=YEAR_NS)),
        LoanFact("draw-again", YEAR_NS, "draw", count=1),
    ), as_of_ns=YEAR_NS)
    assert events[0].disposition == "SHORTFALL"
    assert events[0].accrued_count == 500 and events[0].requested_count == 10_500
    assert events[-1].point.recalled
    assert events[-1].disposition == "REJECTED"
    assert events[-1].point.debt_count == 10_500


def test_future_credit_and_duplicate_fills_never_fund_a_sale():
    sale = LoanFact("sale", 0, "fill", fill=SpotFill("same", LEG, "sell", 1, 100),
                    available=wallet())
    with pytest.raises(ValueError, match="unfunded"):
        evaluate(LoanPoint(BASE, 0), (sale, LoanFact("draw", 1, "draw", count=100)), as_of_ns=1)
    funded = replace(sale, available=wallet(10_000))
    with pytest.raises(ValueError, match="duplicate fill"):
        evaluate(drawn(), (funded, replace(funded, event_id="other")), as_of_ns=0)
    with pytest.raises(ValueError, match="duplicate event"):
        evaluate(drawn(), (funded, funded), as_of_ns=0)


def test_timestamps_future_terms_rate_freshness_and_supplied_order_errors():
    with pytest.raises(ValueError, match="future event"):
        evaluate(drawn(), (LoanFact("future", 1, "accrue"),), as_of_ns=0)
    with pytest.raises(ValueError, match="unordered"):
        evaluate(drawn(), (LoanFact("later", 2, "accrue"), LoanFact("earlier", 1, "accrue")),
                 as_of_ns=2)
    with pytest.raises(ValueError, match="availability"):
        evaluate(drawn(), (LoanFact("terms", 1, "terms", terms=terms(available_at_ns=2)),),
                 as_of_ns=2)
    old = replace(drawn(), terms=terms(maximum_age_ns=DAY_NS))
    assert evaluate(old, (LoanFact("boundary", DAY_NS, "accrue"),), as_of_ns=DAY_NS)
    with pytest.raises(ValueError, match="stale borrow rate"):
        evaluate(old, (LoanFact("stale", DAY_NS + 1, "accrue"),), as_of_ns=DAY_NS + 1)
    with pytest.raises(ValueError, match="stale borrow rate"):
        evaluate(old, (LoanFact("late-cut", DAY_NS + 1, "terms",
            terms=terms(available_at_ns=DAY_NS + 1)),), as_of_ns=DAY_NS + 1)
    with pytest.raises(ValueError, match="terms required"):
        evaluate(LoanPoint(BASE, 0), (LoanFact("draw", 0, "draw", count=1),), as_of_ns=0)


def test_nav_requires_explicit_fresh_currency_marks_not_a_usdt_peg():
    point = drawn()
    with pytest.raises(ValueError, match="missing currency mark"):
        net_value(point, wallet(), (), at_ns=0)
    with pytest.raises(ValueError, match="future or stale"):
        net_value(point, wallet(), marks(1), at_ns=0)
    with pytest.raises(ValueError, match="future or stale"):
        net_value(point, wallet(), marks(), at_ns=1)
    with pytest.raises(ValueError, match="conflicting currency quantum"):
        net_value(point, (CurrencyCount(Currency("BTC", ".001"), 100),), marks(), at_ns=0)
    nonpeg = (marks()[0], replace(marks()[1], value=Fraction(99, 100)))
    assert net_value(point, wallet(10_000), nonpeg, at_ns=0) == 19_800


def test_reconciliation_rejects_invented_pre_event_funding_and_wallet_flows():
    point = drawn()
    fact = LoanFact("pay", 0, "repay", count=100, available=wallet(100))
    events = evaluate(point, (fact,), as_of_ns=0)
    opening = observe("opening", 0, 0, 2_000_000, 10_000, 0, 10_000)
    post = observe("pay", 0, 0, 2_000_000, 9_900, 0, 10_100)
    with pytest.raises(AssertionError, match="pre-event available"):
        reconcile(events, opening=opening, observations=(post,))
    opening = observe("opening", 0, 100, 2_000_000, 10_000, 0, 10_100)
    bad = replace(post, available=wallet(1))
    with pytest.raises(AssertionError, match="observed wallet"):
        reconcile(events, opening=opening, observations=(bad,))


def test_typed_frozen_contracts_reject_float_bool_and_unsupported_economics():
    with pytest.raises(FrozenInstanceError):
        drawn().principal_count = 0
    with pytest.raises(TypeError, match="Fraction"):
        terms(rate=0.05)
    with pytest.raises(TypeError, match="integer"):
        LoanFact("bad", True, "accrue")
    for changes in ({"law": "effective_apy"}, {"period_ns": 360 * DAY_NS},
                    {"rounding": "ceiling"}, {"capitalizing": True}):
        with pytest.raises(ValueError, match="Actual/365"):
            terms(**changes)
    with pytest.raises(ValueError, match="repayment budget"):
        LoanFact("zero", 0, "repay", count=0)
    rows = list(wallet())
    fact = LoanFact("pay", 0, "repay", count=1, available=rows)
    rows.clear()
    assert fact.available == wallet()
