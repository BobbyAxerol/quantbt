"""The recorded futures lifecycle keeps its native state across owner changes."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1

from .test_physical_action_receipts import _actions, _metrics
from .test_predeclared_report_lineage_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, _balances, _client_views, _first_owner, _restore, _rows,
    at_horizon, config, submitted_clocks, suffix,
)
from .test_product_claim_correction_batch import claim_batch, claims


def product_tape(cut, cross, *, predeclared):
    template, plan = claim_batch(35, cross=cross, authority=False)
    data = template.financial
    events = []
    for row in data.product_bundle.events:
        if row.kind == 'definition':
            row = replace(row, profile=replace(row.profile, fixing_start=15, fixing_end=15))
        elif row.kind == 'fixing':
            row = replace(row, payload=(0, 15, 15, 1), economic_at=15, available_at=15, received_at=15)
        elif row.kind == 'expiry_retire_orders_v1':
            row = replace(row, available_at=17, received_at=20 + int(row.event_id == 2003))
        elif row.kind == 'payment':
            amount, at, receipt = {2004:(2,22,26), 2005:(4,23,27), 2052:(3,28,31), 2053:(1,29,32)}[row.event_id]
            row = replace(row, payload=(row.payload[0], amount), economic_at=at, available_at=at, received_at=receipt)
        events.append(row)
    whole = replace(template, financial=replace(data, product_bundle=replace(data.product_bundle, events=tuple(events)),
        order_bundle=replace(data.order_bundle, recorded_reports=tuple(row for row in data.order_bundle.recorded_reports
                                                                      if row.available_at < 15))))
    source = at_horizon(whole, cut)
    if not predeclared:
        finance = source.financial
        source = replace(source, financial=replace(finance, product_bundle=replace(finance.product_bundle,
            events=tuple(row for row in events if row.available_at <= cut))))
    return source, whole, plan


def live_product_suffix(prior, request, cut, *, new_products=False):
    data = request.financial
    events = tuple(row for row in data.product_bundle.events if new_products and row.available_at > cut)
    bundle = replace(data.product_bundle, events=events) if events else None
    return suffix(prior, replace(request, financial=replace(data, carry_bundle=replace(data.carry_bundle, events=()),
                                                            product_bundle=bundle)), cut)


def product_reference(whole, plan, cut):
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        views = _client_views(owner, after=cut)
        result = owner.result(finalize=True).with_action_fx_basis((whole,))
    return views, result


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize(('cut', 'predeclared'), ((14, True), (15, False)), ids=('before-fixing', 'after-fixing'))
def test_live_product_keeps_booked_fixing_expiry_hold_and_receipts(cross, cut, predeclared):
    source, whole, plan = product_tape(cut, cross, predeclared=predeclared)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    assert [row['lots'] for row in _rows(prior, 'account.terminal_positions')] == [1, 1]
    views, expected = product_reference(whole, plan, cut)
    options = config(prior, plan)
    root = live_product_suffix(prior, source, cut)
    tail = live_product_suffix(prior, whole, cut, new_products=not predeclared)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        assert _balances(owner.result()) == _balances(prior)
        assert _rows(owner.result(), 'carry.products.fixings') == _rows(prior, 'carry.products.fixings')
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == views
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert _balances(result) == _balances(expected) == {(0, 0): (111, 0, 0, 0), (1, 0): (95, 0, 0, 0)}
    assert not _rows(result, 'account.terminal_reservations')
    assert claims(result) == claims(expected) == {2002: (5, 0, 0), 2003: (5, 0, 0)}
    products = {row.event_id for row in whole.financial.product_bundle.events if row.available_at > cut}
    assert submitted_clocks(result, products) == submitted_clocks(expected, products)
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [31, 32]
    assert _metrics(result) == _metrics(expected)
    assert [_metrics(result)[m] for m in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost', 'win_rate')] == [2, 6, 5, 4, .5]


def test_product_fixing_and_schedule_survive_two_detached_boundaries():
    source, whole, plan = product_tape(14, True, predeclared=True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    middle = live_product_suffix(prior, at_horizon(whole, 15), 14)
    with NativeFinancialStreamSessionV2(middle, **config(prior, plan)) as owner:
        first_views = _client_views(owner)
        after_fixing = owner.result(finalize=True).with_action_fx_basis((middle,))
    fixing, = _rows(after_fixing, 'carry.products.fixings')
    assert (fixing['fixing_id'], fixing['value'], fixing['available_at']) == (2001, '105', 15)
    suffix_request = live_product_suffix(after_fixing, whole, 15)
    with NativeFinancialStreamSessionV2(suffix_request, **config(after_fixing, plan)) as owner:
        final_views = _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((suffix_request,))
    expected_views, expected = product_reference(whole, plan, 14)
    assert first_views | final_views == expected_views
    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)


def test_relabeling_registered_product_expiry_cannot_book_a_second_claim():
    source, whole, plan = product_tape(14, False, predeclared=True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, tail = (live_product_suffix(prior, request, 14) for request in (source, whole))
    expiry = next(row for row in whole.financial.product_bundle.events if row.event_id == 2002)
    aliased = replace(expiry, event_id=3010, source_id=3010)
    bad_products = replace(source.financial.product_bundle, events=(aliased,))
    bad = replace(tail, financial=replace(tail.financial, product_bundle=bad_products))
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        _client_views(owner)
        state = owner.state()
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with pytest.raises(ValueError, match='product input is already owned by the predecessor'):
            owner.append(bad, expected_generation=0)
        assert owner.state() == state
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == packet
        owner.append(tail, expected_generation=0)
        _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert claims(result) == {2002: (5, 0, 0), 2003: (5, 0, 0)}
