"""Amend/replacement, future suffix and unsupported producer support gates."""
from dataclasses import fields,MISSING

import numpy as np
import pandas as pd
import pytest

from .test_order_ambiguity_history import inputs,Schedule
from quantbt.backends.native_event import NativeEventBackend,NativeEventConfig
from quantbt.core.event_contracts import EVENT_LIFECYCLE_V3_NEXT_OPEN
from quantbt.core.orders import OrderAction,OrderCommand
from quantbt.core.schema import AccountConfig,ExecutionConfig,OrderType,OrderSide


def execute(frame,schedule,mode):
    backend=NativeEventBackend(NativeEventConfig(account=AccountConfig(initial_capital=20000.,leverage=3.),
        execution=ExecutionConfig(slippage_bps=0.),fee_rate=.0004,use_funding=False,native_backend='python',
        reactive_kernel_mode='single_pass',audit_mode='native_trace',execution_contract=EVENT_LIFECYCLE_V3_NEXT_OPEN))
    kwargs=dict(datetime_index=frame.index,symbols=['BTC'],report_level='audit',
        **{name+'s':{'BTC':frame[name]} for name in ('open','high','low','close')})
    if mode=='static':return backend.run_order_commands(commands=tuple(c for row in schedule.values() for c in row),**kwargs)
    return backend.run_strategy(strategy=Schedule(schedule),**kwargs)


@pytest.mark.parametrize('mode',['static','reactive'])
@pytest.mark.parametrize('action',['amend','replace'])
def test_amend_keeps_instance_and_replace_starts_new_history(mode,action):
    frame,schedule=inputs('fill')
    if action=='amend':
        schedule[2]=(OrderCommand(timestamp=frame.index[2],action=OrderAction.AMEND,
            order_id='amend',target_order_id='entry',price=100.),)
    else:
        schedule[2]=(OrderCommand(timestamp=frame.index[2],action=OrderAction.REPLACE,
            order_id='replacement',target_order_id='entry',symbol='BTC',side=OrderSide.BUY,
            order_type=OrderType.STOP_LIMIT,qty=1.,trigger_price=120.,price=118.),)
    result=execute(frame,schedule,mode)
    rows=result.metadata['order_ambiguity_history_v1']['records']
    old=next(r for r in rows if r['order_id']=='entry')
    assert old['first_bar']==1 and old['first_code']==2
    assert not result.fills and result.equity.iloc[-1]==20000 and result.fees.sum()==0
    if action=='replace':
        new=next(r for r in rows if r['order_id']=='replacement')
        assert new['order_instance']!=old['order_instance']
        assert new['evaluated'] and new['first_bar'] is None and new['first_code']==0
    else:assert len(rows)==1


@pytest.mark.parametrize('mode',['static','reactive'])
def test_future_suffix_changes_later_pnl_not_earlier_matcher_observations(mode):
    frame,schedule=inputs('fill');changed=frame.copy()
    changed.loc[changed.index[3:],['open','high','low','close']]*=1.1
    original=execute(frame,schedule,mode);mutated=execute(changed,schedule,mode)
    assert original.metadata['order_ambiguity_history_v1']==mutated.metadata['order_ambiguity_history_v1']
    pd.testing.assert_series_equal(original.equity.iloc[:3],mutated.equity.iloc[:3])
    assert original.equity.iloc[-1]!=mutated.equity.iloc[-1]
    assert [(f.timestamp,f.price,f.qty,f.fee,f.order_id) for f in original.fills]==[
        (f.timestamp,f.price,f.qty,f.fee,f.order_id) for f in mutated.fills]


@pytest.mark.parametrize('include_audit',[False,True])
def test_old_native_audit_transport_cannot_inject_available_history(include_audit):
    from quantbt.backends._native_event_rust import RustFullAuditResult
    values={}
    float_fields={'equity','positions','fees','turnover','funding','initial_margin','maintenance_margin',
        'fill_qty','fill_price','fill_fee'}
    for item in fields(RustFullAuditResult):
        if item.default is not MISSING or item.default_factory is not MISSING:continue
        if item.name=='equity':values[item.name]=np.array([100.,100.])
        elif item.name=='positions':values[item.name]=np.zeros((2,1))
        elif item.name in float_fields:values[item.name]=np.zeros(2) if item.name in (
            'fees','turnover','funding','initial_margin','maintenance_margin') else np.empty(0)
        elif item.name in ('fill_count','event_count','rejected_count','canceled_count'):values[item.name]=0
        elif item.name.startswith(('fill_','event_')):values[item.name]=np.empty(0,dtype='int64')
        elif item.name=='liquidated':values[item.name]=False
        elif item.name=='liquidation_bar':values[item.name]=-1
        elif item.name in ('total_fee','total_turnover','total_funding','max_initial_margin','max_maintenance_margin'):values[item.name]=0.
        else:values[item.name]=0
    fake=RustFullAuditResult(**values)
    result=fake.to_backtest_result(datetime_index=pd.date_range('2026',periods=2,freq='1h',tz='UTC'),
        closes=np.ones((2,1)),symbols=['BTC'],initial_capital=100.,leverage=1.,include_audit_reports=include_audit,
        metadata={'order_ambiguity_history_v1':{'status':'AVAILABLE','records':()}})
    history=result.metadata['order_ambiguity_history_v1']
    assert history['status']==('UNAVAILABLE' if include_audit else 'OMITTED_BY_RETENTION')
    assert history['records']==() and history['identity_kind']=='unavailable'
