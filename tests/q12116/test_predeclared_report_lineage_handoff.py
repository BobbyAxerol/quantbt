"""Registered report lineage must survive a detached financial stream cut."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

from .test_imported_cumulative_order_handoff import physical as cumulative_request
from .test_physical_action_corrected_receipts import _corrected_request
from .test_physical_action_receipts import _actions, _metrics
from .test_predeclared_market_reports_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, _balances, _client_views, _first_owner, _restore, _rows,
    config, submitted_clocks, suffix,
)
from .test_recorded_cumulative_restatement import physical as restated_request


def report_tape(mode, cross):
    if mode == 'restatement':
        return restated_request(40, cross=cross)
    if mode == 'retry':
        request, plan = cumulative_request(35, cross=cross)
        data = request.financial
        bundle = data.order_bundle
        notice, = (row for row in bundle.recorded_reports if row.operation is None)
        retry = replace(notice, event_id=351, source_id=351)
        return replace(request, financial=replace(data, order_bundle=replace(
            bundle, recorded_reports=(*bundle.recorded_reports, retry)))), plan
    if mode == 'cumulative':
        return cumulative_request(35, cross=cross)
    return _corrected_request(35, cross=cross, correction_receipt=32)


def at_horizon(request, horizon):
    return replace(request, financial=replace(request.financial, as_of=horizon))


def continuous(request, plan, cut):
    with NativeFinancialStreamSessionV2(request, execution_source='recorded_reports', outcome_plan=plan) as owner:
        receipts = _client_views(owner, after=cut)
        result = owner.result(finalize=True).with_action_fx_basis((request,))
    assert _balances(result) == {(0, 0): (92, 0, 0, 0), (1, 0): (105, 0, 0, 0)}
    assert [_metrics(result)[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')] == [
        2, -3, 6, .5]
    last_alpha_receipt = 38 if request.financial.as_of == 40 else 32
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [last_alpha_receipt, 31]
    return receipts, result


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize(('mode', 'cut'), (
    ('incremental', 7), ('cumulative', 6), ('cumulative', 9), ('restatement', 12), ('retry', 6),
), ids=('incremental-correction', 'cumulative-confirmation', 'cumulative-correction',
        'cumulative-restatement', 'registered-confirmation-retry'))
def test_predeclared_reports_preserve_original_correction_and_cash(mode, cut, cross):
    whole, plan = report_tape(mode, cross)
    source = at_horizon(whole, cut)
    expected_views, expected = continuous(whole, plan, cut)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    pending = {row.event_id for row in whole.financial.order_bundle.recorded_reports
               if row.available_at > cut}
    sealed = options['imported_action_prefix'].terminal_order_receipts()
    assert pending <= {event for event, _, _ in sealed.scheduled}
    root, tail = (suffix(prior, request, cut) for request in (source, whole))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        original = owner.result()
        assert _balances(original) == _balances(prior)
        assert _rows(original, 'account.terminal_reservation_resources') == _rows(
            prior, 'account.terminal_reservation_resources')
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == expected_views
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == (1 if mode == 'restatement' else 3)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert result.native.order_execution.correction_count == 1
    assert _balances(result) == _balances(expected)
    assert _rows(result, 'account.terminal_positions') == _rows(expected, 'account.terminal_positions')
    assert _rows(result, 'account.terminal_reservations') == []
    assert submitted_clocks(result, pending) == submitted_clocks(expected, pending)
    assert _metrics(result) == _metrics(expected)


def test_relabeling_predeclared_correction_cannot_modify_the_imported_book():
    whole, plan = report_tape('cumulative', True)
    source = at_horizon(whole, 9)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, tail = (suffix(prior, request, 9) for request in (source, whole))
    revision, = (row for row in whole.financial.order_bundle.recorded_reports if row.report_revision)
    duplicate = replace(revision, event_id=77_005, source_id=88_005, report_id=9095)
    component = tail.financial
    bad = replace(tail, financial=replace(component, order_bundle=replace(
        component.order_bundle, recorded_reports=(duplicate,))))
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        _client_views(owner)
        before = owner.state()
        cash = _balances(owner.result())
        with pytest.raises(ValueError, match='pending market or recorded input is already owned'):
            owner.append(bad, expected_generation=0)
        assert owner.state() == before
        assert _balances(owner.result()) == cash
        owner.append(tail, expected_generation=0)
        _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert result.native.order_execution.correction_count == 1
    assert _balances(result) == {(0, 0): (92, 0, 0, 0), (1, 0): (105, 0, 0, 0)}
