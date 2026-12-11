"""Installed oracles for working and book-based settlement auto-borrow."""

from dataclasses import fields, replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import content_digest
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import (
    LiquidityExecutionBundle, LiquidityExecutionEvent, LiquidityExecutionLevel,
    LiquidityExecutionProfile,
)
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee
from quantbt.core.risk import (
    OKX_WORKING_CREDIT_CAPABILITY, CollateralSchedule, CollateralTier, OkxAccountWorkingCreditProfileV1,
)
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_modeled_immediate_match_frontier import _command, _fills, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_partial_cancel import _order_state

from .test_okx_derivative_mr8 import okx_point, wallet
from .test_okx_settlement_credit import account_with_lots, loan_event


def place(identity, at, lots=2, *, tif="gtc"):
    row = _command(identity, at, 0, -1, lots, 90, tif=tif, reduce_only=True)
    return replace(row, command=replace(row.command, symbol=1))


def revision(identity, at, action, **updates):
    row = place(identity, at)
    return replace(row, command=OrderExecutionCommand(command_id=identity, order_id=40,
        action=action, **updates))


def opportunity(identity, at):
    return replace(_quote(identity, at, -1, 1, 90), symbol=1)


def depth(at, *prices):
    snapshot = LiquidityExecutionEvent(event_id=800, source_id=800, source_sequence=1,
        economic_at=at, available_at=at, received_at=at, symbol=1, epoch=1, sequence=1,
        kind="snapshot", levels=tuple(
            LiquidityExecutionLevel(side=1, price_ticks=price, lots=1) for price in prices))
    return LiquidityExecutionBundle(profile=LiquidityExecutionProfile(
        revision=1, model_id=1, fidelity="observed_l2", maximum_age_ns=100), events=(snapshot,))


def request(horizon, commands, *, capacity=30, quotes=(), book=None, maximum_age=50, lots=4, maker_rate="2"):
    data = account_with_lots(horizon, lots=lots, cash=3)
    orders = data.order_bundle
    initial = orders.initial_risk
    old, = initial.profiles
    profile = OkxAccountWorkingCreditProfileV1(**{
        field.name: getattr(old, field.name) for field in fields(OkxAccountWorkingCreditProfileV1)
        if field.init
    })
    primary, linear = orders.instruments
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="2", minimum_count=0)
    orders = replace(orders, initial_risk=replace(initial, profiles=(profile,)),
        instruments=(primary, replace(linear, maker_fees=(replace(fee, rate=maker_rate),), taker_fees=(fee,))),
        scheduled_commands=tuple(row for row in commands if row.available_at <= horizon),
        opportunities=tuple(row for row in quotes if row.available_at <= horizon),
        liquidity_bundle=None if book is None else replace(book,
            events=tuple(row for row in book.events if row.available_at <= horizon)))
    terms = loan_event(90, 1, "borrow_terms", (0, 1, 10, 0, capacity, 0, maximum_age))
    return FinancialExecutionRequestV1(financial=replace(data, order_bundle=orders,
        risk_request=replace(data.risk_request, profiles=(profile,)), carry_bundle=CarryBundle((terms,))))


def settlement(result):
    balance = wallet(result, 1)
    return balance["available"], balance["reserved"], balance["principal"]


def draws(result):
    return [(row["economic_at"], row["correlation_id"], row["count"])
            for row in _rows(result, "account.operations") if row["kind"] == "Borrow"]


def test_gtc_credit_is_held_and_drawn_only_at_partial_and_final_fill_after_cold_restore():
    commands = (place(40, 4),)
    quotes = (opportunity(65, 9), opportunity(66, 14))
    pending = request(7, commands, quotes=quotes)
    partial = request(12, commands, quotes=quotes)
    full = request(20, commands, quotes=quotes)
    assert OKX_WORKING_CREDIT_CAPABILITY in pending.handshake.required_capabilities
    schema = "hp14.okx.working-credit"
    with NativeFinancialStreamSessionV2(pending) as owner:
        _advance(owner)
        accepted = owner.result()
        assert settlement(accepted) == (0, 3, 0)
        assert dict(okx_point(accepted).venue_components)["MR8_potential_usd"] >= 21
        assert not draws(accepted)
        owner.append(partial, expected_generation=0)
        _advance(owner)
        first = owner.result()
        assert settlement(first) == (0, 0, 9)
        assert draws(first) == [(9, 40, 9)]
        state = owner.checkpoint(caller_schema=schema, caller_state=b"after first fill")

    restored, caller = NativeFinancialStreamSessionV2.restore(pending, state,
        expected_sha256=sha256(state).hexdigest(), caller_schema=schema)
    with restored:
        assert caller == b"after first fill"
        restored.append(full, expected_generation=1)
        _advance(restored)
        final = restored.result(finalize=True)
    assert _fills(final) == [(40, 0, 9, -1, "90"), (40, 0, 14, -1, "90")]
    assert draws(final) == [(9, 40, 9), (14, 40, 12)]
    assert settlement(final) == (0, 0, 21)
    assert [(row["currency"], row["count"]) for row in _rows(final, "account.fees")] == [(1, 2), (1, 2)]
    assert draws(_simulate(full)) == draws(final)


