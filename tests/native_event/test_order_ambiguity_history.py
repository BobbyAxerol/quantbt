"""Actual primary Python static/reactive ambiguity history and unchanged finance."""
import copy
import pickle

import pandas as pd
import pytest

from quantbt.backends.native_event import NativeEventBackend,NativeEventConfig
from quantbt.core.event_contracts import EVENT_LIFECYCLE_V3_NEXT_OPEN
from quantbt.core.orders import OrderAction,OrderActivationPolicy,OrderCommand
from quantbt.core.schema import AccountConfig,ExecutionConfig,OrderSide,OrderType,TimeInForce


class Schedule:
    def __init__(self,schedule):self.schedule=schedule
    def initialize(self,context):return ()
    def on_bar_close(self,context):return self.schedule.get(context.bar_index+1,())
    def finalize(self,context):return ()


def inputs(case,side=1):
    index=pd.date_range('2026-01-01',periods=5,freq='1h',tz='UTC')
    opens=[100.,100.,102.,102.,102.];highs=[100.,110.,104.,104.,104.]
    lows=[100.,95.,101.,101.,101.];closes=[100.,105.,102.,102.,102.]
    if side<0:opens,highs,lows,closes=([200-p for p in opens],[200-p for p in lows],
        [200-p for p in highs],[200-p for p in closes])
    frame=pd.DataFrame(dict(open=opens,high=highs,low=lows,close=closes,volume=1000.),index=index)
    stop=120. if case=='untouched' else 105.;limit=118. if case=='untouched' else 103.
    if side<0:stop,limit=200-stop,200-limit
    kwargs={}
    if case=='expire':kwargs.update(tif=TimeInForce.GTD,expires_at=index[2])
    if case=='waiting':kwargs.update(parent_order_id='unfilled-parent',activation_policy=OrderActivationPolicy.ON_PARENT_FIRST_FILL)
    entry=OrderCommand(timestamp=index[1],symbol='BTC',side=OrderSide.BUY if side>0 else OrderSide.SELL,
        order_type=OrderType.STOP_LIMIT,qty=1.,price=limit,trigger_price=stop,order_id='entry',**kwargs)
    schedule={1:(entry,)}
    if case=='waiting':
        parent=OrderCommand(timestamp=index[1],symbol='BTC',side=OrderSide.BUY,order_type=OrderType.LIMIT,
            qty=1.,price=1.,order_id='unfilled-parent')
        schedule={1:(parent,entry)}
    if case=='cancel':schedule[2]=(OrderCommand(timestamp=index[2],action=OrderAction.CANCEL,
        order_id='cancel',target_order_id='entry'),)
    return frame,schedule


def run(case,mode,side=1,level='audit'):
    frame,schedule=inputs(case,side)
    backend=NativeEventBackend(NativeEventConfig(account=AccountConfig(initial_capital=20000.,leverage=3.),
        execution=ExecutionConfig(slippage_bps=0.),fee_rate=.0004,use_funding=False,native_backend='python',
        reactive_kernel_mode='single_pass',audit_mode='native_trace',execution_contract=EVENT_LIFECYCLE_V3_NEXT_OPEN))
    kwargs=dict(datetime_index=frame.index,symbols=['BTC'],report_level=level,
        **{name+'s':{'BTC':frame[name]} for name in ('open','high','low','close')})
    if mode=='static':return backend.run_order_commands(commands=tuple(c for row in schedule.values() for c in row),**kwargs)
    return backend.run_strategy(strategy=Schedule(schedule),**kwargs)


@pytest.mark.parametrize('side',[1,-1],ids=['long','short'])
@pytest.mark.parametrize('mode',['static','reactive'])
@pytest.mark.parametrize('case',['fill','cancel','expire','untouched','waiting'])
def test_first_ambiguity_survives_fill_cancel_expiry_and_unobserved_state(case,mode,side):
    result=run(case,mode,side)
    history=result.metadata['order_ambiguity_history_v1']
    assert history['schema']=='quantbt.order_ambiguity_history.v1' and history['status']=='AVAILABLE'
    records=[r for r in history['records'] if r['order_id']=='entry']
    assert len(records)==1
    record=records[0]
    assert history['start_bar']==0 and history['end_bar']==5 and not history['fill_ambiguity_replaced']
    if case=='waiting':
        assert not record['evaluated'] and record['first_bar'] is None and record['first_code'] is None
        assert record['observation_status']=='NOT_OBSERVED'
    elif case=='untouched':
        assert record['evaluated'] and record['first_bar'] is None and record['first_code']==0
        assert record['observation_status']=='OBSERVED_NO_AMBIGUITY'
    else:
        assert record['evaluated'] and record['first_bar']==1 and record['first_code']==2
        assert record['observation_status']=='FIRST_AMBIGUITY_RETAINED'
    price=102. if side>0 else 98.
    if case=='fill':
        assert [f.price for f in result.fills]==[price]
        assert [f.qty for f in result.fills]==[1.]
        assert result.fees.sum()==pytest.approx(price*.0004,abs=1e-12)
        assert result.equity.iloc[-1]==pytest.approx(20000-price*.0004,abs=1e-9)
        assert result.positions.iloc[-1,0]==side
        if mode=='static':
            row=result.metadata['fill_policy_diagnostics'].query('command_index == 0').iloc[0]
            assert row['fill_ambiguity_code']==0
    else:
        assert not result.fills and result.fees.sum()==0 and result.equity.iloc[-1]==20000
        assert result.positions.iloc[-1,0]==0
    assert not result.liquidated
    if mode=='reactive':assert result.metadata['reactive_static_replay_count']==0


def test_history_is_detached_between_runs_and_metadata_copies():
    first=run('fill','reactive');saved=copy.deepcopy(first.metadata['order_ambiguity_history_v1'])
    second=run('untouched','reactive')
    assert first.metadata['order_ambiguity_history_v1']==saved
    assert saved['records'][0]['first_code']==2
    assert second.metadata['order_ambiguity_history_v1']['records'][0]['first_code']==0
    restored=pickle.loads(pickle.dumps(saved))
    restored['records'][0]['first_code']=1
    assert first.metadata['order_ambiguity_history_v1']==saved


@pytest.mark.parametrize('mode',['static','reactive'])
def test_compact_retention_does_not_change_fills_or_history(mode):
    result=run('fill',mode,level='standard')
    assert result.equity.iloc[-1]==pytest.approx(19999.9592,abs=1e-9)
    assert result.metadata['order_ambiguity_history_v1']['records'][0]['first_code']==2
