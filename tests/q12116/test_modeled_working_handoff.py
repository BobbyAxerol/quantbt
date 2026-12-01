"""The native matcher carries owned working orders across sealed accounts."""

from dataclasses import replace
from hashlib import sha256
import pickle

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_imported_order_receipts import MODELED_WORKING_CAPABILITY
from quantbt.core.order_execution import OrderExecutionCommand

from .test_imported_working_order_handoff import working_successor
from .test_modeled_action_fx_conversion import _assert_conversion, _spot_fills, conversion_request
from .test_modeled_immediate_match_frontier import _command, _fills, _quote
from .test_modeled_terminal_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, PLAN, _actions, _cash, _client_views, _position_facts, _rows,
    _run, action_request, capture_predecessor, read_successor, report_metrics, terminal_request, terminal_successor,
)
from .test_physical_action_partial_cancel import _order_state


def working_request(request):
    request = terminal_request(request)
    capabilities = tuple(sorted({*request.handshake.required_capabilities, MODELED_WORKING_CAPABILITY}))
    return replace(request, handshake=replace(request.handshake, required_capabilities=capabilities))


def matching_successor(prior, original, later, cut):
    start = terminal_successor(prior, original, opening=cut, horizon=later.financial.as_of)
    incoming = later.financial.order_bundle
    order = replace(start.financial.order_bundle,
        scheduled_commands=tuple(row for row in incoming.scheduled_commands if row.available_at > cut),
        opportunities=tuple(row for row in incoming.opportunities if row.available_at > cut))
    return working_successor(prior, replace(start, financial=replace(start.financial, order_bundle=order)), cut)


def restore(root, packet, prefix):
    owner, caller = NativeFinancialStreamSessionV2.restore(root, packet, outcome_plan=PLAN,
        imported_action_prefix=prefix, expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA)
    assert caller == CALLER_BYTES
    return owner


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('foreign_fee', (False, True), ids=('reporting-fee', 'foreign-fee'))
def test_working_fx_order_matches_remaining_owned_quantity_before_third_owner(cross, foreign_fee):
    cut, filled, full = (working_request(conversion_request(at, cross, foreign_fee=foreign_fee))
                          for at in (24, 25, 30))
    prior = capture_predecessor(cut)
    _assert_conversion(prior, 24, foreign_fee=foreign_fee)
    assert _order_state(prior, 109) == (20, 14 if foreign_fee else 16, 'PartiallyFilled', 'None')
    prefix = pickle.loads(pickle.dumps(prior.action_prefix_for_import(), protocol=5))
    assert prefix.working_order_ids() == (109,)
    assert [(r[3], r[5]) for r in prefix.terminal_order_receipts().pending] == [(109, 25), (109, 26)]

    root, tail = (matching_successor(prior, cut, request, 24) for request in (cut, filled))
    with NativeFinancialStreamSessionV2(root, outcome_plan=PLAN, imported_action_prefix=prefix) as owner:
        assert _client_views(owner) == {}
        assert _order_state(owner.result(), 109) == _order_state(prior, 109)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with restore(root, packet, prefix) as owner:
        owner.append(tail, expected_generation=0)
        first = _client_views(owner)
        assert sorted(first) == [25]
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 1
        successor = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert _spot_fills(successor) == [(0, 25, -14 if foreign_fee else -16, '5')]
    assert _order_state(successor, 109) == (34 if foreign_fee else 36, 0, 'Terminal', 'None')
    assert not _rows(successor, 'account.terminal_reservations')
    assert report_metrics(successor) == ([1, 94, 8, 1.] if foreign_fee else [1, 95, 6, 1.])
    terminal = successor.action_prefix_for_import()
    assert terminal.working_order_ids() == ()
    last = terminal_successor(successor, cut, opening=25, horizon=30)
    with NativeFinancialStreamSessionV2(last, outcome_plan=PLAN, imported_action_prefix=terminal) as owner:
        known = _client_views(owner)
        final = read_successor(owner, (last,))
    continuous, expected = _run(full)
    assert first | known == {at: view for at, view in continuous.items() if at > 24}
    assert _position_facts(final) == [(0, 0, -148), (1, 0, 40)]
    assert _cash(final) == _cash(expected) == {
        (0, 0): (150 if foreign_fee else 158, 0, 0, 0), (1, 0): (198 if foreign_fee else 199, 0, 0, 0)}
    assert [row['completion']['terminal_at_ns'] for row in _actions(final).values()] == [28, 23]
    assert report_metrics(final) == ([2, -192, 25, .5] if foreign_fee else [2, -183, 19, .5])


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_working_amend_keeps_accepted_terms_and_effect_clock_after_import(cross):
    boundary = 14 if cross else 13
    cut, whole = (working_request(action_request(at, cross)) for at in (boundary, 24))
    prior = capture_predecessor(cut)
    assert _order_state(prior, 103) == ((2, 1, 'PartiallyFilled', 'Amend') if cross else
                                       (1, 2, 'PartiallyFilled', 'Amend'))
    assert _rows(prior, 'account.terminal_reservation_resources')
    prefix = prior.action_prefix_for_import()
    assert prefix.working_order_ids() == ((103,) if cross else (103, 107))
    assert (611, 103, 0) in prefix.terminal_order_receipts().scheduled
    root, tail = (matching_successor(prior, cut, request, boundary) for request in (cut, whole))
    with NativeFinancialStreamSessionV2(root, outcome_plan=PLAN, imported_action_prefix=prefix) as owner:
        assert _client_views(owner) == {}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with restore(root, packet, prefix) as owner:
        owner.append(tail, expected_generation=0)
        actual = _client_views(owner)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == (1 if cross else 3)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    continuous, expected = _run(whole)
    assert actual == {at: row for at, row in continuous.items() if at > boundary}
    expected_suffix = [] if cross else [(107, 1, 14, 1, '60'), (103, 0, 14, -1, '49')]
    assert _fills(result) == [*expected_suffix, (103, 0, 18, -1, '53')]
    assert _order_state(result, 103) == (3, 0, 'Terminal', 'None')
    assert not _rows(result, 'account.terminal_reservations')
    assert _cash(result) == _cash(expected) == {(0, 0): (36, 0, 0, 0), (1, 0): (105, 0, 0, 0)}
    assert report_metrics(result) == [2, -134, 6, .5]
    assert _actions(result)['alpha']['completion']['terminal_at_ns'] == 22


