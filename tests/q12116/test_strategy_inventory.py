"""Literal reductions only; public account invocations have a separate roster."""
from dataclasses import replace
from fractions import Fraction as F
from types import SimpleNamespace as NS
import pytest

from quantbt.core.strategy_inventory import StrategyInventoryBook
from quantbt.core.orders import OrderCommand
from quantbt.core.schema import OrderSide,OrderType


def fill(book,owner,qty,price,fee=0.,symbol=0):
    book.fill(strategy_id=owner,symbol=symbol,delta=qty,price=price,fee=fee,
              bar=book.fill_count+1,order_id=str(book.fill_count))


def test_owner_basis_realization_bridge_reconciles_one_account():
    book=StrategyInventoryBook(('A',),(1.,));book.enable()
    fill(book,'first',1.,100.,1.)
    fill(book,'second',1.,110.,1.)
    book.funding(symbol=0,cost=2.)
    fill(book,'first',-1.,120.,1.)
    result=book.snapshot(prices=(120.,),account_positions=(1.,),account_pnl=25.)
    first,second=result['rows']
    assert first['quantity']==0. and first['realized_pnl']==20. and first['net_pnl']==17.
    assert second['quantity']==1. and second['average_entry_price']==110.
    assert second['unrealized_pnl']==10. and second['net_pnl']==8.
    assert result['total_net_pnl']==25. and result['pnl_reconciled']
    # Physical average cost105 realizes15 and retains15 unrealized. Ownership
    # realizes20 and retains10. Both reconcile before/after the partial exit.
    assert F(15)+F(15)-F(3)-F(2)==F(25)


def test_opposing_entry_nets_owner_first_and_allocates_command_cost_once():
    book=StrategyInventoryBook(('A',),(1.,));book.enable()
    fill(book,'a',2.,100.,.2);fill(book,'b',-3.,110.,.6)
    book.funding(symbol=0,cost=-.5)
    result=book.snapshot(prices=(105.,),account_positions=(-1.,),account_pnl=24.7)
    a,b=result['rows']
    assert a['quantity']==0. and a['realized_pnl']==20. and a['fees']==.2
    assert b['quantity']==-1. and b['average_entry_price']==110. and b['fees']==.6
    assert b['funding']==-.5 and b['net_pnl']==pytest.approx(4.9)
    assert result['fills'][1]['allocations']==(('a',-2.,20.),('b',-1.,0.))


def test_owner_first_reduction_then_stable_cross_owner_netting():
    book=StrategyInventoryBook(('A',),(2.,));book.enable()
    fill(book,'a',2.,100.);fill(book,'b',2.,110.)
    fill(book,'b',-3.,120.)
    result=book.snapshot(prices=(120.,),account_positions=(1.,),account_pnl=120.)
    assert result['fills'][-1]['allocations']==(('b',-2.,40.),('a',-1.,40.))
    assert book.quantity('a',0)==1. and book.quantity('b',0)==0.


def test_funding_is_partitioned_by_actual_entitled_quantity():
    book=StrategyInventoryBook(('A','B'),(2.,1.));book.enable()
    fill(book,'a',1.,100.);fill(book,'b',3.,100.)
    book.funding(symbol=0,cost=8.)
    result=book.snapshot(prices=(100.,100.),account_positions=(4.,0.),account_pnl=-8.)
    assert [r['funding'] for r in result['rows']]==[2.,6.]
    with pytest.raises(ValueError,match='entitlement'):book.funding(symbol=1,cost=1.)


def test_liquidation_is_non_fill_mtm_and_writeoff_not_fictitious_exit():
    book=StrategyInventoryBook(('A',),(1.,));book.enable()
    fill(book,'a',1.,100.);fill(book,'b',1.,110.)
    book.terminate((80.,),50.)
    result=book.snapshot(prices=(80.,),account_positions=(0.,),account_pnl=-100.)
    assert result['fill_count']==2
    assert [r['realized_pnl'] for r in result['rows']]==[0.,0.]
    assert [r['terminated_mtm'] for r in result['rows']]==[-20.,-30.]
    assert [r['adjustment'] for r in result['rows']]==[-25.,-25.]
    assert [r['net_pnl'] for r in result['rows']]==[-45.,-55.]


def test_score_retention_does_not_change_owner_economics_and_snapshots_detach():
    snapshots=[]
    for retain in (False,True):
        book=StrategyInventoryBook(('A',),(1.,),retain_details=retain);book.enable()
        fill(book,'a',1.,100.);fill(book,'b',1.,110.);fill(book,'a',-1.,120.)
        pos=book.positions();pos['b']['A']=999.
        result=book.snapshot(prices=(120.,),account_positions=(1.,),account_pnl=30.)
        snapshots.append(result['rows'])
        assert bool(result['fills'])==retain and book.quantity('b',0)==1.
    assert snapshots[0]==snapshots[1]


