"""Hand-count witnesses for the independent source-only loan reference."""

from dataclasses import FrozenInstanceError, replace
from fractions import Fraction

import pytest

from tools.q121_runtime.campaign164_loan import (
    DAY_NS, Q, YEAR_NS, FinancialSnapshot, LoanAmounts, LoanPoint, LoanTerms,
    accrue, draw, expected, net_quote_count, repay,
)


# 2022-01-03 00:00 UTC; draw Jan 3 01:00, repay Jan 10 01:00 + 1 ns.
START = 1_641_168_000_000_000_000
HOUR = 3_600_000_000_000
DRAW = START + HOUR
REPAY = DRAW + 7 * DAY_NS + 1
DAILY = tuple(START + i * DAY_NS for i in range(1, 8))


def terms(**changes):
    return replace(LoanTerms(DRAW, REPAY, 5000 * Q), **changes)


def drawn(contract=None):
    contract = terms() if contract is None else contract
    return draw(LoanPoint(contract, contract.draw_at_ns), at_ns=contract.draw_at_ns).point


def pilot(*, cash=2000 * Q, budget=2000 * Q):
    return expected(terms(), accrual_times_ns=DAILY,
                    repayment_cash=FinancialSnapshot(REPAY, cash),
                    repayment_budget_count=budget)


def test_draw_proceeds_match_principal_and_do_not_create_nav_income():
    before = LoanPoint(terms(), DRAW)
    event = draw(before, at_ns=DRAW)
    assert event.proceeds_count == event.point.principal_count == 1000 * Q
    assert event.cash_delta_count == 1000 * Q
    assert event.nav_delta_count == 0
    assert net_quote_count(before, FinancialSnapshot(DRAW, 20_000 * Q)) == 20_000 * Q
    assert net_quote_count(event.point, FinancialSnapshot(DRAW, 21_000 * Q)) == 20_000 * Q
    assert before.principal_count == 0 and before.cursor_ns is None


def test_pilot_daily_rounding_differs_from_one_shot_by_one_count():
    events = pilot()
    assert len(events) == 9
    assert tuple(e.accrued_count for e in events[1:-1]) == (
        13_127_854, 13_698_630, 13_698_630, 13_698_630,
        13_698_630, 13_698_630, 13_698_630,
    )
    assert events[-1].accrued_count == 570_776
    assert events[-1].interest_paid_count == 95_890_410
    one_shot = expected(terms(), accrual_times_ns=(),
                        repayment_cash=FinancialSnapshot(REPAY, 2000 * Q),
                        repayment_budget_count=2000 * Q)
    assert one_shot[-1].accrued_count == 95_890_411
    assert sum(e.nav_delta_count for e in events) == -95_890_410


def test_full_repayment_pays_interest_and_principal_without_spending_surplus():
    event = pilot()[-1]
    assert event.interest_paid_count == 95_890_410
    assert event.principal_paid_count == 1000 * Q
    assert event.paid_count == 100_095_890_410
    assert 2000 * Q + event.cash_delta_count == 99_904_109_590
    assert event.point.principal_count == event.point.interest_count == 0
    assert event.point.repaid and event.point.cursor_ns == REPAY


def test_declared_principal_is_not_hard_coded_to_the_default():
    contract = LoanTerms(0, YEAR_NS, 300 * Q, principal_count=250 * Q)
    events = expected(contract, accrual_times_ns=(),
                      repayment_cash=FinancialSnapshot(YEAR_NS, 300 * Q),
                      repayment_budget_count=300 * Q)
    assert events[0].proceeds_count == 250 * Q
    assert events[-1].interest_paid_count == 1_250_000_000
    assert events[-1].principal_paid_count == 250 * Q


def test_capacity_500_rejects_1000_credit_without_mutating_opening_point():
    before = LoanPoint(terms(capacity_count=500 * Q), DRAW)
    with pytest.raises(ValueError, match="capacity"):
        draw(before, at_ns=DRAW)
    assert before.debt_count == 0 and not before.drawn
    with pytest.raises(ValueError, match="capacity"):
        expected(before.terms, accrual_times_ns=(),
                 repayment_cash=FinancialSnapshot(REPAY, 2000 * Q),
                 repayment_budget_count=2000 * Q)


