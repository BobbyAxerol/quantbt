"""Literal transport, capability and retention controls; no account execution."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS
import pickle
import pytest
from quantbt import LiquidationCloseoutV2
from quantbt.backends.native_event_chronology_wire import decode_chronological_step_v1
from quantbt.backends.native_capacity_closeout_rust import require_support
from quantbt.core.native_capacity_closeout_witness import STEP_SCHEMA,OUTCOME_SCHEMA
from quantbt.core.native_closeout_facts import SYSTEM_ID_BASE
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.liquidation_closeout import require_endpoint_closeout_support
from .test_event_chronology_wire import packet as ordinary_packet
from .test_native_capacity_closeout_facts import packet as fact_packet


def packet():
    p=ordinary_packet();b=p['base'];s=p['chronology']
    b.update(equity=-11.6,fee=.85,total_fee=.85,funding=.75,total_funding=.75)
    s.update(schema=STEP_SCHEMA,capacity_closeout_fee_rate=.01,capacity_closeout=None)
    w=deepcopy(fact_packet(True)['header']['capacity_closeout'])
    w.update(triggered_bar=0,trigger_point=(1,1,5/18,0,10),last_attempt_bar=1,
             orders=[(1,w['orders'][0][1],(1,0,.5,10,20))])
    s.update(capacity_closeout=w,fills=((SYSTEM_ID_BASE,0,-1,1.,85.,.85,13,0,0),),
             events=((0,0,SYSTEM_ID_BASE,-1,0,0),(4,1,SYSTEM_ID_BASE,-1,0,0)))
    r=list(s['records']);r[1]=(*r[1][:8],SYSTEM_ID_BASE)
    r[3]=(*r[3][:8],.75,[1.],[75.]);s['records']=tuple(r)
    return p


def decode(p,**kwargs):
    profile=ChronologicalOHLCV1((0,10),'OHLC',fill_capacity=CandleFillCapacityV1(((2.,),(1.,))))
    return decode_chronological_step_v1(p,bar_index=1,path='OHLC',opening_ns=10,closing_ns=20,
        n_symbols=1,semantic_event_begin=5,require_details=True,profile=profile,owned_policy=True,
        liquidation_policy=LiquidationCloseoutV2(additional_fee_rate=.01),multipliers=(1.,),
        calendar_ns=(10,20),**kwargs)


def test_partial_native_reduction_has_actual_fill_authority_while_account_remains_active():
    raw=packet();step=decode(raw)
    assert not step.base_values()['liquidated'] and step.closeout['remaining_positions']==(1.,)
    assert step.closeout['insolvency_writeoff']==0. and step.fills[0][0]==SYSTEM_ID_BASE
    assert pickle.loads(pickle.dumps(step))==step
    raw['chronology']['capacity_closeout']['remaining_positions'][0]=0.
    assert step.closeout['remaining_positions']==(1.,)


@pytest.mark.parametrize('kind',['missing','price','fee','reason','side','id','duplicate','no-details',
    'ordinary-schema','ordinary-field','untriggered','wrong-calendar','premature-flat'])
def test_partial_step_cannot_invent_system_fills_or_completion(kind):
    p=packet();s=p['chronology'];f=list(s['fills'][0])
    if kind=='missing':s['capacity_closeout']['orders']=[]
    elif kind=='price':f[4]=84.
    elif kind=='fee':f[5]=0.
    elif kind=='reason':f[6]=0
    elif kind=='side':f[2]=1
    elif kind=='id':f[0]+=1
    elif kind=='duplicate':s['capacity_closeout']['orders']*=2
    elif kind=='no-details':s.update(fills=None,events=None)
    elif kind=='ordinary-schema':s['schema']='quantbt.native_event.chronology_step.v1'
    elif kind=='ordinary-field':s['closeout']=None
    elif kind=='untriggered':s['capacity_closeout']=None
    elif kind=='wrong-calendar':s['capacity_closeout']['orders'][0]=(1,s['capacity_closeout']['orders'][0][1],(1,0,.5,11,20))
    elif kind=='premature-flat':s['capacity_closeout']['complete']=True
    if kind!='no-details':s['fills']=(tuple(f),)
    with pytest.raises(ValueError):decode(p)


def descriptor():
    return dict(schema='quantbt.native_event.capacity_closeout_descriptor.v2',contract='liquidation_closeout_v2',
        authority='FullSession',step_schema=STEP_SCHEMA,outcome_schema=OUTCOME_SCHEMA,
        system_order_id_base=SYSTEM_ID_BASE,max_system_orders=16384,shared_capacity_authority='NativeOwnedExecutionV1',
        insolvency_after_actual_flat=True,default_legacy_unchanged=True,fill_reason_code=13)


@pytest.mark.parametrize('field,value',[('authority','Python'),('fill_reason_code',True),
    ('max_system_orders',16384.),('insolvency_after_actual_flat',False)])
def test_descriptor_drift_is_refused_before_command_ingress(field,value):
    d=descriptor();d[field]=value
    native=NS(event_capacity_closeout_descriptor_v2=lambda:d,
        FullReactiveSessionCore=NS(set_capacity_closeout_v2=lambda:None,
        capacity_closeout_witness_v2=lambda:None,step_chronological_v1=lambda:None))
    with pytest.raises(NotImplementedError):require_support(native)


@pytest.mark.parametrize('level,sink',[('summary','memory'),('score','memory'),('audit','arrow')])
def test_incomplete_retention_is_refused_before_any_financial_owner(level,sink):
    with pytest.raises(NotImplementedError,match='in-memory audit'):
        require_endpoint_closeout_support(LiquidationCloseoutV2(),mode='orders',backend='native_event',
            native_backend='python',chronology=ChronologicalOHLCV1((0,),'OHLC',
            fill_capacity=CandleFillCapacityV1(((1.,),))),report_level=level,audit_sink=sink)