def test_gtc_capacity_rejects_amend_and_competing_order_until_cancel():
    commands = (place(40, 4, 1), revision(50, 5, "amend", revision_id=2,
                demand_unit="lots", demand_count=2), place(41, 6, 1),
                revision(51, 9, "cancel"), place(42, 12, 1))
    before = _simulate(request(8, commands, capacity=15))
    assert _order_state(before, 40)[:2] == (0, 1)
    assert _order_state(before, 41)[:2] == (0, 0)
    assert settlement(before) == (0, 3, 0)
    result = _simulate(request(20, commands, capacity=15, quotes=(opportunity(65, 14),)))
    assert _fills(result) == [(42, 0, 14, -1, "90")]
    assert draws(result) == [(14, 42, 9)]
    assert settlement(result) == (0, 0, 9)


def test_gtc_stale_credit_releases_the_native_reserve_without_fill():
    result = _simulate(request(20, (place(40, 4),), quotes=(opportunity(65, 9),), maximum_age=4))
    assert not _fills(result)
    assert not draws(result)
    assert settlement(result) == (3, 0, 0)


@pytest.mark.parametrize("tif", ("ioc", "fok", "gtc"))
def test_observed_depth_posting_borrows_once_and_retains_each_price(tif):
    result = _simulate(request(14, (place(40, 8, tif=tif),), book=depth(6, 96, 91)))
    assert _fills(result) == [(40, 0, 8, -1, "96"), (40, 0, 8, -1, "91")]
    assert draws(result) == [(8, 40, 14)]
    assert settlement(result) == (0, 0, 14)
    assert [(row["currency"], row["count"]) for row in _rows(result, "account.fees")] == [(1, 2), (1, 2)]
    book = result.native.order_execution.liquidity
    assert dict(zip(book.counter_names, book.counters, strict=True))["lots_consumed"] == 2


@pytest.mark.parametrize("capacity, prices", ((13, (96, 91)), (30, (96,))))
def test_fok_depth_rejection_consumes_no_depth_or_cash(capacity, prices):
    result = _simulate(request(14, (place(40, 8, tif="fok"),),
                               capacity=capacity, book=depth(6, *prices)))
    assert not _fills(result)
    assert not draws(result)
    assert not _rows(result, "account.fees")
    assert settlement(result) == (3, 0, 0)
    book = result.native.order_execution.liquidity
    assert dict(zip(book.counter_names, book.counters, strict=True))["lots_consumed"] == 0


@pytest.mark.parametrize("maximum_age, expected", ((50, [(8, 40, 3), (14, 40, 11)]),
                                                 (9, [(8, 40, 3)])))
def test_depth_gtc_resting_fill_rechecks_live_credit_after_cold_restore(maximum_age, expected):
    book = depth(6, 96)
    turn = replace(book.events[0], event_id=801, source_sequence=2, sequence=2,
        previous_sequence=1, economic_at=11, available_at=11, received_at=11,
        levels=(LiquidityExecutionLevel(side=-1, price_ticks=90, lots=1),))
    trade = replace(turn, event_id=802, source_sequence=3, sequence=3, previous_sequence=2,
        economic_at=14, available_at=14, received_at=14, kind="trade", levels=(),
        trade_id=200, aggressor_side=1, price_ticks=90, lots=2)
    book = replace(book, events=(*book.events, turn, trade))
    commands = (place(40, 8),)
    root = request(10, commands, book=book, maximum_age=maximum_age, maker_rate="1")
    full = request(20, commands, book=book, maximum_age=maximum_age, maker_rate="1")
    schema = "hp14.okx.depth-credit"
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        before = owner.result()
        assert settlement(before) == (0, 0, 3)
        assert _order_state(before, 40)[:2] == (1, 1)
        packet = owner.checkpoint(caller_schema=schema, caller_state=b"resting")
    cold, caller = NativeFinancialStreamSessionV2.restore(root, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema=schema)
    with cold:
        assert caller == b"resting"
        cold.append(full, expected_generation=0)
        _advance(cold)
        after = cold.result(finalize=True)
    assert draws(after) == expected
    fills = [(40, 0, 8, -1, "96")]
    if maximum_age == 50:
        fills.append((40, 0, 14, -1, "90"))
    else:
        assert "BORROW_CAPACITY" in after.native.order_execution.report_reasons
    assert _fills(after) == fills
    fees = [row["count"] for row in _rows(after, "account.fees")]
    assert fees == ([2, 1] if maximum_age == 50 else [2])
    assert settlement(after) == (0, 0, sum(amount for _, _, amount in expected))
    assert _order_state(after, 40)[:2] == (len(fills), 0)


