"""Typed/lowering/quantity preservation controls, no financial accounts."""
from dataclasses import replace
import hashlib,json
import numpy as np
import pandas as pd
import pytest
from quantbt.core.orders import OrderCommand,OrderAction,OrderActivationPolicy
from quantbt.core.schema import OrderSide,OrderType
from quantbt.core.owned_protection import OwnedProtectionV2,expand_owned_brackets
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1,EVENT_LIFECYCLE_V4_CHRONOLOGICAL
from quantbt.core.generated_chronology_contracts import CHRONOLOGY_BUNDLE_FINGERPRINT


def entry(**kw):
    fields=dict(timestamp='2026-01-01T01:00:00Z',symbol='A',side=OrderSide.BUY,
        order_type=OrderType.MARKET,qty=1.8,order_id='base',strategy_id='a',group_id='cycle',
        owned_protection=OwnedProtectionV2(.03,.05));fields.update(kw)
    return OrderCommand(**fields)


def test_placeholder_lowering_is_complete_parent_guarded_and_idempotent():
    c=entry();rows=expand_owned_brackets((c,));assert len(rows)==3 and rows[0] is c
    assert [r.order_type for r in rows[1:]]==[OrderType.LIMIT,OrderType.STOP_MARKET]
    assert all(r.parent_order_id==c.order_id and r.strategy_id=='a' and r.reduce_only
        and r.close_group_on_flat_fill and r.activation_policy is OrderActivationPolicy.ON_PARENT_FIRST_FILL for r in rows[1:])
    assert all(a is b for a,b in zip(rows,expand_owned_brackets(rows)))


def test_both_placeholders_allow_later_explicit_policy_type_changes():
    rows=expand_owned_brackets((entry(owned_protection=OwnedProtectionV2(.03,None)),))
    assert len(rows)==3,'disabled SL must remain guarded for an explicit later policy amendment'


@pytest.mark.parametrize('kind',['entry','exit','exclusive'])
def test_quantity_rounding_never_erases_ownership_or_protection(kind):
    from quantbt.backends.native_event import NativeEventBackend
    from quantbt.core.constraints import QuantityConstraints
    from quantbt.core.fill_group_policy import ActualFillGroupV1
    c=entry()
    if kind=='exit':c=expand_owned_brackets((c,))[1]
    if kind=='exclusive':c=replace(c,owned_protection=None,actual_fill_group=ActualFillGroupV1(.03,.05))
    idx=pd.date_range('2026-01-01',periods=4,freq='1h',tz='UTC')
    out,counts=NativeEventBackend._apply_command_quantity_constraints(idx=idx,commands=(c,),
        closes=np.full((4,1),100.),symbol_list=['A'],contract_sizes=np.ones(1),
        constraints=QuantityConstraints(('A',),np.ones(1),np.zeros(1),np.zeros(1)),defer_notional=True)
    assert len(out)==1 and out[0].qty==1. and counts['changed_count']==1
    assert out[0].strategy_id==c.strategy_id
    assert out[0].owned_protection==c.owned_protection and out[0].actual_fill_group==c.actual_fill_group
    assert out[0].close_group_on_flat_fill==c.close_group_on_flat_fill
    assert out[0].parent_order_id==c.parent_order_id


@pytest.mark.parametrize('change',[dict(strategy_id=None),dict(group_id=None),dict(order_id=None),
    dict(owned_protection={}),dict(actual_fill_group=object())])
def test_invalid_owned_identity_or_policy_fails_before_account(change):
    with pytest.raises((ValueError,TypeError)):entry(**change)


@pytest.mark.parametrize('row',[(True,),(-1.,),(float('inf'),),(float('nan'),)])
def test_capacity_rejects_nonphysical_rows(row):
    with pytest.raises(ValueError):CandleFillCapacityV1((row,))


def test_capacity_is_immutable_finite_aligned_and_fingerprint_bound():
    idx=pd.date_range('2026-01-01',periods=4,freq='1h',tz='UTC').as_unit('ns')
    opening=tuple(int(t)-3600_000_000_000 for t in idx.asi8)
    default=ChronologicalOHLCV1(opening,'OHLC')
    old_body=dict(contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL,bundle=CHRONOLOGY_BUNDLE_FINGERPRINT,
        path='OHLC',opening_ns=list(opening),risk_source='last',funding_settlement='close')
    expected=hashlib.sha256(json.dumps(old_body,sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()
    assert default.fingerprint==expected and 'fill_capacity' not in default.to_metadata()
    capacity=CandleFillCapacityV1(((0.,),(1.,),(2.,),(1.,)))
    configured=replace(default,fill_capacity=capacity)
    assert configured.fingerprint!=default.fingerprint
    assert configured.to_metadata()['capacity_model']=='predeclared-candle-capacity-v1'
    with pytest.raises(ValueError):capacity.validate_shape(5,1)
    with pytest.raises(ValueError):capacity.validate_shape(4,2)


def test_historical_four_slot_chronology_pickle_state_retains_default_capacity():
    p=object.__new__(ChronologicalOHLCV1)
    p.__setstate__([(0,1),'OHLC','last','close'])
    assert p.fill_capacity is None
    assert p.to_metadata()['capacity_model']=='full_eligible_quantity_no_book'
