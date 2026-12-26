"""Native terminal facts and original errors survive disposal;0 accounts."""
from types import SimpleNamespace as NS
import pytest
from quantbt.adapters.nautilus.execution_facts import finish_native_engine
from quantbt.adapters.nautilus.owned_cycles import NautilusOwnedCycles,_State
from quantbt.core.parent_outcomes import ParentOutcomeFacts
from quantbt.core.orders import OrderCommand
from quantbt.core.schema import OrderSide,OrderType

def test_reset_failure_cannot_replace_the_actual_financial_error():
    calls=[]
    def reset():calls.append('reset');raise RuntimeError('reset failed')
    engine=NS(reset=reset,dispose=lambda:calls.append('dispose'))
    original=ValueError('actual native execution failed')
    original.quantbt_nautilus_partial={'actual_facts':('prefix',)}
    finish_native_engine(engine,primary_error=original)
    assert calls==['reset','dispose']
    assert original.quantbt_nautilus_partial['actual_facts']==('prefix',)
    assert original.quantbt_nautilus_partial['cleanup_errors'][0]['method']=='reset'

def test_completed_owner_is_preserved_if_only_disposal_fails():
    def dispose():raise RuntimeError('dispose failed')
    actual=object()
    with pytest.raises(RuntimeError,match='cleanup') as caught:
        finish_native_engine(NS(reset=lambda:None,dispose=dispose),completed_result=actual)
    assert caught.value.quantbt_completed_result_v1 is actual

@pytest.mark.parametrize('native_ack',[True,False])
def test_stopping_actor_requires_an_actual_native_cancel_event_not_only_closed_status(native_ack):
    class NativeCanceled:
        client_order_id='native';ts_event=1
    order=NS(is_closed=False,last_event=None)
    def cancel(_):order.is_closed=True;order.last_event=NativeCanceled() if native_ack else None
    strategy=NS(cancel_order=cancel)
    controller=NautilusOwnedCycles(strategy,NS(OrderCanceled=NativeCanceled),{}, {},NS())
    controller.ending=True
    command=OrderCommand(timestamp=0,symbol='A',side=OrderSide.BUY,order_type=OrderType.MARKET,qty=1.,order_id='source')
    state=_State(command,('source',),ParentOutcomeFacts('source'),order=order,native_id='native')
    controller.states=[state];controller.native_states={'native':state}
    if native_ack:
        controller.cancel(state)
        assert controller.cancel_requests['native']=='ACK_CANCELED'
        assert controller.cancel_acks[0]['authority']=='native_order_terminal_event'
    else:
        with pytest.raises(RuntimeError,match='acknowledgment'):controller.cancel(state)
        assert controller.cancel_requests['native']=='REQUESTED' and controller.cancel_acks==[]


def test_manual_limit_reprice_uses_cancel_ack_before_replacement():
    from decimal import Decimal
    from quantbt.core.orders import OrderAction
    class Tick(Decimal):  # the native price surface used by the price grid
        raw=property(lambda self:int(self*10))
        def as_decimal(self): return Decimal(self)
    controller=NautilusOwnedCycles(NS(),NS(),{'A':NS(make_price=Tick,price_increment=Tick('0.5'))}, {},NS())
    original=OrderCommand(timestamp=0,symbol='A',side=OrderSide.SELL,order_type=OrderType.LIMIT,qty=2.,price=103.,order_id='tp')
    state=_State(original,('tp',),ParentOutcomeFacts('tp'),order=NS(is_closed=False,price=Decimal('103'),leaves_qty=Decimal('2')))
    controller.aliases={'tp':state};seen=[]
    controller.cancel=lambda target,command:seen.append(('cancel',target))
    controller._place=lambda command,**kw:seen.append(('place',command,kw))
    amended=OrderCommand(timestamp=1,action=OrderAction.AMEND,symbol='A',target_order_id='tp',price=102.5)
    controller.apply(amended)
    assert seen[0]==('cancel',state)
    assert seen[1][1].price==102.5 and seen[1][1].qty==2.
    assert seen[1][2]['aliases']==('tp',)


def test_parent_replacement_does_not_retire_waiters_during_old_cancel_ack():
    from quantbt.core.orders import OrderActivationPolicy
    controller=NautilusOwnedCycles(NS(),NS(),{'A':NS()}, {},NS())
    parent=controller.parents.register('base',('base',));parent.terminal=True
    command=OrderCommand(timestamp=0,symbol='A',side=OrderSide.SELL,order_type=OrderType.LIMIT,
        qty=1.,price=103.,order_id='child',parent_order_id='base',activation_policy=OrderActivationPolicy.ON_PARENT_FIRST_FILL)
    child=_State(command,('child',),ParentOutcomeFacts('child'),status='WAITING_PARENT')
    controller.states=[child];controller.replacing.add('base')
    controller.release_waiters()
    assert child.status=='WAITING_PARENT'
    controller.replacing.clear();controller.release_waiters()
    assert child.status=='RETIRED_PARENT_UNFILLED'