def test_capacity_equal_to_principal_is_admitted():
    assert drawn(terms(capacity_count=1000 * Q)).principal_count == 1000 * Q


def test_500_cash_pays_interest_first_and_leaves_500_plus_paid_interest_principal():
    event = pilot(cash=500 * Q)[-1]
    assert event.interest_paid_count == 95_890_410
    assert event.principal_paid_count == 49_904_109_590
    assert event.point.principal_count == 50_095_890_410
    assert event.point.principal_count == 500 * Q + event.interest_paid_count
    assert event.point.interest_count == 0
    assert event.paid_count == 500 * Q
    assert 500 * Q + event.cash_delta_count == 0


def test_unpaid_interest_persists_without_any_principal_repayment():
    event = pilot(cash=10)[-1]
    assert event.interest_paid_count == 10 and event.principal_paid_count == 0
    assert event.point.principal_count == 1000 * Q
    assert event.point.interest_count == 95_890_400
    assert event.cash_delta_count == -10


def test_zero_cash_still_accrues_and_never_erases_debt():
    event = pilot(cash=0)[-1]
    assert event.accrued_count == 570_776
    assert event.paid_count == event.cash_delta_count == 0
    assert event.point.principal_count == 1000 * Q
    assert event.point.interest_count == 95_890_410


def test_explicit_budget_caps_payment_even_with_plenty_of_cash():
    event = pilot(cash=2000 * Q, budget=500 * Q)[-1]
    assert event.paid_count == 500 * Q
    assert event.point.principal_count == 50_095_890_410
    assert event.point.interest_count == 0
    assert 2000 * Q + event.cash_delta_count == 1500 * Q


def test_zero_budget_does_not_forgive_interest_or_principal():
    event = pilot(budget=0)[-1]
    assert event.paid_count == 0
    assert event.point.principal_count == 1000 * Q
    assert event.point.interest_count == 95_890_410


def test_repayment_accrues_elapsed_time_before_applying_even_a_tiny_payment():
    point = drawn(LoanTerms(0, DAY_NS, 1000 * Q))
    event = repay(point, FinancialSnapshot(DAY_NS, 1), budget_count=1, cursor_ns=0)
    assert event.accrued_count == 13_698_630
    assert event.interest_paid_count == 1 and event.principal_paid_count == 0
    assert event.point.interest_count == 13_698_629
    assert event.point.principal_count == 1000 * Q


def test_half_even_rounds_exact_half_counts_down_and_up_without_float():
    # 10 or 30 principal counts for a year earn exactly 0.5 or 1.5 counts.
    for principal, interest in ((10, 0), (30, 2)):
        point = drawn(LoanTerms(0, YEAR_NS, principal, principal_count=principal))
        event = accrue(point, at_ns=YEAR_NS, cursor_ns=0)
        assert event.accrued_count == interest
        terminal = repay(event.point, FinancialSnapshot(YEAR_NS, 100),
                         budget_count=100, cursor_ns=YEAR_NS)
        assert terminal.accrued_count == 0
        assert terminal.interest_paid_count == interest


def test_each_event_rounds_independently_and_fractional_dust_is_not_carried():
    contract = LoanTerms(0, 2 * YEAR_NS, 10, principal_count=10)
    point = drawn(contract)
    first = accrue(point, at_ns=YEAR_NS, cursor_ns=0)
    second = accrue(first.point, at_ns=2 * YEAR_NS, cursor_ns=YEAR_NS)
    combined = accrue(point, at_ns=2 * YEAR_NS, cursor_ns=0)
    assert first.accrued_count == second.accrued_count == 0
    assert combined.accrued_count == 1


def test_accrued_interest_is_not_capitalized():
    contract = LoanTerms(0, 2 * YEAR_NS, 1000 * Q)
    first = accrue(drawn(contract), at_ns=YEAR_NS, cursor_ns=0)
    second = accrue(first.point, at_ns=2 * YEAR_NS, cursor_ns=YEAR_NS)
    assert first.accrued_count == second.accrued_count == 50 * Q
    assert second.point.principal_count == 1000 * Q
    assert second.point.interest_count == 100 * Q


