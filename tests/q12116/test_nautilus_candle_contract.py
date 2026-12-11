"""Nonfinancial clock/ownership lattice contracts for native candle profiles."""
from dataclasses import replace
import pandas as pd
import pytest
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.nautilus_candle import NautilusCandleExecutionV1,plan_vertex_quotes
from quantbt.core.strategy_inventory import StrategyInventoryBook

def fixture(path='OHLC'):
    idx=pd.date_range('2026-01-01',periods=3,freq='1h',tz='UTC').as_unit('ns')
    profile=NautilusCandleExecutionV1(ChronologicalOHLCV1(tuple(int(x)-3600_000_000_000 for x in idx.asi8),path))
    data={'A':pd.DataFrame([[100.]*4,[110.,115.,105.,112.],[112.,114.,108.,111.]],index=idx,columns=['open','high','low','close'])}
    return idx,data,profile

@pytest.mark.parametrize('path,phases',[('OHLC',['OPEN','HIGH','LOW','CLOSE']),('OLHC',['OPEN','LOW','HIGH','CLOSE'])])
def test_model_clocks_preserve_close_before_next_open_and_never_expose_future_volume(path,phases):
    idx,data,profile=fixture(path);calendar,rows=plan_vertex_quotes(data,['A'],profile)
    assert rows[0]==(int(idx.asi8[0]),0,'A','CLOSE',100.)
    assert rows[1][0]==int(idx.asi8[0])+1 and rows[1][4]==110.,'new open cannot execute on the previous close quote'
    assert [r[3] for r in rows if r[1]==1 and not r[3].endswith('_SETTLE')]==phases
    assert len(rows)==1+8*4*2
    assert [r[4] for r in rows[1:9]]==[110.]*8
    assert [r[0] for r in rows]==sorted(r[0] for r in rows)
    data['A']['volume']=[1.,1e99,0.]
    assert plan_vertex_quotes(data,['A'],profile)[1]==rows
    assert profile.to_metadata()['price_model']=='four_discrete_vertex_quotes_with_gaps'

def test_vertex_budget_and_invalid_geometry_refuse_before_an_engine_exists():
    _,data,profile=fixture()
    with pytest.raises(ValueError,match='forecast'):plan_vertex_quotes(data,['A'],replace(profile,max_vertices=8))
    data['A'].iloc[1,1]=90.
    with pytest.raises(ValueError,match='geometry'):plan_vertex_quotes(data,['A'],profile)


def test_vertex_clock_binds_equivalent_utc_resolutions_without_shifting_quotes():
    index, data, profile = fixture()
    _, expected = plan_vertex_quotes(data, ["A"], profile)
    milliseconds = {"A": data["A"].set_axis(index.as_unit("ms"))}
    actual_index, actual = plan_vertex_quotes(milliseconds, ["A"], profile)
    assert actual_index.equals(index)
    assert actual == expected

def test_native_lot_units_retire_fractional_inventory_without_floating_ghosts():
    book=StrategyInventoryBook(['A'],[1.],quantity_steps=[.1]);book.enable()
    for i,q in enumerate([.1,.2,-.3]):
        book.fill(strategy_id='alpha',symbol=0,delta=q,price=100.,fee=0.,bar=i,order_id=str(i))
    assert book.quantity('alpha',0)==0. and book.lots[('alpha',0)].basis==0.
    assert book.snapshot(prices=[100.],account_positions=[0.],account_pnl=0.)['quantity_reconciled']
    with pytest.raises(ValueError,match='lattice'):
        book.fill(strategy_id='alpha',symbol=0,delta=.015,price=100.,fee=0.,bar=3,order_id='invalid')

def test_parent_fact_compatibility_alias_is_the_shared_owner():
    from quantbt.backends.native_event_parent_outcomes import ParentOutcomeStore as Old
    from quantbt.core.parent_outcomes import ParentOutcomeStore
    assert Old is ParentOutcomeStore
    store=Old();old=store.register('old',('old',));old.terminal=True
    new=store.register('new',('old','new'))
    assert store.lookup('old') is new and store.lookup('new') is new and not new.ever_filled


def test_committed_native_episode_uses_instrument_lots_to_close_fractional_units():
    from quantbt.core.bar_outcome_journal import BarOutcomeJournalV1
    journal=BarOutcomeJournalV1(['A'],[1.],quantity_steps=[.001])
    for bar,q in enumerate([.1,.2,-.3]):
        journal.fill(bar=bar,symbol=0,before=journal.positions[0],quantity=q,price=100.,fee=0.)
    assert journal.positions==[0.] and journal.rows[-1][4]==0.
    with pytest.raises(ValueError,match='lattice'):
        journal.fill(bar=3,symbol=0,before=0.,quantity=.0001,price=100.,fee=0.)


def test_unqualified_optional_version_refuses_before_constructing_an_account(monkeypatch):
    from types import SimpleNamespace
    from quantbt.adapters.nautilus import owned_candle
    monkeypatch.setattr(owned_candle,'require_nautilus',lambda:SimpleNamespace(version='unqualified'))
    with pytest.raises(NotImplementedError,match='1.230.0') as caught:
        owned_candle.run_owned_candle(None,{},[],[],{})
    assert caught.value.quantbt_preflight_refusal_v1['native_owner_started'] is False


def test_full_eligible_quote_bound_includes_future_quantity_amendments():
    from types import SimpleNamespace
    from quantbt.adapters.nautilus.owned_candle import prepare_commands
    from quantbt.core.orders import OrderCommand,OrderAction
    from quantbt.core.schema import OrderType,OrderSide
    idx,_,profile=fixture()
    instrument=SimpleNamespace(size_increment=.001,min_quantity=.001,max_quantity=1000.)
    commands=[OrderCommand(timestamp=idx[1],symbol='A',side=OrderSide.BUY,order_type=OrderType.LIMIT,
        qty=.1,price=90.,order_id='entry'),
        OrderCommand(timestamp=idx[2],action=OrderAction.AMEND,symbol='A',target_order_id='entry',qty=2.)]
    with pytest.raises(ValueError,match='full eligible'):
        prepare_commands(commands,idx,['A'],{'A':instrument},replace(profile,quote_size=1.))


def test_native_report_notice_names_the_declared_quote_model_and_actual_selected_path():
    from types import SimpleNamespace
    from quantbt.core.ohlcv_sequence_notice import assumptions_from_result
    notice=assumptions_from_result(SimpleNamespace(metadata=dict(execution_contract_id='nautilus_candle_vertices_v1',
        nautilus_candle_execution_v1={'profile':{'path':'OLHC'}})))
    assert notice['path']=='OLHC' and not notice['observed_intrabar_order']
    assert notice['sequence_basis']=='DECLARED_NATIVE_DISCRETE_QUOTE_VERTICES_AND_PULSES'
    assert notice['certification_scope']=='DECLARED_MODEL_ONLY'