def test_ambiguous_ordinary_credit_fees_are_rejected_before_locking_cash():
    result = _simulate(request(12, (place(40, 4),), maker_rate="1"))
    assert not _fills(result)
    assert not draws(result)
    assert settlement(result) == (3, 0, 0)
    assert "pending order risk completion has ambiguous fee role" in result.native.order_execution.report_reasons


def resume_credit(prefix, final, *, advance=_advance):
    with NativeFinancialStreamSessionV2(prefix) as owner:
        advance(owner)
        before = owner.result()
        packet = owner.checkpoint(caller_schema="hp14.okx.credit-resume", caller_state=b"accepted")
    cold, caller = NativeFinancialStreamSessionV2.restore(prefix, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema="hp14.okx.credit-resume")
    with cold:
        assert caller == b"accepted"
        cold.append(final, expected_generation=0)
        advance(cold)
        return before, cold.result(finalize=True)


@pytest.mark.parametrize("maximum_age", (6, 50), ids=("expired", "current"))
def test_cash_reserved_above_maker_bound_remains_in_reduce_only_envelope(maximum_age):
    book = depth(2, 89)
    snapshot = replace(book.events[0], levels=(*book.events[0].levels,
        LiquidityExecutionLevel(side=-1, price_ticks=90, lots=1)))
    trade = replace(snapshot, event_id=801, source_sequence=2, sequence=2, previous_sequence=1,
        economic_at=14, available_at=14, received_at=14, kind="trade", levels=(),
        trade_id=200, aggressor_side=1, price_ticks=90, lots=3)
    book = replace(book, events=(snapshot, trade))
    commands = (place(40, 4, 1), place(41, 10, 1))

    def at(horizon):
        body = request(horizon, commands, maximum_age=maximum_age, maker_rate="1", book=book, lots=1).financial
        balances = tuple((account, currency, (30, *counts[1:]) if currency == 1 else counts)
                         for account, currency, counts in body.opening_balances)
        return FinancialExecutionRequestV1(financial=replace(body, opening_balances=balances))

    initial, cold = resume_credit(at(8), at(13))
    assert settlement(initial) == (18, 12, 0)
    for pending in (cold, _simulate(at(13))):
        assert settlement(pending) == (18, 12, 0)
        assert _order_state(pending, 40)[:2] == (0, 1)
        assert _order_state(pending, 41)[:2] == (0, 0)
        rejection, = [row for row in reports(pending) if row["order_id"] == 41]
        assert rejection["reason"] == "pending reduce-only completion requires path-dependent sizing"
        assert not draws(pending)

    _, cold = resume_credit(at(8), at(20))
    for filled in (cold, _simulate(at(20))):
        assert settlement(filled) == (19, 0, 0)
        assert _fills(filled) == [(40, 0, 14, -1, "90")]
        assert [row["count"] for row in _rows(filled, "account.fees")] == [1]
        assert not draws(filled)


def test_expired_pending_credit_does_not_cancel_a_cash_funded_exit():
    buy = _command(39, 4, 0, 1, 2, 100)
    exit_order = place(40, 5, 1)
    commands = (replace(buy, command=replace(buy.command, symbol=1)),
                replace(exit_order, command=replace(exit_order.command, price_ticks=110)))
    quote = replace(opportunity(66, 14), price_ticks=110)
    prefix = request(7, commands, quotes=(quote,), maximum_age=6)
    final = request(20, commands, quotes=(quote,), maximum_age=6)
    before, restored = resume_credit(prefix, final)
    assert _order_state(before, 39)[:2] == (0, 2)
    assert settlement(before) == (0, 3, 0)
    for result in (_simulate(final), restored):
        assert _fills(result) == [(40, 0, 14, -1, "110")]
        assert _order_state(result, 39)[:2] == (0, 2)
        assert settlement(result) == (8, 3, 0)
        assert draws(result) == []
        assert [row["count"] for row in _rows(result, "account.fees")] == [2]
        risk = result.portfolio_risk_snapshot(account=0, required_profile="okx_account_margin")
        assert any(path.commitment_ids == (39,) and path.rejection == "BorrowCapacity"
                   for path in risk.declared_completion_paths)


