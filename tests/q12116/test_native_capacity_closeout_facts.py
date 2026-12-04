"""Authored literal native V2 observations, without executing financial accounts."""
from copy import deepcopy
from dataclasses import replace
import pickle
import numpy as np
import pytest
from quantbt.core.native_capacity_closeout_facts import NativeCapacityCloseoutFactsV2,project_capacity_closeout_facts
from quantbt.core.native_capacity_closeout_witness import OUTCOME_SCHEMA
from quantbt.core.native_closeout_facts import SYSTEM_ID_BASE
from quantbt.core.outcome_source import OutcomeInvalid,OutcomeUnavailable
from .test_native_forced_closeout_facts import packet as old_packet

def packet(pending=False):
 p=old_packet();h=p['header'];h.pop('closeout_fee_rate');h.pop('closeout')
 orders=[(2,(SYSTEM_ID_BASE,0,0,-1,1.,85.,0.,.85,85.),(0,-1,0.,20,30)),
         (3,(SYSTEM_ID_BASE+1,0,0,-1,1.,75.,0.,.75,75.),(0,-1,0.,30,40))]
 w=dict(schema='quantbt.native_event.capacity_closeout.v2',additional_fee_rate=.01,
  triggered_bar=1,reason=1,trigger_point=(1,1,5/18,10,20),trigger_positions=[2.],trigger_prices=[850/9],
  trigger_equity=170/9,trigger_fill_count=1,last_attempt_bar=2 if pending else 3,
  completed_bar=None if pending else 3,complete=not pending,equity_after_final_fills=None if pending else -12.35,
  insolvency_writeoff=0. if pending else 12.35,orders=orders[:1] if pending else orders,
  current_equity=-11.6 if pending else 0.,remaining_positions=[1.] if pending else [0.])
 ints=[[0,1,0,0,0],[1,2,0,0,1],[2,2,1,0,-1],[3,3,0,0,2],[4,3,3,-1,-1]]
 values=[[0.,2.,2.,100.,0.,0.,0.,0.],[2.,1.,-1.,85.,-15.,.85,0.,0.],
         [1.,1.,0.,0.,0.,0.,.75,0.],[1.,0.,-1.,75.,-25.,.75,0.,0.],[0.,0.,0.,0.,0.,0.,0.,12.35]]
 if pending:ints=ints[:3];values=values[:3]
 h.update(schema=OUTCOME_SCHEMA,bar_count=3 if pending else 4,processed_bar=2 if pending else 3,
  initial_equity=30.,terminal_equity=w['current_equity'],terminal_positions=w['remaining_positions'],
  terminal_unrealized=[-25.] if pending else [0.],total_realized=-15. if pending else -40.,
  total_fee=.85 if pending else 1.6,total_funding=.75,total_account_adjustment=w['insolvency_writeoff'],
  fill_count=2 if pending else 3,event_count=len(ints),retained_rows=len(ints),quantity_steps=[1.],
  capacity_closeout_fee_rate=.01,capacity_closeout=w)
 p.update(integers=np.array(ints,dtype='<i8'),financial=np.array(values,dtype='<f8'));return p

def facts(p):
 bars=p['header']['bar_count']
 return NativeCapacityCloseoutFactsV2.from_payload(p,symbols=('A',),multipliers=(1.,),
  opening_ns=tuple(i*10 for i in range(bars)),calendar_ns=tuple((i+1)*10 for i in range(bars)))

@pytest.mark.parametrize('pending',[False,True])
def test_actual_partial_rows_keep_funding_and_flat_only_writeoff_separate(pending):
 p=packet(pending);f=facts(p);j=project_capacity_closeout_facts(f)
 assert j.positions==([1.] if pending else [0.])
 assert sum(row[7]-row[8]-row[9] for row in j.rows)==pytest.approx(-16.6 if pending else -42.35)
 assert sum(row[10] for row in j.rows)==(0. if pending else 12.35)
 saved=j.rows;p['financial'][0,3]=999.
 assert project_capacity_closeout_facts(f).rows==saved
 assert replace(f)==f and pickle.loads(pickle.dumps(f))==f

