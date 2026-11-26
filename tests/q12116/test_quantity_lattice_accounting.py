"""Literal lot/basis invariants; no account or matching execution."""
import math
import pytest
from quantbt.core.strategy_inventory import StrategyInventoryBook
from quantbt.core.bar_outcome_journal import BarOutcomeJournalV1


@pytest.mark.parametrize('step',[None,0.,.001,.1,1.])
def test_equal_executed_prices_have_exactly_equal_basis_and_zero_realized_profit(step):
    steps=None if step is None else [step]
    book=StrategyInventoryBook(['A'],[1.],quantity_steps=steps);book.enable()
    journal=BarOutcomeJournalV1(['A'],[1.],quantity_steps=steps)
    for bar,q in enumerate([1.,2.]):
        book.fill(strategy_id='alpha',symbol=0,delta=q,price=100.6,fee=0.,bar=bar,order_id=str(bar))
        journal.fill(bar=bar,symbol=0,before=journal.positions[0],quantity=q,price=100.6,fee=0.)
    assert book.lots[('alpha',0)].basis==100.6
    assert journal.basis[0]==100.6
    book.fill(strategy_id='alpha',symbol=0,delta=-3.,price=100.6,fee=0.,bar=2,order_id='exit')
    journal.fill(bar=2,symbol=0,before=journal.positions[0],quantity=-3.,price=100.6,fee=0.)
    assert book.lots[('alpha',0)].realized==0. and journal.rows[-1][7]==0.


def test_mixed_unconstrained_and_declared_lots_do_not_erase_real_tiny_inventory():
    book=StrategyInventoryBook(['tiny','grid'],[1.,1.],quantity_steps=[0.,.001]);book.enable()
    journal=BarOutcomeJournalV1(['tiny','grid'],[1.,1.],quantity_steps=[0.,.001])
    for bar,(symbol,q) in enumerate([(0,1e-18),(0,-.5e-18),(1,.1),(1,.2),(1,-.3)]):
        book.fill(strategy_id='alpha',symbol=symbol,delta=q,price=100.,fee=0.,bar=bar,order_id=str(bar))
        journal.fill(bar=bar,symbol=symbol,before=journal.positions[symbol],quantity=q,price=100.,fee=0.)
    assert book.quantity('alpha',0)==.5e-18 and journal.positions[0]==.5e-18
    assert book.quantity('alpha',1)==0. and journal.positions[1]==0.


def test_a_real_one_ulp_execution_profit_is_preserved_without_a_win_epsilon():
    journal=BarOutcomeJournalV1(['A'],[1.],quantity_steps=[1.])
    journal.fill(bar=0,symbol=0,before=0.,quantity=1.,price=100.6,fee=0.)
    journal.fill(bar=1,symbol=0,before=1.,quantity=-1.,price=math.nextafter(100.6,math.inf),fee=0.)
    assert journal.rows[-1][7]>0.


def test_distinct_prices_still_allocate_actual_weighted_cost():
    journal=BarOutcomeJournalV1(['A'],[1.],quantity_steps=[.001])
    for bar,q,price in [(0,.1,100.),(1,.2,110.),(2,-.3,120.)]:
        journal.fill(bar=bar,symbol=0,before=journal.positions[0],quantity=q,price=price,fee=0.)
    assert journal.positions[0]==0. and math.isclose(journal.rows[-1][7],4.,abs_tol=1e-12)


def test_partial_execution_leaves_and_vwap_preserve_declared_lots_and_equal_prices():
    from types import SimpleNamespace as NS
    import numpy as np
    from quantbt.backends.chronological_capacity import update_state
    owner=NS(chronology=NS(fill_capacity=object()),constraints=NS(qty_step=np.array([.001])),current_pos=np.array([.3]))
    state=NS(command=NS(reduce_only=False,strategy_id=None),symbol_col=0,executed_qty=0.,
        executed_price=0.,executed_fee=0.,working_qty=.3,cancelled_qty=0.,status=0)
    for remaining in [.2,.1,0.]:
        update_state(owner,state,.1,100.6,0.)
        assert state.working_qty==remaining
        assert state.executed_price==100.6
    assert state.executed_qty==.3 and state.status==1


def test_unconstrained_partial_leaves_remain_working_even_below_a_global_epsilon():
    from types import SimpleNamespace as NS
    import numpy as np
    from quantbt.backends.chronological_capacity import update_state
    owner=NS(chronology=NS(fill_capacity=object()),constraints=NS(qty_step=np.array([0.])),current_pos=np.array([1e-18]))
    state=NS(command=NS(reduce_only=False,strategy_id=None),symbol_col=0,executed_qty=0.,
        executed_price=0.,executed_fee=0.,working_qty=2e-18,cancelled_qty=0.,status=0)
    update_state(owner,state,1e-18,100.,0.)
    assert state.working_qty==1e-18 and state.status==0
    update_state(owner,state,1e-18,100.,0.)
    assert state.working_qty==0. and state.status==1 and state.executed_qty==2e-18


def test_a_small_positive_target_is_not_already_satisfied_at_zero_inventory():
    from types import SimpleNamespace as NS
    import pandas as pd
    from quantbt.core.orders import OrderCommand
    from quantbt.core.schema import OrderSide,OrderType
    from quantbt.core.owned_protection import OwnedProtectionV2
    from quantbt.core.portfolio_conditional import PortfolioTargetV1
    from quantbt.backends.portfolio_target import resolve
    command=OrderCommand(timestamp=pd.Timestamp('2026-01-01',tz='UTC'),symbol='A',
        side=OrderSide.BUY,order_type=OrderType.MARKET,qty=1.,order_id='target',strategy_id='alpha',
        group_id='cycle',owned_protection=OwnedProtectionV2(.03,.05,True,True),
        portfolio_target=PortfolioTargetV1(5e-13))
    cancelled=[]
    owner=NS(_chronology_prices=[1e12],contract_sizes=[1.],equity=100.,
        constraints=NS(qty_step=[0.]),strategy_inventory=NS(quantity=lambda *a:0.),
        _chronology_source_commands=[],_cancel_state=lambda *a:cancelled.append(a),_event=lambda *a:None)
    state=NS(command=command,symbol_col=0,status=0,working_qty=1.)
    assert resolve(owner,1,state) and not cancelled
    assert state.working_qty==5e-13 and state.target_units==5e-13