def basis_credit_request(horizon, *, capacity, already_working):
    reduction = place(40, 4, 1)
    reduction = replace(reduction, command=replace(reduction.command, price_ticks=105))
    buy = _command(41, 5 if already_working else 8, 0, 1, 2, 104,
                   tif="gtc" if already_working else "ioc")
    buy = replace(buy, command=replace(buy.command, symbol=1))
    buy_quote = replace(_quote(65, 9 if already_working else 7, 1, 2, 104),
        symbol=1, maximum_age_ns=4)
    sell_quote = replace(opportunity(66, 14), price_ticks=105)
    initial_capacity = 24 if already_working else capacity
    base = request(horizon, (reduction, buy), capacity=initial_capacity,
        lots=2, quotes=(buy_quote, sell_quote)).financial
    first, linear = base.order_bundle.instruments
    fee = replace(linear.taker_fees[0], rate="10")
    orders = replace(base.order_bundle,
        instruments=(first, replace(linear, maker_fees=(fee,), taker_fees=(fee,))))
    carry = base.carry_bundle
    if already_working and horizon >= 7:
        # At acceptance both GTCs fit. Lower capacity after admission to test
        # the check at matching, with both orders and their holds still live.
        refreshed = loan_event(91, 7, "borrow_terms", (0, 1, 10, 0, capacity, 0, 50))
        carry = CarryBundle((*carry.events, refreshed))
    return FinancialExecutionRequestV1(financial=replace(base, order_bundle=orders, carry_bundle=carry))


@pytest.mark.parametrize("already_working", (False, True), ids=("admission", "match"))
@pytest.mark.parametrize("capacity", (22, 24))
def test_fill_that_changes_basis_preserves_existing_credit_commitments(capacity, already_working):
    prefix = basis_credit_request(7, capacity=capacity, already_working=already_working)
    final = basis_credit_request(20, capacity=capacity, already_working=already_working)
    before, restored = resume_credit(prefix, final)
    assert _order_state(before, 40)[:2] == (0, 1)
    assert settlement(before) == (0, 3, 0)
    if already_working:
        assert _order_state(before, 41)[:2] == (0, 2)
    clock = 9 if already_working else 8
    for result in (_simulate(final), restored):
        assert _order_state(result, 40)[:2] == (1, 0)
        if capacity == 22:
            assert _order_state(result, 41)[:2] == (0, 0)
            assert _fills(result) == [(40, 0, 14, -1, "105")]
            assert draws(result) == [(14, 40, 2)]
            assert settlement(result) == (0, 0, 2)
            assert "BORROW_CAPACITY" in result.native.order_execution.report_reasons
            assert [row["count"] for row in _rows(result, "account.fees")] == [10]
        else:
            assert _fills(result) == [(41, 0, clock, 2, "104"), (40, 0, 14, -1, "105")]
            assert draws(result) == [(clock, 41, 20), (14, 40, 4)]
            assert settlement(result) == (0, 0, 24)
            assert [row["count"] for row in _rows(result, "account.fees")] == [20, 10]


def with_loan_updates(base, *updates):
    financial = base.financial
    active = tuple(row for row in updates if row.available_at <= financial.as_of)
    return FinancialExecutionRequestV1(financial=replace(financial,
        carry_bundle=CarryBundle((*financial.carry_bundle.events, *active))))


def interest_terms(base, *, period):
    body = base.financial
    terms, = body.carry_bundle.events
    account, currency, _, *limits = terms.payload
    terms = replace(terms, payload=(account, currency, period, *limits), rate="1")
    return FinancialExecutionRequestV1(financial=replace(body,
        carry_bundle=CarryBundle((terms,))))