@pytest.mark.parametrize('kind',[
 'price','quantity','fee','side','order-id','future-order-bar','wrong-clock','wrong-phase','boolean-trigger',
 'premature-credit','duplicate-credit','credit-before-exit','funding','credit-value','terminal-cash',
 'terminal-units','scope','calendar-shape','schema','unknown-kind','lost-row','forged-trigger-count',
 'trigger-units','final-attempt','future-order-attempt',
])
def test_unknown_or_corrupt_native_capacity_facts_cannot_certify_a_closed_result(kind):
 p=packet();h=p['header'];w=h['capacity_closeout'];at,row,point=w['orders'][0];row=list(row)
 if kind=='price':row[5]=86.
 elif kind=='quantity':row[4]=2.
 elif kind=='fee':row[6]=1.
 elif kind=='side':row[3]=1
 elif kind=='order-id':row[0]+=1
 elif kind=='future-order-bar':at=4
 elif kind=='wrong-clock':point=(*point[:3],21,30)
 elif kind=='wrong-phase':point=(True,*point[1:])
 elif kind=='boolean-trigger':w['trigger_fill_count']=True
 elif kind=='premature-credit':p=packet(True);h=p['header'];h['capacity_closeout']['insolvency_writeoff']=1.
 elif kind=='duplicate-credit':
  p['integers']=np.vstack((p['integers'],[5,3,3,-1,-1]));p['financial']=np.vstack((p['financial'],p['financial'][-1]));h['event_count']=h['retained_rows']=6
 elif kind=='credit-before-exit':
  p['integers'][[3,4]]=p['integers'][[4,3]];p['integers'][:,0]=np.arange(5);p['financial'][[3,4]]=p['financial'][[4,3]]
 elif kind=='funding':p['financial'][2,6]=100.
 elif kind=='credit-value':p['financial'][4,7]=100.
 elif kind=='terminal-cash':h['terminal_equity']=1.
 elif kind=='terminal-units':h['terminal_positions']=[1.]
 elif kind=='scope':h['native_scope_identity']='a'*32
 elif kind=='calendar-shape':h['bar_count']=5
 elif kind=='schema':h['schema']='quantbt.native_event.executed_closeout_outcomes.v1'
 elif kind=='unknown-kind':p['integers'][4,2]=2
 elif kind=='lost-row':h['dropped_rows']=1
 elif kind=='forged-trigger-count':w['trigger_fill_count']=0
 elif kind=='trigger-units':w['trigger_positions']=[3.]
 elif kind=='final-attempt':w['last_attempt_bar']=2
 elif kind=='future-order-attempt':
  p=packet(True);h=p['header'];w=h['capacity_closeout'];w['last_attempt_bar']=1
 w['orders'][0]=(at,tuple(row),point)
 with pytest.raises((OutcomeInvalid,OutcomeUnavailable,ValueError,IndexError)):facts(p)

@pytest.mark.parametrize('complete',[False,True])
def test_capacity_accounting_audit_reconciles_actual_fills_and_pending_debt(complete):
 from quantbt.core.accounting_contracts import build_native_accounting_audit
 result=literal_result(complete);audit=build_native_accounting_audit(result)
 assert audit.invariants['passed']
 assert audit.ledger['insolvency_writeoff'].sum()==pytest.approx(12.35 if complete else 0.)
 assert audit.ledger['equity_expected'].iloc[-1]==pytest.approx(0. if complete else -11.6)
 assert audit.liquidation_report.iloc[0]['status']==('COMPLETE_ACTUAL_FLAT_INVENTORY' if complete else 'PENDING_ACTUAL_REDUCTIONS')

