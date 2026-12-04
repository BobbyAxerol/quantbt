"""Actual native OPEN must not consume the later completed RANGE observation."""
from dataclasses import replace
from decimal import Decimal

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core import order_bar_controller as bar
from tools.q121_runtime.controller_work_controls import HOUR, MS, ROSTER, request

CASES = ('base', 'future-range-mutation')
CUTOFF = HOUR + 2 * MS


def plans():
    original = request(ROSTER[1])
    component = original.financial
    events = component.carry_bundle.events
    mutated = replace(original, financial=replace(component, carry_bundle=replace(
        component.carry_bundle, events=tuple(replace(event,
            payload=(1, HOUR, 10_000, 10_500, 9_900, 10_300, 500))
            if event.kind == bar.RANGE else event for event in events))))
    return tuple(dict(name=name, request=value,
        kwargs=dict(input_mode='orders', backend='rust',
            accounting_backend='native_currency_v1', profile='audit'),
        expected=dict(cash_count=99_795_280_000 if name == 'base' else 99_997_600_000,
            lots=0 if name == 'base' else 600, fills=3 if name == 'base' else 1,
            fees_count=4_720_000 if name == 'base' else 2_400_000,
            realized_count=-200_000_000 if name == 'base' else 0))
        for name,value in zip(CASES,(original,mutated),strict=True))


def observation_prefix(history, cutoff):
    """All declared fields, including ragged rows, at an internal frontier."""
    fields = history.buffers
    count = int(np.searchsorted(fields['clocks'][:,0], cutoff, side='right'))
    groups = dict(account=('account_ids','account_nav','account_valid'),
        wallet=('wallet_keys','wallet_counts'), position=('position_keys','position_lots',
            'position_basis','position_value','position_valid'),
        price=('price_keys','price_clocks','price_revisions','price_values'))
    result = {name:np.array(fields[name][:count],copy=True)
        for name in ('clocks','identities','kinds','nav','valid','flow_counts')}
    for group,names in groups.items():
        offsets = fields[group+'_offsets'][:count+1]
        result[group+'_offsets'] = np.array(offsets,copy=True)
        for name in names:
            result[name] = np.array(fields[name][:int(offsets[-1])],copy=True)
    assert set(result) == set(fields)
    return dict(buffers=result, issues=history.issues[:count])


def execute(row):
    endpoint = QuantBTEndpoint.event_driven(**row['kwargs'])
    return endpoint.simulate(financial_request=row['request'])


def test_prospective_open_payload_and_future_range_only():
    left,right = (row['request'] for row in plans())
    for row in plans():
        assert isinstance(QuantBTEndpoint.event_driven(**row['kwargs']),QuantBTEndpoint)
    for value in (left,right):
        value.validate_components()
        assert bar.validate_request(value.financial)
        assert value.financial.retention == 'audit'
        assert CUTOFF in value.financial.observation_plan.grid_times
        events = value.financial.carry_bundle.events
        assert [event.event_id for event in events] == [101,102,103,104]
        assert events[1].payload == (1,HOUR,10_000,1,1,10,600)
        assert events[1].available_at == CUTOFF
        assert events[2].economic_at == 2*HOUR
        assert events[2].available_at == 2*HOUR+MS > CUTOFF
        assert events[3].payload == (1,2*HOUR,10_000,0,0,1,400)
    assert replace(right.financial,carry_bundle=left.financial.carry_bundle) == left.financial
    changes = [(a.event_id,a.payload,b.payload) for a,b in zip(
        left.financial.carry_bundle.events,right.financial.carry_bundle.events,strict=True) if a != b]
    assert changes == [(103,(1,HOUR,10_000,12_500,8_500,10_000,200),
        (1,HOUR,10_000,10_500,9_900,10_300,500))]
    assert Decimal('1000')-Decimal('.6')*100*Decimal('.0004') == Decimal('999.976')
    assert Decimal('1000')-2-Decimal('.0472') == Decimal('997.9528')


@pytest.mark.parametrize('name',CASES)
def test_actual_native_opening_future_range(name):
    row = next(row for row in plans() if row['name'] == name)
    result = execute(row)
    native,expected = result.native,row['expected']
    balances = dict(zip(map(tuple,native.balance_keys.reshape(-1,2)),
        native.balance_counts.reshape(-1,7),strict=True))
    assert {key:value.tolist() for key,value in balances.items() if value.any()} == {
        (0,2):[expected['cash_count'],0,0,0,0,0,0]}
    positions = dict(zip(map(tuple,native.position_keys.reshape(-1,2)),native.position_lots,strict=True))
    assert positions.get((0,1),0) == expected['lots']
    assert not any(value for key,value in positions.items() if key != (0,1))
    assert sum(native.position_realized_counts) == expected['realized_count']
    assert native.order_execution.original_fill_count == expected['fills']
    assert sum(native.order_execution.report_fee_counts) == expected['fees_count']
    assert native.status == 'COMPLETE'
    assert result.nav == pytest.approx(expected['cash_count']/100_000_000,abs=1e-8)
    controller = native.bar_controller
    assert controller['actual_position_lots'] == expected['lots']
    assert controller['audit_dropped'] == 0 and controller['audit_detail_status'] == 'AVAILABLE'
    prefix = observation_prefix(result.observation_history,CUTOFF)
    fields = prefix['buffers']
    assert len(fields['nav']) > 0 and fields['clocks'][-1,0] == CUTOFF
    assert fields['valid'][-1] and fields['nav'][-1] == pytest.approx(999.976,abs=1e-8)
    assert fields['position_lots'][-1] == 600
    audit = [item for item in controller['audit'] if item['committed_at'] <= CUTOFF]
    assert any(item['reason'] == 'ENTRY' and item['actual_fill_lots'] == 600
        and item['stop_ticks'] == 9000 and item['take_ticks'] == 12000 for item in audit)
