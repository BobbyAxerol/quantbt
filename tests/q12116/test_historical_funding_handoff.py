"""Late funding measures original inventory at the economic timestamp."""

from dataclasses import replace

import pytest

from .test_predeclared_funding_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, NativeFinancialStreamSessionV2, _actions, _balances, _client_views,
    _first_owner, _metrics, _restore, _rows, at_horizon, config, funding_suffix, funding_tape,
    reference, submitted_clocks, with_financial,
)


def historical_tape(cut, cross, *, economic_at=3, predeclared=False):
    _, template, plan = funding_tape(cut, cross)
    data = template.financial
    entitlement, payment, correction = data.carry_bundle.events
    events = (
        replace(entitlement, economic_at=economic_at, available_at=25, received_at=25),
        replace(payment, economic_at=26, available_at=26),
        replace(correction, economic_at=27, available_at=27),
    )
    whole = with_financial(template, replace(data, carry_bundle=replace(data.carry_bundle, events=events)))
    source = at_horizon(whole, cut)
    if not predeclared:
        source = replace(source, financial=replace(source.financial, carry_bundle=replace(data.carry_bundle, events=())))
    return source, whole, plan


def historical_requests(cut, cross, *, economic_at=3, predeclared=False):
    source, whole, plan = historical_tape(cut, cross, economic_at=economic_at, predeclared=predeclared)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root = funding_suffix(prior, source, cut)
    tail = funding_suffix(prior, whole, cut, new_funding=not predeclared)
    return prior, root, tail, whole, plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize(('cut', 'economic_at', 'predeclared'), (
    (23, 3, False), (23, 3, True), (8, 8, False),
), ids=('learned-after-cut', 'registered-before-cut', 'same-time-as-close'))
def test_delayed_entitlement_uses_historical_lots_after_detaching(cross, cut, economic_at, predeclared):
    prior, root, tail, whole, plan = historical_requests(cut, cross, economic_at=economic_at, predeclared=predeclared)
    views, expected = reference(whole, plan, cut)
    assert not any(row['account'] == 0 and row['lots'] for row in _rows(prior, 'account.terminal_positions'))
    options = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        assert _balances(owner.result()) == _balances(prior)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == views
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == int(cut == 8)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    entitlement, = _rows(result, 'carry.entitlements')
    payment, = _rows(result, 'carry.funding_payments')
    assert (entitlement['lots'], payment['amount'], payment['revision']) == (1, -2, 1)
    assert _balances(result) == _balances(expected) == {(0, 0): (106, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [33, 31]
    assert _metrics(result) == _metrics(expected)
    assert [_metrics(result)[key] for key in ('closed_count', 'net_pnl', 'allocated_funding_cost', 'win_rate')] == [2, -2, 2, .5]
    assert submitted_clocks(result, {1001, 1002, 1003}) == submitted_clocks(expected, {1001, 1002, 1003})


def test_registered_late_funding_keeps_original_history_through_two_detachments():
    first_cut, second_cut = 8, 23
    source, whole, plan = historical_tape(first_cut, True, economic_at=8, predeclared=True)
    initial = _first_owner(source, plan).with_action_fx_basis((source,))
    first_suffix = funding_suffix(initial, at_horizon(whole, second_cut), first_cut)
    with NativeFinancialStreamSessionV2(first_suffix, **config(initial, plan)) as owner:
        early = _client_views(owner)
        middle = owner.result(finalize=True).with_action_fx_basis((first_suffix,))
    assert not any(row['lots'] for row in _rows(middle, 'account.terminal_positions'))
    final_suffix = funding_suffix(middle, whole, second_cut)
    with NativeFinancialStreamSessionV2(final_suffix, **config(middle, plan)) as owner:
        late = _client_views(owner)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True).with_action_fx_basis((final_suffix,))
    expected_views, expected = reference(whole, plan, first_cut)
    assert early | late == expected_views
    assert _balances(result) == _balances(expected) == {(0, 0): (106, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    assert _metrics(result) == _metrics(expected)
    entitlement, = _rows(result, 'carry.entitlements')
    assert entitlement['lots'] == 1