def test_working_cancel_retires_reserve_and_prevents_later_execution_after_import():
    def request(horizon):
        start = action_request(horizon, True)
        data, orders = start.financial, start.financial.order_bundle
        commands = tuple(replace(row, command=OrderExecutionCommand(command_id=105, order_id=103, action='cancel'))
                         if row.command.command_id == 105 else row for row in orders.scheduled_commands)
        business = orders.business_response_plan
        effect, = business.responses
        business = replace(business, responses=(replace(effect, outcome='cancel_accepted', revision_id=1),))
        return working_request(replace(start, financial=replace(data,
            order_bundle=replace(orders, scheduled_commands=commands, business_response_plan=business))))

    cut, whole = (request(at) for at in (14, 24))
    prior = capture_predecessor(cut)
    assert _order_state(prior, 103) == (2, 1, 'PartiallyFilled', 'Cancel')
    prefix = prior.action_prefix_for_import()
    assert (611, 103, 0) in prefix.terminal_order_receipts().scheduled
    tail = matching_successor(prior, cut, whole, 14)
    with NativeFinancialStreamSessionV2(tail, outcome_plan=PLAN, imported_action_prefix=prefix) as owner:
        actual = _client_views(owner)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True).with_action_fx_basis((tail,))
    continuous, oracle = _run(whole)
    assert actual == {at: row for at, row in continuous.items() if at > 14}
    assert any(row[1:4] == (103, 'Canceled', 22) for row in actual[22][2])
    assert _order_state(result, 103) == (2, 0, 'Terminal', 'None')
    assert not _rows(result, 'account.terminal_reservations')
    assert [(row['kind'], row['economic_at']) for row in _rows(result, 'account.operations')] == [('Release', 16)]
    assert _cash(result) == _cash(oracle) == {(0, 0): (84, 0, 0, 0), (1, 0): (105, 0, 0, 0)}
    assert _position_facts(result) == [(0, 1, -101), (1, 0, 40)]
    assert report_metrics(result) == [1, 48, 2, 1.]


