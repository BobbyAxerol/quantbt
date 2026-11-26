"""Pure market-intent controls; native cash/matching are never simulated here."""
from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace as NS
import pickle
import pytest
from quantbt.adapters.nautilus.owned_cycles import NautilusOwnedCycles,_State
from quantbt.adapters.nautilus.owned_candle import prepare_commands
from quantbt.core.orders import OrderCommand,OrderAction
from quantbt.core.parent_outcomes import ParentOutcomeFacts
from quantbt.core.schema import OrderSide,OrderType,TimeInForce
from quantbt.core.ohlcv_sequence_notice import assumptions_from_result
from .test_nautilus_partial_liquidity import profile

POLICY='persistent_native_market_v1'

def test_default_metadata_and_old_pickle_state_keep_original_guards():
    _,_,p=profile();metadata=p.to_metadata();assert 'stop_market_activation' not in metadata
    object.__delattr__(p,'stop_market_activation')
    assert p.to_metadata()==metadata and pickle.loads(pickle.dumps(p)).to_metadata()==metadata

@pytest.mark.parametrize('value',[None,True,'unknown',1,'persistent_native_trigger_v1'])
def test_unknown_and_failed_trigger_pin_policy_refuse_before_accounts(value):
    _,_,p=profile()
    with pytest.raises(ValueError,match='activation policy'):replace(p,stop_market_activation=value)

def test_declared_envelope_and_pulses_are_required_and_mechanism_is_visible():
    _,_,p=profile()
    for changes in ({'price_ceiling':None},{'settlement_pulses':3}):
        with pytest.raises(ValueError):replace(p,stop_market_activation=POLICY,**changes)
    metadata=replace(p,stop_market_activation=POLICY).to_metadata()
    assert 'cancel_ack_then_market_IOC' in metadata['native_market_continuation']
    notice=assumptions_from_result(NS(metadata={'execution_contract_id':'nautilus_candle_liquidity_v2',
        'nautilus_candle_execution_v2':{'profile':metadata}}))
    assert 'native_IOC_children' in notice['stop_activation_owner'] and not notice['observed_intrabar_order']

def controller(side=OrderSide.SELL,*,ack=True,ceiling=1300.):
    canceled=[];children=[];observed={'quantity':.1}
    def forbidden(*a,**k):raise AssertionError('market continuation must not modify a native trigger')
    instrument=NS(price_increment=Decimal('.1'),make_price=lambda p:p,make_qty=lambda q:q.quantize(Decimal('.1')))
    inventory=NS(quantity=lambda *a:observed['quantity'],fill_count=0,lots={('alpha',0):NS(basis=1000.)})
    c=NautilusOwnedCycles(NS(modify_order=forbidden,current_quote=lambda s:1000.),NS(),
        {'A':instrument},{'A':'A.native'},inventory,stop_price_ceiling=ceiling)
    command=OrderCommand(timestamp='2026-01-01T01:00:00Z',symbol='A',side=side,
        order_type=OrderType.STOP_MARKET,qty=.1,trigger_price=950. if side is OrderSide.SELL else 1050.,
        strategy_id='alpha',order_id='stop',reduce_only=True,group_id='cycle',close_group_on_flat_fill=True)
    state=_State(command,('stop',),ParentOutcomeFacts('stop'),role='sl',native_id='native-stop',
        order=NS(is_closed=False,is_inflight=False,trigger_price=command.trigger_price,leaves_qty=.1),status='ACTIVE')
    c.states.append(state);c.native_states[state.native_id]=state;c.aliases['stop']=state
    c.cycles[('A','alpha')]=NS(policy=NS(take_profit_pct=None,stop_loss_pct=.05),closing=False,
        sign=1 if side is OrderSide.SELL else -1,entered=True,groups={'cycle'})
    c.protection[(('A','alpha'),'sl')]=state
    if side is OrderSide.BUY:observed['quantity']=-.1
    def cancel(target,*args):
        canceled.append(target.native_id)
        c.cancel_requests[target.native_id]='ACK_CANCELED' if ack else 'REQUESTED'
        target.order.is_closed=ack
    def place(command,*,role):
        children.append((command,role))
        return _State(command,(command.order_id,),ParentOutcomeFacts(command.order_id),role=role,
            native_id='native-'+command.order_id,order=NS(is_closed=True),status='CANCELED')
    c.cancel=cancel;c._place=place
    return c,state,canceled,children,observed

@pytest.mark.parametrize('side,cross',[(OrderSide.SELL,950.),(OrderSide.BUY,1050.)])
def test_crossing_obtains_cancel_ack_once_and_remains_pending_after_recovery(side,cross):
    c,s,canceled,children,_=controller(side)
    c.latch_stops('A',1000.);assert not canceled
    c.latch_stops('A',cross);c.latch_stops('A',1000.)
    assert canceled==['native-stop'] and not children
    assert s.stop_latched and s.stop_latch_acknowledged and s.stop_market_pending
    assert s.command.trigger_price==cross
    assert c.cycles[('A','alpha')].closing
    assert [v['original_trigger'] for v in c.events if v['kind']=='stop_activation']==[cross]