@pytest.mark.parametrize("explicit_accrual", (False, True))
def test_second_draw_posts_native_interest_once_before_fill(explicit_accrual):
    def at(horizon):
        base = request(horizon, (place(40, 4),), quotes=(opportunity(65, 9), opportunity(66, 14)))
        base = interest_terms(base, period=5)
        if explicit_accrual:
            return with_loan_updates(base, loan_event(91, 14, "accrue", (0, 1, 0)))
        return base

    before, restored = resume_credit(at(11), at(22))
    assert settlement(before) == (0, 0, 9) and wallet(before, 1)["interest"] == 0
    for result in (_simulate(at(22)), restored):
        assert _fills(result) == [(40, 0, 9, -1, "90"), (40, 0, 14, -1, "90")]
        assert draws(result) == [(9, 40, 9), (14, 40, 12)]
        assert settlement(result) == (0, 0, 21) and wallet(result, 1)["interest"] == 9
        assert [row["count"] for row in _rows(result, "account.fees")] == [2, 2]
        postings = [(row["kind"], row.get("count")) for row in _rows(result, "account.operations")
                    if row["economic_at"] == 14 and row["kind"] in ("AccrueInterest", "Borrow", "PositionFill")]
        assert [kind for kind, _ in postings] == ["AccrueInterest", "Borrow", "PositionFill"]
        assert [count for _, count in postings[:2]] == [9, 12]


def pending_interest_request(horizon, *, accrue=False, touch=False, sibling=False, factor=1.0):
    commands = (place(40, 4), place(41, 12, 1)) if sibling else (place(40, 4),)
    quotes = (opportunity(65, 9), opportunity(66, 14)) if touch else (opportunity(65, 9),)
    data = interest_terms(request(horizon, commands, capacity=60, quotes=quotes), period=5)
    if factor != 1.0:
        body = data.financial
        orders = body.order_bundle
        policy, = orders.initial_risk.profiles
        collateral = (*policy.collateral[:2], CollateralSchedule(2, (CollateralTier(None, factor),)))
        policy = replace(policy, collateral=collateral,
                         policy_sha256=content_digest((policy.policy_sha256, collateral)))
        data = FinancialExecutionRequestV1(financial=replace(body,
            order_bundle=replace(orders, initial_risk=replace(orders.initial_risk, profiles=(policy,))),
            risk_request=replace(body.risk_request, profiles=(policy,))))
    if accrue:
        return with_loan_updates(data, loan_event(91, 14, "accrue", (0, 1, 0)))
    return data


def projected_interest_risk(result):
    snapshot = result.portfolio_risk_snapshot(account=0, required_profile="okx_account_margin")
    return {
        path.mask: (path.values.eligible_collateral, path.values.initial_margin,
                    path.values.maintenance_margin, path.values.initial_shortfall)
        for path in snapshot.declared_completion_paths
    }


@pytest.mark.parametrize("factor, expected", (
    (1.0, (330.0, 47.4, 30.0, 0.0)), (0.2775, (41.0, 47.4, 30.0, 6.4)),
))
def test_pending_completion_projects_interest_before_draw_without_posting(factor, expected):
    prefix = pending_interest_request(12, factor=factor)
    working = pending_interest_request(14, factor=factor)
    explicit = _simulate(pending_interest_request(14, accrue=True, factor=factor))
    assert projected_interest_risk(explicit)[1] == pytest.approx(expected)
    _, restored = resume_credit(prefix, working)
    for result in (_simulate(working), restored):
        assert projected_interest_risk(result)[1] == pytest.approx(expected)
        assert draws(result) == [(9, 40, 9)]
        assert wallet(result, 1)["interest"] == 0
    touched = pending_interest_request(14, touch=True, factor=factor)
    _, restored = resume_credit(prefix, touched)
    for result in (_simulate(touched), restored):
        if factor == 1.0:
            assert projected_interest_risk(result)[0] == pytest.approx(expected)
            assert draws(result) == [(9, 40, 9), (14, 40, 12)]
            assert wallet(result, 1)["interest"] == 9
        else:
            assert draws(result) == [(9, 40, 9)] and wallet(result, 1)["interest"] == 0
            assert any("initial deficit requires a nonreversing risk reduction" in reason
                       for reason in result.native.order_execution.report_reasons if reason)


@pytest.mark.parametrize("touch", (False, True))
def test_same_wallet_completions_share_old_interest_only_once(touch):
    prefix = pending_interest_request(12, sibling=True)
    request = pending_interest_request(14, sibling=True, touch=touch)
    explicit = _simulate(pending_interest_request(14, sibling=True, touch=touch, accrue=True))
    expected = projected_interest_risk(explicit)
    assert set(expected) == ({0, 1} if touch else {0, 1, 2, 3})
    _, cold = resume_credit(prefix, request)
    for result in (_simulate(request), cold):
        paths = projected_interest_risk(result)
        assert paths.keys() == expected.keys()
        for mask in paths.keys() - {0}:
            assert paths[mask] == pytest.approx(expected[mask])
        assert draws(result) == ([(9, 40, 9), (14, 40, 12)] if touch else [(9, 40, 9)])
        assert wallet(result, 1)["interest"] == (9 if touch else 0)


