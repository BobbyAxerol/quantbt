"""Literal actual-shaped cold buffers, never a native call or matching fixture."""

from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialReplayRequest
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.core.package_execution import (
    PackageExecutionBundle, PackageFinancial, PackagePlan, PackageResource, PackageTrade,
)
from tools.q121_runtime.stage2164_loan import DAY_NS, YEAR_NS
from tools.q121_runtime.stage2164_loan_actual import LoanWitness, UnsupportedLoanPath

HOUR = 3_600_000_000_000
DRAW = HOUR
FIRST, SECOND = DRAW + DAY_NS, DRAW + 2 * DAY_NS
REPAY = SECOND + 3_000_000
# Supplied generated identities, unrelated to the request's 50001/50003 templates.
DRAW_ID, REPAY_ID = (1 << 57) + 113, (1 << 57) + 929


def event(identity, kind, payload, at, **values):
    return CarryEvent(identity, kind, payload, at, at, 7, identity,
                      received_at=at, **values)


def trade(node, symbol, side, at, **values):
    command = OrderExecutionCommand(command_id=node * 10_000, action="place", order_id=node * 10_000,
        task_id=node, revision_id=1, account=0, symbol=symbol, side=side, style="market", tif="ioc",
        demand_unit="lots", demand_count=1, reduce_only=False, post_only=False)
    return PackageTrade(node_id=node, command=command, not_before=at, **values)


def request(base=1, principal=10_950, *, repay_at=REPAY, budget=20_000):
    borrow = PackageFinancial(node_id=1, event=event(50_001, "borrow", (0, base, principal), 0),
                              not_before=DRAW)
    repayment = PackageFinancial(node_id=3, event=event(50_003, "repay", (0, base, budget, 1, 1), 0),
                                 after=(1,), not_before=repay_at)
    sale = trade(2, base - 1, -1, DRAW + 1_000_000, after=(1,),
                 resource=PackageResource(from_node=1, account=0, currency=base, maximum_count=principal))
    plans = (PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=DRAW,
                        deadline_at=repay_at + 2, policy="concurrent", nodes=(borrow, sale, repayment),
                        maximum_attempts=1),
             PackagePlan(package_id=2, profile_revision=1, account=0, starts_at=DRAW,
                        deadline_at=repay_at + 2, policy="concurrent",
                        nodes=(trade(11, 2 - base, 1, DRAW),
                               trade(12, 2 - base, -1, SECOND, after=(11,))), maximum_attempts=1))
    events = (event(100, "borrow_terms", (0, base, YEAR_NS, 0, 20_000, 0, YEAR_NS), 0,
                    rate="0.05", law="nominal_apr"),
              event(101, "accrue", (0, base, 0), FIRST),
              event(102, "accrue", (0, base, 0), SECOND),
              replace(event(400, "fx", (base, DAY_NS), FIRST + 1, reference="100"),
                      available_at=FIRST + 2, received_at=FIRST + 2))
    # The unexecuted envelope exposes only fields used by this cold adapter.
    orders = NS(profile=NS(submit_latency_ns=0, feedback_latency_ns=0),
                package_bundle=PackageExecutionBundle(plans=plans))
    return FinancialReplayRequest(accounts=(0,),
        currencies=tuple(FinancialCurrency("0.00000001", principal_limit=20_000 if i == base else 0)
                         for i in range(3)), operations=(), as_of=repay_at + 2, reporting_currency=0,
        fx=(None, None, None), opening_balances=((0, 0, (2_000_000, 0, 0, 0, 0, 0, 0)),),
        carry_bundle=CarryBundle(events), order_bundle=orders, retention="audit",
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(repay_at + 2,), capture_events=True))


