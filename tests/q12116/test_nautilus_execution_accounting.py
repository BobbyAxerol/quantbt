"""Literal per-execution reporting controls; no optional engine/account runs."""
import pandas as pd
import pytest
from quantbt.adapters.nautilus.reports import _reconstruct_equity_from_fills,_positions_from_fills

@pytest.mark.parametrize('quantities,expected',[
    ([1.,1.,2.],[1000.,999.9,1009.79,1029.55]),
    ([.5,.5,1.],[1000.,999.95,1004.895,1014.775]),
])
def test_intrabar_executions_and_repeated_partial_order_keep_actual_cash_nav(quantities,expected):
    idx=pd.date_range('2026-01-01',periods=4,freq='1h',tz='UTC')
    report=pd.DataFrame(dict(instrument_id=['A']*3,side=['BUY','BUY','SELL'],filled_qty=quantities,
        avg_px=[100.,110.,120.],commissions=[quantities[0]*.1,quantities[1]*.11,quantities[2]*.12],
        client_order_id=['entry','entry','exit'],ts_last=idx[:3]+pd.Timedelta('30min')))
    closes=pd.DataFrame({'Close_A':[100.,100.,110.,120.]},index=idx)
    equity=_reconstruct_equity_from_fills(report,closes,['A'],1000.)
    assert list(equity)==pytest.approx(expected)
    positions=_positions_from_fills(report,['A'],idx)
    assert positions.iloc[:,0].tolist()==[0.,quantities[0],sum(quantities[:2]),0.]

def fact(timestamp,quantity,price,fee,trade,**kwargs):
    from quantbt.adapters.nautilus.execution_facts import NautilusExecutionFactV1
    return NautilusExecutionFactV1(timestamp_ns=int(pd.Timestamp(timestamp).value),instrument_id='A',
        signed_quantity=quantity,price=price,commission=fee,commission_currency='USDT',
        client_order_id='same-order',trade_id=trade,liquidity='TAKER',**kwargs)

def test_actual_execution_tape_overrides_cumulative_order_totals():
    from quantbt.adapters.nautilus.execution_facts import NautilusExecutionFactsV1
    from quantbt.adapters.nautilus.reports import result_from_nautilus_reports
    from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
    idx=pd.date_range('2026-01-01',periods=4,freq='1h',tz='UTC')
    rows=tuple(fact(idx[i]+pd.Timedelta('30min'),q,p,fee,str(i))
        for i,q,p,fee in [(0,.5,100.,.05),(1,.5,110.,.055),(2,-1.,120.,.12)])
    tape=NautilusExecutionFactsV1(rows)
    aggregate=pd.DataFrame(dict(instrument_id=['A'],side=['BUY'],filled_qty=[999.],avg_px=[999.],ts_last=[idx[2]]))
    result=result_from_nautilus_reports(account_report=pd.DataFrame({'total':[1000.,1014.775]},index=idx[[0,-1]]),
        symbols=['A'],initial_capital=1000.,closes={'A':pd.Series([100.,100.,110.,120.],index=idx)},
        orders_report=aggregate,fills_report=aggregate,execution_facts=tape)
    assert list(result.equity)==pytest.approx([1000.,999.95,1004.895,1014.775])
    assert result.positions.iloc[:,0].tolist()==[0.,.5,1.,0.]
    assert [f.qty for f in result.fills]==[.5,.5,1.]
    assert result.fills[0].timestamp==idx[1]
    assert result.fills[0].metadata['actual_execution_timestamp_ns']==rows[0].timestamp_ns
    assert result.fees.tolist()==pytest.approx([0.,.05,.055,.12])
    assert result.metadata['fills_count']==3 and result.metadata['legacy_order_fills_report_rows']==1
    assert completed_outcome_metrics(result)['status']=='unavailable','an execution tape alone does not invent full scope/action authority'

def test_execution_recorder_keeps_partial_facts_and_rejects_duplicate_callback():
    from quantbt.adapters.nautilus.execution_facts import NautilusExecutionRecorder
    recorder=NautilusExecutionRecorder()
    a=fact('2026-01-01T00:30:00Z',.5,100.,.05,'a',strategy_id='alpha',group_id='g')
    b=fact('2026-01-01T01:30:00Z',.5,110.,.055,'b',strategy_id='alpha',group_id='g')
    recorder.append(a);recorder.append(b)
    with pytest.raises(ValueError,match='duplicate'):recorder.append(b)
    assert recorder.freeze().rows==(a,b)
    assert recorder.freeze().table()['filled_qty'].tolist()==[.5,.5]

def test_overflow_keeps_actual_overflow_fact_and_refuses_complete_projection():
    from quantbt.adapters.nautilus.execution_facts import NautilusExecutionRecorder
    recorder=NautilusExecutionRecorder(limit=1)
    a=fact('2026-01-01T00:30:00Z',.5,100.,.05,'a');b=fact('2026-01-01T01:30:00Z',.5,110.,.055,'b')
    recorder.append(a)
    with pytest.raises(ValueError,match='capacity'):recorder.append(b)
    tape=recorder.freeze();assert tape.rows==(a,) and tape.overflow==b
    with pytest.raises(ValueError,match='overflow'):tape.table()

def test_execution_outside_final_close_is_never_silently_lost():
    from quantbt.adapters.nautilus.execution_facts import NautilusExecutionFactsV1
    idx=pd.date_range('2026-01-01',periods=2,freq='1h',tz='UTC')
    tape=NautilusExecutionFactsV1((fact(idx[-1]+pd.Timedelta('1ns'),1.,100.,.1,'late'),))
    with pytest.raises(ValueError,match='after'):tape.fills(idx,['A'])
    with pytest.raises(ValueError,match='past'):
        _reconstruct_equity_from_fills(tape.table(),pd.DataFrame({'Close_A':[100.,100.]},index=idx),['A'],1000.)

def test_native_reports_are_attached_before_disposal_on_error():
    from types import SimpleNamespace as NS
    from quantbt.adapters.nautilus.execution_facts import NautilusExecutionRecorder,attach_error_prefix
    recorder=NautilusExecutionRecorder();recorder.append(fact('2026-01-01T00:30:00Z',1.,100.,.1,'a'))
    engine=NS(trader=NS(generate_account_report=lambda venue:('actual-account',venue),
        generate_orders_report=lambda:'actual-orders',generate_positions_report=lambda:'actual-position',
        generate_order_fills_report=lambda:'actual-fills'))
    error=RuntimeError('actual matcher interrupted');attach_error_prefix(error,engine,NS(execution_recorder=recorder),'venue')
    prefix=error.quantbt_nautilus_partial
    assert len(prefix['execution_facts'].rows)==1 and prefix['reports']['orders']=='actual-orders'
    assert prefix['source']=='actual_nautilus_owner_before_reset'
