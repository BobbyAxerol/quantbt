"""Independent requested-lot boundaries; never construct financial accounts."""
from dataclasses import replace
from types import SimpleNamespace as NS
import math
import numpy as np
import pandas as pd
import pytest
from quantbt.core.quantity_request import quantize_requested_quantity_v2,REQUESTED_QUANTITY_RULE_V2
from quantbt.core.intrabar_kernel import _quantize_requested_quantity_numba,_quantize_signed_quantity_numba
from quantbt.core.constraints import quantize_signed_quantity
from quantbt.backends.portfolio_target import desired_units
from quantbt.core.orders import OrderCommand,OrderAction
from quantbt.core.schema import OrderSide,OrderType
from quantbt.core.owned_protection import OwnedProtectionV2,expand_owned_brackets
from quantbt.core.portfolio_conditional import PortfolioTargetV1
from quantbt.backends.native_event import NativeEventBackend
from quantbt.backends._native_event_rust import RustReactiveSessionAdapter
from quantbt.preparation.native_event import _apply_quantity_preflight


@pytest.mark.parametrize('scale',[1e-18,1.,1e18])
@pytest.mark.parametrize('sign',[-1.,1.])
def test_sub_lot_request_never_materializes_one_whole_lot_at_any_scale(scale,sign):
    request=.9999999999999*scale;step=scale
    assert step-request>8*math.ulp(step)
    assert quantize_requested_quantity_v2(sign*request,100.,qty_step=step)==0.
    assert _quantize_requested_quantity_numba(sign*request,100.,1.,step,0.,0.)==0.
    owner=NS(symbol_to_col={'A':0},_chronology_prices=[100.],contract_sizes=[1.],equity=1000.,constraints=NS(qty_step=[step]))
    assert desired_units(owner,NS(symbol='A',portfolio_target=PortfolioTargetV1(sign*request)))==0.


@pytest.mark.parametrize('amount,step,expected',[(.3,.1,3*.1),(.29999999999999,.1,.2),(3.9999999999999,1.,3.)])
@pytest.mark.parametrize('sign',[-1.,1.])
def test_representation_noise_and_materially_smaller_requested_lots_are_distinct(amount,step,expected,sign):
    assert quantize_requested_quantity_v2(sign*amount,100.,qty_step=step)==sign*expected
    assert _quantize_requested_quantity_numba(sign*amount,100.,1.,step,0.,0.)==sign*expected


@pytest.mark.parametrize('qty',[1e-300,1e-18,1e-12,.3])
@pytest.mark.parametrize('sign',[-1.,1.])
def test_zero_step_preserves_real_small_requested_quantity(qty,sign):
    assert quantize_requested_quantity_v2(sign*qty,100.)==sign*qty
    assert _quantize_requested_quantity_numba(sign*qty,100.,1.,0.,0.,0.)==sign*qty


@pytest.mark.parametrize('qty,step',[(1e300,1e-300),(2.**53,1.),(float('nan'),1.),(float('inf'),1.),(1.,-1.)])
def test_unknown_or_unrepresentable_lots_refuse_instead_of_silent_zero(qty,step):
    with pytest.raises(ValueError):quantize_requested_quantity_v2(qty,100.,qty_step=step)
    with pytest.raises(ValueError):_quantize_requested_quantity_numba(qty,100.,1.,step,0.,0.)


def command(**kwargs):
    fields=dict(timestamp=pd.Timestamp('2026-02-01 07:00',tz='UTC'),symbol='A',side=OrderSide.BUY,
        order_type=OrderType.MARKET,qty=.29999999999999,order_id='entry',strategy_id='alpha')
    fields.update(kwargs);return OrderCommand(**fields)


def preflight(commands,step,kind):
    idx=pd.date_range('2026-02-01 06:00',periods=2,freq='h',tz='UTC').as_unit('ns')
    table=NS(qty_step=np.array([step]),min_qty=np.array([step]),min_notional=np.array([0.]),contract_size=np.array([1.]))
    if kind=='prepared':
        return _apply_quantity_preflight(index=idx,commands=commands,closes=np.full((2,1),100.),symbols=('A',),table=table,defer_notional=True)
    return NativeEventBackend._apply_command_quantity_constraints(idx=idx,commands=commands,closes=np.full((2,1),100.),
        symbol_list=['A'],contract_sizes=np.array([1.]),constraints=NS(enabled=True,**table.__dict__),defer_notional=True)


@pytest.mark.parametrize('kind',['prepared','backend'])
def test_effective_quantity_is_persisted_and_original_request_retained(kind):
    source=command();effective,meta=preflight((source,),.1,kind)
    assert len(effective)==1 and effective[0].qty==.2 and source.qty==.29999999999999
    assert effective[0].metadata['requested_qty']==source.qty
    assert meta['changed_count']==1 and meta['requested_quantity_rule']==REQUESTED_QUANTITY_RULE_V2