def native(base=1, *, paid=10_954, shortfall=False, principal=10_950, daily=2,
           draw_id=DRAW_ID, repay_id=REPAY_ID, repay_at=REPAY, repay_accrual=0):
    # Each 10950-count daily interval earns 1.5 counts, independently rounded to 2.
    # Requested repayment is debt, not the 20000-count package budget.
    rows = ((100, 0, 0, 0, base, 0, 0, 0, 1),
            (draw_id, DRAW, DRAW, 0, base, 0, principal, principal, 0),
            (101, FIRST, FIRST, 0, base, principal, daily, 0, 0),
            (400, FIRST + 1, FIRST + 2, -1, base, 0, 0, 0, 1),
            (102, SECOND, SECOND, 0, base, principal, daily, 0, 0),
            (repay_id, repay_at, repay_at, 0, base, 0, paid,
             principal + 2 * daily + repay_accrual, 2 if shortfall else 0))
    packages = NS(
        leg_ids=np.asarray(((1, 1), (1, 2), (1, 3), (2, 11), (2, 12)), dtype=np.uint64).ravel(),
        leg_dispositions=["APPLIED", "FILLED", "TERMINAL_PARTIAL" if shortfall else "APPLIED",
                          "FILLED", "FILLED"],
        trace_ids=np.asarray(((1, 1, 0),) * 3 + ((1, 3, 0),) * 3, dtype=np.uint64).ravel(),
        trace_valid=np.asarray(((True, True, False),) * 6, dtype=bool).ravel(),
        trace_values=np.asarray(((DRAW, 0), (DRAW, principal), (DRAW, 0),
                                 (repay_at, 0), (repay_at, 20_000), (repay_at, 0)), dtype=np.int64).ravel(),
        trace_kinds=["FINANCIAL_REQUEST", "FINANCIAL_EFFECTIVE", "FINANCIAL_FEEDBACK"] * 2)
    return NS(carry_trace=np.asarray(rows, dtype=np.int64).ravel(), order_execution=NS(packages=packages))


def observe(witness, identity, at, available=0, **values):
    source, sequence = (7, identity) if identity < 1 << 56 else ((1 << 63) | identity, 0)
    arguments = dict(identity=identity, clocks=(at,) * 4, source=source, sequence=sequence,
                     available_base_count=available)
    arguments.update(values)
    return witness.observe(**arguments)


def prefix(witness, draw_id=DRAW_ID):
    assert observe(witness, 100, 0)
    assert observe(witness, draw_id, DRAW)
    assert observe(witness, 101, FIRST)
    assert observe(witness, 102, SECOND)


def change_event(value, identity, **values):
    return replace(value, carry_bundle=replace(value.carry_bundle, events=tuple(
        replace(row, **values) if row.event_id == identity else row for row in value.carry_bundle.events)))


def change_node(value, node_id, **values):
    plans = value.order_bundle.package_bundle.plans
    plan = replace(plans[0], nodes=tuple(replace(node, **values) if node.node_id == node_id else node
                                        for node in plans[0].nodes))
    return replace(value, order_bundle=NS(profile=value.order_bundle.profile,
        package_bundle=replace(value.order_bundle.package_bundle, plans=(plan, plans[1]))))


@pytest.mark.parametrize("base", [1, 2])
def test_tiny_main_audit_golden_two_plans_and_reserved_inclusive_counts(base):
    value = request(base)
    assert tuple(len(plan.nodes) for plan in value.order_bundle.package_bundle.plans) == (3, 2)
    witness = LoanWitness(value, native(base, paid=100, shortfall=True))
    # Independent pre-event wallet facts; repayment has no reserved base.
    rows = ((100, 0, 0, 0, 0, 0, 0),
            (DRAW_ID, DRAW, 0, 0, 10_950, 10_950, 0),
            (101, FIRST, 60, 40, 10_952, 10_950, 2),
            (102, SECOND, 25, 75, 10_954, 10_950, 4),
            (REPAY_ID, REPAY, 100, 0, 10_854, 10_850, 4))
    for identity, at, available, reserved, debt, asset_delta, interest in rows:
        assert observe(witness, identity, at, available_base_count=available + reserved)
        assert (witness.point.debt_count, witness.asset_delta_count,
                witness.base_currency, witness.interest_count_total) == (debt, asset_delta, base, interest)
    assert witness.point.principal_count == 10_854 and witness.point.interest_count == 0
    witness.complete()


