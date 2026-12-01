"""A detached order owner keeps the exchange schedule of predecessor inputs."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionCommand

from .test_imported_product_claim_settlement import config
from .test_modeled_immediate_match_frontier import _quote, _request
from .test_modeled_placement_handoff import placement_request
from .test_pending_arrival_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, PLAN, _balances, _client_views, _fills, _first_owner, _metrics, _rows, _run,
    _restore, capture_predecessor, modeled_request, recorded_request, restore, working_successor,
)


def predeclared(at, cross):
    request = modeled_request(at, cross, first=True)
    original = _request(cross, None, horizon=at, tif='ioc').financial.order_bundle
    commands = tuple(replace(row, economic_at=2, available_at=3) if row.command.order_id == 102 else row
                     for row in original.scheduled_commands if row.command.order_id in (101, 102))
    data = request.financial
    return replace(request, financial=replace(data, order_bundle=replace(data.order_bundle, scheduled_commands=commands)))


def handoff(prior, request, cut):
    data = request.financial
    orders = replace(data.order_bundle, scheduled_commands=(), business_response_plan=None)
    return working_successor(prior, replace(request, financial=replace(data, order_bundle=orders)), cut)


def submitted_clocks(result, ids):
    limits = result.financial_audit_metadata()['page_limits']
    start = 0
    rows = []
    while start is not None:
        page = result.native.financial_actual_clock_page_v2('events', start, limits['page_rows'],
                                                          limits['maximum_page_cells'])
        rows.extend(page['rows'])
        start = page['next_start']
    return [(row['event_id'], row['source_id'], row['source_sequence'], row['economic_at'],
             row['available_at'], row['received_at'], row['microstep'], row['actor'])
            for row in rows if row['event_id'] in ids]


def seed_options(prefix):
    return dict(outcome_plan=PLAN, imported_action_prefix=prefix)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('cut', (1, 3), ids=('before-all-submissions', 'one-in-flight'))
def test_modeled_predeclared_order_clock_remains_native_across_two_owner_changes(cross, cut):
    start, middle, whole = (predeclared(at, cross) for at in (cut, 3, 8))
    prior = capture_predecessor(start)
    assert _fills(prior) == []
    prefix = prior.action_prefix_for_import()
    assert prefix.working_order_ids() == (101, 102)
    scheduled = prefix.terminal_order_receipts().scheduled
    planned = {row.event_id for row in start.financial.order_bundle.scheduled_commands if row.received_at > cut}
    assert {event for event, _, _ in scheduled if event < 1 << 56} == planned
    root, phase = (handoff(prior, request, cut) for request in (start, middle))
    with NativeFinancialStreamSessionV2(root, **seed_options(prefix)) as owner:
        assert _client_views(owner) == {}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with restore(root, packet, prefix) as owner:
        if cut < 3:
            owner.append(phase, expected_generation=0)
            assert _client_views(owner) == {}
        middle_result = owner.result(finalize=True).with_action_fx_basis((root, phase) if cut < 3 else (root,))
    next_prefix = middle_result.action_prefix_for_import()
    assert [(event, order, owner) for event, order, owner in next_prefix.terminal_order_receipts().scheduled if event < 1 << 56] == [
        (10_102, 102, 1)]
    tail = handoff(middle_result, whole, 3)
    views, continuous = _run(whole)
    with NativeFinancialStreamSessionV2(tail, **seed_options(next_prefix)) as owner:
        assert _client_views(owner) == views
        result = owner.result(finalize=True).with_action_fx_basis((tail,))
    assert submitted_clocks(result, {10_101, 10_102}) == [(10_102, 20_102, 0, 2, 3, 4, 0, 'Client')]
    assert _fills(result) == _fills(continuous) == [(101, 0, 5, 4, '100'), (102, 1, 7, -1, '100')]
    assert _balances(result) == _balances(continuous)
    assert _balances(result)[0, 1] == (217, 0, 0, 0)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_predeclared_amend_and_cancel_execute_once_with_original_costs(cross):
    def request(at):
        original = predeclared(at, cross)
        data = original.financial
        first, amend, cancel = (
            data.order_bundle.scheduled_commands[0],
            OrderExecutionCommand(command_id=211, action='amend', order_id=101, revision_id=2,
                                  demand_unit='lots', demand_count=4, price_ticks=101),
            OrderExecutionCommand(command_id=212, action='cancel', order_id=101),
        )
        actions = tuple(replace(first, command=command, event_id=identity, source_id=identity + 10_000,
                                economic_at=when, available_at=when, received_at=when)
                        for identity, command, when in ((10_211, amend, 6), (10_212, cancel, 8)))
        market = tuple(_quote(identity, when, 1, 1, price) for identity, when, price in
                       ((1, 5, 100), (2, 7, 101), (3, 9, 100), (4, 11, 99)) if when <= at)
        return replace(original, financial=replace(data, order_bundle=replace(data.order_bundle,
            scheduled_commands=(first, *actions), opportunities=market)))

    start, whole = request(3), request(14)
    prior = capture_predecessor(start)
    prefix = prior.action_prefix_for_import()
    assert {row[0] for row in prefix.terminal_order_receipts().scheduled if row[0] < 1 << 56} == {10_211, 10_212}
    root, tail = (handoff(prior, req, 3) for req in (start, whole))
    views, continuous = _run(whole)
    with NativeFinancialStreamSessionV2(root, **seed_options(prefix)) as owner:
        assert _client_views(owner) == {}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with restore(root, packet, prefix) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == views
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert submitted_clocks(result, {10_211, 10_212}) == submitted_clocks(continuous, {10_211, 10_212})
    assert _fills(result) == _fills(continuous) == [(101, 0, 5, 1, '100'), (101, 0, 7, 1, '101'), (101, 0, 9, 1, '100')]
    assert _balances(result) == _balances(continuous)
    assert not _rows(result, 'account.terminal_reservations')


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_predeclared_recorded_reductions_bind_original_money_and_scope(cross):
    start, plan = recorded_request(3, cross)
    whole, _ = recorded_request(35, cross)
    start = replace(start, financial=replace(start.financial, order_bundle=replace(start.financial.order_bundle,
                    scheduled_commands=whole.financial.order_bundle.scheduled_commands)))
    prior = _first_owner(start, plan).with_action_fx_basis((start,))
    options = config(prior, plan)
    assert options['imported_action_prefix'].working_order_ids() == (10, 20)
    root, tail = (handoff(prior, req, 3) for req in (start, whole))
    with NativeFinancialStreamSessionV2(whole, execution_source='recorded_reports', outcome_plan=plan) as owner:
        views = _client_views(owner, after=3)
        continuous = owner.result(finalize=True).with_action_fx_basis((whole,))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == views
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert submitted_clocks(result, {110, 120}) == submitted_clocks(continuous, {110, 120})
    assert _fills(result) == [(10, 0, 8, -1, '110'), (20, 1, 12, -1, '95')]
    assert _balances(result) == _balances(continuous) == {(0, 0): (108, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    metrics = _metrics(result)
    assert [metrics[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')] == [2, 0, 5, .5]


@pytest.mark.parametrize('cross,accepted', ((False, True), (True, False)), ids=('isolated-accept', 'cross-reject'))
def test_predeclared_submission_keeps_its_authored_exchange_answer(cross, accepted):
    def request(at):
        original = placement_request(at, cross, outcome='place_accepted' if accepted else 'place_rejected',
                                     tif='ioc', replacement=49)
        data = original.financial
        carry = replace(data.carry_bundle, events=tuple(event for event in data.carry_bundle.events
                        if event.kind in ('mark', 'fx')))
        return replace(original, financial=replace(data, carry_bundle=carry))

    start, middle, whole = (request(at) for at in (1, 12, 18))
    prior = capture_predecessor(start)
    prefix = prior.action_prefix_for_import()
    assert (600, 103, 0) in prefix.terminal_order_receipts().scheduled
    assert (10_103, 103, 0) in prefix.terminal_order_receipts().scheduled
    root, phase, tail = (handoff(prior, req, 1) for req in (start, middle, whole))
    views, continuous = _run(whole)
    with NativeFinancialStreamSessionV2(root, **seed_options(prefix)) as owner:
        assert _client_views(owner) == {}
        owner.append(phase, expected_generation=0)
        actual = _client_views(owner)
        assert actual == {at: value for at, value in views.items() if at <= 12}
        assert owner.result().native.order_execution.business_responses[0][-2:] == (True, False)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with restore(root, packet, prefix) as owner:
        owner.append(tail, expected_generation=1)
        actual.update(_client_views(owner))
        result = owner.result(finalize=True).with_action_fx_basis((root, phase, tail))
    assert actual == views
    assert _fills(result) == _fills(continuous) == [(101, 0, 5, 4, '100'), (102, 1, 7, -1, '100'),
        *([(103, 0, 13, -1, '49')] if accepted else [])]
    assert _balances(result) == _balances(continuous)
    assert _balances(result)[0, 1] == (165 if accepted else 217, 0, 0, 0)


@pytest.mark.parametrize('change', ('same-id', 'source-slot', 'command-id', 'order-id'))
def test_repeating_inherited_submit_is_rejected_atomically(change):
    start, whole = predeclared(3, True), predeclared(8, True)
    prior = capture_predecessor(start)
    prefix = prior.action_prefix_for_import()
    root, tail = (handoff(prior, req, 3) for req in (start, whole))
    inherited = whole.financial.order_bundle.scheduled_commands[1]
    same_command = inherited.command
    if change in ('source-slot', 'order-id'):
        same_command = replace(same_command, command_id=910 if change == 'source-slot' else 912,
                               order_id=913 if change == 'source-slot' else inherited.command.order_id)
    extra = replace(inherited, command=same_command,
                    event_id=inherited.event_id if change == 'same-id' else 70_000,
                    source_id=inherited.source_id if change == 'source-slot' else 80_000)
    data = tail.financial
    bad = replace(tail, financial=replace(data, order_bundle=replace(data.order_bundle, scheduled_commands=(extra,))))
    with NativeFinancialStreamSessionV2(root, **seed_options(prefix)) as owner:
        assert _client_views(owner) == {}
        before = owner.state()
        with pytest.raises(ValueError, match='pending submission is already owned'):
            owner.append(bad, expected_generation=0)
        assert owner.state() == before
        owner.append(tail, expected_generation=0)
        _client_views(owner)
        assert _fills(owner.result()) == [(101, 0, 5, 4, '100'), (102, 1, 7, -1, '100')]