def test_separate_cash_snapshots_do_not_change_accrual_or_infer_trading():
    point = drawn()
    assert net_quote_count(point, FinancialSnapshot(DRAW, 17 * Q)) == -983 * Q
    assert net_quote_count(point, FinancialSnapshot(DRAW, 1000 * Q)) == 0
    assert point.interest_count == 0 and point.cursor_ns == DRAW
    low, high = pilot(cash=500 * Q), pilot(cash=2000 * Q)
    assert low[:-1] == high[:-1]
    assert low[-1].point.debt_count > 0 and high[-1].point.debt_count == 0
    with pytest.raises(ValueError, match="event clock"):
        net_quote_count(point, FinancialSnapshot(DRAW + 1, 1000 * Q))


def test_wrong_financial_law_rate_day_basis_capitalization_and_quantum_reject():
    changes = ({"law": "effective_apy"}, {"rate": Fraction(1, 10)}, {"rate": 0.05},
               {"year_ns": 360 * DAY_NS}, {"capitalizing": True},
               {"quote_quantum": Fraction(1, 100)})
    for change in changes:
        with pytest.raises(ValueError, match="simple 5%"):
            terms(**change)


def test_terms_reject_negative_fractional_boolean_and_reversed_clocks_or_amounts():
    for field in ("draw_at_ns", "repay_at_ns", "capacity_count", "principal_count"):
        for invalid in (-1, Fraction(1, 2), 1.0, True):
            with pytest.raises(ValueError, match="nonnegative integer"):
                terms(**{field: invalid})
    with pytest.raises(ValueError, match="precedes draw"):
        terms(repay_at_ns=DRAW - 1)
    with pytest.raises(ValueError, match="positive"):
        terms(principal_count=0)


def test_snapshot_and_budget_reject_invalid_cash_and_amount_types():
    for invalid in (-1, 0.5, True):
        with pytest.raises(ValueError, match="nonnegative integer"):
            FinancialSnapshot(REPAY, invalid)
        with pytest.raises(ValueError, match="nonnegative integer"):
            FinancialSnapshot(invalid, 0)
        with pytest.raises(ValueError, match="budget_count"):
            repay(drawn(), FinancialSnapshot(REPAY, 2000 * Q),
                  budget_count=invalid, cursor_ns=DRAW)
        with pytest.raises(ValueError, match="nonnegative integer"):
            LoanAmounts(drawn(), interest_paid_count=invalid)


def test_repeated_draw_and_repayment_attempts_reject_including_zero_cash():
    point = drawn()
    with pytest.raises(ValueError, match="repeated draw"):
        draw(point, at_ns=DRAW)
    terminal = pilot(cash=0)[-1].point
    with pytest.raises(ValueError, match="already attempted"):
        repay(terminal, FinancialSnapshot(REPAY, 2000 * Q),
              budget_count=2000 * Q, cursor_ns=REPAY)
    with pytest.raises(ValueError, match="already attempted"):
        accrue(terminal, at_ns=REPAY, cursor_ns=REPAY)


def test_accrual_and_repayment_require_draw():
    point = LoanPoint(terms(), DRAW)
    with pytest.raises(ValueError, match="draw required"):
        accrue(point, at_ns=DRAW + 1, cursor_ns=DRAW)
    with pytest.raises(ValueError, match="draw required"):
        repay(point, FinancialSnapshot(REPAY, 2000 * Q),
              budget_count=2000 * Q, cursor_ns=DRAW)


def test_wrong_draw_or_repayment_clock_rejects():
    before = LoanPoint(terms(), DRAW - 1)
    with pytest.raises(ValueError, match="declared monotone clock"):
        draw(before, at_ns=DRAW - 1)
    with pytest.raises(ValueError, match="declared clock"):
        repay(drawn(), FinancialSnapshot(REPAY - 1, 2000 * Q),
              budget_count=2000 * Q, cursor_ns=DRAW)