@pytest.mark.parametrize("base", [1, 2])
def test_base_draw_daily_rounding_and_interest_first_full_repayment(base):
    witness = LoanWitness(request(base), native(base))
    assert witness.base_currency == base and type(witness.base_currency) is int
    assert witness.point.cursor_ns is None and witness.asset_delta_count == 0
    assert observe(witness, 100, 0)
    assert observe(witness, DRAW_ID, DRAW)
    assert witness.point.principal_count == witness.asset_delta_count == 10_950
    assert observe(witness, 101, FIRST)
    assert witness.point.interest_count == witness.interest_count_total == 2
    before = witness.point
    assert witness.observe(400, (FIRST + 2, FIRST + 1, FIRST + 2, FIRST + 2), 7, 400, 123) is False
    assert witness.point is before  # FX/spot observations never accrue or move the cursor.
    assert observe(witness, 102, SECOND)
    assert witness.interest_count_total == 4  # A single two-day accrual would be 3.
    assert observe(witness, REPAY_ID, REPAY, 20_000)
    assert witness.point.debt_count == 0 and witness.point.cursor_ns == REPAY
    assert witness.asset_delta_count == -4 and witness.interest_count_total == 4
    assert witness.complete() is None


@pytest.mark.parametrize("paid,principal,interest", [
    (0, 10_950, 4), (1, 10_950, 3), (100, 10_854, 0),
])
def test_partial_and_zero_repayment_complete_without_forgiving_residual_debt(paid, principal, interest):
    witness = LoanWitness(request(), native(paid=paid, shortfall=True))
    prefix(witness)
    assert observe(witness, REPAY_ID, REPAY, paid)
    assert (witness.point.principal_count, witness.point.interest_count) == (principal, interest)
    assert witness.asset_delta_count == 10_950 - paid
    assert witness.interest_count_total == 4
    witness.complete()


def test_daily_half_counts_round_down_without_carrying_fractional_dust():
    witness = LoanWitness(request(principal=3650), native(principal=3650, daily=0, paid=3650))
    prefix(witness)
    assert witness.point.interest_count == witness.interest_count_total == 0
    assert observe(witness, REPAY_ID, REPAY, 3650)
    assert witness.asset_delta_count == 0  # Combining two daily 0.5 counts would charge 1.
    witness.complete()


def test_repayment_accrues_its_own_interval_before_paying_booked_interest():
    at = SECOND + DAY_NS
    witness = LoanWitness(request(repay_at=at), native(repay_at=at, repay_accrual=2, paid=10_956))
    prefix(witness)
    assert witness.interest_count_total == 4
    assert observe(witness, REPAY_ID, at, 10_956)
    assert witness.interest_count_total == 6 and witness.point.debt_count == 0
    assert witness.asset_delta_count == -6
    witness.complete()


def test_repayment_budget_is_not_debt_forgiveness_or_a_shortfall_when_funded():
    output = native(paid=100)
    output.carry_trace.reshape(-1, 9)[-1, 7] = 100
    output.order_execution.packages.trace_values.reshape(-1, 2)[4, 1] = 100
    witness = LoanWitness(request(budget=100), output)
    prefix(witness)
    assert observe(witness, REPAY_ID, REPAY, 20_000)
    assert witness.point.principal_count == 10_854 and witness.point.interest_count == 0
    assert witness.asset_delta_count == 10_850
    witness.complete()


def test_actual_identity_is_not_template_id_namespace_offset_or_expected_amount():
    actual_draw, actual_repay = (1 << 57) + 71_113, (1 << 57) + 98_929
    witness = LoanWitness(request(), native(draw_id=actual_draw, repay_id=actual_repay))
    assert observe(witness, 50_001, DRAW) is False
    assert observe(witness, DRAW_ID, DRAW) is False
    prefix(witness, actual_draw)
    assert observe(witness, actual_repay, REPAY, 10_954)
    witness.complete()


