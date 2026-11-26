"""Literal detached native records, descriptor refusals and corrupt lineage; no accounts."""
from copy import deepcopy
from dataclasses import replace
import json
from types import SimpleNamespace as NS
import numpy as np
import pytest

from quantbt.core.generated_owned_execution_contracts import OWNED_EXECUTION_FINGERPRINT
from quantbt.core.native_closeout_facts import (
    NativeCloseoutFactsV1, OUTCOME_SCHEMA, SYSTEM_ID_BASE, project_closeout_facts,
)
from quantbt.core.outcome_source import OutcomeInvalid


def packet(gap=False):
    price, fee, gross, raw, credit, residual = (40., 8., -600., -418., 418., 0.) if gap else (90., 18., -100., 72., 0., 72.)
    ints=[[0,1,0,0,0],[1,2,0,0,1]]
    values=[[0.,10.,10.,100.,0.,10.,0.,0.],[10.,0.,-10.,price,gross,fee,0.,0.]]
    if gap: ints.append([2,2,3,-1,-1]); values.append([0.,0.,0.,0.,0.,0.,0.,418.])
    w=dict(schema='quantbt.native_event.forced_closeout.v1',bar=2,additional_fee_rate=.01,
        equity_after_fills=raw,insolvency_writeoff=credit,residual_equity=residual,complete=True,
        orders=((SYSTEM_ID_BASE,0,0,-1,10.,price,fee/2,fee/2,price*10.),))
    h=dict(schema=OUTCOME_SCHEMA,capture_limit=100,bar_count=3,processed_bar=2,fill_count=2,
        event_count=len(ints),retained_rows=len(ints),dropped_rows=0,initial_equity=200.,terminal_equity=residual,
        total_realized=gross,total_fee=10.+fee,total_funding=0.,total_account_adjustment=credit,
        total_terminated_unrealized=0.,complete=True,invalid=False,non_fill_liquidation=False,
        terminal_positions=[0.],terminal_unrealized=[0.],native_scope_identity='a'*64,native_calendar_identity='b'*32,
        source_binding_version=2,execution_contract_id='event_lifecycle_v4_chronological',
        owned_execution_fingerprint=OWNED_EXECUTION_FINGERPRINT,quantity_steps=[0.],closeout_fee_rate=.01,closeout=w)
    return dict(header=h,integers=np.array(ints,dtype='<i8'),financial=np.array(values,dtype='<f8'))


def facts(p):
    return NativeCloseoutFactsV1.from_payload(p,symbols=('BTC',),multipliers=(1.,))


@pytest.mark.parametrize('gap',[False,True])
def test_actual_closeout_passive_rows_preserve_fill_pnl_and_separate_writeoff(gap):
    p=packet(gap); f=facts(p); journal=project_closeout_facts(f)
    assert journal.rows[1][-1]=='liquidation'
    assert sum(row[7]-row[8] for row in journal.rows)==(-618. if gap else -128.)
    assert sum(row[10] for row in journal.rows)==(418. if gap else 0.)
    detached=f.identity;p['financial'][1,3]=999.
    assert f.identity==detached and project_closeout_facts(f).rows==journal.rows
    assert replace(f)==f


@pytest.mark.parametrize('kind',['price','side','fee','turnover','owner','order-id','bar','credit-bar',
    'credit-before-fill','duplicate-credit','schema','boolean-count','scope','terminal','incomplete','unknown-kind'])
