"""Negotiation and detached projection for actual FullSession closeout facts."""
import json
from ..core.native_closeout_facts import STEP_SCHEMA,OUTCOME_SCHEMA,SYSTEM_ID_BASE

def require_support(native):
    expected=dict(schema='quantbt.native_event.forced_closeout_descriptor.v1',contract='liquidation_closeout_v1',
        authority='FullSession',step_schema=STEP_SCHEMA,outcome_schema=OUTCOME_SCHEMA,
        system_order_id_base=SYSTEM_ID_BASE,max_system_orders=16384,default_legacy_unchanged=True,fill_reason_code=13)
    descriptor=getattr(native,'event_forced_closeout_descriptor_v1',None)
    core=getattr(native,'FullReactiveSessionCore',None)
    value=descriptor() if callable(descriptor) else None
    if (type(value) is not dict or set(value)!=set(expected)
            or any(type(value[k]) is not type(v) or value[k]!=v for k,v in expected.items())
            or not all(callable(getattr(core,n,None))
            for n in ('set_forced_closeout_v1','forced_closeout_witness_v1','step_chronological_v1'))):
        error=NotImplementedError('actual Rust closeout requires its exact versioned native descriptor/methods; rebuild/install native')
        error.quantbt_preflight_refusal_v1=dict(native_owner_started=False,contract='liquidation_closeout_v1')
        raise error
    from .native_event_chronology_orders import require_command_ingress_support
    require_command_ingress_support(native,required=True)

def attach_outcomes(result,owner,payload,*,stream_identity=None):
    from ..core.native_closeout_facts import NativeCloseoutFactsV1
    from ..core.event_outcome_source import native_calendar_identity,event_calendar
    from ..core.bar_outcome_source import bind_bar_outcome_source
    from ..core.position_episodes import near
    facts=NativeCloseoutFactsV1.from_payload(payload,symbols=owner.symbols,multipliers=owner.contract_sizes)
    header=json.loads(facts.header_json)
    if (header['native_scope_identity']!=owner._executed_outcome_scope_identity
            or header['native_calendar_identity']!=native_calendar_identity(event_calendar(result))
            or header['closeout_fee_rate']!=owner.liquidation_execution.additional_fee_rate
            or bool(header['closeout'])!=bool(result.liquidated)):
        raise ValueError('native closeout outcome owner/calendar/policy binding mismatch')
    from ..core.native_closeout_facts import project_closeout_facts
    journal=project_closeout_facts(facts)
    near(header['initial_equity'],float(result.initial_capital),'native closeout opening equity')
    near(header['terminal_equity'],float(result.equity.iloc[-1]),'native closeout result terminal equity')
    result.metadata.update(liquidation_execution_v1=owner.liquidation_execution.to_metadata(),
        native_forced_closeout_facts_v1=facts)
    bind_bar_outcome_source(result,journal=journal,family='event',backend='rust',currency=owner._executed_outcome_currency,
        producer='native_fullsession_closeout_v1',observed_terminal_unrealized=header['terminal_unrealized'],
        policy=dict(native_scope_identity=header['native_scope_identity'],native_facts_identity=facts.identity,
            execution_policy=owner._executed_outcome_policy_identity,market=owner._executed_outcome_market_identity,
            chronology=owner.chronology.to_metadata(),quantity_steps=tuple(map(float,owner.constraints.qty_step)),
            liquidation_execution_v1=owner.liquidation_execution.to_metadata(),
            basis_arithmetic='stable_incremental_weighted_mean_v1',
            **({'stream_identity': stream_identity} if stream_identity is not None else {})))

def register_system_orders(projection,step):
    """Create read-only public identities from actual native accepted system orders."""
    if step.closeout is None:return
    from ..core.orders import OrderCommand
    from ..core.schema import OrderType,OrderSide,TimeInForce
    owner=projection.owner;w=step.closeout
    if w['bar']!=step.bar_index:return
    source_bar = w['bar'] + (owner.window.start if getattr(owner, '_bar_input_uses_native_window', False) else 0)
    for oid,actor,symbol,side,quantity,price,ordinary,additional,turnover in w['orders']:
        public=f'quantbt-liquidation-{owner.liquidation_execution.identity[:16]}-{w["bar"]}-{oid-SYSTEM_ID_BASE}'
        while public in owner._id_to_code or public in projection.system_ids.values():public+='-next'
        projection.system_ids[oid]=public
        actor=owner._owned_projection.name(actor)
        command=OrderCommand(timestamp=owner.idx[source_bar],symbol=owner.symbols[symbol],
            side=OrderSide.BUY if side>0 else OrderSide.SELL,order_type=OrderType.MARKET,
            qty=quantity,tif=TimeInForce.IOC,reduce_only=True,order_id=public,
            strategy_id=None if actor=='__account__' else actor,
            metadata=dict(system_execution='liquidation_closeout_v1',native_forced_order_id=oid,
                ordinary_execution_fee=ordinary,additional_liquidation_fee=additional,fill_reason='liquidation'))
        projection.creators[oid]=command