def test_completeness_requires_terms_accruals_and_repayment_not_just_zero_opening_debt():
    witness = LoanWitness(request(), native())
    with pytest.raises(AssertionError, match="missing committed"):
        witness.complete()
    with pytest.raises(AssertionError, match="unordered"):
        observe(witness, DRAW_ID, DRAW)
    prefix(witness)
    with pytest.raises(AssertionError, match="missing committed"):
        witness.complete()


@pytest.mark.parametrize("values", [
    {"clocks": (DRAW + 1,) * 4}, {"clocks": (DRAW, DRAW, DRAW, DRAW + 1)},
    {"source": 7}, {"source": (1 << 63) | (DRAW_ID + 1)}, {"sequence": 1},
])
def test_wrong_clock_source_and_sequence_leave_state_unchanged(values):
    witness = LoanWitness(request(), native())
    observe(witness, 100, 0)
    before = witness.point
    with pytest.raises(AssertionError, match="clocks differ|source/sequence"):
        observe(witness, DRAW_ID, DRAW, **values)
    assert witness.point is before and witness.asset_delta_count == witness.interest_count_total == 0
    assert observe(witness, DRAW_ID, DRAW)
    with pytest.raises(AssertionError, match="duplicate"):
        observe(witness, DRAW_ID, DRAW)


def test_external_source_drift_is_not_accepted_as_internal_source():
    witness = LoanWitness(request(), native())
    with pytest.raises(AssertionError, match="source/sequence"):
        observe(witness, 100, 0, sequence=101)
    assert witness.point.terms is None
    assert observe(witness, 100, 0)


@pytest.mark.parametrize("invalid", [None, -1, True, 1.0])
def test_available_base_is_required_exact_and_cannot_be_replaced_by_quote_cash(invalid):
    witness = LoanWitness(request(), native(paid=0, shortfall=True))
    prefix(witness)
    before = witness.point
    with pytest.raises(ValueError, match="available_base_count"):
        observe(witness, REPAY_ID, REPAY, invalid)
    assert witness.point is before
    assert observe(witness, REPAY_ID, REPAY, 0)
    witness.complete()


def test_unrelated_unknown_observation_does_not_mutate_and_repay_uses_pre_event_base_only():
    witness = LoanWitness(request(), native(paid=100, shortfall=True))
    assert observe(witness, 999, 0) is False
    prefix(witness)
    before = witness.point
    with pytest.raises(AssertionError, match="independent exact arithmetic"):
        observe(witness, REPAY_ID, REPAY, 0)  # A post-payment balance cannot prove the debit.
    assert witness.point is before and witness.asset_delta_count == 10_950
    assert observe(witness, REPAY_ID, REPAY, 100)


@pytest.mark.parametrize("column,value", [(3, 1), (4, 0), (5, 1), (6, 10_951), (7, 10_949), (8, 3)])
def test_native_draw_account_currency_amount_requested_and_disposition_are_checked(column, value):
    output = native()
    output.carry_trace.reshape(-1, 9)[1, column] = value
    witness = LoanWitness(request(), output)
    observe(witness, 100, 0)
    before = witness.point
    with pytest.raises(AssertionError, match="independent exact arithmetic"):
        observe(witness, DRAW_ID, DRAW)
    assert witness.point is before and witness.asset_delta_count == 0


@pytest.mark.parametrize("column,value", [(6, 101), (7, 10_953), (8, 0)])
def test_partial_repayment_trace_cannot_change_paid_requested_or_shortfall(column, value):
    output = native(paid=100, shortfall=True)
    output.carry_trace.reshape(-1, 9)[-1, column] = value
    witness = LoanWitness(request(), output)
    prefix(witness)
    before = witness.point
    with pytest.raises(AssertionError, match="independent exact arithmetic"):
        observe(witness, REPAY_ID, REPAY, available_base_count=100)
    assert witness.point is before and witness.asset_delta_count == 10_950