def test_native_closeout_refuses_corrupt_committed_facts(kind):
    p=packet(True);h=p['header'];w=h['closeout'];row=list(w['orders'][0])
    if kind=='price':row[5]=41.
    elif kind=='side':row[3]=1
    elif kind=='fee':row[6]=5.
    elif kind=='turnover':row[8]=401.
    elif kind=='owner':row[1]=-1
    elif kind=='order-id':row[0]+=1
    elif kind=='bar':w['bar']=1
    elif kind=='credit-bar':p['integers'][2,1]=1
    elif kind=='credit-before-fill':
        p['integers'][[1,2]]=p['integers'][[2,1]];p['integers'][:,0]=[0,1,2]
        p['financial'][[1,2]]=p['financial'][[2,1]]
    elif kind=='duplicate-credit':
        p['integers']=np.vstack([p['integers'],[3,2,3,-1,-1]])
        p['financial']=np.vstack([p['financial'],p['financial'][-1]])
        h['retained_rows']=h['event_count']=4
    elif kind=='schema':h['schema']='quantbt.native_event.executed_outcomes.v1'
    elif kind=='boolean-count':h['dropped_rows']=False
    elif kind=='scope':h['native_scope_identity']='a'*32
    elif kind=='terminal':h['terminal_equity']=1.
    elif kind=='incomplete':w['complete']=False
    elif kind=='unknown-kind':p['integers'][2,2]=2
    w['orders']=(tuple(row),)
    with pytest.raises((OutcomeInvalid,ValueError)):facts(p)


def test_old_native_extension_refuses_before_owner_creation():
    from quantbt.backends.native_forced_closeout import require_support
    with pytest.raises(NotImplementedError) as error:require_support(NS())
    assert error.value.quantbt_preflight_refusal_v1['native_owner_started'] is False


def test_exact_native_descriptor_is_required_without_creating_an_owner():
    from quantbt.backends.native_forced_closeout import require_support,STEP_SCHEMA
    d=dict(schema='quantbt.native_event.forced_closeout_descriptor.v1',contract='liquidation_closeout_v1',
        authority='FullSession',step_schema=STEP_SCHEMA,outcome_schema=OUTCOME_SCHEMA,
        system_order_id_base=SYSTEM_ID_BASE,max_system_orders=16384,default_legacy_unchanged=True,fill_reason_code=13)
    core=NS(**{n:lambda:None for n in ('set_forced_closeout_v1','forced_closeout_witness_v1','step_chronological_v1','command_ingress_witness_v1')})
    module=NS(event_forced_closeout_descriptor_v1=lambda:deepcopy(d),FullReactiveSessionCore=core,
        event_command_ingress_descriptor_v1=lambda:dict(schema='quantbt.native_event.command_ingress_descriptor.v1',
            witness_schema='quantbt.native_event.command_ingress.v1',authority='FullSession',legacy_wires_unchanged=True))
    require_support(module)
    d['fill_reason_code']=2
    with pytest.raises(NotImplementedError):require_support(module)


def bound_result(gap):
    """Literal committed public observations, not an account execution."""
    import pandas as pd
    from quantbt.core.orders import Fill
    from quantbt.core.schema import OrderSide
    from quantbt.core.event_outcome_source import native_calendar_identity
    from quantbt.core.bar_outcome_source import bind_bar_outcome_source
    from quantbt.core.liquidation_closeout import LiquidationCloseoutV1
    p=packet(gap);index=pd.date_range('2026-02-01',periods=3,freq='h',tz='UTC')
    p['header']['native_calendar_identity']=native_calendar_identity(tuple(map(int,index.as_unit('ns').asi8)))
    f=facts(p);h=p['header'];w=h['closeout'];price=w['orders'][0][5];fee=w['orders'][0][6]*2
    policy=LiquidationCloseoutV1(additional_fee_rate=.01).to_metadata()
    result=NS(symbols=['BTC'],initial_capital=200.,liquidated=True,liquidation_bar=2,
        equity=pd.Series([200.,190.,w['residual_equity']],index=index),
        fees=pd.Series([0.,10.,fee],index=index),funding=pd.Series([0.,0.,0.],index=index),
        positions=pd.DataFrame({'Position_BTC':[0.,10.,0.]},index=index),
        closes=pd.DataFrame({'Close_BTC':[100.,100.,price]},index=index),
        fills=[Fill(timestamp=index[1],symbol='BTC',side=OrderSide.BUY,qty=10.,price=100.,fee=10.),
               Fill(timestamp=index[2],symbol='BTC',side=OrderSide.SELL,qty=10.,price=price,fee=fee)],
        metadata=dict(backend='native_event',report_level='audit',native_event_backend_resolved='rust',native_account_currency='USD',
            execution_contract_id=h['execution_contract_id'],liquidation_execution_v1=policy,native_forced_closeout_facts_v1=f,
            native_event_outcome_scope_identity=h['native_scope_identity'],native_event_outcome_policy_identity='c'*64,
            native_event_outcome_market_identity='d'*64))
    bind_bar_outcome_source(result,journal=project_closeout_facts(f),family='event',backend='rust',currency='USD',
        producer='native_fullsession_closeout_v1',observed_terminal_unrealized=[0.],
        policy=dict(native_scope_identity=h['native_scope_identity'],native_facts_identity=f.identity,execution_policy='c'*64,
            market='d'*64,quantity_steps=(0.,),liquidation_execution_v1=policy))
    return result


