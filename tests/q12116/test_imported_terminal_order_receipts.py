"""Compare terminal order feedback against an uninterrupted recorded owner."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_action_receipts import ImportedActionReceiptsV1
from quantbt.core.outcome_source import OutcomeUnavailable

from .test_imported_product_claim_settlement import config
from .test_imported_product_receipts import receipt_successor
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_partial_cancel import _metrics, _partial_cancel
from .test_physical_action_receipts import _actions
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _rows


def _delayed_cancel(horizon, cross, *, funding=False):
    request, plan = _partial_cancel(horizon, cross=cross)
    data = request.financial
    bundle = data.order_bundle
    first, *later = bundle.recorded_reports
    carries = data.carry_bundle
    if funding:
        carries = CarryBundle(tuple(row for row in (
            CarryEvent(1100, 'funding_entitlement', (0, 0, 2), 3, 3, 1100, 0, reference='100'),
            CarryEvent(1101, 'funding_payment', (1100,), 12, 12, 1101, 0,
                       rate='0.005', received_at=23, causes=(1100,)),
        ) if row.available_at <= horizon))
    return replace(request, financial=replace(data, carry_bundle=carries, order_bundle=replace(
        bundle, recorded_reports=(replace(first, received_at=23), *later)))), plan


def _client_views(owner, *, after=0):
    views = {}
    while (view := owner.advance_orders()) is not None:
        at = int(view.received_at)
        if at > after:
            reports = []
            kinds = dict(dict(view.enum_schema)['report_kind'])
            for ids, codes, times, qty, valid in zip(
                view.received_report_ids.reshape(-1, 6).tolist(),
                view.received_report_codes.reshape(-1, 2).tolist(),
                view.received_report_times.reshape(-1, 3).tolist(),
                view.received_report_quantities.reshape(-1, 5).tolist(),
                view.received_report_quantities_valid.reshape(-1, 5).tolist(), strict=True,
            ):
                reports.append((ids[0], ids[1], kinds[codes[0]], times[2], tuple(qty) if all(valid) else None))
            views[at] = (tuple(view.known_position_count(a, 0) for a in (0, 1)),
                         tuple(view.known_balance_count(a, 0, b) for a in (0, 1) for b in (0, 1)), reports)
        owner.submit_orders(())
    return views


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_terminal_cancel_can_arrive_ahead_of_its_inherited_fill_detail(cross):
    whole, plan = _delayed_cancel(35, cross)
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        literal = _client_views(owner, after=13)
        continuous = owner.result(finalize=True).with_action_fx_basis((whole,))
    before, = [row for row in literal[17][2] if row[1:4] == (10, 'Canceled', 17)]
    after, = [row for row in literal[23][2] if row[1:4] == (10, 'Canceled', 17)]
    assert before[-1] is None and after[-1] == (2, 1, 0, 1, 1)
    assert _metrics(continuous.closed_outcomes()['closed_action']) == [2, 6, 6, .5]

    request, _ = _delayed_cancel(13, cross)
    prior = _first_owner(request, plan).with_action_fx_basis((request,))
    assert [r['lots'] for r in _rows(prior, 'account.terminal_positions')] == [0, 0]
    assert _metrics(prior.closed_outcomes()['closed_action']) == [0, 0, 0, None]
    options = config(prior, plan)
    root, tail = (receipt_successor(prior, request, opening=13, horizon=at) for at in (13, 35))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _advance(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == literal
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
    assert result.native.order_execution.original_fill_count == 0
    assert result.native.order_execution.report_count == 0
    assert _rows(result, 'account.operations') == []
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [34, 31]
    assert _metrics(result.closed_outcomes()['closed_action']) == _metrics(continuous.closed_outcomes()['closed_action'])


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_terminal_order_and_funding_receipts_survive_a_second_detached_owner(cross):
    request, plan = _delayed_cancel(13, cross, funding=True)
    prior = _first_owner(request, plan).with_action_fx_basis((request,))
    options = config(prior, plan)
    funding, = options['imported_action_prefix'].cash_receipts()
    assert (funding.source_event, funding.received_at) == (1101, 23)
    first = receipt_successor(prior, request, opening=13, horizon=17)
    with NativeFinancialStreamSessionV2(first, **options) as owner:
        first_views = _client_views(owner)
        middle = owner.result(finalize=True).with_action_fx_basis((first,))
    assert next(row for row in first_views[17][2] if row[1:4] == (10, 'Canceled', 17))[-1] is None
    tail = receipt_successor(middle, request, opening=17, horizon=35)
    with NativeFinancialStreamSessionV2(tail, **config(middle, plan)) as owner:
        second_views = _client_views(owner)
        final = owner.result(finalize=True).with_action_fx_basis((tail,))
    assert next(row for row in second_views[23][2] if row[1:4] == (10, 'Canceled', 17))[-1] == (2, 1, 0, 1, 1)
    whole, _ = _delayed_cancel(35, cross, funding=True)
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        assert _client_views(owner, after=13) == first_views | second_views
        continuous = owner.result(finalize=True).with_action_fx_basis((whole,))
    assert _metrics(final.closed_outcomes()['closed_action']) == _metrics(continuous.closed_outcomes()['closed_action']) == [2, 5, 6, .5]
    assert _rows(final, 'account.operations') == []


@pytest.mark.parametrize('changed', ('body', 'monetary-exit'))
def test_terminal_order_packet_preserves_original_bytes_and_monetary_lineage(changed):
    request, plan = _delayed_cancel(13, False)
    prior = _first_owner(request, plan).with_action_fx_basis((request,))
    prefix = prior.action_prefix_for_import()
    (identity, original), = prefix.receipts.rows
    packet = original.terminal_order_feedback
    if changed == 'body':
        altered = replace(packet, body=packet.body[:-1] + bytes((packet.body[-1] ^ 1,)))
        reason = 'original native segment'
    else:
        assert packet.monetary_exit_reports
        altered = replace(packet, monetary_exit_reports=())
        reason = 'monetary exit lineage'
    receipts = ImportedActionReceiptsV1(rows=((identity, replace(original, terminal_order_feedback=altered)),))
    with pytest.raises(ValueError, match=reason):
        replace(prefix, receipts=receipts)


def test_working_order_still_requires_the_full_owner_checkpoint():
    request, plan = _delayed_cancel(10, False)
    prior = _first_owner(request, plan).with_action_fx_basis((request,))
    assert prior.native.financial_terminal_order_feedback_v1() is None
    with pytest.raises(OutcomeUnavailable, match='full-state durable restore'):
        prior.action_prefix_for_import()


def test_terminal_order_price_ticks_require_the_original_symbol_definition():
    request, plan = _delayed_cancel(13, False)
    prior = _first_owner(request, plan).with_action_fx_basis((request,))
    root = receipt_successor(prior, request, opening=13, horizon=35)
    financial = root.financial
    bundle = financial.order_bundle
    instrument, = bundle.instruments
    wrong = replace(root, financial=replace(financial, order_bundle=replace(bundle,
        instruments=(replace(instrument, price_quantum='2'),))))
    with pytest.raises(ValueError, match='terminal order definitions changed'):
        NativeFinancialStreamSessionV2(wrong, **config(prior, plan))


@pytest.mark.parametrize('order_id', (10, 77), ids=('archived-id', 'new-id'))
def test_local_suffix_preserves_new_fill_activity_and_archived_order_identity(order_id):
    request, plan = _delayed_cancel(13, False)
    prior = _first_owner(request, plan).with_action_fx_basis((request,))
    root = receipt_successor(prior, request, opening=13, horizon=35)
    data = root.financial
    original = request.financial.order_bundle
    scheduled = original.scheduled_commands[0]
    command = replace(scheduled.command, command_id=77, order_id=order_id, task_id=77, demand_count=1)
    scheduled = replace(scheduled, command=command, event_id=177, source_id=177,
                        economic_at=26, available_at=26, received_at=26)
    template = original.recorded_reports[0]
    operation = replace(template.operation, operation_id=277, source_event_id=277, correlation_id=order_id,
                        economic_at=28, available_at=28)
    fill = replace(template, event_id=377, source_id=377, order_id=order_id, report_id=477, fill_id=477,
                   economic_at=28, available_at=28, received_at=30, operation=operation)
    opened = replace(request.financial.operations[0], operation_id=70, source_event_id=70, payload=(0, 0, 1),
                     economic_at=25, available_at=25)
    if order_id == 10:
        # An alias against the sealed order must fail before any new work on that order.
        current = replace(root, financial=replace(data, order_bundle=replace(data.order_bundle,
            scheduled_commands=(scheduled,))))
        with NativeFinancialStreamSessionV2(current, **config(prior, plan)) as owner:
            with pytest.raises(ValueError, match='imported terminal order ID is already owned'):
                _client_views(owner)
        return
    current = replace(root, financial=replace(data, operations=(opened,), order_bundle=replace(data.order_bundle,
        scheduled_commands=(scheduled,), recorded_reports=(fill,))))
    with NativeFinancialStreamSessionV2(current, **config(prior, plan)) as owner:
        views = _client_views(owner)
        assert any(row[1:4] == (77, 'Filled', 30) for row in views[30][2])
        result = owner.result(finalize=True).with_action_fx_basis((current,))
    assert result.native.order_execution.original_fill_count == 1
    assert [row['operation_id'] for row in _rows(result, 'account.operations') if row['kind'] == 'PositionFill'] == [70, 277]
    assert _metrics(result.closed_outcomes()['closed_action']) == [2, 14, 8, .5]
