"""Source-frozen gap tests only, to be run by the parent's serial native worker.

Planned: 22 simulate/native-batch attempts (U05=4, U06=11, U07=7), including
five ValueError paths; zero explicit feedback-session factories or retries.
No U04 or U05/U06/U07 main account is rerun. Builders/expectations are unchanged.
U05 invalid marks retain a current-capability blocker: active recovery stops
with a committed partial, not a successful terminal unavailable-risk report.
"""

from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction

import pytest

from quantbt import QuantBTEndpoint
from tools.q121_runtime.request164.u04_u05 import recovery_cases
from tools.q121_runtime.request164.u06 import cases as quota_cases
from tools.q121_runtime.u07164 import cases as successor_cases
from tools.q121_runtime.final164.u07_prefix import unavailable_prefix

from risk_carry_assertions import (
    account, checkpoint, journal, near, order, reports, reservation, risk, snapshots,
)


DAY = 86_400_000_000_000
IM_REJECTION = "order risk initial deficit requires a nonreversing risk reduction"
UNAVAILABLE = "order risk valuation/profile unavailable"
U05_OPEN = (700, 0, 0, 200, 0, 0, 0)
U05_PARTIAL = (650, 25, 0, 200, 0, 0, 0)
U07_OPEN = (2500, 0, 0, 0, 0, 0, 0)
U05_REPORTS = [
    (100000, 100000, 1, 1, (8, 8, 8), (2, 0, 2, 0, 0), None),
    (100000, 100000, 1, 3, (10, 10, 10), (2, 1, 1, 0, 1), None),
]
U07_PREFIX = [
    (10000, 10000, 1, 1, (1, 1, 1), (2, 0, 2, 0, 0), None),
    (200000, 200000, 1, 2, (2, 2, 2), (0, 0, 0, 1, 0), IM_REJECTION),
]
U07_REJECT_AMEND = (10000, 10001, 1, 2, (3, 3, 3), (2, 0, 2, 0, 0), IM_REJECTION)


def _case(builder, key):
    case, = [case for case in builder() if case.key == key]
    assert case.comparison == "EXACT_COUNTS_LOTS_IDS_CLOCKS_RISK_SUPPORT_ABS_1E_8_REL_1E_12"
    return case


def _endpoint(request):
    if request.order_bundle is None:
        return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    return QuantBTEndpoint.event_driven(input_mode="orders", backend="rust", profile="audit",
                                      accounting_backend="native_currency_v1")


def _complete(endpoint, request):
    result = endpoint.simulate(financial_request=request)
    assert result.native.status == "COMPLETE"
    assert result.metadata["backend"] == "rust"
    assert result.metadata["financial_contract"] == "native_currency_v1"
    assert result.metadata["matching_certified"] is False
    assert result.metadata["retention"] == "audit"
    assert not result.native.valuation_issues
    assert endpoint.full_report() == result.summary()
    return result


def _recovery_state(native):
    account(native, U05_PARTIAL, -1, 10)
    reservation(native, [(100000, 25)])
    output = native.order_execution
    assert output.command_count == 1 and output.order_count == 1
    reports(output, U05_REPORTS, [25])
    order(output, 100000, revision=1, total=2, price=10,
          quantities=(2, 2, 1, 1, 1, 0, 0, 1), lifecycle=3)
    assert output.order_flags.reshape(-1, 2).tolist() == [[True, False]]
    journal(native, U05_OPEN, U05_PARTIAL, fills=((10, -2, -1, 25, 10),))
    # Fee25 counts is an expense; the unfilled fee25 reserve and debt200 survive.
    assert sum(U05_PARTIAL[:3]) == 700 - 25
    assert Fraction(sum(U05_PARTIAL[:3]) - 200, 100) == Fraction("4.75")