def test_default_profile_performs_no_activation_or_native_command():
    c,s,canceled,children,_=controller(ceiling=None);c.latch_stops('A',950.)
    assert not s.stop_latched and not canceled and not children

def test_missing_cancel_ack_cannot_create_a_market_child():
    c,s,_,children,_=controller(ack=False)
    with pytest.raises(RuntimeError,match='ACK'):c.latch_stops('A',950.)
    assert not s.stop_latch_acknowledged and not children

@pytest.mark.parametrize('price',[0.,1301.,float('nan'),float('inf')])
def test_out_of_envelope_quote_cannot_activate_an_order(price):
    c,s,canceled,children,_=controller()
    with pytest.raises(RuntimeError,match='envelope'):c.latch_stops('A',price)
    assert not canceled and not children and not s.stop_latched

def test_empty_supply_and_quote_pulses_cannot_create_or_retry_market_children():
    c,s,_,children,_=controller();c.latch_stops('A',950.)
    supply=NS(remaining=lambda *a:0)
    c.continue_stops('A',(2,'LOW'),supply);assert not children
    supply.remaining=lambda *a:100
    c.continue_stops('A',(2,'CLOSE'),supply)
    c.continue_stops('A',(2,'CLOSE'),supply)
    assert len(children)==1
    command,role=children[0]
    assert command.order_type is OrderType.MARKET and command.tif is TimeInForce.IOC
    assert command.reduce_only and command.qty==.1 and role=='sl_market'
    assert command.metadata['activated_stop_order_id']=='stop'
    c.continue_stops('A',(3,'OPEN'),supply);assert len(children)==2

def test_live_native_child_must_finish_before_another_child_can_submit():
    c,s,_,children,_=controller();c.latch_stops('A',950.)
    supply=NS(remaining=lambda *a:100)
    c.continue_stops('A',(2,'CLOSE'),supply);s.market_child.order.is_closed=False
    c.continue_stops('A',(3,'OPEN'),supply);assert len(children)==1

def test_actual_flat_owner_discharges_the_intent_without_fabricating_a_fill():
    c,s,_,children,observed=controller();c.latch_stops('A',950.)
    observed['quantity']=0.;c.continue_stops('A',(3,'OPEN'),NS(remaining=lambda *a:100))
    assert not s.stop_market_pending and not children

def test_pending_owner_intent_survives_empty_horizon_and_refuses_unused_supply():
    c,s,_,children,_=controller();c.latch_stops('A',950.)
    c.assert_vertex_settled('A',1000.,NS(remaining=lambda *a:0))
    assert s.stop_market_pending and not children
    with pytest.raises(RuntimeError,match='executable pending'):
        c.assert_vertex_settled('A',1000.,NS(remaining=lambda *a:100))

def test_quantity_synchronization_does_not_recreate_canceled_native_stop():
    c,s,_,children,observed=controller();c.latch_stops('A',950.)
    observed['quantity']=.2;c.synchronize(('A','alpha'));assert not children
    c.continue_stops('A',(3,'OPEN'),NS(remaining=lambda *a:100))
    assert children[0][0].qty==.2 and s.stop_market_pending

def test_cancel_all_cannot_silently_remove_matching_mandatory_owned_intent():
    c,s,_,_,_=controller();c.latch_stops('A',950.)
    c.apply(OrderCommand(timestamp=s.command.timestamp,action=OrderAction.CANCEL_ALL,symbol='A',strategy_id='alpha'))
    assert c.events[-1]['reason']=='LATCHED_STOP_REQUIRES_OWNER_FLATTEN'
    c.apply(OrderCommand(timestamp=s.command.timestamp,action=OrderAction.CANCEL_ALL,symbol='A',strategy_id='alpha',group_id='other'))
    assert c.events[-1]['status']=='ACCEPTED' and s.stop_market_pending

def test_standalone_stop_and_external_generated_stop_parent_refuse_pre_owner():
    index,_,p=profile();p=replace(p,stop_market_activation=POLICY)
    command=controller()[1].command
    with pytest.raises(NotImplementedError,match='generated owned'):
        prepare_commands((replace(command,timestamp=index[1]),),index,['A'],{},p)
    limit=replace(command,timestamp=index[1],order_type=OrderType.LIMIT,price=100.,trigger_price=None,parent_order_id='generated-stop')
    with pytest.raises(NotImplementedError,match='external'):
        prepare_commands((limit,),index,['A'],{},p)

@pytest.mark.parametrize('side',['buy','sell',True,1,NS(sign=1.,value='buy')],ids=['buy','sell','bool','int','side-like'])
def test_malformed_side_is_refused_before_instrument_and_account_work(side):
    index,_,p=profile()
    command=OrderCommand(timestamp=index[1],symbol='A',side=side,order_type=OrderType.LIMIT,qty=.1,price=100.)
    with pytest.raises(TypeError,match='canonical OrderSide'):prepare_commands((command,),index,['A'],{},p)
