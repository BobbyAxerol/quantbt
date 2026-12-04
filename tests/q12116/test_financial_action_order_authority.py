"""Literal final-order masks and lifecycle, not an execution or accounting test."""
from types import SimpleNamespace as NS
import numpy as np
import pytest
from quantbt.core.financial_action_orders import order_obligations
from quantbt.core.outcome_source import OutcomeInvalid,OutcomeUnavailable


def fixture(*,working=0,pending=0,lifecycle=4,reserved=0):
    layout={
        'order_ids':('uint64',('order_id','reservation_id'),[[17,71 if reserved else 0]]),
        'order_ids_valid':('bool',('order_id','reservation_id'),[[True,bool(reserved)]]),
        'order_keys':('uint32',('account',),[[7]]),
        'order_quantities':('int64',('working','pending_submission'),[[working,0]]),
        'order_quantities_valid':('bool',('working','pending_submission'),[[True,True]]),
        'order_codes':('uint8',('lifecycle','pending_action'),[[lifecycle,pending]]),
        'order_codes_valid':('bool',('lifecycle','pending_action'),[[True,True]]),
        'reserve_ids':('uint64',('order_id','reservation_id'),[[17,71]] if reserved else []),
        'reserve_ids_valid':('bool',('order_id','reservation_id'),[[True,True]] if reserved else []),
        'reserve_currencies':('uint32',('currency',),[[0]] if reserved else []),
        'reserve_counts':('int64',('count',),[[reserved]] if reserved else []),
    }
    output=NS(schema_version=1,order_count=1,algorithms=None,packages=None,callback_failed=False,
        array_schema=[(name,dtype,len(columns),columns) for name,(dtype,columns,rows) in layout.items()],
        enum_schema=[('lifecycle',[(2,'Working'),(4,'Terminal')]),
                     ('pending_action',[(0,'None'),(1,'Submit'),(2,'Amend'),(3,'Cancel')])])
    for name,(dtype,columns,rows) in layout.items():
        value=np.array(rows,dtype=dtype).reshape(-1)
        value.flags.writeable=False
        setattr(output,name,value)
    return NS(metadata={'order_schema':1},native=NS(order_execution=output))


def test_complete_native_terminal_and_discharged_resources():
    pending,identity=order_obligations(fixture(),7)
    assert pending==[] and len(identity)==64


@pytest.mark.parametrize('changes',[{'working':1},{'pending':1},{'pending':2},{'pending':3},
    {'lifecycle':2},{'reserved':1}])
def test_flat_inventory_or_filled_quantity_cannot_erase_pending_order(changes):
    assert order_obligations(fixture(**changes),7)[0]


def test_reserve_only_blocks_the_action_that_owns_the_order():
    result = fixture(reserved=6)
    assert order_obligations(result, (7,), all_accounts=(7, 8))[0] == ['orders:reserved-resources']
    assert order_obligations(result, (8,), all_accounts=(7, 8))[0] == []


@pytest.mark.parametrize(('name', 'values'), [
    ('reserve_ids', [18, 71]),
    ('reserve_ids', [17, 72]),
    ('reserve_ids_valid', [True, False]),
    ('reserve_currencies', [1 << 16]),
    ('reserve_counts', [-1]),
    ('reserve_counts', []),
])
def test_invalid_reserve_is_detected_even_outside_the_selected_action(name, values):
    result = fixture(reserved=6)
    orders = result.native.order_execution
    array = np.array(values, dtype=getattr(orders, name).dtype)
    array.flags.writeable = False
    setattr(orders, name, array)
    with pytest.raises(OutcomeInvalid, match='resource'):
        order_obligations(result, (8,), all_accounts=(7, 8))


def test_present_order_state_with_missing_schema_cannot_prove_completion():
    result = fixture(working=1)
    result.metadata.clear()
    with pytest.raises(OutcomeUnavailable, match='native order state'):
        order_obligations(result, 7)


@pytest.mark.parametrize('name',['order_ids_valid','order_quantities_valid','order_codes_valid'])
def test_missing_exact_native_mask_is_invalid(name):
    result=fixture()
    value=getattr(result.native.order_execution,name).copy()
    value[0]=False
    value.flags.writeable=False
    setattr(result.native.order_execution,name,value)
    with pytest.raises(OutcomeInvalid):order_obligations(result,7)


@pytest.mark.parametrize('changes',[{'callback_failed':True},{'algorithms':object()},{'packages':object()}])
def test_incomplete_or_different_membership_authority_is_unavailable(changes):
    result=fixture()
    for key,value in changes.items():setattr(result.native.order_execution,key,value)
    with pytest.raises(OutcomeUnavailable):order_obligations(result,7)
