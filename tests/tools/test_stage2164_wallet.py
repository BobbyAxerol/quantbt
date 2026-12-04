from dataclasses import replace
from fractions import Fraction
import pytest
from tools.q121_runtime.stage2164_wallet import WalletRow, ReceivedFill, evaluate, qualify_wallets, common_nav
from tools.q121_runtime.stage2164_loan import CurrencyMark
from tools.q121_runtime.spot164_math import Currency, SpotLeg, SpotFill, SpotFee

QUOTE=Currency('USDT','.01');BASE=Currency('ETH','.0001')
LEG=SpotLeg('venue',BASE,QUOTE,'.0001','.01',(SpotFee(QUOTE,'quote_notional',Fraction(1,2500)),))


def opening(cash0=700000):
    return tuple(WalletRow(a,c,(n,0,0,0,0,0,0)) for a in (0,1) for c,n in
                 ((QUOTE,cash0 if a==0 else 700000),(BASE,10000)))


def marks(at=2,price=3100):
    return (CurrencyMark(QUOTE,Fraction(1),at,at,0),CurrencyMark(BASE,Fraction(price),at,at,0))


def test_whole_nav_is_not_incremental_arbitrage_profit():
    result=qualify_wallets()
    assert result['incremental_trading_pnl']=='1899/25000'
    assert result['opening_inventory_mtm']=='200' and result['native_outputs_checked']==0


def test_literal_partial_and_missing_leg_keep_residual_and_no_rollback():
    fills=(ReceivedFill(0,1,SpotFill('partial',LEG,'buy',50,300000)),)
    result=evaluate(opening(),fills,marks(),opening_at_ns=0,at_ns=2)
    assert result.opening_marked_now==20200 and result.incremental_trading_pnl==Fraction('.49')
    assert {(r.account,r.currency.code):r.buckets[0] for r in result.wallets}=={
        (0,'USDT'):698499,(0,'ETH'):10050,(1,'USDT'):700000,(1,'ETH'):10000}


def test_no_trade_reference_only_has_opening_inventory_mtm():
    result=evaluate(opening(),(),marks(),opening_at_ns=0,at_ns=2)
    assert result.nav==20200 and result.incremental_trading_pnl==0
    assert result.account_nav==((0,Fraction(10100)),(1,Fraction(10100)))


def test_rich_second_account_cannot_fund_first_account_buy():
    fills=(ReceivedFill(0,1,SpotFill('unfunded',LEG,'buy',100,300000)),)
    with pytest.raises(ValueError,match='fund|available'):
        evaluate(opening(cash0=0),fills,marks(),opening_at_ns=0,at_ns=2)


@pytest.mark.parametrize('fault',['duplicate','future','reordered'])
def test_supplied_fills_keep_identity_and_horizon(fault):
    first=ReceivedFill(0,1,SpotFill('one',LEG,'buy',1,300000))
    second=ReceivedFill(1,2,SpotFill('two',LEG,'sell',1,301000))
    fills=(first,first) if fault=='duplicate' else (replace(first,at_ns=3),) if fault=='future' else (second,first)
    with pytest.raises(ValueError):evaluate(opening(),fills,marks(),opening_at_ns=0,at_ns=2)


@pytest.mark.parametrize('bucket',range(1,7))
def test_other_wallet_buckets_need_their_own_oracle_not_ignored(bucket):
    values=[0]*7;values[bucket]=1
    with pytest.raises(ValueError,match='separate witness'):WalletRow(0,QUOTE,tuple(values))


@pytest.mark.parametrize('fault',['future','stale','missing','duplicate'])
def test_common_fx_requires_current_eligible_explicit_sources(fault):
    values=marks()
    if fault=='future':values=(values[0],replace(values[1],available_at_ns=3))
    elif fault=='stale':values=marks(1)
    elif fault=='missing':values=values[:1]
    else:values=(*values,values[1])
    with pytest.raises(ValueError):common_nav(opening(),values,2)


def test_original_opening_wallets_are_not_mutated_and_roster_cannot_be_pooled():
    rows=opening();before=rows
    evaluate(rows,(ReceivedFill(0,1,SpotFill('buy',LEG,'buy',1,300000)),),marks(),opening_at_ns=0,at_ns=2)
    assert rows==before
    with pytest.raises(ValueError):common_nav(rows[:2],marks(),2)
