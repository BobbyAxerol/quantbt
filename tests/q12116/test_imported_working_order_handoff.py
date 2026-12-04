"""Native reservation and callback continuity for a detached working order."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOpeningReservation
from quantbt.core.financial_transport import FinancialExecutionRequestV1

from .test_imported_product_claim_settlement import config
from .test_imported_terminal_order_receipts import _client_views, _delayed_cancel
from .test_physical_action_amend_receipts import _amended
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_partial_cancel import _metrics, _order_state
from .test_physical_action_receipts import _actions
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _rows


def working_successor(prior, request, cut):
    data = request.financial
    names = ('available', 'reserved', 'locked', 'principal', 'interest', 'receivable', 'payable')
    cash = tuple((row['account'], row['currency'], tuple(row[name] for name in names))
                 for row in _rows(prior, 'account.terminal_balances'))
    positions = tuple((row['account'], row['instrument'], row['lots'], row['average_entry'], row['realized_native_count'])
                      for row in _rows(prior, 'account.terminal_positions'))
    resources = _rows(prior, 'account.terminal_reservation_resources')
    reservations = tuple(FinancialOpeningReservation(row['reservation_id'], row['account'], row['parent_id'],
        row['package_id'], tuple((cell['currency'], cell['count']) for cell in resources
                                 if cell['reservation_id'] == row['reservation_id']))
        for row in _rows(prior, 'account.terminal_reservations'))
    bundle = data.order_bundle
    risk = replace(bundle.initial_risk, frame=replace(bundle.initial_risk.frame, as_of=cut))
    order = replace(bundle, started_at=cut, initial_risk=risk,
        scheduled_commands=tuple(row for row in bundle.scheduled_commands if row.available_at > cut),
        recorded_reports=tuple(row for row in bundle.recorded_reports if row.available_at > cut))
    current = replace(data, audit_plan=replace(data.audit_plan, opening_at=cut), opening_balances=cash,
                      opening_positions=positions, opening_reservations=reservations, operations=(), order_bundle=order)
    typed = FinancialExecutionRequestV1(financial=current)
    return replace(typed, handshake=replace(typed.handshake, required_capabilities=tuple(sorted({
        *typed.handshake.required_capabilities, *request.handshake.required_capabilities,
    }))))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('cut', (8, 10), ids=('before-cancel', 'during-cancel'))
def test_working_order_and_cancel_keep_the_original_reserve_and_client_knowledge(cross, cut):
    whole, plan = _delayed_cancel(35, cross)
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        expected = _client_views(owner, after=cut)
        continuous = owner.result(finalize=True).with_action_fx_basis((whole,))
    assert _metrics(continuous.closed_outcomes()['closed_action']) == [2, 6, 6, .5]
    source, _ = _delayed_cancel(cut, cross)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    assert _order_state(prior, 10) == (1, 1, 'PartiallyFilled', 'Cancel' if cut == 10 else 'None')
    assert _rows(prior, 'account.terminal_reservation_resources')
    options = config(prior, plan)
    root = working_successor(prior, source, cut)
    tail = working_successor(prior, whole, cut)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner, after=cut) == expected
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
    assert _order_state(result, 10) == (1, 0, 'Terminal', 'None')
    assert [row['operation_id'] for row in _rows(result, 'account.operations') if row['kind'] == 'PositionFill'] == [220, 255]
    assert not _rows(result, 'account.terminal_reservations')
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [34, 31]
    assert _metrics(result.closed_outcomes()['closed_action']) == [2, 6, 6, .5]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_working_order_pending_amend_and_its_revised_fill_survive_handoff(cross):
    whole, plan = _amended(35, cross=cross)
    source, _ = _amended(9, cross=cross)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    assert _order_state(prior, 10) == (1, 1, 'PartiallyFilled', 'Amend')
    current = working_successor(prior, whole, 9)
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        expected = _client_views(owner, after=9)
    with NativeFinancialStreamSessionV2(current, **config(prior, plan)) as owner:
        assert _client_views(owner, after=9) == expected
        result = owner.result(finalize=True).with_action_fx_basis((current,))
    assert _order_state(result, 10) == (2, 0, 'Terminal', 'None')
    assert result.native.order_execution.original_fill_count == 2
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [17, 31]
    assert _metrics(result.closed_outcomes()['closed_action']) == [2, 6, 6, .5]


def test_imported_cancel_effective_once_through_a_second_working_order_cut():
    source, plan = _delayed_cancel(10, True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    whole, _ = _delayed_cancel(35, True)
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        expected = _client_views(owner, after=10)
    after_cancel, _ = _delayed_cancel(11, True)
    first = working_successor(prior, after_cancel, 10)
    with NativeFinancialStreamSessionV2(first, **config(prior, plan)) as owner:
        assert _client_views(owner) == {at: view for at, view in expected.items() if at <= 11}
        middle = owner.result(finalize=True).with_action_fx_basis((first,))
    assert middle.action_prefix_for_import().working_order_ids() == (20,)
    assert _order_state(middle, 10) == (1, 0, 'Terminal', 'None')
    tail = working_successor(middle, whole, 11)
    with NativeFinancialStreamSessionV2(tail, **config(middle, plan)) as owner:
        assert _client_views(owner) == {at: view for at, view in expected.items() if at > 11}
        result = owner.result(finalize=True).with_action_fx_basis((tail,))
    assert _metrics(result.closed_outcomes()['closed_action']) == [2, 6, 6, .5]
    assert not _rows(result, 'account.terminal_reservations')


def test_imported_working_deadline_keeps_the_original_expiry_and_book():
    def expiring(horizon):
        request, plan = _delayed_cancel(horizon, False)
        data = request.financial
        bundle = data.order_bundle
        orders = tuple(replace(row, command=replace(row.command, tif='gtd', expires_at=11))
                       if row.command.order_id == 10 else row
                       for row in bundle.scheduled_commands if row.command.action != 'cancel')
        return replace(request, financial=replace(data, order_bundle=replace(bundle, scheduled_commands=orders))), plan

    root, plan = expiring(10)
    previous = _first_owner(root, plan).with_action_fx_basis((root,))
    pending = previous.action_prefix_for_import().terminal_order_receipts().scheduled
    assert [row[1:] for row in pending] == [(10, 0)]
    whole, _ = expiring(35)
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        expected = _client_views(owner, after=10)
    current = working_successor(previous, whole, 10)
    with NativeFinancialStreamSessionV2(current, **config(previous, plan)) as owner:
        assert _client_views(owner) == expected
        result = owner.result(finalize=True).with_action_fx_basis((current,))
    assert _order_state(result, 10) == (1, 0, 'Terminal', 'None')
    assert not _rows(result, 'account.terminal_reservations')
    assert _metrics(result.closed_outcomes()['closed_action']) == [2, 6, 6, .5]


@pytest.mark.parametrize('change', ('count', 'task', 'omitted'))
def test_working_handoff_requires_the_exact_original_reservation(change):
    source, plan = _delayed_cancel(10, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root = working_successor(prior, source, 10)
    first, *remaining = root.financial.opening_reservations
    if change == 'count':
        (currency, amount), = first.resources
        first = replace(first, resources=((currency, amount + 1),))
    elif change == 'task':
        first = replace(first, parent_id=first.parent_id + 1)
    reservations = tuple(remaining) if change == 'omitted' else (first, *remaining)
    changed = replace(root, financial=replace(root.financial, opening_reservations=reservations))
    with pytest.raises(ValueError, match='reservation differs from the original native book'):
        NativeFinancialStreamSessionV2(changed, **config(prior, plan))