def opportunity_request(horizon, age):
    request = action_request(24, True)
    data, orders = request.financial, request.financial.order_bundle
    alpha, beta, close_alpha, *_ = orders.scheduled_commands
    beta = replace(beta, command=replace(beta.command, demand_count=3))
    closes = (_command(110, 9, 1, 1, 1, 60, reduce_only=True),
              _command(107, 12, 1, 1, 1, 60, tif='ioc', reduce_only=True),
              _command(108, 12, 1, 1, 1, 60, tif='ioc', reduce_only=True))
    commands = tuple(row for row in (alpha, beta, close_alpha, *closes) if row.available_at <= horizon)
    book = (*(replace(row, lots=3) if row.liquidity_id == 2 else row for row in orders.opportunities),
            replace(_quote(170, 11, 1, 2, 60), maximum_age_ns=age))
    orders = replace(orders, scheduled_commands=commands, business_response_plan=None,
        opportunities=tuple(row for row in book if row.liquidity_id != 5 and row.available_at <= horizon))
    risk = replace(data.risk_request, frame=replace(data.risk_request.frame, as_of=horizon))
    carry = replace(data.carry_bundle, events=tuple(
        replace(row, payload=(1, 0, -3)) if row.event_id == 1702 else row
        for row in data.carry_bundle.events if row.available_at <= horizon))
    balances = (data.opening_balances[0], (1, 0, (250, 0, 0, 0, 0, 0, 0)))
    return working_request(replace(request, financial=replace(data, as_of=horizon,
        opening_balances=balances, order_bundle=orders, risk_request=risk, carry_bundle=carry)))


@pytest.mark.parametrize('age', (2, 3), ids=('expired-at-arrival', 'still-eligible'))
def test_working_owner_preserves_opportunity_age_and_rejects_duplicate_liquidity(age):
    cut, whole = (opportunity_request(at, age) for at in (11, 24))
    prior = capture_predecessor(cut)
    assert _order_state(prior, 103) == (1, 2, 'PartiallyFilled', 'None')
    assert [row for row in _fills(prior) if row[0] == 110] == [(110, 1, 11, 1, '60')]
    prefix = prior.action_prefix_for_import()
    root, tail = (matching_successor(prior, cut, request, 11) for request in (cut, whole))
    data, orders = tail.financial, tail.financial.order_bundle
    original = next(row for row in cut.financial.order_bundle.opportunities if row.liquidity_id == 170)
    repeat = replace(_quote(171, 13, 1, 2, 60), liquidity_id=170)
    rebadged = replace(_quote(172, 13, 1, 2, 60), source_id=original.source_id,
                       source_sequence=original.source_sequence, maximum_age_ns=3)
    repeated_event = replace(_quote(173, 13, 1, 2, 60), event_id=original.event_id)
    with NativeFinancialStreamSessionV2(root, outcome_plan=PLAN, imported_action_prefix=prefix) as owner:
        _client_views(owner)
        known = owner.state()
        for row, kind in ((repeat, 'liquidity ID'), (rebadged, 'event or source sequence'),
                          (repeated_event, 'event or source sequence')):
            duplicate = replace(tail, financial=replace(data,
                order_bundle=replace(orders, opportunities=(*orders.opportunities, row))))
            with pytest.raises(ValueError, match=f'modeled {kind} is already owned by the predecessor'):
                owner.append(duplicate, expected_generation=0)
            assert owner.state() == known
        owner.append(tail, expected_generation=0)
        actual = _client_views(owner)
        successor = owner.result(finalize=True).with_action_fx_basis((root, tail))
    continuous, oracle = _run(whole)
    assert actual == {at: row for at, row in continuous.items() if at > 11}
    assert _fills(successor) == [row for row in _fills(oracle) if row[2] > 11]
    assert [row for row in _fills(successor) if row[0] in (107, 108)] == (
        [(107, 1, 14, 1, '60')] if age == 3 else [])
    assert _cash(successor) == _cash(oracle)
    assert _position_facts(successor) == _position_facts(oracle)
    assert _position_facts(successor)[1][1] == (-1 if age == 3 else -2)