def literal_result(complete=True):
 import pandas as pd
 from quantbt import LiquidationCloseoutV2
 from quantbt.core.orders import Fill
 from quantbt.core.results import BacktestResultV2
 from quantbt.core.schema import OrderSide
 n=4 if complete else 3;idx=pd.to_datetime([10,20,30,40][:n],utc=True);policy=LiquidationCloseoutV2(additional_fee_rate=.01).to_metadata()
 fills=[Fill(timestamp=idx[1],symbol='A',side=OrderSide.BUY,qty=2.,price=100.,fee=0.,order_id='entry')]
 records=[]
 for bar,price,fee,oid in [(2,85.,.85,'f1'),(3,75.,.75,'f2')][:2 if complete else 1]:
  fills.append(Fill(timestamp=idx[bar],symbol='A',side=OrderSide.SELL,qty=1.,price=price,fee=fee,order_id=oid,
   metadata=dict(system_execution='liquidation_closeout_v2',ordinary_execution_fee=0.,additional_liquidation_fee=fee)))
  records.append(dict(bar=bar,order_id=oid,strategy_id=None,symbol=0,side=-1,quantity=1.,price=price,
   ordinary_fee=0.,additional_fee=fee,turnover=price))
 equity=pd.Series([30.,-10.,-11.6,0.][:n],index=idx)
 state=dict(schema='quantbt.capacity-closeout-progress.v2',execution_policy=policy,triggered_bar=1,reason=1,
  trigger_fill_count=1,complete=complete,completed_bar=3 if complete else None,
  orders=records,insolvency_writeoff=12.35 if complete else 0.,remaining_positions=[0.] if complete else [1.],
  current_equity=0. if complete else -11.6,equity_after_final_fills=-12.35 if complete else None)
 return BacktestResultV2(equity=equity,returns=equity.pct_change().fillna(0),symbols=['A'],initial_capital=30.,
  liquidated=complete,liquidation_bar=3 if complete else -1,fills=tuple(fills),
  positions=pd.DataFrame({'Position_A':[0.,2.,1.,0.][:n]},index=idx),
  closes=pd.DataFrame({'Close_A':[100.,80.,75.,75.][:n]},index=idx),
  fees=pd.Series([0.,0.,.85,.75][:n],index=idx),funding=pd.Series([0.,0.,.75,0.][:n],index=idx),
  metadata=dict(liquidation_execution_v1=policy,capacity_liquidation_v2=state,
   candle_fill_capacity_v1=dict(profile=dict(quantities=((0.,),(2.,),(1.,),(1.,))[:n]),consumed_total_per_symbol=(4. if complete else 3.,))))

@pytest.mark.parametrize('complete',[False,True])
def test_pending_progress_is_never_rendered_as_a_financial_liquidation_allocation(complete):
 from quantbt.core.accounting_contracts import build_native_accounting_audit
 from quantbt.core.execution_trace import build_canonical_execution_trace
 result=literal_result(complete);result.metadata.update(build_native_accounting_audit(result).to_metadata())
 trace=build_canonical_execution_trace(result).trace
 assert 'LIQUIDATION_ALLOCATION' not in trace['event_kind'].tolist()
 settlement=trace[trace['event_kind']=='LIQUIDATION_SETTLEMENT']
 assert len(settlement)==int(complete)
 if complete:
  assert settlement.iloc[0]['equity_before']==pytest.approx(-12.35)
  assert settlement.iloc[0]['equity_after']==0.

@pytest.mark.parametrize('complete',[False,True])
def test_original_native_facts_bind_closed_trades_without_equity_or_writeoff_winrate(complete):
 from types import SimpleNamespace as NS
 from quantbt import LiquidationCloseoutV2
 from quantbt.core.candle_capacity import CandleFillCapacityV1
 from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
 from quantbt.core.event_outcome_source import event_calendar,native_calendar_identity
 from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
 from quantbt.backends.native_capacity_closeout_reporting import attach_outcomes
 result=literal_result(complete);p=packet(not complete);cal=event_calendar(result);n=len(cal)
 p['header']['native_calendar_identity']=native_calendar_identity(cal)
 result.metadata.update(backend='native_event',report_level='audit',native_event_backend_resolved='rust',
  native_account_currency='USD',execution_contract_id=p['header']['execution_contract_id'],
  native_event_outcome_scope_identity='a'*64,native_event_outcome_policy_identity='c'*64,
  native_event_outcome_market_identity='d'*64)
 owner=NS(symbols=('A',),contract_sizes=np.array([1.]),constraints=NS(qty_step=np.array([1.])),
  chronology=ChronologicalOHLCV1(tuple(i*10 for i in range(n)),'OHLC',
   fill_capacity=CandleFillCapacityV1(((0.,),(2.,),(1.,),(1.,))[:n])),
  liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=.01),
  _executed_outcome_scope_identity='a'*64,_executed_outcome_currency='USD',
  _executed_outcome_policy_identity='c'*64,_executed_outcome_market_identity='d'*64)
 attach_outcomes(result,owner,p)
 group=completed_outcome_metrics(result);assert group['status']=='available',group
 values={row['metric_id'].split('.')[-1]:row['value'] for row in group['metrics']}
 assert values['closed_count']==int(complete) and values['win_count']==0
 assert values['net_pnl']==pytest.approx(-42.35 if complete else 0.)
 if not complete:assert values['win_rate'] is None
