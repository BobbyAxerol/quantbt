"""Authored acknowledgements for native linear maintenance IOC requests."""

from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_business import OrderBusinessResponsePlan, OrderMaintenanceBusinessResponse

from .test_business_response_stream_frontier import _assert_received_at, _checkpoint, _continuous, restore
from .test_imported_terminal_order_receipts import _client_views
from .test_modeled_immediate_match_frontier import _event, _fills, _quote, _request
from .test_physical_action_partial_cancel import _order_state
from .test_physical_late_product_restatement import _balances, _rows


def maintenance_response_request(horizon, cross, *, condition='fill', zero_latency=False, rival=False,
                                 response_changes=None, include_mandate=True):
    whole = _request(cross, None).financial
    data = _request(cross, None, horizon=horizon).financial
    bundle = data.order_bundle
    response = OrderMaintenanceBusinessResponse(event_id=600, source_id=60_600, source_sequence=0,
        economic_at=11, effective_at=13, available_at=13, received_at=16, microstep=1,
        command_id=103, order_id=103, revision_id=0, maintenance_event_id=703,
        outcome='place_rejected' if condition == 'rejected' else 'place_accepted')
    if response_changes:
        response = replace(response, **response_changes)
    # The exact native check is declared in the immutable root even if the chunk ends before it.
    events = tuple(row for row in data.carry_bundle.events if row.event_id not in (703, 711))
    if include_mandate:
        events += tuple(row for row in whole.carry_bundle.events if row.event_id == 703)
    if rival:
        events += tuple(row for row in whole.carry_bundle.events if row.event_id == 711)
    if condition == 'healthy':
        events = tuple(replace(row, reference='140') if row.event_id == 500 else row for row in events)
    if condition == 'recovered' and horizon >= 12:
        events += (_event(501, 12, 'mark', (0, 1000), reference='140'),)
    if condition == 'healthy':
        risk = data.risk_request
        mark = replace(risk.frame.marks[0], value=140.)
        data = replace(data, risk_request=replace(risk, frame=replace(risk.frame, marks=(mark,))))
    price = 45 if condition == 'ineligible' else 49
    market = (*bundle.opportunities, *((_quote(91, 13, -1, 1, price, microstep=2),) if horizon >= 13 else ()))
    if rival and horizon >= 12:
        market += (_quote(92, 12, 1, 1, 60, microstep=2),)
    profile = replace(bundle.profile, submit_latency_ns=0) if zero_latency else bundle.profile
    orders = replace(bundle, profile=profile, opportunities=market,
        business_response_plan=OrderBusinessResponsePlan(responses=(response,)))
    carry = replace(data.carry_bundle, events=events)
    return FinancialExecutionRequestV1(financial=replace(data, order_bundle=orders, carry_bundle=carry))


