"""Declared amend clocks leave old terms executable until the exchange effect."""

from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_business import OrderBusinessResponse, OrderBusinessResponsePlan
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand

from .test_business_response_stream_frontier import _assert_received_at, _checkpoint, _continuous, restore
from .test_imported_terminal_order_receipts import _client_views
from .test_modeled_immediate_match_frontier import _fills, _quote, _request
from .test_physical_action_partial_cancel import _order_state
from .test_physical_late_product_restatement import _balances, _rows


def amendment_request(horizon, cross, *, case='accepted', declared=True, response_changes=None,
                      same_time_quote=None):
    data = _request(cross, None, horizon=horizon, tif='gtc').financial
    bundle = data.order_bundle
    *opening, sell = bundle.scheduled_commands
    sell = replace(sell, command=replace(sell.command, demand_count=3))
    total = {'below_filled': 1, 'shrink_to_filled': 2}.get(case, 3)
    edit = OrderExecutionCommand(command_id=105, action='amend', order_id=103, revision_id=2,
        demand_unit='lots', demand_count=total, price_ticks=1001 if case == 'early_refusal' else 52)
    command = OrderExecutionScheduledCommand(command=edit, event_id=10_105, source_id=20_105,
        source_sequence=0, economic_at=12, available_at=12, received_at=12)
    plan = None
    if declared:
        response = OrderBusinessResponse(event_id=611, source_id=60_611, source_sequence=0,
            economic_at=13, effective_at=16, available_at=16, received_at=22, microstep=1,
            command_id=105, order_id=103, revision_id=2,
            outcome='amend_rejected' if case == 'rejected' else 'amend_accepted')
        if response_changes:
            response = replace(response, **response_changes)
        plan = OrderBusinessResponsePlan(responses=(response,))
    additional = (_quote(96, 14, -1, 2 if case == 'filled_before_effect' else 1, 49),
                  _quote(97, 17, -1, 1, 51), _quote(98, 18, -1, 1, 53))
    if same_time_quote is not None:
        additional += (_quote(99, 16, -1, 1, 49, microstep=same_time_quote),)
    market = (*bundle.opportunities, *(row for row in additional if row.available_at <= horizon))
    orders = replace(bundle, scheduled_commands=(*opening, sell, command), opportunities=market,
                     business_response_plan=plan)
    return FinancialExecutionRequestV1(financial=replace(data, order_bundle=orders))


def _position_facts(result):
    return [(row['account'], row['lots'], row['realized_native_count'])
            for row in _rows(result, 'account.terminal_positions')]