def _recovery_prefix(rows):
    checkpoint(rows, 7, U05_OPEN, -2, "5")
    checkpoint(rows, 9, (650, 50, 0, 200, 0, 0, 0), -2, "5")
    checkpoint(rows, 10, U05_PARTIAL, -1, "4.75")
    shock, = [row for row in rows if row["event"] == 500]
    assert shock["clock"] == (5, 5, 5, 8) and shock["wallet"] == U05_OPEN
    for row in rows:
        if row["clock"][0] < 8:
            assert row["wallet"] == U05_OPEN and row["lots"] == -2
        if row["clock"][0] < 10:
            assert row["lots"] == -2
    opportunity, = [row for row in rows if row["event"] == 503]
    assert opportunity["clock"] == (10, 10, 10, 10)
    assert opportunity["lots"] == -2, "liquidity observation is not the committed fill"


def test_u05_later_committed_mark_retains_partial_fill_debt_and_remaining_deficit():
    case = _case(recovery_cases, "U05-late-mark-deficit")
    request = case.request
    assert request.as_of == 20 and request.risk_request.profiles[0].revision == 3
    mark, = request.carry_bundle.events
    assert (mark.event_id, mark.economic_at, mark.available_at, mark.received_at, mark.reference) == (
        501, 20, 20, 20, "15")
    assert case.expected["nav"] == "-0.25" and case.expected["im_deficit"] == "7.75"
    result = _complete(_endpoint(request), request)
    _recovery_state(result.native)
    rows = snapshots(result.native, request, complete=True)
    _recovery_prefix(rows)
    checkpoint(rows, 20, U05_PARTIAL, -1, "-0.25")
    assert rows[-1]["mark"] == (15.0, (20, 20, 100))
    upl = Fraction(-1) * (15 - 10)
    nav = Fraction(700 - 25 - 200, 100) + upl
    im, mm = Fraction(15, 2), Fraction(6)
    assert (upl, nav, im - nav, mm - nav) == (
        Fraction(-5), Fraction("-0.25"), Fraction("7.75"), Fraction("6.25"))
    near(result.nav, nav)
    unit = risk(result.native, 20, "BankruptOrUnresolvedDeficit",
                (nav, nav, 15, im, mm, im - nav, mm - nav, 0), revision=3)
    assert unit["flags"]["negative_nav"] and unit["flags"]["margin_breach"]


def test_u05_future_unreceived_shock_cannot_trigger_recovery_at_available_opportunity():
    case = _case(recovery_cases, "U05-future-shock-prefix")
    request = case.request
    shock, = request.order_bundle.package_bundle.risk_updates
    assert (shock.economic_at, shock.available_at, shock.received_at) == (5, 25, 28)
    assert request.as_of == 10 and request.risk_request.profiles[0].revision == 1
    assert case.expected["commands"] == case.expected["fills"] == 0
    result = _complete(_endpoint(request), request)
    native, output = result.native, result.native.order_execution
    account(native, U05_OPEN, -2, 10)
    reservation(native, [])
    reports(output, [], [])
    assert output.command_count == output.order_count == 0
    journal(native, U05_OPEN, U05_OPEN)
    rows = snapshots(native, request, complete=True)
    assert 500 not in [row["event"] for row in rows]
    assert 503 in [row["event"] for row in rows]
    assert all(row["wallet"] == U05_OPEN and row["lots"] == -2 for row in rows)
    assert all(row["valid"] for row in rows)
    for row in rows:
        near(row["nav"], 5)
    near(result.nav, 5)
    risk(native, 10, "SolventAndLiquid", (5, 5, 20, 2, 1, 0, 0, 0), revision=1)