def test_terminal_only_rounding_cannot_replace_the_explicit_per_event_accruals():
    output = native()
    output.carry_trace.reshape(-1, 9)[4, 6] = 1
    witness = LoanWitness(request(), output)
    observe(witness, 100, 0)
    observe(witness, DRAW_ID, DRAW)
    observe(witness, 101, FIRST)
    with pytest.raises(AssertionError, match="independent exact arithmetic"):
        observe(witness, 102, SECOND)
    assert witness.point.cursor_ns == FIRST and witness.interest_count_total == 2


def test_bound_buffers_are_copied_without_mutating_or_following_later_native_edits():
    value, output = request(), native()
    before = output.carry_trace.copy()
    witness = LoanWitness(value, output)
    assert np.array_equal(output.carry_trace, before)
    output.carry_trace[:] = 0
    output.order_execution.packages.leg_dispositions[2] = "REJECTED_OR_UNFILLED"
    prefix(witness)
    assert observe(witness, REPAY_ID, REPAY, 10_954)
    witness.complete()


@pytest.mark.parametrize("index,status", [(0, "REJECTED_OR_UNFILLED"), (2, "REJECTED_OR_UNFILLED")])
def test_rejected_financial_nodes_do_not_manufacture_an_accepted_witness(index, status):
    output = native()
    output.order_execution.packages.leg_dispositions[index] = status
    with pytest.raises(UnsupportedLoanPath, match="accepted draw"):
        LoanWitness(request(), output)


def test_package_shortfall_disposition_must_agree_with_actual_partial_payment():
    output = native(paid=100, shortfall=True)
    output.order_execution.packages.leg_dispositions[2] = "APPLIED"
    witness = LoanWitness(request(), output)
    prefix(witness)
    with pytest.raises(AssertionError, match="package repayment disposition"):
        observe(witness, REPAY_ID, REPAY, 100)
    assert witness.point.principal_count == 10_950


@pytest.mark.parametrize("fault", ["clock", "count", "node", "valid", "missing", "duplicate"])
def test_effective_package_trace_is_required_and_cannot_supply_guessed_identity(fault):
    output = native()
    package = output.order_execution.packages
    if fault == "clock":
        package.trace_values.reshape(-1, 2)[1, 0] += 1
    elif fault == "count":
        package.trace_values.reshape(-1, 2)[1, 1] += 1
    elif fault == "node":
        package.trace_ids.reshape(-1, 3)[1, 1] = 2
    elif fault == "valid":
        package.trace_valid.reshape(-1, 3)[1, 1] = False
    elif fault == "missing":
        package.trace_kinds[1] = "FINANCIAL_REQUEST"
    else:
        package.trace_kinds[2] = "FINANCIAL_EFFECTIVE"
    with pytest.raises(AssertionError, match="effective|financial"):
        LoanWitness(request(), output)


@pytest.mark.parametrize("fault", ["duplicate", "missing", "ambiguous", "namespace", "extra", "order"])
def test_native_carry_identity_clock_and_order_are_bound_without_outcome_matching(fault):
    output = native()
    rows = output.carry_trace.reshape(-1, 9)
    if fault == "duplicate":
        rows[1, 0] = 100
    elif fault == "missing":
        output.carry_trace = rows[1:].ravel()
    elif fault == "ambiguous":
        rows[-1, 1:3] = DRAW
    elif fault == "namespace":
        rows[1, 0] = 12345
    elif fault == "extra":
        output.carry_trace = np.vstack((rows, ((1 << 57) + 444, REPAY, REPAY, 0, 1, 0, 0, 0, 0))).ravel()
    else:
        output.carry_trace = rows[[0, 2, 1, 3, 4, 5]].ravel()
    with pytest.raises(AssertionError):
        LoanWitness(request(), output)


