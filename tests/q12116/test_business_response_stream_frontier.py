"""Restore modeled exchange responses without exposing future client reports."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_business import OrderBusinessResponse, OrderBusinessResponsePlan
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand
from .test_imported_terminal_order_receipts import _client_views
from .test_modeled_immediate_match_frontier import _fills, _quote, _request
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA
from .test_physical_action_partial_cancel import _order_state
from .test_physical_late_product_restatement import _balances, _rows


def request_at(horizon, cross, *, outcome='place_accepted', tif='ioc', replacement=49):
    original = _request(cross, None, horizon=horizon, tif=tif)
    data = original.financial
    bundle = data.order_bundle
    reply = OrderBusinessResponse(event_id=600, source_id=60_600, source_sequence=0,
        economic_at=11, effective_at=13, available_at=13, received_at=16, microstep=1,
        command_id=103, order_id=103, revision_id=1, outcome=outcome)
    quotes = (*bundle.opportunities, *((_quote(91, 13, -1, 1, replacement, microstep=2),) if horizon >= 13 else ()))
    bundle = replace(bundle, business_response_plan=OrderBusinessResponsePlan(responses=(reply,)),
                     opportunities=quotes)
    return FinancialExecutionRequestV1(financial=replace(data, order_bundle=bundle))


def restore(root, packet):
    owner, caller = NativeFinancialStreamSessionV2.restore(root, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA)
    assert caller == CALLER_BYTES
    return owner


def _checkpoint(owner):
    return owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)


def _continuous(request):
    with NativeFinancialStreamSessionV2(request) as owner:
        views = _client_views(owner)
        return views, owner.result(finalize=True)


def _assert_received_at(views, at, order, kinds, expected_lots):
    positions, _, reports = views[at]
    assert positions == (expected_lots, -1)
    assert [(row[2], row[3]) for row in reports if row[1] == order and row[3] == at] == [(kind, at) for kind in kinds]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('tif,outcome,replacement,kinds', (
    ('ioc', 'place_accepted', 49, ('Accepted', 'Filled')),
    ('fok', 'place_accepted', 49, ('Accepted', 'Canceled')),
    ('ioc', 'place_accepted', 45, ('Accepted', 'Canceled')),
    ('ioc', 'place_rejected', 49, ('Rejected',)),
), ids=('partial-ioc', 'atomic-fok', 'withdrawn-quote', 'place-rejected'))
def test_delayed_place_crosses_dispatch_effect_and_receive_frontiers(cross, tif, outcome, replacement, kinds):
    root, middle, final = (
        request_at(at, cross, outcome=outcome, tif=tif, replacement=replacement) for at in (12, 14, 18)
    )
    views, expected = _continuous(final)
    filled = int('Filled' in kinds)
    assert views[14][0] == (4, -1)
    assert all(row[1] != 103 or row[2] == 'Submitted' for row in views[14][2])
    _assert_received_at(views, 16, 103, kinds, 4-filled)
    with NativeFinancialStreamSessionV2(root) as owner:
        assert _client_views(owner) == {at: row for at, row in views.items() if at <= 12}
        book = owner.result()
        assert book.native.order_execution.business_responses[0][-2:] == (True, False)
        assert len(_fills(book)) == 2 and _balances(book)[(0, 1)] == (177, 0, 0, 0)
        first = _checkpoint(owner)
    with restore(root, first) as owner:
        owner.append(middle, expected_generation=0)
        assert _client_views(owner) == {at: row for at, row in views.items() if 12 < at <= 14}
        book = owner.result()
        assert book.native.order_execution.business_responses[0][-2:] == (False, True)
        assert len(_fills(book)) == 2+filled and _balances(book)[(0, 1)] == (125 if filled else 177, 0, 0, 0)
        second = _checkpoint(owner)
    with restore(root, second) as owner:
        owner.append(final, expected_generation=1)
        assert _client_views(owner) == {at: row for at, row in views.items() if at > 14}
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True)
    assert _fills(result) == _fills(expected) == [(101, 0, 5, 4, '100'), (102, 1, 7, -1, '100'),
        *([(103, 0, 13, -1, '49')] if filled else [])]
    assert _balances(result) == _balances(expected) == {
        (0, 1): (125 if filled else 177, 0, 0, 0), (1, 0): (10, 0, 0, 0), (1, 1): (56, 0, 0, 0),
    }
    if filled:
        assert _order_state(result, 103) == (1, 0, 'Terminal', 'None')
        assert 'IMMEDIATE_REMAINDER_CANCELED' in result.native.order_execution.report_reasons
        report = next(row for row in views[16][2] if row[1:4] == (103, 'Filled', 16))
        assert report[4] == (2, 1, 0, 1, 1)
    positions = _rows(result, 'account.terminal_positions')
    assert [(row['account'], row['lots'], row['realized_native_count']) for row in positions] == [
        (0, 4-filled, -51 if filled else 0), (1, -1, 0),
    ]
    fees = _rows(result, 'account.fees')
    assert [(row['currency'], row['count']) for row in fees] == [(1, 1)] * (2+filled)


def cancel_request(horizon, cross, accepted):
    request = _request(cross, None, horizon=horizon, tif='gtc')
    data = request.financial
    bundle = data.order_bundle
    cancel = OrderExecutionScheduledCommand(command=OrderExecutionCommand(command_id=105, action='cancel', order_id=103),
        event_id=10_105, source_id=20_105, source_sequence=0, economic_at=12, available_at=12, received_at=12)
    reply = OrderBusinessResponse(event_id=601, source_id=60_601, source_sequence=0,
        economic_at=14, effective_at=16, available_at=16, received_at=19, microstep=1,
        command_id=105, order_id=103, revision_id=1, outcome='cancel_accepted' if accepted else 'cancel_rejected')
    opportunities = (*bundle.opportunities, *((_quote(92, 17, -1, 1, 49),) if horizon >= 17 else ()))
    bundle = replace(bundle, scheduled_commands=(*bundle.scheduled_commands, cancel),
        business_response_plan=OrderBusinessResponsePlan(responses=(reply,)), opportunities=opportunities)
    return FinancialExecutionRequestV1(financial=replace(data, order_bundle=bundle))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('accepted', (True, False), ids=('canceled', 'cancel-rejected'))
def test_delayed_cancel_retains_reserve_and_late_fill_authority(cross, accepted):
    root, middle, final = (cancel_request(at, cross, accepted) for at in (15, 17, 22))
    views, expected = _continuous(final)
    with NativeFinancialStreamSessionV2(root) as owner:
        assert _client_views(owner) == {at: row for at, row in views.items() if at <= 15}
        book = owner.result()
        assert book.native.order_execution.business_responses[0][-2:] == (True, False)
        assert _order_state(book, 103) == (1, 1, 'PartiallyFilled', 'Cancel')
        assert _balances(book)[(0, 1)] == (73, 53, 0, 0)
        first = _checkpoint(owner)
    with restore(root, first) as owner:
        owner.append(middle, expected_generation=0)
        assert _client_views(owner) == {at: row for at, row in views.items() if 15 < at <= 17}
        book = owner.result()
        assert book.native.order_execution.business_responses[0][-2:] == (False, True)
        assert _balances(book)[(0, 1)] == (126 if accepted else 74, 0, 0, 0)
        second = _checkpoint(owner)
    with restore(root, second) as owner:
        owner.append(final, expected_generation=1)
        assert _client_views(owner) == {at: row for at, row in views.items() if at > 17}
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True)
    assert _fills(result) == _fills(expected)
    assert [row for row in _fills(result) if row[0] == 103] == [
        (103, 0, 11, -1, '50'), *([] if accepted else [(103, 0, 17, -1, '49')]),
    ]
    assert _balances(result) == _balances(expected)
    _assert_received_at(views, 19, 103, ('Canceled',) if accepted else ('Rejected',), 3)
    if not accepted:
        _assert_received_at(views, 20, 103, ('Filled',), 2)


def test_stream_cannot_rewrite_the_declared_future_response():
    root = request_at(12, True)
    rewritten = request_at(18, True, outcome='place_rejected')
    unchanged = request_at(18, True)
    with NativeFinancialStreamSessionV2(root) as owner:
        _client_views(owner)
        before = owner.state()
        with pytest.raises(ValueError, match='removed or changed a prior external event'):
            owner.append(rewritten, expected_generation=0)
        assert owner.state() == before
        owner.append(unchanged, expected_generation=0)
        _client_views(owner)
        assert _fills(owner.result(finalize=True))[-1] == (103, 0, 13, -1, '49')


def test_finite_simulation_keeps_its_response_horizon_check():
    endpoint = QuantBTEndpoint.event_driven(input_mode='orders', backend='rust', profile='audit',
                                          accounting_backend='native_currency_v1')
    with pytest.raises(ValueError, match='business response outside financial horizon'):
        endpoint.simulate(financial_request=request_at(14, False))