@pytest.mark.parametrize("name", ("missing", "stale"))
def test_u05_unavailable_recovery_mark_stops_explicitly_with_committed_partial(name):
    case = _case(recovery_cases, f"U05-{name}-risk-mark")
    request = case.request
    assert case.expected_outcome == "RISK_UNAVAILABLE"
    assert case.expected["risk_im"] is case.expected["risk_mm"] is None
    assert case.expected["risk_zero_substitution"] is False
    mark, = request.risk_request.frame.marks
    if name == "missing":
        assert mark is None and request.carry_bundle is None
    else:
        assert (mark.value, mark.economic_at, mark.available_at, mark.maximum_age_ns) == (15., 11, 11, 0)
    # Current source cannot finish an active recovery under unavailable risk.
    # Do not rewrite the prepared RISK_UNAVAILABLE expectation into COMPLETE.
    with pytest.raises(ValueError, match=r'^InvalidInput\("package recovery risk unavailable"\);') as raised:
        _endpoint(request).simulate(financial_request=request)
    failure = raised.value
    assert failure.uncertain_operation is None
    assert type(failure.failed_operation) is int and failure.failed_operation >> 56 == 2
    assert str(failure) == (
        'InvalidInput("package recovery risk unavailable"); '
        f'failed_operation=Some({failure.failed_operation})')
    native = failure.quantbt_financial_partial
    assert native.status == "INCOMPLETE" and native.lifecycle_status == "CARRY_INCOMPLETE"
    assert native.nav is native.collateral_adjusted_value is None
    assert native.account_nav.size == native.account_nav_valid.size == 0
    assert native.risk_summary() is None
    assert native.risk_unit_keys.size == native.risk_unit_values.size == native.risk_unit_valid.size == 0
    _recovery_state(native)
    rows = snapshots(native, request, complete=False)
    _recovery_prefix(rows)
    late = [row for row in rows if row["clock"][0] == 20]
    assert late and all(row["wallet"] == U05_PARTIAL and row["lots"] == -1 for row in late)
    if name == "missing":
        assert all(row["mark"] == (10.0, (0, 0, 100)) and row["valid"] for row in late)
        for row in late:
            near(row["nav"], Fraction("4.75"))
    else:
        assert all(row["mark"] == (15.0, (11, 11, 0)) and not row["valid"] for row in late)


QUOTA_COMPLETE = (
    ("grace-prefix", 10000, (0, 0), 0, 1),
    ("capacity-one-count", 10000, (0, 0, 80), 80, 0),
    ("principal-19", 1900, (0, 0, 0), 0, 0),
    ("principal-20", 2000, (0, 0, 0), 0, 0),
    ("principal-21", 2100, (0, 0, 1), 1, 0),
    ("explicit-zero", 10000, (0, 0, 0), 0, 0),
    ("positive-minimum", 2100, (0, 0, 1), 1, 0),
    ("minimum-disabled", 2100, (0, 0, 0), 0, 0),
)


@pytest.mark.parametrize("name,principal,increments,interest,pending", QUOTA_COMPLETE,
                         ids=[row[0] for row in QUOTA_COMPLETE])
