"""Replacement-child activation identifies the parent, not the replaced target."""
from dataclasses import replace

import pytest

from quantbt.core.orders import OrderAction, OrderActivationPolicy, OrderCommand
from quantbt.core.event import ORDER_STATUS_PENDING
from quantbt.core.schema import OrderSide, OrderType
from .test_parent_outcomes import CLOCKS, fixture, run_schedule


@pytest.mark.parametrize('clock', CLOCKS)
@pytest.mark.parametrize('mode', ['static', 'reactive'])
@pytest.mark.parametrize('timing', ['late', 'waiting'])
def test_replacement_child_activation_reports_resolved_parent(clock, mode, timing):
    frame, _ = fixture('late_full')
    idx = frame.index
    pending = OrderCommand(timestamp=idx[1], symbol='BTC', side=OrderSide.BUY,
                           order_type=OrderType.LIMIT, qty=1., price=50., order_id='old')
    parent = replace(pending, timestamp=idx[1 if timing == 'late' else 4],
                     order_type=OrderType.MARKET, price=None, order_id='parent')
    child = replace(pending, timestamp=idx[3], action=OrderAction.REPLACE,
                    side=OrderSide.SELL, order_type=OrderType.MARKET, price=None,
                    target_order_id='old', order_id='child', parent_order_id='parent',
                    activation_policy=OrderActivationPolicy.ON_PARENT_FULL_FILL, reduce_only=True)
    schedule = {1: (pending,), 3: (child,)}
    when = 1 if timing == 'late' else 4
    schedule[when] = (*schedule.get(when, ()), parent)
    result = run_schedule(frame, schedule, clock, mode)
    assert [fill.order_id for fill in result.fills] == ['parent', 'child']
    assert [result.equity.index.get_loc(fill.timestamp) for fill in result.fills] == [when, 3 if timing == 'late' else 4]
    assert [fill.qty for fill in result.fills] == [1., 1.]
    assert result.equity.iloc[-1] == pytest.approx(19_999.92, abs=1e-9)
    assert result.positions['Position_BTC'].iloc[-1] == 0.
    events = result.metadata['order_events']
    activated = events[(events['order_id'] == 'child') & (events['event_name'] == 'activate')]
    assert activated['target_order_id'].tolist() == ['parent']
    replaced = events[(events['order_id'] == 'child') & (events['event_name'] == 'replace')
                      & (events['status'] == ORDER_STATUS_PENDING)]
    assert replaced['target_order_id'].tolist() == ['old']
