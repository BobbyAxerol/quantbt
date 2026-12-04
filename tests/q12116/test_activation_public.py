"""Four fixed continuous-account controls for typed callback activation."""
from functools import partial
import json

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.wfo_execution import WfoExecutionWindow,execute_window,stitch_execution_windows
from tests.q12116.activation_handoff_fixtures import FIXTURE,ParameterActor,activation_window

CASES=('base','pending-mutation','delayed-ready','unbound-default')

def plan(name,*,handoffs_override=None):
    kwargs={} if name!='pending-mutation' else {'pending_qty':7}
    if name=='delayed-ready':kwargs=dict(ready='2026-01-02T03:30:00Z',effective='2026-01-02T04:00:00Z')
    if name!='unbound-default':
        window,tape,created=activation_window(**kwargs,handoffs_override=handoffs_override)
    else:
        tape,created=[],[]
        index=pd.DatetimeIndex(json.loads(FIXTURE.read_text())['bar_close_times'])
        window=WfoExecutionWindow('event_driven',index,strategy_factory=lambda:None)
    if name=='unbound-default':
        parts=[]
        for calendar,params in ((window.index[:2],{'qty':1}),(window.index[2:],{'qty':3})):
            parts.append(WfoExecutionWindow('event_driven',calendar,strategy_factory=partial(ParameterActor,params,tape)))
        window=stitch_execution_windows(parts,window.index)
    data=pd.DataFrame(dict(open=[100.,105.,110.,115.,120.],high=[101.,106.,111.,116.,121.],
        low=[99.,104.,109.,114.,119.],close=[100.,105.,110.,115.,120.],volume=[100.]*5),index=window.index)
    endpoint_kwargs=dict(initial_capital=1000.,leverage=1.,fee_rate=.0004,use_funding=False,
        native_backend='rust',execution_contract='event_lifecycle_v2_next_bar_close',report_level='audit',
        reactive_runtime='legacy_python_loop',reactive_kernel_mode='single_pass')
    return dict(name=name,window=window,tape=tape,created=created,data=data,endpoint_kwargs=endpoint_kwargs)

def execute(row):
    endpoint=QuantBTEndpoint.native_event_strategy(**row['endpoint_kwargs'])
    return execute_window(endpoint.config,row['data'],row['window'],symbols=('X',))

@pytest.mark.parametrize('name',CASES)
def test_public_continuous_account_waits_for_typed_activation(name):
    row=plan(name);result=execute(row)
    expected_qty=7 if name=='pending-mutation' else 3
    delayed=name=='delayed-ready'
    assert [r['params']['qty'] for r in row['tape']]==([1,1,1,1,3] if delayed else [1,1,expected_qty,expected_qty,expected_qty])
    assert result.positions.iloc[:,0].tolist()==([0.,1.,1.,1.,1.] if delayed else [0.,1.,1.,1.+expected_qty,1.+expected_qty])
    assert len(result.fills)==(1 if delayed else 2)
    first=result.fills[0]
    assert first.timestamp==row['window'].index[1] and first.price==105. and first.qty==1.
    assert first.fee==pytest.approx(.042)
    if not delayed:
        second=result.fills[1]
        assert second.timestamp==row['window'].index[3] and second.price==115. and second.qty==expected_qty
        assert second.fee==pytest.approx(115.*expected_qty*.0004)
    final=1000.+15.-.042 if delayed else 1000.+15.+5.*expected_qty-(105.+115.*expected_qty)*.0004
    assert result.equity.iloc[-1]==pytest.approx(final)
    metadata=result.metadata['wfo_execution_window']
    assert metadata['final_stitch']=='one_original_continuous_account'
    if name=='unbound-default':assert 'callback_activation' not in metadata
    else:
        events=metadata['callback_activation']['events']
        assert len(events)==2
        assert events[0]['activated_at']==row['window'].index[0].isoformat()
        assert events[1]['activated_at']==row['window'].index[4 if delayed else 2].isoformat()
        assert row['tape'][2]['positions']['X']==1.