def test_u06_quota_grace_capacity_minimum_and_explicit_zero(
        name, principal, increments, interest, pending):
    case = _case(quota_cases, "U06-" + name)
    request = case.request
    assert request.as_of == len(increments) * DAY
    terms, *events = request.carry_bundle.events
    assert (terms.event_id, terms.economic_at, terms.available_at, terms.received_at) == (606000, 0, 0, 0)
    assert terms.payload[:7] == (0, 0, DAY, 2000, 10000, 2 * DAY, 4 * DAY)
    minimum = terms.payload[7]
    computed = []
    for day in range(1, len(increments) + 1):
        duration = max(day * DAY - max((day - 1) * DAY, 2 * DAY), 0)
        exact = Fraction(max(principal - 2000, 0)) * Fraction(terms.rate) * Fraction(duration, DAY)
        rounded = int((Decimal(exact.numerator) / Decimal(exact.denominator)).quantize(
            Decimal(1), rounding=ROUND_HALF_EVEN))
        computed.append(max(rounded, minimum) if exact > 0 else 0)
    assert tuple(computed) == increments and sum(computed) == interest
    if name in ("positive-minimum", "minimum-disabled"):
        assert Fraction(principal - 2000) * Fraction(terms.rate) == Fraction(1, 100)
        assert minimum == int(name == "positive-minimum")
    if name == "explicit-zero":
        assert terms.rate == "0" and minimum == 1 and interest == 0
    expected_trace = [[606000, 0, 0, 0, 0, 0, 0, 0, 1]]
    for day, count in enumerate(increments, 1):
        expected_trace.append([606000 + day, day * DAY, day * DAY, 0, 0, principal, count, 0, 0])
    if name == "capacity-one-count":
        borrow, = [event for event in events if event.kind == "borrow"]
        assert (borrow.event_id, borrow.economic_at, borrow.available_at, borrow.received_at) == (
            606004, DAY + 1, DAY + 1, DAY + 8)
        assert borrow.payload == (0, 0, 1) and DAY + 1 < 2 * DAY
        assert principal + 1 > 10000 and principal + 1 < request.currencies[0].principal_limit
        expected_trace.insert(2, [606004, DAY + 1, DAY + 1, 0, 0, 0, 0, 1, 3])
    for event in events:
        if event.kind == "accrue":
            day = event.event_id - 606000
            assert (event.economic_at, event.available_at, event.received_at) == (day * DAY, day * DAY, day * DAY + 7)
    wallet = (15000, 0, 0, principal, interest, 0, 0)
    assert case.expected["carry_trace"] == expected_trace
    assert case.expected["balance_counts"] == list(wallet)
    result = _complete(_endpoint(request), request)
    native = result.native
    account(native, wallet, 0, 0)
    assert native.order_execution is None and native.risk_summary() is None
    assert native.reservation_resources.size == native.position_posting_keys.size == 0
    assert native.carry_trace.reshape(-1, 9).tolist() == expected_trace
    assert native.carry_liquidity.reshape(-1, 10).tolist() == [
        [0, 0, 15000, 0, 0, 0, principal, interest, 0, 0]]
    assert native.carry_pending_events == pending
    assert native.carry_visited == len(expected_trace) and native.carry_observations == 1
    assert native.carry_rejected == int(name == "capacity-one-count") and native.carry_shortfalls == 0
    assert native.lifecycle_status == "OUTSTANDING_OR_CENSORED"
    journal(native, (15000, 0, 0, principal, 0, 0, 0), wallet, interest=interest)
    operation_id = (1 << 62) + 606003 * 16
    assert native.posting_metadata.reshape(-1, 7).tolist() == (
        [[operation_id, operation_id, 3 * DAY, 3 * DAY, 0, 0, 4]] if interest else [])
    assert native.posting_counts.reshape(-1, 2).tolist() == ([[0, interest]] if interest else [])
    nav = (Decimal(15000) - principal - interest) * Decimal("0.01")
    near(result.nav, nav)
    assert native.account_nav_valid.tolist() == [True]
    near(native.account_nav.tolist()[0], nav)


@pytest.mark.parametrize("name,reason,failed,pending", (
    ("stale-zero", "stale borrow rate", 606003, 0),
    ("missing-terms", "missing borrow terms", 606001, 2),
    ("future-terms", "missing borrow terms", 606001, 3),
))
def test_u06_missing_future_and_stale_zero_terms_fail_without_free_credit(name, reason, failed, pending):
    case = _case(quota_cases, "U06-" + name)
    request = case.request
    expected_trace = []
    if name == "stale-zero":
        terms = request.carry_bundle.events[0]
        assert terms.rate == "0" and terms.payload == (0, 0, DAY, 2000, 10000, 2 * DAY, 2 * DAY, 1)
        expected_trace = [
            [606000, 0, 0, 0, 0, 0, 0, 0, 1],
            [606001, DAY, DAY, 0, 0, 10000, 0, 0, 0],
            [606002, 2 * DAY, 2 * DAY, 0, 0, 10000, 0, 0, 0],
        ]
    elif name == "future-terms":
        terms = request.carry_bundle.events[0]
        assert terms.economic_at == terms.available_at == terms.received_at == 4 * DAY > request.as_of
    else:
        assert all(event.kind != "borrow_terms" for event in request.carry_bundle.events)
    expected_message = f'InvalidInput("{reason}"); failed_operation=Some({failed})'
    assert case.expected["error"]["message"] == expected_message
    assert case.expected["carry_trace"] == expected_trace
    with pytest.raises(ValueError) as raised:
        _endpoint(request).simulate(financial_request=request)
    failure = raised.value
    assert str(failure) == expected_message
    assert failure.failed_operation == failed and failure.uncertain_operation is None
    native = failure.quantbt_financial_partial
    wallet = (15000, 0, 0, 10000, 0, 0, 0)
    account(native, wallet, 0, 0)
    journal(native, wallet, wallet)
    assert native.status == "INCOMPLETE" and native.lifecycle_status == "CARRY_INCOMPLETE"
    assert native.nav is native.collateral_adjusted_value is None
    assert native.account_nav.size == native.account_nav_valid.size == 0
    assert native.order_execution is None and native.risk_summary() is None
    assert native.reservation_resources.size == 0
    assert native.carry_trace.reshape(-1, 9).tolist() == expected_trace
    assert failed not in [row[0] for row in expected_trace]
    assert native.carry_pending_events == pending and native.carry_visited == len(expected_trace)
    assert native.carry_shortfalls == native.carry_rejected == 0
    assert native.carry_liquidity.reshape(-1, 10).tolist() == [[0, 0, 15000, 0, 0, 0, 10000, 0, 0, 0]]