@pytest.mark.parametrize("refresh_at", (7, 8, 13))
def test_unused_expired_rate_can_be_replaced_at_the_new_cutoff(refresh_at):
    update = loan_event(91, refresh_at, "borrow_terms", (0, 1, 10, 0, 30, 0, 50))

    def at(horizon):
        return with_loan_updates(request(horizon, (place(40, 4, 1),), maximum_age=6,
                                         quotes=(opportunity(66, 14),)), update)

    before, restored = resume_credit(at(6), at(20))
    assert settlement(before) == (0, 3, 0)
    for result in (_simulate(at(20)), restored):
        assert _fills(result) == [(40, 0, 14, -1, "90")]
        assert draws(result) == [(14, 40, 9)]
        assert settlement(result) == (0, 0, 9)
        assert wallet(result, 1)["interest"] == 0


@pytest.mark.parametrize("price", (90, 110))
def test_recall_with_unused_expired_terms_keeps_funded_matching(price):
    order = place(40, 4, 1)
    order = replace(order, command=replace(order.command, price_ticks=price))
    quote = replace(opportunity(66, 14), price_ticks=price)
    recall = loan_event(91, 13, "recall", (0, 1))

    def at(horizon):
        return with_loan_updates(request(horizon, (order,), maximum_age=6, quotes=(quote,)), recall)

    _, restored = resume_credit(at(8), at(20))
    for result in (_simulate(at(20)), restored):
        assert not draws(result) and wallet(result, 1)["interest"] == 0
        if price == 110:
            assert _fills(result) == [(40, 0, 14, -1, "110")]
            assert settlement(result) == (11, 0, 0)
        else:
            assert _fills(result) == []
            assert settlement(result) == (3, 0, 0)
            assert reports(result)[-1]["reason"] == "BORROW_CAPACITY"


@pytest.mark.parametrize("economic_at", (8, 9, 12))
def test_late_working_credit_recall_effect_is_at_available_cursor(economic_at):
    recall = replace(loan_event(91, 12, "recall", (0, 1)), economic_at=economic_at)

    def at(horizon):
        base = request(horizon, (place(40, 4),), quotes=(opportunity(65, 9), opportunity(66, 14)))
        return with_loan_updates(interest_terms(base, period=3), recall)

    before, restored = resume_credit(at(11), at(22))
    assert draws(before) == [(9, 40, 9)]
    for result in (_simulate(at(22)), restored):
        assert _fills(result) == [(40, 0, 9, -1, "90")]
        assert draws(result) == [(9, 40, 9)]
        assert settlement(result) == (0, 0, 9) and wallet(result, 1)["interest"] == 9
        interest, = [row for row in _rows(result, "account.operations") if row["kind"] == "AccrueInterest"]
        assert (interest["economic_at"], interest["available_at"], interest["count"]) == (12, 12, 9)
        assert reports(result)[-1]["reason"] == "BORROW_CAPACITY"


def test_rate_expiry_cannot_authorize_new_draw_or_guess_unpriced_interest():
    unused = request(20, (), maximum_age=6)
    borrow = loan_event(91, 13, "borrow", (0, 1, 1))
    with pytest.raises(ValueError, match="stale borrow rate"):
        _simulate(with_loan_updates(unused, borrow))

    used = request(20, (place(40, 4, 1),), maximum_age=10, quotes=(opportunity(65, 9),))
    renewal = loan_event(91, 13, "borrow_terms", (0, 1, 10, 0, 30, 0, 50))
    with pytest.raises(ValueError, match="stale borrow rate"):
        _simulate(with_loan_updates(interest_terms(used, period=5), renewal))


@pytest.mark.parametrize("borrowers,capacity,exit_at", ((1, 0, 6), (1, 1, 6),
    (2, 4, 6), (2, 5, 6), (1, 0, 9), (2, None, 6)))