def test_stale_cursor_rejects_for_accrual_and_repayment():
    point = accrue(drawn(), at_ns=DAILY[0], cursor_ns=DRAW).point
    with pytest.raises(ValueError, match="stale accrual cursor"):
        accrue(point, at_ns=DAILY[1], cursor_ns=DRAW)
    with pytest.raises(ValueError, match="stale accrual cursor"):
        repay(point, FinancialSnapshot(REPAY, 2000 * Q),
              budget_count=2000 * Q, cursor_ns=DRAW)
    assert point.cursor_ns == DAILY[0] and point.interest_count == 13_127_854


def test_nonmonotone_duplicate_and_post_repayment_accrual_clocks_reject():
    point = drawn()
    with pytest.raises(ValueError, match="monotone"):
        accrue(point, at_ns=DRAW - 1, cursor_ns=DRAW)
    with pytest.raises(ValueError, match="strictly advance"):
        accrue(point, at_ns=DRAW, cursor_ns=DRAW)
    with pytest.raises(ValueError, match="no later than repayment"):
        accrue(point, at_ns=REPAY + 1, cursor_ns=DRAW)
    for clocks in ((DAILY[1], DAILY[0]), (DAILY[0], DAILY[0])):
        with pytest.raises(ValueError):
            expected(terms(), accrual_times_ns=clocks,
                     repayment_cash=FinancialSnapshot(REPAY, 2000 * Q),
                     repayment_budget_count=2000 * Q)


def test_event_clocks_and_cursors_reject_negative_noninteger_or_boolean_values():
    for invalid in (-1, 0.5, True):
        with pytest.raises(ValueError, match="at_ns"):
            draw(LoanPoint(terms(), DRAW), at_ns=invalid)
        with pytest.raises(ValueError, match="at_ns"):
            accrue(drawn(), at_ns=invalid, cursor_ns=DRAW)
        with pytest.raises(ValueError, match="cursor_ns"):
            accrue(drawn(), at_ns=DAILY[0], cursor_ns=invalid)
        with pytest.raises(ValueError, match="cursor_ns"):
            repay(drawn(), FinancialSnapshot(REPAY, 2000 * Q),
                  budget_count=2000 * Q, cursor_ns=invalid)


def test_same_clock_draw_and_repayment_has_no_interest():
    contract = LoanTerms(DRAW, DRAW, 1000 * Q)
    events = expected(contract, accrual_times_ns=(),
                      repayment_cash=FinancialSnapshot(DRAW, 1000 * Q),
                      repayment_budget_count=1000 * Q)
    assert events[-1].accrued_count == events[-1].interest_paid_count == 0
    assert events[-1].principal_paid_count == 1000 * Q
    assert events[-1].point.debt_count == 0


def test_points_reject_forged_debt_and_stale_internal_cursor():
    point = drawn()
    with pytest.raises(ValueError, match="stale cursor"):
        replace(point, cursor_ns=DRAW - 1)
    with pytest.raises(ValueError, match="only at repayment"):
        replace(point, principal_count=500 * Q)
    with pytest.raises(ValueError, match="nonnegative integer"):
        replace(point, interest_count=-1)
    with pytest.raises(ValueError, match="no cursor or debt"):
        LoanPoint(terms(), DRAW, interest_count=1)


def test_outputs_and_inputs_are_immutable_and_prior_points_are_preserved():
    events = pilot()
    assert isinstance(events, tuple)
    assert events[0].point.interest_count == 0
    assert events[1].point.interest_count == 13_127_854
    with pytest.raises(FrozenInstanceError):
        events[-1].point.principal_count = 0
    with pytest.raises(FrozenInstanceError):
        events[-1].interest_paid_count = 0
    with pytest.raises(FrozenInstanceError):
        events[-1].point.terms.rate = Fraction(1, 10)
    snapshot = FinancialSnapshot(REPAY, 500 * Q)
    with pytest.raises(FrozenInstanceError):
        snapshot.available_cash_count = 2000 * Q