def _successor(name):
    case = _case(successor_cases, "U07-" + name)
    profile, = case.request.order_bundle.fee_profiles
    baseline, changed = profile.schedules
    assert (baseline.revision, baseline.effective_at, baseline.available_at) == (1, 0, 0)
    assert (changed.revision, changed.effective_at, changed.available_at) == (
        2, 6, 12 if name == "future-update-not-active" else 6)
    for schedule, rate in ((baseline, "1"), (changed, "2")):
        tier, = schedule.tiers
        assert tier.maker_fees == tier.taker_fees
        fee, = tier.maker_fees
        assert (fee.currency, fee.basis, fee.rate, fee.minimum_count) == (0, "native_per_lot", rate, 0)
    return case


def test_u07_successor_total_one_resizes_actual_working_order_and_fee_reservation():
    case = _successor("amend-one-resized")
    request = case.request
    assert request.as_of == 4 and case.expected["working_total"] == 1
    assert request.order_bundle.scheduled_commands[1].command.demand_count == 1
    result = _complete(_endpoint(request), request)
    native, output = result.native, result.native.order_execution
    wallet = (2400, 100, 0, 0, 0, 0, 0)
    account(native, wallet, 0, 0)
    reservation(native, [(10000, 100)])
    assert output.command_count == 3 and output.order_count == 2
    reports(output, U07_PREFIX + [
        (10000, 10001, 2, 9, (3, 3, 3), (1, 0, 1, 0, 0), None)], [])
    order(output, 10000, revision=2, total=1, quantities=(2, 1, 0, 1, 1, 0, 0, 0), lifecycle=2)
    order(output, 200000, revision=1, total=1, quantities=(1, 0, 0, 0, 0, 0, 1, 0), lifecycle=4, terminal=1)
    journal(native, U07_OPEN, wallet)
    rows = snapshots(native, request, complete=True)
    for at in (1, 2):
        checkpoint(rows, at, (2300, 200, 0, 0, 0, 0, 0), 0, "25")
    checkpoint(rows, 4, wallet, 0, "25")
    near(result.nav, 25)  # The remaining reserved fee is not paid.
    assert Fraction(25) - 1 == 24 and Fraction(100) * Fraction("0.1") == 10
    risk(native, 4, "SolventAndLiquid", (25, 25, 0, 0, 0, 0, 0, 0), revision=1)