@pytest.mark.parametrize("field,value", [
    ("carry_trace", None), ("carry_trace", np.zeros(9, dtype=float)),
    ("carry_trace", np.zeros((9, 2), dtype=np.int64)),
    ("trace_valid", np.ones(18, dtype=np.uint64)),
    ("trace_values", np.zeros(11, dtype=np.int64)),
])
def test_missing_wrong_dtype_shape_or_mask_buffers_fail_closed(field, value):
    output = native()
    owner = output if field == "carry_trace" else output.order_execution.packages
    setattr(owner, field, value)
    with pytest.raises(ValueError, match="buffer"):
        LoanWitness(request(), output)


@pytest.mark.parametrize("values", [
    {"rate": "0.06"}, {"law": "effective_apy"}, {"revision": 1},
    {"fees": ((1, 1, 7),)}, {"available_at": 1},
    {"payload": (0, 1, 360 * DAY_NS, 0, 20_000, 0, YEAR_NS)},
    {"payload": (0, 1, YEAR_NS, 1, 20_000, 0, YEAR_NS)},
    {"payload": (0, 1, YEAR_NS, 0, 20_000, 1, YEAR_NS)},
    {"payload": (0, 1, YEAR_NS, 0, 20_000, 0, YEAR_NS, 1)},
    {"payload": (0, 1, YEAR_NS, 0, 20_000, 0, FIRST)},
])
def test_revised_or_different_terms_and_loan_fees_fail_explicitly(values):
    with pytest.raises(UnsupportedLoanPath):
        LoanWitness(change_event(request(), 100, **values), native())


@pytest.mark.parametrize("kind,payload", [("accrue", (0, 1, 1)), ("recall", (0, 1)),
                                         ("borrow", (0, 1, 1)), ("unknown", (0, 1, 0)),
                                         ("accrue", (1, 1, 0)), ("accrue", (0, 2, 0))])
def test_unknown_capitalizing_recall_extra_draw_or_foreign_loan_events_fail(kind, payload):
    with pytest.raises(UnsupportedLoanPath):
        LoanWitness(change_event(request(), 101, kind=kind, payload=payload), native())


def test_duplicate_requested_identity_or_second_rate_vintage_is_unsupported():
    value = request()
    term = value.carry_bundle.events[0]
    for extra in (term, replace(term, event_id=103, source_sequence=103)):
        changed = replace(value, carry_bundle=replace(value.carry_bundle,
                          events=value.carry_bundle.events + (extra,)))
        with pytest.raises(UnsupportedLoanPath, match="duplicate requested|one fixed"):
            LoanWitness(changed, native())


def test_quote_loan_other_account_opening_debt_and_wrong_rounding_are_unsupported():
    value = request()
    with pytest.raises(UnsupportedLoanPath, match="base currency"):
        LoanWitness(change_node(value, 1, event=replace(value.order_bundle.package_bundle.plans[0].nodes[0].event,
                                                       payload=(0, 0, 10_950))), native())
    with pytest.raises(UnsupportedLoanPath, match="account 0"):
        LoanWitness(replace(value, accounts=(1,)), native())
    with pytest.raises(UnsupportedLoanPath, match="account 0"):
        LoanWitness(replace(value, accounts=(False,)), native())
    with pytest.raises(UnsupportedLoanPath, match="opening without debt"):
        LoanWitness(replace(value, opening_balances=((0, 1, (0, 0, 0, 1, 0, 0, 0)),)), native())
    currencies = (value.currencies[0], replace(value.currencies[1], rounding="ceiling"), value.currencies[2])
    with pytest.raises(UnsupportedLoanPath, match="half_even"):
        LoanWitness(replace(value, currencies=currencies), native())


@pytest.mark.parametrize("flags", [(0, 1), (1, 0)])
def test_principal_first_or_nonpartial_repayment_is_outside_the_frozen_contract(flags):
    value = request()
    repayment = value.order_bundle.package_bundle.plans[0].nodes[2]
    value = change_node(value, 3, event=replace(repayment.event, payload=(0, 1, 20_000, *flags)))
    with pytest.raises(UnsupportedLoanPath, match="interest-first partial"):
        LoanWitness(value, native())
