"""Compose expiry handoff, atomic correction and actual foreign cash settlement."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

from .test_imported_product_claim_settlement import FX_CLOCKS, config, successor
from .test_predeclared_report_lineage_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, _balances, _first_owner, _metrics, _restore, _rows, submitted_clocks,
)
from .test_product_claim_correction_batch import claims
from .test_product_claim_correction_fx import assert_foreign_outcomes, foreign_claim_batch


def expiry_correction_tape(cross, hedged, registered):
    cut = 17
    whole, plan = foreign_claim_batch(37, cross=cross, hedged=hedged)
    source, _ = foreign_claim_batch(cut, cross=cross, hedged=hedged)
    if registered:
        data = source.financial
        full = whole.financial
        source = replace(source, handshake=whole.handshake, financial=replace(data,
            product_bundle=full.product_bundle,
            order_bundle=replace(data.order_bundle, recorded_reports=full.order_bundle.recorded_reports)))
    return source, whole, plan, cut


def correction_suffix(prior, whole, cut, horizon, registered):
    request = successor(prior, whole, opening=cut, horizon=horizon)
    if registered:
        return replace(request, financial=replace(request.financial, product_bundle=None))
    data = request.financial
    incoming = whole.financial.order_bundle.recorded_reports
    reports = tuple(row for row in incoming if cut < row.available_at <= horizon)
    return replace(request, financial=replace(data, order_bundle=replace(data.order_bundle, recorded_reports=reports)))


def known_book(owner, after):
    snapshots = {}
    while (view := owner.advance_orders()) is not None:
        at = int(view.received_at)
        if at > after:
            lots = tuple(view.known_position_count(a, 0) for a in (0, 1))
            cash = tuple(view.known_balance_count(a, c, bucket)
                         for a in (0, 1) for c in (0, 1) for bucket in range(7))
            snapshots[at] = (lots, cash)
        owner.submit_orders(())
    return snapshots


def correction_reference(request, plan, cut):
    with NativeFinancialStreamSessionV2(request, execution_source='recorded_reports', outcome_plan=plan) as owner:
        views = known_book(owner, cut)
        final = owner.result(finalize=True).with_action_fx_basis((request,))
    return views, final


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('hedged', (False, True), ids=('same-side', 'hedged'))
@pytest.mark.parametrize('registered', (False, True), ids=('learned', 'registered'))
def test_atomic_correction_preserves_expiry_and_payment_knowledge(cross, hedged, registered):
    source, whole, plan, cut = expiry_correction_tape(cross, hedged, registered)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    assert claims(prior) == {2002: (5, 3, 0), 2003: (-5, -5, 0) if hedged else (5, 5, 0)}
    assert sorted(row.received_at for row in options['imported_action_prefix'].cash_receipts()
                  if row.kind == 'product_expiry') == [18, 18]
    root, middle, tail = (correction_suffix(prior, whole, cut, at, registered) for at in (cut, 20, 37))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, cut) == {}
        assert _balances(owner.result()) == _balances(prior)
        owner.append(middle, expected_generation=0)
        first = known_book(owner, cut)
        assert claims(owner.result()) == {2002: (0, -2, 1), 2003: (-10, -6, 1) if hedged else (10, 6, 1)}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        second = known_book(owner, 20)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))
    expected_views, expected = correction_reference(whole, plan, cut)
    assert first | second == expected_views
    assert claims(result) == claims(expected)
    assert_foreign_outcomes(result, horizon=37, hedged=hedged)
    assert _metrics(result) == _metrics(expected)
    assert not any(row['kind'] == 'PositionSettlement' for row in _rows(result, 'account.operations'))
    assert submitted_clocks(result, {350, 351, 2050, 2051}) == submitted_clocks(expected, {350, 351, 2050, 2051})


def test_learned_after_expiry_correction_and_receipts_cross_two_detached_boundaries():
    source, whole, plan, cut = expiry_correction_tape(True, True, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    middle = correction_suffix(prior, whole, cut, 20, False)
    with NativeFinancialStreamSessionV2(middle, **config(prior, plan)) as owner:
        first = known_book(owner, cut)
        booked = owner.result(finalize=True).with_action_fx_basis((middle,))
    assert claims(booked) == {2002: (0, -2, 1), 2003: (-10, -6, 1)}
    assert _metrics(booked)['closed_count'] == 0
    assert booked.action_prefix_for_import().correction_history() is not None
    tail = correction_suffix(booked, whole, 20, 37, False)
    root = correction_suffix(booked, whole, 20, 20, False)
    options = config(booked, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, 20) == {}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0, financial_clocks=FX_CLOCKS)
        second = known_book(owner, 20)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    expected_views, expected = correction_reference(whole, plan, cut)
    assert first | second == expected_views
    assert _balances(result) == _balances(expected) and _metrics(result) == _metrics(expected)
    assert not any(row['kind'] in ('PositionSettlement', 'Correction', 'ModeledSettlementRevisionV3')
                   for row in _rows(result, 'account.operations'))


def test_history_cannot_authorize_a_new_correction_for_both_expired_positions():
    source, whole, plan, cut = expiry_correction_tape(False, True, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    assert options['imported_action_prefix'].correction_history() is not None
    root, valid = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20))
    finance = valid.financial
    events = tuple(row for row in finance.product_bundle.events if row.event_id != 2050)
    invalid = replace(valid, financial=replace(finance, product_bundle=replace(finance.product_bundle, events=events)))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, cut) == {}
        before = owner.result()
        state = owner.state()
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with pytest.raises(ValueError, match='execution after the imported native product trading boundary|UnsupportedCorrection'):
            owner.append(invalid, expected_generation=0)
        assert owner.state() == state and claims(owner.result()) == claims(before)
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == packet
        owner.append(valid, expected_generation=0)
        known_book(owner, cut)
        assert claims(owner.result()) == {2002: (0, -2, 1), 2003: (-10, -6, 1)}
