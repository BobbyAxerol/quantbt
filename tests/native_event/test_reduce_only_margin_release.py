"""Pure reductions pay fees from solvent equity, not locked initial margin."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, OrderCommand, OrderSide, OrderType, QuantBTEndpoint, TimeInForce
from quantbt.backends.native_event import NativeEventBackend, NativeEventConfig
from quantbt.core.event import _event_margin_allows_fill
from quantbt.core.schema import AccountConfig

from .conftest import ScheduledCommandStrategy, run_reactive


def scenario(*, quantity=190., reduce_only=True, extra_side=OrderSide.BUY,
             close_type=OrderType.MARKET, open_price=110.):
    idx=pd.date_range('2024-01-01',periods=4,freq='h',tz='UTC')
    close=pd.Series([100.,100.,110.,110.],index=idx)
    frame=pd.DataFrame(dict(open=close,high=close,low=close,close=close,volume=10000.),index=idx)
    frame.loc[idx[2],'open']=open_price
    frame.loc[idx[2],'high']=max(110.,open_price)
    frame.loc[idx[2],'low']=min(110.,open_price)
    extra=dict(trigger_price=open_price) if close_type==OrderType.STOP_MARKET else {}
    commands=(OrderCommand(timestamp=idx[1],symbol='BTC',side=OrderSide.SELL,
        order_type=OrderType.MARKET,qty=190.,tif=TimeInForce.IOC,order_id='entry'),
        OrderCommand(timestamp=idx[2],symbol='BTC',side=extra_side,order_type=close_type,
        qty=quantity,reduce_only=reduce_only,tif=TimeInForce.IOC,order_id='exit',**extra))
    return frame,commands


def execute(kind,frame,commands,*,execution_contract='event_lifecycle_v2_next_bar_close'):
    if kind=='callback_python':
        schedule={i:[replace(command,timestamp=frame.index[i])] for i,command in enumerate(commands)}
        return run_reactive('single_pass',ScheduledCommandStrategy(schedule),data=frame,
            initial_capital=20000.,leverage=1.,fee_rate=.0004,native_backend='python',
            execution_contract=execution_contract)
    backend=NativeEventBackend(NativeEventConfig(account=AccountConfig(initial_capital=20000.,leverage=1.),
        fee_rate=.0004,use_funding=False,native_backend='rust' if kind=='rust' else 'python',
        execution_contract=execution_contract))
    return backend.run_order_commands(frame.index,commands,{'BTC':frame.close},{'BTC':frame.high},
        {'BTC':frame.low},opens={'BTC':frame.open},symbols=['BTC'])


@pytest.mark.parametrize('kind',['numba','callback_python','rust'])
@pytest.mark.parametrize('quantity',[10.,190.,1000.])
def test_solvent_full_partial_and_clipped_reduction_with_negative_free_margin(kind,quantity):
    frame,commands=scenario(quantity=quantity)
    result=execute(kind,frame,commands)
    actual=min(quantity,190.)
    assert len(result.fills)==2
    assert result.fills[-1].qty==pytest.approx(actual)
    assert result.positions.iloc[-1,0]==pytest.approx(-190.+actual)
    assert result.equity.iloc[-1]==pytest.approx(18092.4-actual*110*.0004)
    assert not result.liquidated


@pytest.mark.parametrize('kind',['numba','callback_python','rust'])
@pytest.mark.parametrize('side,quantity',[(OrderSide.SELL,1.),(OrderSide.BUY,300.),(OrderSide.BUY,190.)])
def test_non_reduce_only_increase_reversal_and_legacy_reduction_keep_original_gate(kind,side,quantity):
    frame,commands=scenario(quantity=quantity,reduce_only=False,extra_side=side)
    result=execute(kind,frame,commands)
    assert len(result.fills)==1
    assert result.positions.iloc[-1,0]==pytest.approx(-190.)
    assert result.equity.iloc[-1]==pytest.approx(18092.4)


@pytest.mark.parametrize("kind", ("static_python", "callback_python", "static_rust"))
def test_fee_affordability_uses_actual_fill_price_equity(kind):
    frame,commands=scenario(open_price=90.)
    openings = (frame.index - pd.Timedelta("30min")).as_unit("ns")
    callback = kind == "callback_python"
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(tuple(openings.asi8), "OHLC"),
        input_mode="strategy" if callback else "orders",
        backend="rust" if kind == "static_rust" else "python",
        initial_capital=20_000., leverage=1., fee_rate=.0004, use_funding=False, profile="audit",
    )
    if callback:
        schedule = {i: [replace(command, timestamp=frame.index[i])] for i, command in enumerate(commands)}
        inputs = {"strategy": ScheduledCommandStrategy(schedule)}
    else:
        inputs = {"order_commands": commands}
    result = endpoint.simulate(data=frame, symbols=["BTC"], **inputs)
    assert len(result.fills)==2 and result.fills[-1].price==pytest.approx(90.)
    assert result.fills[-1].fee == pytest.approx(6.84)
    assert result.positions.iloc[-1,0]==pytest.approx(0.)
    assert result.equity.iloc[-1]==pytest.approx(20000.-7.6+1900.-6.84)


@pytest.mark.parametrize('kind',['numba','callback_python','rust'])
def test_protective_stop_can_release_locked_margin(kind):
    frame,commands=scenario(close_type=OrderType.STOP_MARKET)
    result=execute(kind,frame,commands)
    assert len(result.fills)==2
    assert result.positions.iloc[-1,0]==pytest.approx(0.)
    assert result.equity.iloc[-1]==pytest.approx(18084.04)


@pytest.mark.parametrize("compiled", [False, True])
def test_insolvent_fee_and_reversal_do_not_receive_a_reduction_exemption(compiled):
    check = _event_margin_allows_fill if compiled else _event_margin_allows_fill.py_func
    account = AccountConfig(initial_capital=20_000.0, leverage=1.0)
    short_notional = 190.0 * 110.0
    position = dict(
        reduce_only=True, current=-190.0, current_initial_margin=short_notional / account.leverage,
        close=110.0, exec_price=110.0, contract_size=1.0,
        maintenance=short_notional * account.maintenance_ratio, maint_ratio=account.maintenance_ratio,
    )
    assert not check(delta=190.0, equity=1.0, required=8.36, fee_cost=8.36, **position)
    assert not check(delta=300.0, equity=18_092.4, required=13.2, fee_cost=13.2, **position)
    assert check(delta=10.0, equity=18_092.4, required=0.44, fee_cost=0.44, **position)


def test_numba_python_and_rust_account_paths_match():
    frame,commands=scenario()
    results=[execute(k,frame,commands) for k in ('numba','callback_python','rust')]
    for other in results[1:]:
        for field in ('equity','positions','fees','funding','margin'):
            np.testing.assert_allclose(np.asarray(getattr(results[0],field)),
                                       np.asarray(getattr(other,field)),rtol=0,atol=1e-10)