def test_pending_credit_loss_does_not_block_a_funded_order(borrowers, capacity, exit_at):
    commands = []
    for identity, at in ((39, 4), (41, 5))[:borrowers]:
        row = _command(identity, at, 0, 1, 2, 100)
        commands.append(replace(row, command=replace(row.command, symbol=1)))
    exit_order = place(40, exit_at, 1)
    commands += [replace(exit_order, command=replace(exit_order.command, price_ticks=110))]
    quote = replace(opportunity(66, 14), price_ticks=110)
    update = (loan_event(91, 7, "recall", (0, 1)) if capacity is None
              else loan_event(91, 7, "borrow_terms", (0, 1, 10, 0, capacity, 0, 50)))

    def at(horizon):
        return with_loan_updates(request(horizon, commands, quotes=(quote,)), update)

    before, restored = resume_credit(at(8), at(20))
    paths = {path.commitment_ids: path.rejection for path in okx_point_paths(before)}
    if capacity == 4:
        assert paths[(39,)] is None and paths[(41,)] is None
        assert paths[(39, 41)] == "BorrowCapacity"
    if capacity is None:
        assert paths[(39,)] == paths[(41,)] == "BorrowCapacity"
    for result in (restored, _simulate(at(20))):
        assert _fills(result) == [(40, 0, 14, -1, "110")]
        assert settlement(result) == (8, 3, 0)
        assert draws(result) == []
        assert [row["count"] for row in _rows(result, "account.fees")] == [2]
        assert all(_order_state(result, row.command.order_id)[:2] == (0, 2)
                   for row in commands[:-1])


def okx_point_paths(result):
    return result.portfolio_risk_snapshot(
        account=0, required_profile="okx_account_margin").declared_completion_paths


@pytest.mark.parametrize("new_terms_at", (13, 15, None))
def test_actual_draw_needs_capacity_at_match_and_recall_survives_new_terms(new_terms_at):
    if new_terms_at is None:
        updates = (loan_event(91, 7, "recall", (0, 1)),
                   loan_event(92, 13, "borrow_terms", (0, 1, 10, 0, 30, 0, 50)))
    else:
        updates = (loan_event(91, 7, "borrow_terms", (0, 1, 10, 0, 0, 0, 50)),
                   loan_event(92, new_terms_at, "borrow_terms", (0, 1, 10, 0, 30, 0, 50)))

    def at(horizon):
        only_order = request(horizon, (place(40, 4, 1),), quotes=(opportunity(66, 14),))
        return with_loan_updates(only_order, *updates)

    before, restored = resume_credit(at(8), at(20))
    assert settlement(before) == (0, 3, 0)
    for result in (restored, _simulate(at(20))):
        if new_terms_at == 13:
            assert _fills(result) == [(40, 0, 14, -1, "90")]
            assert draws(result) == [(14, 40, 9)]
            assert settlement(result) == (0, 0, 9)
        else:
            assert _fills(result) == draws(result) == []
            assert settlement(result) == (3, 0, 0)
            cancel, = [row for row in reports(result) if row["report_kind"] == 7]
            assert (cancel["economic_at"], cancel["reason"]) == (14, "BORROW_CAPACITY")


@pytest.mark.parametrize("price,lots,age,expected,working,cancels", (
    (110, 1, 6, (11, 0, 0), 0, True),
    (111, 1, 6, (0, 12, 0), 1, False),
    (110, 2, 6, (19, 0, 0), 0, False),
    (110, 1, 50, (0, 11, 0), 1, False),
))
def test_funded_partial_and_unfundable_leaves_have_separate_receipts(
    price, lots, age, expected, working, cancels,
):
    quote = replace(opportunity(66, 14), price_ticks=price, lots=lots)

    def at(horizon):
        return request(horizon, (place(40, 4),), quotes=(quote,), maximum_age=age)

    _, restored = resume_credit(at(8), at(20))
    for result in (restored, _simulate(at(20))):
        assert _fills(result) == [(40, 0, 14, -lots, str(price))]
        assert settlement(result) == expected and not draws(result)
        assert _order_state(result, 40)[:2] == (lots, working)
        assert [row["count"] for row in _rows(result, "account.fees")] == [lots * 2]
        fill, = [row for row in reports(result) if row["report_kind"] == 3]
        canceled = [row for row in reports(result) if row["report_kind"] == 7]
        if cancels:
            cancel, = canceled
            assert (fill["working_count"], fill["terminal_unfilled_count"]) == (1, 0)
            assert cancel["report_id"] > fill["report_id"]
            assert (cancel["economic_at"], cancel["available_at"], cancel["received_at"]) == (14, 14, 17)
            assert (cancel["filled_count"], cancel["working_count"], cancel["terminal_unfilled_count"]) == (1, 0, 1)
            assert cancel["reason"] == "BORROW_CAPACITY_REMAINDER_CANCELED"
        else:
            assert not canceled


