"""Literal two-wallet native-shaped buffers; zero native sessions/imports."""
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_observations import FinancialObservationPlan
from tools.q121_runtime.stage2164_venue import make_venue_pilot, OPENING, ENTRY, MS
from tools.q121_runtime.stage2164_native_oracle import audit
from test_stage2164_venue import sources

Q=100_000_000


def witness():
    market,daily=sources();pilot=make_venue_pilot(market,daily)
    request=replace(pilot.request,as_of=ENTRY+3*MS,carry_bundle=CarryBundle(()),
        fx=tuple(replace(p,maximum_age_ns=10**18) for p in pilot.request.fx),
        observation_plan=FinancialObservationPlan(opening_at=OPENING,grid_times=(ENTRY+MS,),maximum_snapshots=100))
    initial={(a,c):list(v) for a,c,v in request.opening_balances}
    terminal={k:list(v) for k,v in initial.items()}
    terminal[0,0][0]-=3_001_200_000;terminal[0,1][0]+=1_000_000
    b={n:[] for n in ('clocks','identities','kinds','nav','valid','flow_counts','account_ids','account_nav','account_valid',
        'wallet_keys','wallet_counts','position_keys','position_lots','position_basis','position_value','position_valid',
        'price_keys','price_clocks','price_revisions','price_values')}
    for group in ('account','wallet','position','price'):b[group+'_offsets']=[0]
    for at,kind,identity,filled in ((OPENING,0,0,False),(ENTRY+MS,4,0,False),
                                    (ENTRY+2*MS,1,101,True),(ENTRY+3*MS,5,0,True)):
        wallets=terminal if filled else initial
        b['clocks'].append((at,)*4);b['identities'].append((identity,20,identity) if kind==1 else (0,0,0))
        for n,v in (('kinds',kind),('nav',19999.988 if filled else 20000.),('valid',True),('flow_counts',0)):b[n].append(v)
        for a in (0,1):
            b['account_ids'].append(a);b['account_nav'].append(9999.988 if a==0 and filled else 10000.);b['account_valid'].append(True)
        for key,v in wallets.items():b['wallet_keys'].append(key);b['wallet_counts'].append(v)
        for c,p in enumerate(request.fx):
            b['price_keys'].append((0,c));b['price_clocks'].append((p.economic_at,p.available_at,p.maximum_age_ns))
            b['price_revisions'].append(p.revision);b['price_values'].append(p.value)
        for group,name in (('account','account_ids'),('wallet','wallet_keys'),('position','position_lots'),('price','price_values')):
            b[group+'_offsets'].append(len(b[name]))
    widths=dict(clocks=4,identities=3,wallet_keys=2,wallet_counts=7,position_keys=2,price_keys=2,price_clocks=3)
    for name,values in b.items():
        dtype=bool if name in ('valid','account_valid','position_valid') else float if name in (
            'nav','account_nav','position_basis','position_value','price_values') else np.int64
        b[name]=np.asarray(values,dtype=dtype)
        if name in widths:b[name]=b[name].reshape(-1,widths[name])
    order=NS(reports_available=True,correction_count=0,original_fill_count=1,
        report_codes=np.array([[3,1]]),report_ids=np.array([[1,256,1,256,1,0]]),report_keys=np.array([[0,0]]),
        report_times=np.array([[ENTRY+2*MS]*3]),report_sides=np.array([1]),report_fill_delta_lots=np.array([100]),
        report_fill_price_ticks=np.array([300000]),report_fee_report_ids=np.array([1]),
        report_fee_currencies=np.array([0]),report_fee_counts=np.array([1200000]),
        report_ids_valid=np.ones((1,6),dtype=bool),report_keys_valid=np.ones((1,2),dtype=bool),
        report_codes_valid=np.ones((1,2),dtype=bool),report_sides_valid=np.ones(1,dtype=bool),report_fill_price_valid=np.ones(1,dtype=bool))
    posts=np.array([[1,101,ENTRY+2*MS,ENTRY+2*MS,0,c,0] for c in (0,1)],dtype=np.int64)
    values=np.array([[initial[0,c][0],terminal[0,c][0]] for c in (0,1)],dtype=np.int64)
    native=NS(order_execution=order,carry_trace=np.empty((0,9),dtype=np.int64),transfer_claims=np.empty(0,dtype=np.int64),
        capital_flows=np.empty(0,dtype=np.int64),carry_pending_events=0,carry_rejected=0,carry_shortfalls=0,
        posting_metadata=posts,posting_counts=values,balance_keys=np.array(list(terminal)),balance_counts=np.array(list(terminal.values())),
        position_keys=np.empty((0,2),dtype=np.int64),position_lots=np.empty(0,dtype=np.int64),position_basis=np.empty(0),
        position_realized_counts=np.empty(0,dtype=np.int64),nav=19999.988)
    return NS(native=native,observation_history=NS(buffers=b,header=dict(schema_version=1,complete=True,issues=((),)*4))),request


def test_literal_two_account_actual_buffers_reconcile_each_snapshot():
    result,request=witness();answer=audit(result,request,'cross_exchange')
    assert answer['observations_checked']==4 and answer['original_fills']==1
    assert answer['terminal_nav']==19999.988 and answer['fees_currency_counts']=={'USDT':1200000,'ETH':0}
    assert answer['terminal_wallet_counts']['0/ETH'][0]==101000000
    assert answer['terminal_wallet_counts']['1/ETH'][0]==Q
    assert answer['incremental_trading_pnl']==-.012


@pytest.mark.parametrize('field,index,delta',[('nav',2,1),('account_nav',5,1),('wallet_counts',(8,0),1),
    ('wallet_counts',(9,3),1),('price_values',5,1),('price_clocks',(5,0),1)])
def test_intermediate_wallet_debt_nav_and_common_fx_are_checked(field,index,delta):
    result,request=witness();result.observation_history.buffers[field][index]+=delta
    with pytest.raises((AssertionError,ValueError)):audit(result,request,'cross_exchange')


def test_posting_chain_cannot_replace_independent_economics():
    result,request=witness();result.native.posting_counts[0,0]-=1
    with pytest.raises(AssertionError,match='discontinuity'):audit(result,request,'cross_exchange')


def test_missing_horizon_or_account_is_not_a_pass():
    for field in ('horizon','account'):
        result,request=witness()
        if field=='horizon':result.observation_history.buffers['clocks'][-1,0]-=1
        else:result.observation_history.buffers['account_ids'][3]=0
        with pytest.raises((AssertionError,ValueError)):audit(result,request,'cross_exchange')
