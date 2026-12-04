"""Post-fill lifecycle reductions with literal facts, never account execution."""
from dataclasses import replace
from types import SimpleNamespace as NS
import pytest
from quantbt.core.orders import OrderCommand,OrderAction
from quantbt.core.schema import OrderSide,OrderType
from quantbt.core.owned_protection import OwnedProtectionV2,expand_owned_brackets
from quantbt.core.strategy_inventory import StrategyInventoryBook
from quantbt.backends.native_event import _ReactiveOrderState
from quantbt.backends.owned_protection import (_OwnedCycle,synchronize,after_fill,entries_stop,
    admits,ready_to_fill,blocks_mutation,amend_policy,preserve_on_cancel_all)


def fixture(policy=None):
    policy=policy or OwnedProtectionV2(.03,.05)
    c=OrderCommand(timestamp=0,symbol='A',side=OrderSide.BUY,order_type=OrderType.MARKET,
        qty=2.,order_id='base',strategy_id='a',group_id='cycle',owned_protection=policy)
    commands=expand_owned_brackets((c,));book=StrategyInventoryBook(('A',),(1.,));book.enable()
    book.fill(strategy_id='a',symbol=0,delta=1.,price=100.,fee=0.,bar=1,order_id='base')
    states=[_ReactiveOrderState(x,i,0,active=True,working_qty=2.) for i,x in enumerate(commands)]
    states[0].status=1;events=[]
    facts=NS(ever_filled=True,terminal=False)
    owner=NS(strategy_inventory=book,pending=states[1:],owned_protection_groups={('A','a'):_OwnedCycle(policy,1,{'cycle'},True)},
        parent_outcomes=NS(lookup=lambda _:facts),symbol_to_col={'A':0},closed_order_groups=set(),
        _active_snapshot_dirty=False,_chronology_source_commands=[],_is_pending=lambda s:s.status==0,
        _event=lambda *a,**k:events.append((a,k)))
    def cancel(bar,s,*args):s.status=2;s.active=s.waiting_parent=s.policy_disabled=False
    owner._cancel_state=cancel;owner._lookup_pending=lambda id:next((s for s in owner.pending if s.command.order_id==id and s.status==0),None)
    return owner,states,events


def test_actual_owner_basis_and_partial_exit_keep_both_protective_leaves():
    o,states,_=fixture();book=o.strategy_inventory
    book.fill(strategy_id='a',symbol=0,delta=1.,price=99.,fee=0.,bar=1,order_id='safety')
    synchronize(o,1);tp,sl=states[1:]
    assert tp.working_price==pytest.approx(102.485) and sl.working_trigger==pytest.approx(94.525)
    assert tp.working_qty==sl.working_qty==2.
    book.fill(strategy_id='a',symbol=0,delta=-1.,price=102.485,fee=0.,bar=2,order_id=tp.command.order_id)
    after_fill(o,2,tp)
    assert tp.status==sl.status==0 and tp.working_qty==sl.working_qty==1.
    assert o.owned_protection_groups[('A','a')].closing
    book.fill(strategy_id='a',symbol=0,delta=-1.,price=94.525,fee=0.,bar=3,order_id=sl.command.order_id)
    after_fill(o,3,sl)
    assert tp.status==sl.status==2 and not o.owned_protection_groups
    assert ('A','a','cycle') in o.closed_order_groups


def test_disabled_leg_survives_for_an_explicit_policy_amendment():
    o,states,_=fixture(OwnedProtectionV2(.03,None));tp,sl=states[1:]
    synchronize(o,1)
    assert tp.active and sl.policy_disabled and not sl.active
    c=OrderCommand(timestamp=1,action=OrderAction.AMEND,symbol='A',strategy_id='a',group_id='cycle',
        target_order_id=tp.command.order_id,owned_protection=OwnedProtectionV2(.04,.05))
    assert amend_policy(o,2,c)
    assert tp.working_price==104. and sl.working_trigger==95. and sl.active and not sl.policy_disabled


def test_protection_cannot_be_removed_by_cancel_replace_or_untyped_amend():
    o,states,_=fixture();tp=states[1]
    for action in (OrderAction.CANCEL,OrderAction.AMEND,OrderAction.REPLACE):
        kw=dict(timestamp=1,action=action,target_order_id=tp.command.order_id,strategy_id='a')
        if action is OrderAction.REPLACE:kw.update(symbol='A',side=OrderSide.SELL,order_type=OrderType.LIMIT,price=200.,qty=1.)
        assert blocks_mutation(o,OrderCommand(**kw))
    assert tp.status==0 and preserve_on_cancel_all(o,tp)


def test_armed_stop_cancels_safety_and_refuses_new_entry_before_capacity_returns():
    o,states,_=fixture();safety=_ReactiveOrderState(replace(states[0].command,order_id='safety'),4,0,active=True,working_qty=1.)
    o.pending.append(safety);entries_stop(o,2,states[2])
    assert safety.status==2 and o.strategy_inventory.quantity('a',0)==1.
    assert not admits(o,replace(states[0].command,order_id='new-entry'))


def test_incomplete_protection_is_rejected_before_any_entry_fill():
    o,states,_=fixture();assert ready_to_fill(o,states[0])
    o.pending=[states[1]];assert not ready_to_fill(o,states[0])


def test_pending_exit_of_other_strategy_is_not_repriced_or_cancelled():
    o,states,_=fixture();foreign=_ReactiveOrderState(replace(states[1].command,strategy_id='b',order_id='foreign'),5,0,
        active=True,working_qty=7.,working_price=777.)
    o.pending.append(foreign);synchronize(o,1)
    assert foreign.working_qty==7. and foreign.working_price==777. and foreign.status==0
