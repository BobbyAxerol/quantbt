"""Carry atomic recorded corrections and their owners across a financial stream cut."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

from .test_imported_product_claim_settlement import FX_CLOCKS, config, successor
from .test_physical_action_durable_receipts import _advance
from .test_physical_action_receipts import _actions, _metrics
from .test_predeclared_report_lineage_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, _balances, _client_views, _first_owner, _restore, _rows, at_horizon,
    submitted_clocks, suffix,
)
from .test_product_claim_correction_fx import assert_foreign_outcomes, foreign_claim_batch
from .test_product_claim_correction_batch import claims
from .test_recorded_correction_batch import assert_linear_batch, linear_batch
from .test_recorded_correction_group import assert_linear, physical as linear_group


def product_source(whole, cross, hedged):
    root, plan = foreign_claim_batch(19, cross=cross, hedged=hedged)
    data = root.financial
    reports = whole.financial.order_bundle.recorded_reports
    products = whole.financial.product_bundle.events
    authorizations = tuple(row for row in products if row.kind == 'authorize_fill_restatement_v3')
    root = replace(root, handshake=whole.handshake, financial=replace(data,
        product_bundle=replace(data.product_bundle, events=(*data.product_bundle.events, *authorizations)),
        order_bundle=replace(data.order_bundle, recorded_reports=reports)))
    return root, plan


def product_suffix(prior, request, horizon):
    tail = successor(prior, request, opening=19, horizon=horizon)
    data = tail.financial
    if data.product_bundle is None:
        return tail
    events = tuple(row for row in data.product_bundle.events if row.kind != 'authorize_fill_restatement_v3')
    return replace(tail, financial=replace(data, product_bundle=replace(data.product_bundle, events=events)
                                           if events else None))


def atomic_tape(mode, cross, hedged=False):
    if mode == 'product':
        whole, _ = foreign_claim_batch(37, cross=cross, hedged=hedged)
        source, plan = product_source(whole, cross, hedged)
        return source, whole, plan, 19
    factory, cut = (linear_group, 13) if mode == 'group' else (linear_batch, 19)
    whole, plan = factory(40, cross=cross)
    return at_horizon(whole, cut), whole, plan, cut


def reference(whole, plan, cut, mode):
    if mode == 'product':
        original = _first_owner(whole, plan).with_action_fx_basis((whole,))
        return None, original
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        receipts = _client_views(owner, after=cut)
        result = owner.result(finalize=True).with_action_fx_basis((whole,))
    return receipts, result


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('mode', ('group', 'batch'))
def test_predeclared_atomic_linear_report_keeps_reserves_and_actual_receipts(mode, cross):
    source, whole, plan, cut = atomic_tape(mode, cross)
    expected, continuous = reference(whole, plan, cut, mode)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    scheduled = options['imported_action_prefix'].terminal_order_receipts().scheduled
    assert {row for row in scheduled if row[0] == 350} == (
        {(350, 10, 0)} if mode == 'group' else {(350, 10, 0), (350, 20, 1)})
    if mode == 'batch':
        assert all('order:pending-event:350' in action['completion']['pending_obligation_ids']
                   for action in _actions(prior).values())
    root, tail = (suffix(prior, request, cut) for request in (source, whole))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        assert _balances(owner.result()) == _balances(prior)
        assert _rows(owner.result(), 'account.terminal_reservation_resources') == _rows(
            prior, 'account.terminal_reservation_resources')
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, checkpoint, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == expected
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == (1 if mode == 'group' else 0)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert _balances(result) == _balances(continuous)
    assert _rows(result, 'account.terminal_positions') == _rows(continuous, 'account.terminal_positions')
    correction_rows = [row for row in _rows(result, 'account.operations') if row['kind'] == 'Correction']
    assert len(correction_rows) == 2 and {row['causation_id'] for row in correction_rows} == {350}
    pending = {row.event_id for row in whole.financial.order_bundle.recorded_reports if row.available_at > cut}
    assert submitted_clocks(result, pending) == submitted_clocks(continuous, pending)
    if mode == 'group':
        assert_linear(result)
    else:
        assert_linear_batch(result, delivered=True)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('hedged', (False, True), ids=('same-side', 'hedged'))
def test_predeclared_product_batch_keeps_both_claims_original_fx_and_paid_funding(cross, hedged):
    source, whole, plan, cut = atomic_tape('product', cross, hedged)
    _, continuous = reference(whole, plan, cut, 'product')
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    scheduled = options['imported_action_prefix'].terminal_order_receipts().scheduled
    assert {(350, 10, 0), (350, 20, 1), (2050, 10, 0), (2051, 20, 1)} <= set(scheduled)
    root, middle, tail = (product_suffix(prior, whole, horizon) for horizon in (19, 20, 37))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        assert claims(owner.result()) == claims(prior)
        owner.append(middle, expected_generation=0)
        assert _client_views(owner) == {}
        assert owner.result().native.order_execution.correction_count == 2
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, checkpoint, options) as owner:
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        assert _advance(owner).count(29) == 2
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))
    assert result.native.order_execution.original_fill_count == 0
    assert_foreign_outcomes(result, horizon=37, hedged=hedged)
    assert [row['native_funding_counts'] for row in _actions(result).values()] == [
        row['native_funding_counts'] for row in _actions(continuous).values()]
    assert claims(result) == claims(continuous)
    assert _metrics(result) == _metrics(continuous)
    assert submitted_clocks(result, {350, 351, 2050, 2051}) == submitted_clocks(continuous, {350, 351, 2050, 2051})


def test_invalid_second_member_of_predeclared_batch_cannot_commit_first_member():
    whole, _ = foreign_claim_batch(20, cross=True)
    data = whole.financial
    reports = tuple(replace(row, legs=(row.legs[0], replace(row.legs[1], through_report_id=490)))
                    if row.event_id in (350, 351) else row for row in data.order_bundle.recorded_reports)
    whole = replace(whole, financial=replace(data, order_bundle=replace(data.order_bundle, recorded_reports=reports)))
    source, plan = product_source(whole, True, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, tail = (product_suffix(prior, whole, horizon) for horizon in (19, 20))
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        _client_views(owner)
        before = owner.result()
        owner.append(tail, expected_generation=0)
        with pytest.raises(ValueError, match='invalid order lifecycle transition') as failure:
            _client_views(owner)
        partial = failure.value.quantbt_financial_partial
    assert partial.order_execution.correction_count == 0
    for name in ('balance_counts', 'position_lots', 'posting_counts', 'product_pending_claims'):
        assert getattr(partial, name).tolist() == getattr(before.native, name).tolist()


def test_relabeling_batch_rows_cannot_spend_a_predeclared_correction_revision_twice():
    source, whole, plan, cut = atomic_tape('batch', True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, tail = (suffix(prior, request, cut) for request in (source, whole))
    batch = next(row for row in source.financial.order_bundle.recorded_reports if row.event_id == 350)
    legs = tuple(replace(leg, members=tuple(replace(member, report_id=member.report_id + 9000,
        operation=replace(member.operation, operation_id=member.operation.operation_id + 9000))
        for member in leg.members)) for leg in batch.legs)
    relabeled = replace(batch, event_id=700, source_id=701, legs=legs)
    data = tail.financial
    bad = replace(tail, financial=replace(data, order_bundle=replace(data.order_bundle,
        recorded_reports=(relabeled,))))
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        _client_views(owner)
        initial = owner.state()
        before = _balances(owner.result())
        with pytest.raises(ValueError, match='pending market or recorded input is already owned'):
            owner.append(bad, expected_generation=0)
        assert owner.state() == initial
        assert _balances(owner.result()) == before
        owner.append(tail, expected_generation=0)
        _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert_linear_batch(result, delivered=True)
