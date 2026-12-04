"""Preserve the exchange arrival of an order still in modeled latency."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

from .test_imported_product_claim_settlement import config
from .test_imported_working_order_handoff import working_successor
from .test_modeled_immediate_match_frontier import _command, _quote, _request
from .test_modeled_physical_action_receipts import ACTION_RECEIPTS, ACTUAL_CLOCK, MODELED_RECEIPTS, PLAN
from .test_modeled_working_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, _client_views, _fills, _order_state, _run,
    capture_predecessor, matching_successor, restore, working_request,
)
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _inputs, _metrics
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _balances, _rows


def modeled_request(horizon, cross, *, first):
    request = _request(cross, None, horizon=horizon, tif='ioc')
    required = set(request.handshake.required_capabilities).union((ACTION_RECEIPTS, ACTUAL_CLOCK, MODELED_RECEIPTS))
    data = request.financial
    orders = replace(data.order_bundle, scheduled_commands=tuple(
        row for row in data.order_bundle.scheduled_commands if row.available_at <= horizon))
    carry = data.carry_bundle
    if first:
        carry = replace(carry, events=tuple(row for row in carry.events if row.kind == 'mark'))
    return working_request(replace(request, financial=replace(data, order_bundle=orders, carry_bundle=carry),
        handshake=replace(request.handshake,
        required_capabilities=tuple(sorted(required)))))


def modeled_successor(prior, original, request, cut):
    if cut >= 8:
        return matching_successor(prior, original, request, cut)
    return working_successor(prior, request, cut)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('cut,arrival,end,order_id,cash', ((3, 4, 8, 101, 217), (10, 11, 18, 103, 126)),
                         ids=('before-first-report', 'existing-book'))
def test_modeled_arrival_uses_original_latency_and_live_opportunity(cross, cut, arrival, end, order_id, cash):
    start, middle, end_request = (modeled_request(at, cross, first=cut == 3) for at in (cut, arrival, end))
    before = capture_predecessor(start)
    assert _order_state(before, order_id) == (0, 0, 'Submitted', 'Submit')
    prefix = before.action_prefix_for_import()
    assert prefix.working_order_ids() == (order_id,)
    feedback = prefix.terminal_order_receipts()
    assert [row[1:] for row in feedback.scheduled] == [(order_id, 0)]
    if cut == 3:
        assert before.native.order_execution.report_count == 0 and feedback.pending == ()
    root, phase, tail = (modeled_successor(before, start, request, cut) for request in (start, middle, end_request))
    literal, continuous = _run(end_request)
    with NativeFinancialStreamSessionV2(root, outcome_plan=PLAN, imported_action_prefix=prefix) as owner:
        assert _client_views(owner) == {}
        assert _order_state(owner.result(), order_id) == (0, 0, 'Submitted', 'Submit')
        assert _fills(owner.result()) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with restore(root, packet, prefix) as owner:
        owner.append(phase, expected_generation=0)
        observed = _client_views(owner)
        assert observed == {at: row for at, row in literal.items() if cut < at <= arrival}
        assert _fills(owner.result()) == ([] if cut == 3 else [(103, 0, 11, -1, '50')])
        later = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with restore(root, later, prefix) as owner:
        owner.append(tail, expected_generation=1)
        observed.update(_client_views(owner))
        result = owner.result(finalize=True).with_action_fx_basis((root, phase, tail))
    assert observed == {at: row for at, row in literal.items() if at > cut}
    assert _fills(result) == [row for row in _fills(continuous) if row[2] > cut]
    assert _balances(result) == _balances(continuous)
    assert _balances(result)[0, 1] == (cash, 0, 0, 0)
    assert _rows(result, 'account.terminal_positions') == _rows(continuous, 'account.terminal_positions')
    assert not _rows(result, 'account.terminal_reservations')


def recorded_request(at, cross):
    request, plan = _inputs(at, cross=cross, with_fees=True)
    data = request.financial
    orders = data.order_bundle
    bundle = replace(orders, profile=replace(orders.profile, submit_latency_ns=3),
        scheduled_commands=tuple(row for row in orders.scheduled_commands if row.available_at <= at),
        recorded_reports=tuple(row for row in orders.recorded_reports if row.available_at <= at))
    return replace(request, financial=replace(data, order_bundle=bundle)), plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_recorded_arrival_before_first_ack_retains_pending_action_and_actual_cost(cross):
    before_request, plan = recorded_request(4, cross)
    whole, _ = recorded_request(35, cross)
    before = _first_owner(before_request, plan).with_action_fx_basis((before_request,))
    assert _order_state(before, 10) == (0, 0, 'Submitted', 'Submit')
    assert before.native.order_execution.report_count == 0
    options = config(before, plan)
    sealed = options['imported_action_prefix']
    assert sealed.working_order_ids() == (10,)
    assert [row[1:] for row in sealed.terminal_order_receipts().scheduled] == [(10, 0)]
    root = working_successor(before, before_request, 4)
    tail = working_successor(before, whole, 4)
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        expected = _client_views(owner, after=4)
        continuous = owner.result(finalize=True).with_action_fx_basis((whole,))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner, after=4) == expected
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert _fills(result) == [(10, 0, 8, -1, '110'), (20, 1, 12, -1, '95')]
    assert _balances(result) == _balances(continuous) == {(0, 0): (108, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    metrics = _metrics(result)
    assert metrics == _metrics(continuous)
    assert [metrics[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')] == [2, 0, 5, .5]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_two_in_flight_arrivals_preserve_priority_and_expiry_on_a_single_lot(cross):
    def request(at):
        original = modeled_request(at, cross, first=True)
        data = original.financial
        commands = []
        for identity, account, microstep in ((101, 0, 0), (102, 1, 1)):
            row = _command(identity, 2, account, 1, 1, 100)
            commands.append(replace(row, microstep=microstep,
                command=replace(row.command, tif='gtd', expires_at=6)))
        orders = replace(data.order_bundle, scheduled_commands=tuple(commands),
            opportunities=(_quote(1, 5, 1, 1, 100),) if at >= 5 else ())
        cash = tuple((account, currency, (218, 0, 0, 0, 0, 0, 0) if (account, currency) == (1, 1) else counts)
                     for account, currency, counts in data.opening_balances)
        return replace(original, financial=replace(data, order_bundle=orders, opening_balances=cash))

    start, whole = request(3), request(10)
    before = capture_predecessor(start)
    assert before.native.order_execution.report_count == 0
    assert all(_order_state(before, order) == (0, 0, 'Submitted', 'Submit') for order in (101, 102))
    prefix = before.action_prefix_for_import()
    assert prefix.working_order_ids() == (101, 102)
    root, tail = (working_successor(before, request, 3) for request in (start, whole))
    views, continuous = _run(whole)
    with NativeFinancialStreamSessionV2(root, outcome_plan=PLAN, imported_action_prefix=prefix) as owner:
        assert _client_views(owner) == {}
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with restore(root, checkpoint, prefix) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == {at: view for at, view in views.items() if at > 3}
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert _fills(result) == _fills(continuous) == [(101, 0, 5, 1, '100')]
    assert _order_state(result, 102) == (0, 0, 'Terminal', 'None')
    assert _balances(result) == _balances(continuous)
    assert not _rows(result, 'account.terminal_reservations')
