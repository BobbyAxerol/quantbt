"""Active peers precede newly activated children; waiting OCO stays canceled."""
from __future__ import annotations

import pandas as pd
import pytest

from quantbt.backends.native_event import NativeEventBackend, NativeEventConfig
from quantbt.core.event import ORDER_STATUS_CANCELED, ORDER_STATUS_FILLED
from quantbt.core.event_contracts import EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE, EVENT_LIFECYCLE_V3_NEXT_OPEN
from quantbt.core.orders import OrderActivationPolicy, OrderCommand
from quantbt.core.schema import AccountConfig, ExecutionConfig, OrderSide, OrderType


CLOCKS = [EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE, EVENT_LIFECYCLE_V3_NEXT_OPEN]
CASES = ['child_before', 'active_peer', 'nested_child', 'waiting_oco', 'sibling_oco', 'untriggered_parent']


class FrontierSchedule:
    def __init__(self, schedule):
        self.schedule = schedule
        self.observed = {}

    def initialize(self, context):
        return ()

    def on_bar_close(self, context):
        self.observed[context.bar_index] = tuple(fill.order_id for fill in context.fills_this_bar)
        return self.schedule.get(context.bar_index+1, ())

    def finalize(self, context):
        return ()


def fixture(case, side):
    index = pd.date_range('2026-01-01', periods=6, freq='1h', tz='UTC')
    frame = pd.DataFrame({'open':100., 'high':101., 'low':99., 'close':100., 'volume':1000.}, index=index)
    buy = OrderSide.BUY if side > 0 else OrderSide.SELL
    sell = OrderSide.SELL if side > 0 else OrderSide.BUY

    def command(name, *, bar=1, direction=buy, parent=None, oco=None, reduce=False, limit=None):
        return OrderCommand(timestamp=index[bar], symbol='BTC', side=direction,
            order_type=OrderType.MARKET if limit is None else OrderType.LIMIT, qty=1., price=limit,
            reduce_only=reduce, order_id=name, parent_order_id=parent, oco_group_id=oco,
            activation_policy=OrderActivationPolicy.ON_PARENT_FIRST_FILL if parent else OrderActivationPolicy.IMMEDIATE)

    parent = command('parent')
    child = command('child', direction=sell, parent='parent', reduce=True)
    if case == 'child_before':
        schedule = {1:(child,parent)}
    elif case == 'active_peer':
        # Child-after-parent catches a naive full-range continuation that cuts in before peer.
        schedule = {1:(parent,child,command('peer', direction=sell, reduce=True))}
    elif case == 'nested_child':
        schedule = {1:(command('grandchild',parent='child'),child,parent)}
    elif case == 'waiting_oco':
        schedule = {1:(command('waiting',direction=sell,parent='later',oco='g',reduce=True),
                       command('peer',oco='g')),
                    2:(command('later',bar=2),)}
    elif case == 'sibling_oco':
        schedule = {1:(command('first',direction=sell,parent='parent',oco='g',reduce=True),
                       command('second',direction=sell,parent='parent',oco='g',reduce=True),parent)}
    elif case == 'untriggered_parent':
        schedule = {1:(child,command('parent',limit=50. if side>0 else 150.))}
    else:
        raise ValueError('closed frontier fixture roster')
    return frame, schedule


def run_case(case, clock, mode, side=1):
    frame, schedule = fixture(case, side)
    backend = NativeEventBackend(NativeEventConfig(
        account=AccountConfig(initial_capital=20_000.,leverage=3.),
        execution=ExecutionConfig(slippage_bps=0.),fee_rate=.0004,use_funding=False,
        native_backend='python',reactive_kernel_mode='single_pass',audit_mode='native_trace',
        execution_contract=clock,diagnostics=True))
    kwargs = dict(datetime_index=frame.index,
        **{name+'s':{'BTC':frame[name]} for name in ('open','high','low','close')},symbols=['BTC'])
    strategy = None
    if mode == 'static':
        result = backend.run_order_commands(commands=tuple(c for row in schedule.values() for c in row), **kwargs)
    else:
        assert mode == 'reactive'
        strategy = FrontierSchedule(schedule)
        result = backend.run_strategy(strategy=strategy,**kwargs)
        assert result.metadata['reactive_static_replay_count'] == 0
    return result,strategy


def expected(case):
    return {
        'child_before':(['parent','child'],[1,1],0.,{}),
        'active_peer':(['parent','peer'],[1,1],0.,{'child':True}),
        'nested_child':(['parent','child','grandchild'],[1,1,1],1.,{}),
        'waiting_oco':(['peer','later'],[1,2],2.,{'waiting':True}),
        'sibling_oco':(['parent','first'],[1,1],0.,{'second':True}),
        'untriggered_parent':([],[],0.,{}),
    }[case]


@pytest.mark.parametrize('case', CASES)
@pytest.mark.parametrize('clock',CLOCKS)
@pytest.mark.parametrize('mode',['static','reactive'])
@pytest.mark.parametrize('side',[1,-1],ids=['long','short'])
def test_matching_frontier_literal_finance_and_feedback(case,clock,mode,side):
    result,strategy=run_case(case,clock,mode,side)
    names,bars,position,canceled=expected(case)
    assert [fill.order_id for fill in result.fills] == names
    assert [result.equity.index.get_loc(fill.timestamp) for fill in result.fills] == bars
    assert [fill.qty for fill in result.fills] == [1.]*len(names)
    assert [fill.price for fill in result.fills] == [100.]*len(names)
    assert [fill.fee for fill in result.fills] == [.04]*len(names)
    assert result.positions['Position_BTC'].iloc[-1] == side*position
    assert result.equity.iloc[-1] == pytest.approx(20_000.-.04*len(names),abs=1e-9)
    assert result.fees.sum() == pytest.approx(.04*len(names),abs=1e-12)
    assert not result.liquidated
    report=result.metadata['command_report'].set_index('order_id')
    if mode == 'static':
        ledger=result.metadata['compact_fill_ledger']
        assert [ledger.id_values[int(code)] for code in ledger.order_id_code] == names
        assert ledger.bar.tolist() == bars
    for name in names:
        assert int(report.loc[name,'status']) == ORDER_STATUS_FILLED
    for name in canceled:
        assert int(report.loc[name,'status']) == ORDER_STATUS_CANCELED
        assert not bool(report.loc[name,'active'])
    if strategy is not None:
        for bar in range(len(result.equity)):
            assert strategy.observed[bar] == tuple(name for name,when in zip(names,bars) if when==bar)