def _position_facts(result):
    return [(row['account'], row['lots'], row['realized_native_count'])
            for row in _rows(result, 'account.terminal_positions')]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('condition,report_kinds,reason', (
    ('fill', ('Accepted', 'Filled'), 'IMMEDIATE_REMAINDER_CANCELED'),
    ('ineligible', ('Accepted', 'Canceled'), 'NO_ELIGIBLE_IMMEDIATE_LIQUIDITY'),
    ('rejected', ('Rejected',), 'DECLARED_MODELED_PLACE_REJECTED'),
    ('recovered', ('Rejected',), 'MAINTENANCE_MANDATE_CHANGED'),
    ('healthy', (), None),
))
def test_maintenance_acknowledgement_preserves_native_margin_clock(cross, condition, report_kinds, reason):
    root, pending, booked, end = (maintenance_response_request(at, cross, condition=condition)
                                 for at in (8, 12, 14, 18))
    views, continuous = _continuous(end)
    fill = int(condition == 'fill')
    placed = condition != 'healthy'
    assert views[14][0] == (4, -1)
    if placed:
        _assert_received_at(views, 16, 103, report_kinds, 4-fill)
        assert reason in continuous.native.order_execution.report_reasons
    else:
        assert all(row[1] != 103 for _, _, reports in views.values() for row in reports)
    with NativeFinancialStreamSessionV2(root) as owner:
        assert _client_views(owner) == {at: row for at, row in views.items() if at <= 8}
        assert owner.result().native.order_execution.business_responses[0][-2:] == (False, False)
        before_check = _checkpoint(owner)
    with restore(root, before_check) as owner:
        owner.append(pending, expected_generation=0)
        assert _client_views(owner) == {at: row for at, row in views.items() if 8 < at <= 12}
        prefix = owner.result()
        assert prefix.native.order_execution.business_responses[0][-2:] == (placed, False)
        assert _balances(prefix)[(0, 1)] == (177, 0, 0, 0) and len(_fills(prefix)) == 2
        before_ack = _checkpoint(owner)
    with restore(root, before_ack) as owner:
        owner.append(booked, expected_generation=1)
        assert _client_views(owner) == {at: row for at, row in views.items() if 12 < at <= 14}
        prefix = owner.result()
        assert prefix.native.order_execution.business_responses[0][-2:] == (False, placed)
        assert _position_facts(prefix) == [(0, 4-fill, -51*fill), (1, -1, 0)]
        assert len(_fills(prefix)) == 2+fill
        before_receipt = _checkpoint(owner)
    with restore(root, before_receipt) as owner:
        owner.append(end, expected_generation=2)
        assert _client_views(owner) == {at: row for at, row in views.items() if at > 14}
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True)
    assert _fills(result) == _fills(continuous) == [(101, 0, 5, 4, '100'), (102, 1, 7, -1, '100'),
        *([(103, 0, 13, -1, '49')] if fill else [])]
    assert _position_facts(result) == [(0, 4-fill, -51*fill), (1, -1, 0)]
    assert _balances(result) == _balances(continuous) == {
        (0, 1): (125 if fill else 177, 0, 0, 0), (1, 0): (10, 0, 0, 0), (1, 1): (56, 0, 0, 0),
    }
    assert [(row['currency'], row['count']) for row in _rows(result, 'account.fees')] == [(1, 1)] * (2+fill)
    if fill:
        assert _order_state(result, 103) == (1, 0, 'Terminal', 'None')


def test_delayed_maintenance_owns_the_pooled_attempt_with_even_zero_submit_latency():
    request = maintenance_response_request(18, True, zero_latency=True, rival=True)
    views, result = _continuous(request)
    assert _fills(result) == [(101, 0, 5, 4, '100'), (102, 1, 7, -1, '100'), (103, 0, 13, -1, '49')]
    assert all(row[1] != 104 for _, _, reports in views.values() for row in reports)
    assert _balances(result)[(1, 1)] == (56, 0, 0, 0)


@pytest.mark.parametrize('changes', (
    {'maintenance_event_id': 999}, {'order_id': 104}, {'command_id': 104},
    {'economic_at': 9, 'effective_at': 9, 'available_at': 9},
))
def test_wrong_maintenance_response_identity_or_clock_is_refused(changes):
    with pytest.raises(ValueError, match='bind its mandate identity and follow its decision clock'):
        maintenance_response_request(18, False, response_changes=changes)


def test_response_without_any_maintenance_mandate_is_refused():
    with pytest.raises(ValueError, match='requires a declared maintenance IOC mandate'):
        maintenance_response_request(18, False, include_mandate=False)


def test_finite_event_endpoint_matches_completed_maintenance_response():
    request = maintenance_response_request(18, False)
    endpoint = QuantBTEndpoint.event_driven(input_mode='orders', backend='rust', profile='audit',
                                          accounting_backend='native_currency_v1')
    result = endpoint.simulate(financial_request=request)
    assert _fills(result)[-1] == (103, 0, 13, -1, '49')
    assert _position_facts(result) == [(0, 3, -51), (1, -1, 0)]
    assert _balances(result)[(0, 1)] == (125, 0, 0, 0)
