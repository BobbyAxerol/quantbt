"""Real command mutation on a passive fixture; no financial accounts."""
from types import SimpleNamespace as NS
import pandas as pd
import pytest
from quantbt.core.orders import OrderCommand,OrderAction
from quantbt.core.schema import OrderSide,OrderType
from quantbt.backends.native_event import _NativeEventReactiveSession
from quantbt.contracts.requested_quantity import require_amend_support,QUANTITY_AMENDMENT_RULE_V1


def fixture(*,step=1.,minimum=1.,reduce=False,legacy=False):
    initial=OrderCommand(timestamp=pd.Timestamp('2026-02-01',tz='UTC'),symbol='A',side=OrderSide.BUY,
        order_type=OrderType.LIMIT,qty=2.,price=50.,order_id='original',reduce_only=reduce)
    target=NS(command=initial,symbol_col=0,working_qty=2.,working_price=50.,working_trigger=75.)
    events=[]
    owner=NS(chronology=None if legacy else object(),strategy_inventory=None,contract_sizes=[1.,10.],
        constraints=NS(qty_step=[step,.01],min_qty=[minimum,.01]),
        _lookup_pending=lambda key:target if key in ('original','alias') else None,
        _event=lambda *args,**kwargs:events.append((args,kwargs)))
    return owner,target,events


def amend(qty=None,**kwargs):
    return OrderCommand(timestamp=pd.Timestamp('2026-02-02',tz='UTC'),action=OrderAction.AMEND,
        target_order_id=kwargs.pop('target_order_id','original'),qty=qty,price=99.,trigger_price=88.,**kwargs)


@pytest.mark.parametrize('kwargs,step,minimum,qty',[
    ({},1.,1.,.9999999999999),({'symbol':'B'},1.,1.,.9999999999999),
    ({'target_order_id':'alias'},1.,1.,.9999999999999),({},.1,1.,.5),
    ({},1.,0.,2.**53)])
def test_invalid_quantity_rejects_atomically_without_changing_price_trigger_or_pending_leaves(kwargs,step,minimum,qty):
    owner,target,events=fixture(step=step,minimum=minimum)
    _NativeEventReactiveSession._apply_command(owner,2,amend(qty,**kwargs))
    assert (target.working_qty,target.working_price,target.working_trigger)==(2.,50.,75.)
    assert len(events)==1 and events[0][0][2]=='reject' and events[0][1]['reject_code']==4


@pytest.mark.parametrize('qty,want',[(.3,3*.1),(.29999999999999,.2),(1e-18,1e-18)])
def test_valid_request_changes_remaining_quantity_and_prices_at_resolved_target(qty,want):
    owner,target,events=fixture(step=0. if qty==1e-18 else .1,minimum=0.)
    _NativeEventReactiveSession._apply_command(owner,2,amend(qty,symbol='B',target_order_id='alias'))
    assert (target.working_qty,target.working_price,target.working_trigger)==(want,99.,88.)
    assert len(events)==1 and events[0][0][2]=='amend'


def test_reducing_target_keeps_minimum_quantity_waiver_from_its_creator():
    owner,target,events=fixture(step=.1,minimum=1.,reduce=True)
    _NativeEventReactiveSession._apply_command(owner,2,amend(.29999999999999))
    assert target.working_qty==.2 and events[0][0][2]=='amend'


def test_price_only_mutation_keeps_quantity():
    owner,target,events=fixture()
    _NativeEventReactiveSession._apply_command(owner,2,amend())
    assert (target.working_qty,target.working_price)==(2.,99.) and events[0][0][2]=='amend'


def test_legacy_quantity_mutation_remains_reproducible():
    owner,target,events=fixture(legacy=True)
    _NativeEventReactiveSession._apply_command(owner,2,amend(.9999999999999))
    assert target.working_qty==.9999999999999 and events[0][0][2]=='amend'


def test_unknown_target_remains_unknown_instead_of_quantity_error():
    owner,target,events=fixture()
    _NativeEventReactiveSession._apply_command(owner,2,amend(.9999999999999,target_order_id='missing'))
    assert target.working_qty==2. and events[0][1]['reject_code']==3


def descriptor():
    return dict(schema='quantbt.native_event.quantity_amendment_descriptor.v1',authority='FullSession',
        rule=QUANTITY_AMENDMENT_RULE_V1,requested_quantity_rule='bounded_ulp_lot_floor_v2',
        symbol='resolved_target',quantity='remaining_executable',invalid='reject_keep_working_order',reject_code=4)


@pytest.mark.parametrize('field,value',[('rule','legacy'),('symbol','command_hint'),('reject_code',True),('invalid','cancel_order')])
def test_native_mutation_contract_drift_refuses_before_owner(field,value):
    d=descriptor();d[field]=value
    with pytest.raises(NotImplementedError) as e:require_amend_support(NS(event_quantity_amendment_descriptor_v1=lambda:d))
    assert e.value.quantbt_preflight_refusal_v1['native_owner_started'] is False


@pytest.mark.parametrize('started',[False,True])
def test_missing_native_mutation_method_reports_the_actual_owner_boundary(started):
    with pytest.raises(NotImplementedError) as e:require_amend_support(NS(),owner_started=started)
    assert e.value.quantbt_preflight_refusal_v1['native_owner_started'] is started