@pytest.mark.parametrize("retaining_amend", (False, True))
def test_maker_partial_removes_unfunded_leaves_from_the_actual_queue(retaining_amend):
    book = depth(2, 89)
    initial = replace(book.events[0], levels=(*book.events[0].levels,
        LiquidityExecutionLevel(side=-1, price_ticks=90, lots=1)))
    trade = replace(initial, event_id=801, source_sequence=2, sequence=2, previous_sequence=1,
        economic_at=14, available_at=14, received_at=14, kind="trade", levels=(),
        trade_id=200, aggressor_side=1, price_ticks=90, lots=2)
    book = replace(book, events=(initial, trade))
    commands = (place(40, 4),)
    if retaining_amend:
        commands += (revision(50, 10, "amend", revision_id=2, demand_unit="lots", demand_count=1),)

    def at(horizon):
        body = request(horizon, commands, maximum_age=6, maker_rate="1", book=book).financial
        balances = tuple((account, currency, (11, *counts[1:]) if currency == 1 else counts)
                         for account, currency, counts in body.opening_balances)
        return FinancialExecutionRequestV1(financial=replace(body, opening_balances=balances))

    working, restored_before = resume_credit(at(8), at(20))
    assert working.native.order_execution.liquidity.queue_keys.reshape(-1, 4)[:, 0].tolist() == [40]
    terminal, restored_after = resume_credit(at(18), at(20))
    for result in (terminal, restored_before, restored_after, _simulate(at(20))):
        assert _fills(result) == [(40, 0, 14, -1, "90")]
        assert settlement(result) == (0, 0, 0)
        assert not draws(result)
        assert [row["count"] for row in _rows(result, "account.fees")] == [1]
        assert result.native.order_execution.liquidity.queue_keys.tolist() == []
        rows = reports(result)
        if retaining_amend:
            amended, = [row for row in rows if row["command_id"] == 50 and row["report_kind"] != 3]
            assert (amended["report_kind"], amended["revision_id"], amended["working_count"]) == (9, 2, 1)
            assert (amended["economic_at"], amended["received_at"], amended["reason"]) == (10, 13, None)
            assert all(row["report_kind"] != 7 for row in rows)
        else:
            cancel, = [row for row in rows if row["report_kind"] == 7]
            assert (cancel["filled_count"], cancel["working_count"], cancel["terminal_unfilled_count"]) == (1, 0, 1)
            assert cancel["reason"] == "BORROW_CAPACITY_REMAINDER_CANCELED"


@pytest.mark.parametrize("reprice", (False, True))
def test_amend_keeping_book_priority_validates_on_the_maker_fee_grid(reprice):
    book = depth(6, 80)
    turn = replace(book.events[0], event_id=801, source_sequence=2, sequence=2,
        previous_sequence=1, economic_at=11, available_at=11, received_at=11,
        levels=(LiquidityExecutionLevel(side=-1, price_ticks=90, lots=1),))
    trade = replace(turn, event_id=802, source_sequence=3, sequence=3, previous_sequence=2,
        economic_at=14, available_at=14, received_at=14, kind="trade", levels=(),
        trade_id=200, aggressor_side=1, price_ticks=90, lots=2)
    book = replace(book, events=(*book.events, turn, trade))
    amend = revision(50, 10, "amend", revision_id=2, demand_unit="lots", demand_count=1,
                     price_ticks=91 if reprice else None)

    def at(horizon):
        body = request(horizon, (place(40, 8), amend), capacity=50, maker_rate="1", book=book).financial
        primary, linear = body.order_bundle.instruments
        fee = replace(linear.taker_fees[0], rate="0.5")
        orders = replace(body.order_bundle, instruments=(primary, replace(linear, taker_fees=(fee,))))
        currencies = tuple(replace(row, rounding="exact") if index == 1 else row
                           for index, row in enumerate(body.currencies))
        return FinancialExecutionRequestV1(financial=replace(body, order_bundle=orders, currencies=currencies))

    _, restored = resume_credit(at(9), at(20))
    for result in (restored, _simulate(at(20))):
        assert _fills(result) == [(40, 0, 14, -1, "90")]
        assert [row["count"] for row in _rows(result, "account.fees")] == [1]
        assert _order_state(result, 40)[:2] == (1, 1 if reprice else 0)
        response, = [row for row in reports(result) if row["command_id"] == 50
                     and row["report_kind"] != 3]
        assert response["reason"] == ("QUANTITY_MINIMUM" if reprice else None)