@pytest.mark.parametrize("name,second_fee,nav,revision", (
    ("fee-only-fill", 200, "22", 2),
    ("future-update-not-active", 100, "23", 1),
))
def test_u07_successor_second_actual_fill_uses_only_available_fee_and_risk(name, second_fee, nav, revision):
    case = _successor(name)
    request = case.request
    update, = request.order_bundle.package_bundle.risk_updates
    clock = (6, 12, 12) if revision == 1 else (6, 6, 6)
    assert (update.economic_at, update.available_at, update.received_at) == clock
    assert request.as_of == 8 and case.expected["nav"] == nav
    result = _complete(_endpoint(request), request)
    native, output = result.native, result.native.order_execution
    available = 2500 - 100 - second_fee
    wallet = (available, 0, 0, 0, 0, 0, 0)
    account(native, wallet, 2, 100)
    reservation(native, [])
    assert output.command_count == 3 and output.order_count == 2
    reports(output, U07_PREFIX + [U07_REJECT_AMEND,
        (10000, 10001, 1, 3, (5, 5, 5), (2, 1, 1, 0, 1), None),
        (10000, 10001, 1, 3, (7, 7, 7), (2, 2, 0, 0, 2), None)], [100, second_fee])
    order(output, 10000, revision=1, total=2, quantities=(2, 2, 2, 0, 0, 0, 0, 2), lifecycle=4, terminal=0)
    order(output, 200000, revision=1, total=1, quantities=(1, 0, 0, 0, 0, 0, 1, 0), lifecycle=4, terminal=1)
    journal(native, U07_OPEN, wallet, fills=((5, 0, 1, 100, 100), (7, 1, 2, second_fee, 100)))
    rows = snapshots(native, request, complete=True)
    for at in (1, 2, 3, 4):
        checkpoint(rows, at, (2300, 200, 0, 0, 0, 0, 0), 0, "25")
    for at in (5, 6):
        checkpoint(rows, at, (2300, 100, 0, 0, 0, 0, 0), 1, "24")
    checkpoint(rows, 8, wallet, 2, nav)
    assert all(row["mark"] == (100., (0, 0, 100)) for row in rows)
    assert (701 in [row["event"] for row in rows]) is (revision == 2)
    if revision == 2:
        activation, = [row for row in rows if row["event"] == 701]
        assert activation["clock"] == (6, 6, 6, 6)
        assert activation["wallet"] == (2300, 100, 0, 0, 0, 0, 0)
    else:
        assert update.request.profiles[0].available_at == 12 > request.as_of
    expected_nav = Decimal(25) - Decimal(100 + second_fee) * Decimal("0.01")
    assert expected_nav == Decimal(nav)
    near(result.nav, expected_nav)
    risk(native, 8, "SolventAndLiquid", (expected_nav, expected_nav, 200, 20, 10, 0, 0, 0), revision=revision)


@pytest.mark.parametrize("name,issue", (
    ("stale", "StaleProfile"), ("future", "FutureProfile"),
    ("missing", "MissingProfile"), ("venue-exact", "UnsupportedVenueExact"),
))
def test_u07_unavailable_prefix_successor_rejects_before_fill_reserve_or_expense(name, issue):
    case = _successor("unavailable-" + name)
    request = unavailable_prefix(case.request)
    assert request.as_of == 1 and case.expected_outcome == "RISK_UNAVAILABLE"
    profiles = request.order_bundle.initial_risk.profiles
    if name == "missing":
        assert profiles == ()
    elif name == "stale":
        assert profiles[0].maximum_age_ns == 0
    elif name == "future":
        assert profiles[0].available_at == 2
    else:
        assert profiles[0].method == "venue_exact"
    result = _complete(_endpoint(request), request)
    native, output = result.native, result.native.order_execution
    account(native, U07_OPEN, 0, 0)
    reservation(native, [])
    assert output.command_count == output.order_count == 1
    reports(output, [(10000, 10000, 1, 2, (1, 1, 1), (0, 0, 0, 2, 0), UNAVAILABLE)], [])
    order(output, 10000, revision=1, total=2, quantities=(2, 0, 0, 0, 0, 0, 2, 0), lifecycle=4, terminal=1)
    journal(native, U07_OPEN, U07_OPEN)
    rows = snapshots(native, request, complete=True)
    assert all(row["wallet"] == U07_OPEN and row["lots"] == 0 for row in rows)
    near(result.nav, 25)
    unit = risk(native, 1, "Unavailable", (25, None, 0, None, None, None, None, 0),
                revision=None if name == "missing" else 1)
    assert any(issue in str(value) for value in unit["issues"])
