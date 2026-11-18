"""A complete event ledger, not slot position, determines same-bar fill order."""
from __future__ import annotations

import numpy as np
import pytest

from quantbt.backends.native_event_fill_order import fill_order_from_events


def fixture():
    return dict(fill_bar=np.array([2,1,1,-1]),fill_qty=np.array([1.,1.,1.,0.]),
        event_bar=np.array([1,1,1,1,1,2]),event_command=np.array([0,1,2,1,2,0]),
        event_type=np.array([0,0,0,4,4,4]),event_count=6,fill_event_code=4)


def test_full_fill_order_is_authoritative_and_immutable():
    data=fixture();before={key:value.copy() for key,value in data.items() if isinstance(value,np.ndarray)}
    order=fill_order_from_events(**data)
    assert order.tolist()==[1,2,0] and not order.flags.writeable
    for key,value in before.items():np.testing.assert_array_equal(data[key],value)
    with pytest.raises(ValueError):order[0]=0


@pytest.mark.parametrize('change,exception,reason',[
    ({'event_count':5},ValueError,'cover every'),
    ({'event_count':7},ValueError,'coverage'),
    ({'event_count':True},TypeError,'not bool'),
    ({'event_count':5.5},TypeError,'integer'),
    ({'event_command':np.array([0,1,2,1,2,1])},ValueError,'exactly once'),
    ({'event_command':np.array([0,1,2,1,2,4])},ValueError,'outside'),
    ({'event_command':np.array([0,1,2,1,2,-1])},ValueError,'outside'),
    ({'event_command':np.array([0.,1.,2.,1.,2.,0.])},TypeError,'integer arrays'),
    ({'event_bar':np.array([1,1,1,1,2,2])},ValueError,'chronology'),
    ({'fill_qty':np.array([1.,1.,1.,1.])},ValueError,'contradict'),
    ({'fill_qty':np.array([np.nan,1.,1.,0.])},ValueError,'contradict'),
    ({'fill_qty':np.array([-1.,1.,1.,0.])},ValueError,'contradict'),
    ({'fill_qty':np.array([1.,1.])},ValueError,'shapes'),
    ({'event_type':np.zeros((2,3),dtype=int)},ValueError,'shapes'),
])
def test_incomplete_or_inconsistent_fill_history_cannot_guess_order(change,exception,reason):
    data=fixture();data.update(change)
    with pytest.raises(exception,match=reason):fill_order_from_events(**data)


def test_empty_complete_fill_history_is_distinct_from_missing_events():
    data=fixture();data['fill_bar'][:]=-1;data['fill_qty'][:]=0.;data['event_type'][:]=0
    assert fill_order_from_events(**data).tolist()==[]


def test_legacy_fill_projection_is_stable_chronological():
    import pandas as pd
    from quantbt.backends.native_event import NativeEventBackend
    from quantbt.core.orders import OrderCommand
    from quantbt.core.schema import OrderSide,OrderType
    idx=pd.date_range('2026-01-01',periods=3,freq='1h',tz='UTC')
    orders=[(i,OrderCommand(timestamp=idx[1],symbol='BTC',side=OrderSide.BUY,
        order_type=OrderType.MARKET,qty=1.,order_id=str(i))) for i in range(3)]
    fills=NativeEventBackend._build_fills(orders,idx,np.array([2,1,1]),np.ones(3),np.full(3,100.),np.zeros(3))
    assert [fill.order_id for fill in fills]==['1','2','0']