def test_unassigned_prefix_has_actual_basis_and_cost_at_late_activation():
    book=StrategyInventoryBook(('A',),(1.,))
    fill(book,None,1.,100.,1.);book.enable();fill(book,'b',1.,110.,1.)
    result=book.snapshot(prices=(120.,),account_positions=(2.,),account_pnl=28.)
    assert result['rows'][0]['strategy_id']=='__account__'
    assert result['rows'][0]['net_pnl']==19. and result['detail_start_fill']==1


def test_capacity_and_reconciliation_fail_loudly():
    book=StrategyInventoryBook(('A',),(1.,),limit=1);book.enable();fill(book,'a',1.,100.)
    with pytest.raises(ValueError,match='capacity'):book.check_capacity('b',0)
    assert book.quantity('b',0)==0.
    with pytest.raises(ValueError,match='quantity'):book.snapshot(prices=(100.,),account_positions=(2.,),account_pnl=0.)
    with pytest.raises(ValueError,match='NAV'):book.snapshot(prices=(100.,),account_positions=(1.,),account_pnl=99.)


def test_tiny_unconstrained_units_preserve_material_closed_basis_and_realization():
    book=StrategyInventoryBook(('A',),(1.,));book.enable()
    fill(book,'alpha',1e-200,1e200,.001)
    fill(book,'alpha',-5e-201,1.1e200,.00055)
    assert book.quantity('alpha',0)==5e-201
    assert book.lots[('alpha',0)].basis==1e200
    assert book.lots[('alpha',0)].realized==pytest.approx(.05)
    fill(book,'alpha',-5e-201,1.1e200,.00055)
    result=book.snapshot(prices=(1.1e200,),account_positions=(0.,),account_pnl=.0979)
    assert result['rows'][0]['quantity']==0. and result['rows'][0]['realized_pnl']==pytest.approx(.1)


@pytest.mark.parametrize('value',['', ' ', '__account__',3,True])
def test_strategy_identity_is_typed_and_never_silently_erased(value):
    with pytest.raises(ValueError,match='strategy_id'):
        OrderCommand(timestamp=0,symbol='A',side=OrderSide.BUY,order_type=OrderType.MARKET,qty=1.,strategy_id=value)


def test_strategy_identity_binds_tape_and_cannot_lower_to_unowned_intent():
    import pandas as pd
    from quantbt.core.order_compiler import compile_order_commands
    idx=pd.date_range('2026-01-01',periods=3,freq='1h',tz='UTC')
    c=OrderCommand(timestamp=idx[1],symbol='A',side=OrderSide.BUY,order_type=OrderType.MARKET,qty=1.,strategy_id='a')
    first=compile_order_commands(idx,(c,),{'A':0}).tape_fingerprint
    second=compile_order_commands(idx,(replace(c,strategy_id='b'),),{'A':0}).tape_fingerprint
    assert first!=second
    with pytest.raises(ValueError,match='retain OrderCommand'):c.to_intent()


def test_group_retirement_is_strategy_scoped_not_account_flat():
    from quantbt.backends.fill_group_lifecycle import close_group_after_fill,group_is_closed
    from quantbt.core.event import ORDER_STATUS_PENDING
    book=StrategyInventoryBook(('A',),(1.,));book.enable()
    fill(book,'a',1.,100.);fill(book,'b',1.,100.);fill(book,'a',-1.,103.)
    command=OrderCommand(timestamp=0,symbol='A',side=OrderSide.SELL,order_type=OrderType.MARKET,
        qty=1.,reduce_only=True,strategy_id='a',group_id='same',close_group_on_flat_fill=True)
    a=NS(command=replace(command,order_id='a'),status=ORDER_STATUS_PENDING)
    b=NS(command=replace(command,order_id='b',strategy_id='b'),status=ORDER_STATUS_PENDING)
    canceled=[]
    owner=NS(current_pos=[1.],strategy_inventory=book,closed_order_groups=set(),pending=[a,b],
        actual_fill_groups={},_is_pending=lambda s:s.status==ORDER_STATUS_PENDING,
        _cancel_state=lambda bar,state,*args:canceled.append(state.command.order_id))
    close_group_after_fill(owner,1,NS(command=command,symbol_col=0))
    assert canceled==['a'] and group_is_closed(owner,command)
    assert not group_is_closed(owner,replace(command,strategy_id='b'))
def test_quantity_reconciliation_cannot_hide_material_tiny_units_at_equal_basis():
    from quantbt.core.strategy_inventory import StrategyInventoryBook
    book=StrategyInventoryBook(['A'],[1.],quantity_steps=[0.])
    book.enable()
    book.fill(strategy_id='alpha',symbol=0,delta=1e-200,price=1e200,fee=0.,bar=0,order_id='entry')
    assert book.snapshot(prices=[1e200],account_positions=[1e-200],account_pnl=0.)['quantity_reconciled']
    import pytest
    with pytest.raises(ValueError,match='quantity does not reconcile'):
        book.snapshot(prices=[1e200],account_positions=[0.],account_pnl=0.)
