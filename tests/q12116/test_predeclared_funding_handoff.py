"""Funding state and original receipt clocks survive a detached native owner."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1

from .test_physical_action_funding_completion import _funding_request
from .test_physical_action_receipts import _actions, _metrics
from .test_predeclared_report_lineage_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, _balances, _client_views, _first_owner, _restore,
    _rows, at_horizon, config, submitted_clocks, suffix,
)


def funding_tape(cut, cross, *, initial='0.01', revised='0.02', predeclared=True):
    whole, plan = _funding_request(35, cross=cross, rate=initial, revised_rate=revised)
    source = at_horizon(whole, cut)
    if not predeclared:
        data = source.financial
        source = replace(source, financial=replace(data, carry_bundle=replace(data.carry_bundle,
            events=tuple(row for row in data.carry_bundle.events if row.available_at <= cut))))
    return source, whole, plan


def funding_suffix(prior, request, cut, *, new_funding=False):
    data = request.financial
    events = tuple(row for row in data.carry_bundle.events if new_funding and row.available_at > cut)
    return suffix(prior, replace(request, financial=replace(data, carry_bundle=replace(
        data.carry_bundle, events=events))), cut)


def reference(whole, plan, cut):
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        views = _client_views(owner, after=cut)
        result = owner.result(finalize=True).with_action_fx_basis((whole,))
    return views, result


def with_financial(request, financial):
    typed = FinancialExecutionRequestV1(financial=financial)
    caps = tuple(sorted(set(typed.handshake.required_capabilities) | set(request.handshake.required_capabilities)))
    return replace(typed, handshake=replace(typed.handshake, required_capabilities=caps))


def assert_funding(result, expected, *, amount, terminal):
    assert _balances(result) == _balances(expected) == {
        (0, 0): (108 + amount, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    payment, = _rows(result, 'carry.funding_payments')
    assert (payment['payment_id'], payment['entitlement'], payment['amount'], payment['revision']) == (1002, 1001, amount, 1)
    entitlement, = _rows(result, 'carry.entitlements')
    assert (entitlement['lots'], entitlement['paid']) == (1, True)
    values = _metrics(result)
    assert values == _metrics(expected)
    assert [values[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost', 'win_rate')] == [
        2, amount, 5, -amount, .5]
    assert [action['completion']['terminal_at_ns'] for action in _actions(result).values()] == [terminal, 31]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize(('cut', 'initial', 'revised', 'amount', 'terminal'), (
    (2, '0.01', '0.02', -2, 33),
    (23, '0.004', '0.003', 0, 24),
    (24, '0.01', '0.02', -2, 33),
    (25, '0.004', '0.01', -1, 33),
), ids=('before-entitlement', 'unpaid-rounded-zero', 'booked-unreceived', 'zero-then-monetary-revision'))
def test_predeclared_funding_preserves_entitlement_payment_revision_and_outcome(cross, cut, initial, revised, amount, terminal):
    source, whole, plan = funding_tape(cut, cross, initial=initial, revised=revised)
    views, expected = reference(whole, plan, cut)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    root, tail = (funding_suffix(prior, request, cut) for request in (source, whole))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        assert _balances(owner.result()) == _balances(prior)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == views
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == (2 if cut == 2 else 0)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    pending = {row.event_id for row in whole.financial.carry_bundle.events if row.available_at > cut}
    assert submitted_clocks(result, pending) == submitted_clocks(expected, pending)
    posted = [row['count'] for row in _rows(result, 'account.operations')
              if row['kind'] == 'SettledCashflow' and row['channel'] == 'Funding']
    assert posted == ([] if not amount else [-1, -1] if cut == 2 else [-1])
    assert_funding(result, expected, amount=amount, terminal=terminal)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_newly_learned_funding_revision_uses_detached_original_payment(cross):
    cut = 24
    source, whole, plan = funding_tape(cut, cross, predeclared=False)
    views, expected = reference(whole, plan, cut)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root = funding_suffix(prior, source, cut)
    tail = funding_suffix(prior, whole, cut, new_funding=True)
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        assert _client_views(owner) == {}
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == views
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert_funding(result, expected, amount=-2, terminal=33)


def test_relabeling_pending_funding_revision_cannot_book_it_twice():
    cut = 24
    source, whole, plan = funding_tape(cut, True)
    _, expected = reference(whole, plan, cut)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, tail = (funding_suffix(prior, request, cut) for request in (source, whole))
    data = tail.financial
    revision = whole.financial.carry_bundle.events[-1]
    duplicate = replace(revision, event_id=4010, source_id=4011)
    bad = replace(tail, financial=replace(data, carry_bundle=replace(data.carry_bundle, events=(duplicate,))))
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        _client_views(owner)
        state = owner.state()
        balances = _balances(owner.result())
        with pytest.raises(ValueError, match='funding input is already owned by the predecessor'):
            owner.append(bad, expected_generation=0)
        assert owner.state() == state
        assert _balances(owner.result()) == balances
        owner.append(tail, expected_generation=0)
        _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert_funding(result, expected, amount=-2, terminal=33)


def test_late_entitlement_without_original_position_history_does_not_use_opening_lots():
    cut = 23
    source, whole, plan = funding_tape(cut, False)
    finance = source.financial
    source = replace(source, financial=replace(finance, carry_bundle=replace(finance.carry_bundle, events=())))
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    assert not any(row['lots'] for row in _rows(prior, 'account.terminal_positions'))
    root, tail = (funding_suffix(prior, request, cut) for request in (source, whole))
    data = tail.financial
    old = replace(whole.financial.carry_bundle.events[0], economic_at=0, available_at=25, received_at=25)
    bad = with_financial(tail, replace(data, carry_bundle=replace(data.carry_bundle, events=(old,))))
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        _client_views(owner)
        state = owner.state()
        with pytest.raises(ValueError, match='late funding entitlement requires original position history'):
            owner.append(bad, expected_generation=0)
        assert owner.state() == state


def foreign_tape(cross):
    from quantbt.core.carry import CarryEvent
    from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice
    from quantbt.core.risk import CollateralSchedule, CollateralTier

    _, request, plan = funding_tape(24, cross)
    data = request.financial
    book = data.order_bundle
    fx = (FinancialPrice(1., 0, 0, revision=1, maximum_age_ns=100),
          FinancialPrice(2., 0, 0, revision=1, maximum_age_ns=100))
    collateral = CollateralSchedule(1, (CollateralTier(None, 1.),))
    risk = replace(book.initial_risk, frame=replace(book.initial_risk.frame, fx=fx),
        profiles=tuple(replace(profile, collateral=(*profile.collateral, collateral))
                       for profile in book.initial_risk.profiles))
    balances = tuple((account, currency, (count, 0, 0, 0, 0, 0, 0)) for account in (0, 1)
                     for currency, count in ((0, 1000), (1, 100)))
    reports = tuple(replace(row, operation=replace(row.operation,
        fees=tuple((1, amount, source) for _, amount, source in row.operation.fees)))
        for row in book.recorded_reports)
    quotes = tuple(CarryEvent(identity, 'fx', (1, 100), at, at, identity, 0,
        reference=price, revision=revision) for identity, at, price, revision in (
        (2001, 23, '2', 2), (2002, 25, '3', 3)))
    conversions = tuple(FinancialOperation(identity, identity, 'spot_fill', (account, 1, 0, -count),
        at, at, price='3', definition_revision=1) for identity, account, count, at in (
        (50, 0, 106, 27), (51, 1, 92, 29)))
    finances = replace(data, currencies=(FinancialCurrency('1'), FinancialCurrency('1')), fx=fx,
        instruments=(replace(data.instruments[0], settlement=1),), opening_balances=balances,
        order_bundle=replace(book, initial_risk=risk, recorded_reports=reports))
    root = with_financial(request, replace(finances, as_of=24, carry_bundle=replace(
        data.carry_bundle, events=(*data.carry_bundle.events, quotes[0]))))
    whole = with_financial(request, replace(finances,
        operations=(*data.operations, *conversions), carry_bundle=replace(data.carry_bundle,
            events=(*data.carry_bundle.events, *quotes))))
    return root, whole, plan, quotes[1], conversions


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_imported_funding_revision_uses_its_own_actual_foreign_fx_fixing(cross):
    from quantbt.core.financial_replay import FinancialPrice
    from quantbt.core.financial_stream_binding import FinancialInputClockV2

    source, whole, plan, quote, conversions = foreign_tape(cross)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    expected = _first_owner(whole, plan).with_action_fx_basis((whole,))
    root, tail = (funding_suffix(prior, request, 24) for request in (source, whole))

    def opening(request, events=(), operations=()):
        data = request.financial
        orders = data.order_bundle
        fx = data.fx[0], FinancialPrice(2., 23, 23, revision=2, maximum_age_ns=100)
        risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, fx=fx))
        return with_financial(request, replace(data, fx=fx,
            carry_bundle=replace(data.carry_bundle, events=events), operations=operations,
            order_bundle=replace(orders, initial_risk=risk)))

    root, tail = opening(root), opening(tail, (quote,), conversions)
    clocks = tuple(FinancialInputClockV2(operation_id=row.operation_id, source_id=row.source_event_id,
                                       source_sequence=0) for row in conversions)
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        _client_views(owner)
        owner.append(tail, expected_generation=0, financial_clocks=clocks)
        _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert _balances(result) == _balances(expected) == {
        (0, 0): (1318, 0, 0, 0), (0, 1): (0, 0, 0, 0),
        (1, 0): (1276, 0, 0, 0), (1, 1): (0, 0, 0, 0)}
    assert _metrics(result) == _metrics(expected)
    assert _metrics(result)['allocated_funding_cost'] == 5
