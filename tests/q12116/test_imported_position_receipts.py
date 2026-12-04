"""Check physical accounting and delayed raw fill feedback across owner boundaries."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_action_receipts import ImportedActionReceiptsV1
from quantbt.core.financial_replay import FinancialOperation

from .test_imported_cumulative_order_handoff import continuous, physical
from .test_imported_product_claim_settlement import config
from .test_imported_terminal_order_receipts import _client_views
from .test_imported_working_order_handoff import working_successor
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _actions, _inputs, _metrics
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _balances, _rows


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('cut', (6, 7), ids=('both-pending', 'one-pending'))
def test_raw_openings_keep_client_lots_and_correction_order_across_restore(cross, cut):
    whole, plan = physical(35, cross=cross)
    expected_views, expected = continuous(whole, plan, after=6)
    assert expected_views[7][0] == (4, 0)
    assert expected_views[8][0] == (4, 1)

    source, _ = physical(cut, cross=cross)
    previous = _first_owner(source, plan).with_action_fx_basis((source,))
    assert [(row['account'], row['lots']) for row in _rows(previous, 'account.terminal_positions')] == [(0, 3), (1, 1)]
    options = config(previous, plan)
    receipts = options['imported_action_prefix'].cash_receipts()
    assert [(row.source_event, row.account, row.received_at, row.position) for row in receipts] == [
        (30 + account, account, 7 + account, (0, (0, 0., 0), (4 if account == 0 else 1, 100., 0)))
        for account in range(cut - 6, 2)
    ]
    root = working_successor(previous, source, cut)
    mid_source, _ = physical(8, cross=cross)
    middle = working_successor(previous, mid_source, cut)
    tail = working_successor(previous, whole, cut)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        assert _balances(owner.result()) == _balances(previous)
        assert _rows(owner.result(), 'account.terminal_positions') == _rows(previous, 'account.terminal_positions')
        owner.append(middle, expected_generation=0)
        assert _client_views(owner, after=cut) == {at: row for at, row in expected_views.items() if cut < at <= 8}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1)
        assert _client_views(owner, after=8) == {at: row for at, row in expected_views.items() if at > 8}
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))
    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [32, 31]
    assert {30, 31}.isdisjoint(row['operation_id'] for row in _rows(result, 'account.operations'))


def raw_exit(horizon, cross):
    request, plan = _inputs(horizon, cross=cross, with_fees=True)
    data = request.financial
    bundle = data.order_bundle
    operation = FinancialOperation(32, 32, 'position_fill', (0, 0, -1), 4, 4,
                                   price='111', definition_revision=1, fees=((0, 2, 901),))
    commands = tuple(row for row in bundle.scheduled_commands
                     if row.command.order_id == 20 and row.available_at <= horizon)
    reports = tuple(row for row in bundle.recorded_reports if row.order_id == 20 and row.available_at <= horizon)
    return replace(request, financial=replace(data, operations=(*data.operations, operation),
        order_bundle=replace(bundle, scheduled_commands=commands, recorded_reports=reports))), plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_raw_exit_receipt_carries_pnl_and_completes_only_on_delivery(cross):
    whole, plan = raw_exit(35, cross)
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        expected_views = _client_views(owner)
        expected = owner.result(finalize=True).with_action_fx_basis((whole,))
    assert expected_views[8][0] == (1, 1)
    assert expected_views[8][1][0] == 100
    assert expected_views[10][0] == (0, 1)
    assert expected_views[10][1][0] == 109

    source, _ = raw_exit(7, cross)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    assert _balances(prior)[(0, 0)] == (109, 0, 0, 0)
    assert _actions(prior)['alpha']['completion']['status'] == 'open'
    assert _metrics(prior)['closed_count'] == 0
    mid_source, _ = raw_exit(8, cross)
    middle = working_successor(prior, mid_source, 7)
    with NativeFinancialStreamSessionV2(middle, **config(prior, plan)) as owner:
        assert _client_views(owner, after=7) == {8: expected_views[8]}
        detached = owner.result(finalize=True).with_action_fx_basis((middle,))
    assert _metrics(detached)['closed_count'] == 0
    options = config(detached, plan)
    receipt, = options['imported_action_prefix'].cash_receipts()
    assert (receipt.source_event, receipt.received_at, receipt.position, receipt.effects) == (
        32, 10, (0, (1, 100., 0), (0, 0., 11)), ((0, 0, (9, 0, 0, 0, 0, 0, 0)),))
    root = working_successor(detached, mid_source, 8)
    tail = working_successor(detached, whole, 8)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner, after=8) == {at: row for at, row in expected_views.items() if at > 8}
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))

    assert _balances(result) == _balances(expected) == {(0, 0): (109, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    assert _metrics(result) == _metrics(expected)
    metrics = _metrics(result)
    assert tuple(metrics[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')) == (2, 1, 5, .5)
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [10, 31]
    assert 32 not in {row['operation_id'] for row in _rows(result, 'account.operations')}


def test_imported_raw_receipt_rejects_altered_position_posting():
    source, plan = physical(6, cross=False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    prefix = prior.action_prefix_for_import()
    (identity, receipts), = prefix.receipts.rows
    alpha, beta = receipts.cash_payments
    changed = replace(alpha, position=(0, (0, 0., 0), (5, 100., 0)))
    forged = ImportedActionReceiptsV1(rows=((identity, replace(receipts, cash_payments=(changed, beta))),))
    with pytest.raises(ValueError, match='pending position receipt differs from its sealed native fill'):
        replace(prefix, receipts=forged)
