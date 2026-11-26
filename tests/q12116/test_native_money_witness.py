"""Literal native monetary observations, with no account or matcher execution."""
from dataclasses import replace
import pytest
from quantbt.core.native_money import NativeCashChangeV1,NativeMoneyObserverV1,validate_money_quantization
from quantbt.core.nautilus_execution_facts import NautilusExecutionFactV1,NautilusExecutionFactsV1
from quantbt.core.strategy_inventory import StrategyInventoryBook


def fact(q,p,fee,before,after,owner,index):
    return NautilusExecutionFactV1(index,'A',q,p,fee,'USDT',str(index),str(index),'TAKER',
        strategy_id=owner,cash_change=NativeCashChangeV1(before,after,str(fee),8))


def test_native_wallet_witness_and_owner_currency_rounding_do_not_invent_pnl():
    rows=[fact(1.,100.,.018,'1000','999.982','alpha',1),
        fact(2.,99.,.03564,'999.982','999.94636','beta',2),
        fact(-1.,102.,.01836,'999.94636','1002.59466667','alpha',3),
        fact(-1.,103.,.01854,'1002.59466667','1006.24279334','beta',4)]
    assert len(NautilusExecutionFactsV1(tuple(rows)).rows)==4
    observer=NativeMoneyObserverV1(['A'],[.001],8)
    inventory=StrategyInventoryBook(['A'],[1.],quantity_steps=[.001]);inventory.enable()
    for row in rows:
        observer.fill(row,symbol=0,bar=row.timestamp_ns)
        inventory.fill(strategy_id=row.strategy_id,symbol=0,delta=row.signed_quantity,
            price=row.price,fee=row.commission,bar=row.timestamp_ns,order_id=row.client_order_id)
    observer.mark(prices=[100.],native_unrealized=[.66666667],inventory=inventory)
    actual=inventory.snapshot(prices=[100.],account_positions=[1.],account_pnl=6.90946001)
    assert abs(actual['total_net_pnl']-6.90946001)<1e-12
    assert actual['native_currency_rounding'][0][1]>0.
    with pytest.raises(ValueError,match='quantization'):
        observer.mark(prices=[100.],native_unrealized=[.66666668],inventory=inventory)
    bad=replace(rows[-1],cash_change=NativeCashChangeV1('1002','1006.24279334','.01854',8))
    with pytest.raises(ValueError,match='discontinuous'):
        NautilusExecutionFactsV1(tuple(rows[:-1]+[bad]))


@pytest.mark.parametrize('actual,ideal',[(2.66666667,8./3.),(-2.66666667,-8./3.),(0.,0.)])
def test_half_currency_unit_has_an_explicit_finite_lattice(actual,ideal):
    assert validate_money_quantization(actual,ideal,8)==actual


@pytest.mark.parametrize('actual,ideal',[(1e-8,0.),(.123456789,.123456789),(float('nan'),0.)])
def test_quantization_cannot_accept_an_arbitrary_equity_residual(actual,ideal):
    with pytest.raises(ValueError):validate_money_quantization(actual,ideal,8)


def test_fill_commission_and_actual_wallet_witness_must_agree():
    good=fact(1.,100.,.018,'1000','999.982','alpha',1)
    with pytest.raises(ValueError,match='commission'):
        replace(good,cash_change=NativeCashChangeV1('1000','999.982','.019',8))