def _order_reports(result, order_id):
    source = result.native.order_execution
    kinds = dict(dict(source.enum_schema)['report_kind'])
    return [(int(ids[3]), int(ids[4]), kinds[codes[0]], tuple(times), int(fill))
            for ids, codes, times, fill in zip(source.report_ids.reshape(-1, 6), source.report_codes.reshape(-1, 2),
                 source.report_times.reshape(-1, 3), source.report_fill_delta_lots, strict=True)
            if ids[1] == order_id]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('case,kind,reason,second_lots,last,final_lots,realized', (
    ('accepted', 'Amended', None, 1, (18, '53'), 1, -148),
    ('rejected', 'Rejected', 'DECLARED_MODELED_AMEND_REJECTED', 1, (17, '51'), 1, -150),
    ('below_filled', 'Rejected', 'AMEND_TOTAL_BELOW_FILLED', 1, (17, '51'), 1, -150),
    ('filled_before_effect', 'Rejected', 'ORDER_ALREADY_TERMINAL', 2, None, 1, -152),
    ('shrink_to_filled', 'Amended', None, 1, None, 2, -101),
    ('early_refusal', 'Rejected', 'PRICE_BAND', 1, (17, '51'), 1, -150),
))
def test_modeled_amendment_respects_fill_and_client_clocks(cross, case, kind, reason, second_lots, last,
                                                        final_lots, realized):
    root, middle, final = (amendment_request(at, cross, case=case) for at in (14, 19, 24))
    views, expected = _continuous(final)
    first_closes = [(103, 0, 11, -1, '50'), (103, 0, 14, -second_lots, '49')]
    fills = [(101, 0, 5, 4, '100'), (102, 1, 7, -1, '100'), *first_closes]
    if last is not None:
        fills.append((103, 0, last[0], -1, last[1]))
    early = case == 'early_refusal'
    with NativeFinancialStreamSessionV2(root) as owner:
        assert _client_views(owner) == {at: view for at, view in views.items() if at <= 14}
        book = owner.result()
        assert _fills(book) == fills[:4]
        assert book.native.order_execution.business_responses[0][-2:] == (not early, False)
        tail = 3 - 1 - second_lots
        assert _order_state(book, 103) == (1+second_lots, tail, 'PartiallyFilled' if tail else 'Terminal',
                                          'None' if early else 'Amend')
        assert _balances(book)[(0, 1)] == ((23, 0, 0, 0) if tail == 0 else (21, 53, 0, 0))
        pending = _checkpoint(owner)
    cash = 218 - 40 + realized - (len(fills)-1)
    with restore(root, pending) as owner:
        owner.append(middle, expected_generation=0)
        assert _client_views(owner) == {at: view for at, view in views.items() if 14 < at <= 19}
        book = owner.result()
        assert book.native.order_execution.business_responses[0][-2:] == (False, not early)
        assert _fills(book) == fills
        assert _balances(book)[(0, 1)] == (cash, 0, 0, 0)
        awaiting_receipt = _checkpoint(owner)
    with restore(root, awaiting_receipt) as owner:
        owner.append(final, expected_generation=1)
        assert _client_views(owner) == {at: view for at, view in views.items() if at > 19}
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True)
    assert _fills(result) == _fills(expected) == fills
    assert _position_facts(result) == [(0, final_lots, realized), (1, -1, 0)]
    assert _balances(result) == _balances(expected) == {(0, 1): (cash, 0, 0, 0),
        (1, 0): (10, 0, 0, 0), (1, 1): (56, 0, 0, 0)}
    assert [(row['currency'], row['count']) for row in _rows(result, 'account.fees')] == [(1, 1)] * len(fills)
    reports = _order_reports(result, 103)
    amendment = [row for row in reports if row[0] == 105 and row[2] in ('Amended', 'Rejected')]
    assert len(amendment) == 1
    assert amendment[0][1:4] == (2 if kind == 'Amended' else 1, kind, (12, 12, 15) if early else (16, 16, 22))
    if reason is not None:
        assert reason in result.native.order_execution.report_reasons
    if not early:
        _assert_received_at(views, 22, 103, (kind,), final_lots)
    if case == 'accepted':
        assert [(row[1], row[3][0]) for row in reports if row[2] == 'Filled'] == [(1, 11), (1, 14), (2, 18)]
        assert views[21][0] == (1, -1)
        assert all(row[2] != 'Amended' for row in views[21][2])


@pytest.mark.parametrize('changes', ({'revision_id': 1}, {'order_id': 102}, {'outcome': 'cancel_accepted'}))
def test_declared_amendment_requires_the_requested_revision_and_order(changes):
    with pytest.raises(ValueError, match='revision_id|action/order_id'):
        amendment_request(24, False, response_changes=changes)


def test_public_finite_endpoint_accepts_typed_amendment_reporting():
    endpoint = QuantBTEndpoint.event_driven(input_mode='orders', backend='rust', profile='audit',
                                          accounting_backend='native_currency_v1')
    result = endpoint.simulate(financial_request=amendment_request(24, False))
    assert _fills(result)[-1] == (103, 0, 18, -1, '53')
    assert _balances(result)[(0, 1)] == (26, 0, 0, 0)
    native = result.native.order_execution.business_responses[0]
    assert native[5:] == (2, [13, 16, 16, 22], 1, 'amend_accepted', False, True)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('quote_microstep', (0, 4), ids=('before-effect', 'after-effect'))
def test_same_timestamp_fill_uses_declared_microstep_order(cross, quote_microstep):
    request = amendment_request(24, cross, response_changes={'microstep': 3}, same_time_quote=quote_microstep)
    views, result = _continuous(request)
    earlier = quote_microstep == 0
    assert _fills(result)[-1] == (103, 0, 16 if earlier else 18, -1, '49' if earlier else '53')
    assert _position_facts(result) == [(0, 1, -152 if earlier else -148), (1, -1, 0)]
    assert _balances(result)[(0, 1)] == (22 if earlier else 26, 0, 0, 0)
    assert ('ORDER_ALREADY_TERMINAL' in result.native.order_execution.report_reasons) == earlier
    _assert_received_at(views, 22, 103, ('Rejected' if earlier else 'Amended',), 1)