@pytest.mark.parametrize('gap',[False,True])
def test_bound_rust_closeout_reducer_reaches_shared_independent_audit(monkeypatch,gap):
    from quantbt.core import accounting_contracts
    from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
    import pandas as pd
    calls=[]
    def audit(result,**kw):
        # This test isolates policy dispatch. The actual public account controls
        # independently run the real audit over every retained fill and cash path.
        assert type(result.metadata['native_forced_closeout_facts_v1']) is NativeCloseoutFactsV1
        calls.append(kw);return NS(invariants={'passed':True},
            liquidation_report=pd.DataFrame([{'insolvency_writeoff':418. if gap else 0.}]))
    monkeypatch.setattr(accounting_contracts,'build_native_accounting_audit',audit)
    group=completed_outcome_metrics(bound_result(gap));assert group['status']=='available',group
    metrics={v['metric_id'].split('.')[-1]:v['value'] for v in group['metrics']}
    assert metrics['closed_count']==1 and metrics['win_count']==0 and metrics['net_pnl']==(-618. if gap else -128.)
    assert len(calls)==1


@pytest.mark.parametrize('field',['native_event_outcome_scope_identity','native_event_outcome_policy_identity',
    'native_event_outcome_market_identity','native_event_backend_resolved'])
def test_bound_rust_closeout_refuses_borrowed_owner_authority(field):
    from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
    result=bound_result(False);result.metadata[field]='altered'
    assert completed_outcome_metrics(result)['status']=='invalid'


@pytest.mark.parametrize('backend',['python','rust'])
@pytest.mark.parametrize('mode',['orders','native_event_strategy','portfolio'])
def test_closeout_endpoint_preflight_uses_existing_execution_owners(monkeypatch,backend,mode):
    from quantbt import QuantBTEndpoint,LiquidationCloseoutV1
    from quantbt.core.schema import AccountConfig
    from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
    from quantbt.core.portfolio_conditional import PortfolioConditionalV1
    from quantbt.core.owned_protection import OwnedProtectionV2
    profile=ChronologicalOHLCV1((0,10,20),'OHLC')
    if mode=='portfolio' and backend=='rust':
        from quantbt.core import order_group_policy
        def qualified(p,b,r):assert p==profile and b=='rust' and r=='legacy_python_loop'
        # Pure routing test; actual descriptor preflight is checked separately
        # before the frozen real portfolio requests are admitted.
        monkeypatch.setattr(order_group_policy,'require_chronological_owner',qualified)
    kw=dict(mode=mode,backend='native_event',native_backend=backend,
        account=AccountConfig(1000.,liquidation_execution=LiquidationCloseoutV1()))
    if mode=='portfolio':kw['portfolio_execution']=PortfolioConditionalV1(profile,OwnedProtectionV2(.5,.2,adopt_inventory=True,allow_reversal=True))
    else:kw['execution_contract']=profile
    assert QuantBTEndpoint(**kw).config.mode==mode


