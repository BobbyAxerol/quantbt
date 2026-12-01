"""Expiry bookkeeping and client knowledge can straddle separate owners."""

from dataclasses import replace

import pytest

from quantbt.core.outcome_source import OutcomeUnavailable

from .test_live_product_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, NativeFinancialStreamSessionV2, _actions, _balances, _client_views,
    _first_owner, _metrics, _restore, _rows, at_horizon, claims, config, live_product_suffix,
    product_reference, product_tape, submitted_clocks,
)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('cut', (16, 17), ids=('due-unbooked', 'booked-unreceived'))
@pytest.mark.parametrize('registered', (False, True), ids=('learned-suffix', 'registered-suffix'))
def test_expiry_handoff_preserves_shadow_book_and_original_clocks(cross, cut, registered):
    source, whole, plan = product_tape(cut, cross, predeclared=registered)
    original = _first_owner(source, plan)
    assert original.native.status == ('UNPRICEABLE' if cut == 16 else 'COMPLETE')
    if cut == 16:
        assert original.nav is None
        assert original.closed_outcomes()['closed_action']['status'] == 'unavailable'
    prior = original.with_action_fx_basis((source,))
    options = config(prior, plan)
    root = live_product_suffix(prior, source, cut)
    tail = live_product_suffix(prior, whole, cut, new_products=not registered)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        opening = owner.result()
        assert _balances(opening) == _balances(prior)
        assert [row['lots'] for row in _rows(opening, 'account.terminal_positions')] == ([1, 1] if cut == 16 else [0, 0])
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        views = _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
    expected_views, expected = product_reference(whole, plan, cut)
    assert views == expected_views
    assert [views[at][0] for at in (20, 21, 31)] == [(0, 2), (0, 1), (0, 0)]
    assert _balances(result) == _balances(expected) == {(0, 0): (111, 0, 0, 0), (1, 0): (95, 0, 0, 0)}
    assert claims(result) == {2002: (5, 0, 0), 2003: (5, 0, 0)}
    assert _metrics(result) == _metrics(expected)
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [31, 32]
    suffix_products = {row.event_id for row in whole.financial.product_bundle.events if row.available_at > cut}
    assert submitted_clocks(result, suffix_products) == submitted_clocks(expected, suffix_products)
    expiry_bookings = [row for row in _rows(result, 'account.operations') if row['kind'] == 'PositionSettlement']
    assert len(expiry_bookings) == (2 if cut == 16 else 0)


def test_unpriced_without_official_fixing_does_not_adopt_expiry_state():
    source, _, plan = product_tape(16, True, predeclared=False)
    data = source.financial
    products = replace(data.product_bundle, events=tuple(row for row in data.product_bundle.events if row.kind != 'fixing'))
    source = replace(source, financial=replace(data, product_bundle=products))
    original = _first_owner(source, plan)
    assert original.native.status == 'UNPRICEABLE'
    assert original.closed_outcomes()['closed_action']['status'] == 'unavailable'
    with pytest.raises(OutcomeUnavailable, match='complete original financial execution'):
        original.with_action_fx_basis((source,))


def test_expiry_state_then_receipt_cross_two_detached_boundaries():
    source, whole, plan = product_tape(16, True, predeclared=True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    middle = live_product_suffix(prior, at_horizon(whole, 17), 16)
    with NativeFinancialStreamSessionV2(middle, **config(prior, plan)) as owner:
        assert _client_views(owner) == {}
        booked = owner.result(finalize=True).with_action_fx_basis((middle,))
    assert claims(booked) == {2002: (5, 5, 0), 2003: (5, 5, 0)}
    assert _metrics(booked)['closed_count'] == 0
    prefix = booked.action_prefix_for_import()
    assert [(row.source_event, row.received_at, row.position[1][0], row.position[2][0])
            for row in prefix.cash_receipts() if row.kind == 'product_expiry'] == [(2002, 20, 1, 0), (2003, 21, 1, 0)]
    tail = live_product_suffix(booked, whole, 17)
    with NativeFinancialStreamSessionV2(tail, **config(booked, plan)) as owner:
        actual_views = _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((tail,))
    expected_views, expected = product_reference(whole, plan, 17)
    assert actual_views == expected_views
    assert _balances(result) == _balances(expected) and _metrics(result) == _metrics(expected)
    assert not any(row['kind'] in ('PositionSettlement', 'Release') for row in _rows(result, 'account.operations'))
    assert len(result.closed_outcomes()['closed_action']['source']['history']['segments']) == 3