@pytest.mark.parametrize('kind',['prepared','backend'])
def test_typed_target_placeholders_defer_to_real_owner_quantity_including_large_lots(kind):
    source=command(qty=1.,group_id='cycle',owned_protection=OwnedProtectionV2(.05,.05,True,True),
        portfolio_target=PortfolioTargetV1(20.))
    inputs=expand_owned_brackets((source,));actual,meta=preflight(inputs,10.,kind)
    assert tuple(actual)==inputs and len(actual)==3 and meta['dropped_count']==0
    assert actual[0].portfolio_target.value==20. and actual[0].qty==1.


@pytest.mark.parametrize('kind',['prepared','backend'])
def test_plain_metadata_cannot_claim_deferred_target_quantity_authority(kind):
    source=command(qty=.9999999999999,metadata={'portfolio_target_derived_placeholder':True})
    effective,meta=preflight((source,),1.,kind)
    assert effective==() and meta['dropped_count']==1


@pytest.mark.parametrize('kind',['python','rust'])
def test_strategy_context_sizing_observes_same_requested_notional_lot_bound(kind):
    constraints=NS(qty_step=np.array([1.]),min_qty=np.array([1.]),min_notional=np.array([0.]))
    if kind=='python':size=NativeEventBackend._reactive_size_helper(['A'],constraints,np.array([1.]),chronology=object())
    else:
        owner=NS(symbols=['A'],contract_sizes=np.array([1.]),constraints=constraints,chronology=object())
        size=lambda *a,**kw:RustReactiveSessionAdapter._size_order(owner,*a,**kw)
    assert size('A',99.99999999999,100.)==0.
    assert size('A',200.,100.)==2.


@pytest.mark.parametrize('action',[OrderAction.PLACE,OrderAction.AMEND])
def test_nautilus_preparation_refuses_sub_lot_request_before_native_account(action):
    from quantbt.adapters.nautilus.owned_candle import prepare_commands
    from quantbt.core.nautilus_candle import NautilusCandleExecutionV1
    from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
    c=command(qty=.9999999999999)
    if action is OrderAction.AMEND:
        c=OrderCommand(timestamp=c.timestamp,action=action,symbol='A',qty=c.qty,target_order_id='entry')
    idx=pd.date_range('2026-02-01 06:00',periods=2,freq='h',tz='UTC').as_unit('ns')
    profile=NautilusCandleExecutionV1(ChronologicalOHLCV1(tuple(map(int,(idx-pd.Timedelta(hours=1)).asi8)),'OHLC'))
    with pytest.raises(ValueError,match='lot constraints'):
        prepare_commands((c,),idx,['A'],{'A':NS(size_increment=1.,min_quantity=1.,max_quantity=1000.)},profile)


def descriptor():
    return dict(schema='quantbt.native_event.requested_quantity_descriptor.v2',authority='shared_native_numeric',
        rule=REQUESTED_QUANTITY_RULE_V2,max_quantized_count=9_007_199_254_740_991,legacy_default_unchanged=True,
        surfaces=('owned_targets','ordered_intrabar'))


@pytest.mark.parametrize('field,value',[('rule','absolute_epsilon'),('max_quantized_count',True),
    ('surfaces',['owned_targets','ordered_intrabar']),('legacy_default_unchanged',False)])
def test_native_rule_drift_refuses_before_target_owner(field,value):
    from quantbt.contracts.requested_quantity import require_support
    d=descriptor();d[field]=value
    with pytest.raises(NotImplementedError) as error:require_support(NS(event_requested_quantity_descriptor_v2=lambda:d))
    assert error.value.quantbt_preflight_refusal_v1['native_owner_started'] is False


def test_legacy_numeric_reproduction_remains_distinct():
    assert quantize_signed_quantity(.9999999999999,100.,qty_step=1.)==1.
    assert _quantize_signed_quantity_numba(.9999999999999,100.,1.,1.,0.,0.)==1.
    assert quantize_requested_quantity_v2(.9999999999999,100.,qty_step=1.)==0.


def test_missing_native_quantity_descriptor_refuses_before_account_construction():
    from quantbt.contracts.requested_quantity import require_support
    with pytest.raises(NotImplementedError) as error:require_support(NS())
    assert error.value.quantbt_preflight_refusal_v1['native_owner_started'] is False


@pytest.mark.parametrize('getter',[None,lambda:None,lambda:'legacy_absolute_epsilon'])
def test_stale_cached_native_intrabar_core_cannot_claim_current_quantity_rule(getter):
    from quantbt.contracts.requested_quantity import require_core_support
    with pytest.raises(ValueError,match='stale intrabar quantity rule'):
        require_core_support(NS(requested_quantity_rule_v2=getter))