@pytest.mark.parametrize('mode,backend',[('portfolio','native_event'),('dca_ladder','native_event'),
    ('orders','nautilus'),('bar','native_portfolio')])
def test_other_endpoint_models_cannot_borrow_closeout_authority(mode,backend):
    from quantbt.core.liquidation_closeout import LiquidationCloseoutV1,require_endpoint_closeout_support
    from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
    with pytest.raises(NotImplementedError):require_endpoint_closeout_support(LiquidationCloseoutV1(),mode=mode,
        backend=backend,native_backend='python',chronology=ChronologicalOHLCV1((0,10,20),'OHLC'))


def ingress_packet(complete):
    from quantbt.backends.native_event_chronology_wire import wire_binding
    from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
    profile=ChronologicalOHLCV1((0,10),'OHLC');contract,_,bundle=wire_binding(profile)
    step=NS(bar_index=1,base_values=lambda:dict(liquidated=not complete))
    return profile,step,dict(schema='quantbt.native_event.command_ingress.v1',bar_index=1,contract_id=contract,
        bundle_fingerprint=bundle,submitted_command_count=1,ingress_completed=complete)


@pytest.mark.parametrize('complete',[False,True])
def test_ingress_frontier_is_actual_completion_bound_to_current_input(complete):
    from quantbt.backends.native_event_chronology_orders import decode_command_ingress_v1
    profile,step,payload=ingress_packet(complete)
    assert decode_command_ingress_v1(payload,step=step,profile=profile,command_count=1) is complete


@pytest.mark.parametrize('kind',['bar','count','boolean','schema','bundle','missing','unliquidated'])
def test_ingress_frontier_rejects_borrowed_or_guessed_preemption(kind):
    from quantbt.backends.native_event_chronology_orders import decode_command_ingress_v1
    profile,step,p=ingress_packet(False)
    if kind=='bar':p['bar_index']=0
    elif kind=='count':p['submitted_command_count']=0
    elif kind=='boolean':p['ingress_completed']=0
    elif kind=='schema':p['schema']='old'
    elif kind=='bundle':p['bundle_fingerprint']='wrong'
    elif kind=='missing':del p['ingress_completed']
    elif kind=='unliquidated':step.base_values=lambda:dict(liquidated=False)
    with pytest.raises(ValueError):decode_command_ingress_v1(p,step=step,profile=profile,command_count=1)


def test_completed_ingress_cannot_drop_dispositions_and_preempted_cannot_invent_them():
    from quantbt.backends.native_event_chronology_orders import decode_chronological_order_views_v1,ORDER_VIEWS_SCHEMA
    profile,_,p=ingress_packet(False)
    views=dict(schema=ORDER_VIEWS_SCHEMA,bundle_fingerprint=p['bundle_fingerprint'],bar_index=1,
        active_orders=(),command_dispositions=())
    kw=dict(bar_index=1,n_symbols=1,legacy_event_count=1,command_count=1,profile=profile,unprocessed_due_liquidation=True)
    assert decode_chronological_order_views_v1(views,ingress_completed=False,**kw).command_dispositions==()
    with pytest.raises(ValueError):decode_chronological_order_views_v1(views,ingress_completed=True,**kw)
    views['command_dispositions']=((0,0,0,0,-1,True,0,0,0,1),)
    with pytest.raises(ValueError):decode_chronological_order_views_v1(views,ingress_completed=False,**kw)


def test_old_native_ingress_fails_before_any_account_and_v4_legacy_probe_is_optional():
    from quantbt.backends.native_event_chronology_orders import require_command_ingress_support
    assert require_command_ingress_support(NS(),required=False) is False
    with pytest.raises(NotImplementedError) as error:require_command_ingress_support(NS(),required=True)
    assert error.value.quantbt_preflight_refusal_v1['native_owner_started'] is False
