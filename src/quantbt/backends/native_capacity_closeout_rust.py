"""Exact negotiation for native continuing-liquidation authority."""
from ..core.native_capacity_closeout_witness import STEP_SCHEMA,OUTCOME_SCHEMA


def require_support(native):
    from ..core.native_closeout_facts import SYSTEM_ID_BASE
    expected = dict(schema='quantbt.native_event.capacity_closeout_descriptor.v2',
        contract='liquidation_closeout_v2', authority='FullSession',
        step_schema=STEP_SCHEMA, outcome_schema=OUTCOME_SCHEMA,
        system_order_id_base=SYSTEM_ID_BASE, max_system_orders=16384,
        shared_capacity_authority='NativeOwnedExecutionV1',
        insolvency_after_actual_flat=True, default_legacy_unchanged=True,
        fill_reason_code=13)
    descriptor = getattr(native, 'event_capacity_closeout_descriptor_v2', None)
    value = descriptor() if callable(descriptor) else None
    core = getattr(native, 'FullReactiveSessionCore', None)
    if (type(value) is not dict or set(value) != set(expected)
            or any(type(value[k]) is not type(v) or value[k] != v for k, v in expected.items())
            or not all(callable(getattr(core, name, None)) for name in (
                'set_capacity_closeout_v2', 'capacity_closeout_witness_v2', 'step_chronological_v1'))):
        error = NotImplementedError('continuing Rust liquidation requires its exact V2 native descriptor and methods')
        error.quantbt_preflight_refusal_v1 = dict(native_owner_started=False, contract='liquidation_closeout_v2')
        raise error
    from .native_event_chronology_orders import require_command_ingress_support
    require_command_ingress_support(native, required=True)


def register_system_orders(projection,step):
    """Project actual native accepted orders; never submits or prices a fill."""
    from ..core.native_closeout_facts import SYSTEM_ID_BASE
    from ..core.orders import OrderCommand
    from ..core.schema import OrderSide,OrderType,TimeInForce
    from .native_event_chronological_rust import _trace
    owner=projection.owner;w=step.closeout
    if w is None:return
    normalized=[]
    offset = owner.window.start if getattr(owner, '_bar_input_uses_native_window', False) else 0
    for bar,execution,point in w['orders']:
        oid,actor,symbol,side,quantity,price,ordinary,additional,turnover=execution
        public=projection.system_ids.get(oid)
        if public is None:
            public=f'quantbt-capacity-liquidation-{owner.liquidation_execution.identity[:16]}-{oid-SYSTEM_ID_BASE}'
            while public in owner._id_to_code or public in projection.system_ids.values():public+='-next'
            projection.system_ids[oid]=public
        actor=owner._owned_projection.name(actor)
        strategy=None if actor=='__account__' else actor
        if bar==step.bar_index:
            projection.creators[oid]=OrderCommand(timestamp=owner.idx[bar + offset],symbol=owner.symbols[symbol],
                side=OrderSide.BUY if side>0 else OrderSide.SELL,order_type=OrderType.MARKET,
                qty=quantity,tif=TimeInForce.IOC,reduce_only=True,order_id=public,strategy_id=strategy,
                metadata=dict(system_execution='liquidation_closeout_v2',liquidation_reason=w['reason'],
                    native_forced_order_id=oid,ordinary_execution_fee=ordinary,
                    additional_liquidation_fee=additional,fill_reason='liquidation'))
        normalized.append(dict(bar=bar,order_id=public,strategy_id=strategy,symbol=symbol,side=side,
            quantity=quantity,price=price,ordinary_fee=ordinary,additional_fee=additional,
            turnover=turnover,point=_trace(owner,bar + offset,point)))
    owner._capacity_closeout=dict(schema='quantbt.capacity-closeout-progress.v2',
        native_origin='COMMITTED_FULLSESSION_V2',triggered_bar=w['triggered_bar'],reason=w['reason'],
        trigger_point=_trace(owner,w['triggered_bar'] + offset,w['trigger_point']),
        trigger_positions=w['trigger_positions'],trigger_prices=w['trigger_prices'],
        trigger_equity=w['trigger_equity'],trigger_fill_count=w['trigger_fill_count'],
        complete=w['complete'],completed_bar=w['completed_bar'],last_attempt_bar=w['last_attempt_bar'],
        orders=normalized,insolvency_writeoff=w['insolvency_writeoff'],
        equity_after_final_fills=w['equity_after_final_fills'],
        current_equity=w['current_equity'],remaining_positions=w['remaining_positions'])
