"""Continuing mandatory reductions through the existing Python fill commit."""
from copy import deepcopy
import math

from ..core.capacity_closeout import is_capacity_closeout
from ..core.quantity_lattice import signed_grid_value
from ..core.event import ORDER_STATUS_CANCELED
from ..core.orders import OrderCommand
from ..core.schema import OrderSide, OrderType, TimeInForce
from .native_event_commit import commit_execution


def pending(owner):
    state = getattr(owner, '_capacity_closeout', None)
    return state is not None and not state['complete']


def latched(owner):
    return getattr(owner, '_capacity_closeout', None) is not None


def _inventory(owner):
    book = owner.strategy_inventory
    for symbol in range(len(owner.symbols)):
        if book is not None and book.enabled:
            from ..core.strategy_inventory import ACCOUNT_OWNER
            for (strategy, column), lot in tuple(book.lots.items()):
                if column == symbol and lot.quantity:
                    yield None if strategy == ACCOUNT_OWNER else strategy, symbol, float(lot.quantity)
        elif owner.current_pos[symbol]:
            yield None, symbol, float(owner.current_pos[symbol])


def advance(owner, bar, reason):
    """Latch once; attempt only actual remaining capacity at this native point."""
    if not is_capacity_closeout(owner.liquidation_execution):
        raise RuntimeError('continuing closeout needs its explicit V2 policy')
    from .chronological_capacity import configured, available
    if not configured(owner):
        raise RuntimeError('continuing closeout needs its declared shared capacity')
    state = getattr(owner, '_capacity_closeout', None)
    if state is None:
        positions = tuple(map(float, owner.current_pos))
        prices = tuple(map(float, owner._chronology_prices))
        if not any(positions) or not all(math.isfinite(v) for v in (*positions, *prices, owner.equity)):
            raise ValueError('finite actual nonflat liquidation inventory required')
        state = dict(schema='quantbt.capacity-closeout-progress.v2', triggered_bar=int(bar),
                     reason=int(reason), trigger_point=deepcopy(owner._chronology_trace),
                     trigger_positions=positions, trigger_prices=prices,
                     trigger_equity=float(owner.equity), trigger_fill_count=int(owner.fill_count),
                     complete=False, completed_bar=None,
                     last_attempt_bar=None, orders=[], insolvency_writeoff=0.)
        owner._capacity_closeout = state
        for order in tuple(owner.pending):
            if owner._is_pending(order):
                owner._cancel_state(bar, order, 'liquidate', ORDER_STATUS_CANCELED, order.command)
        owner.actual_fill_groups.clear()
        owner.owned_protection_groups.clear()
        owner._chronology_account_event(bar, 'account_liquidation_pending', snapshot(owner))
    if state['complete'] or state['last_attempt_bar'] == bar:
        return
    state['last_attempt_bar'] = int(bar)
    policy = owner.liquidation_execution
    for strategy, column, inventory in _inventory(owner):
        quantity = min(abs(inventory), available(owner, column))
        if quantity == 0.:
            continue
        side = OrderSide.SELL if inventory > 0. else OrderSide.BUY
        quote = float(owner._chronology_prices[column])
        price = quote * (1. + side.sign * owner.slippage)
        turnover = float(signed_grid_value(quantity, price, owner.contract_sizes[column], owner.constraints.qty_step[column]))
        ordinary = turnover * float(owner.fee_rates[column])
        additional = turnover * policy.additional_fee_rate
        if not all(math.isfinite(v) and v >= 0. for v in (quantity, price, turnover, ordinary, additional)) or price == 0.:
            raise ValueError('invalid actual capacity closeout fill/cost')
        if len(state['orders']) >= 16384:
            raise ValueError('continuing closeout exceeds16384 committed system orders')
        identity = f'quantbt-capacity-liquidation-{policy.identity[:16]}-{len(state["orders"])}'
        while identity in owner.id_to_order:
            identity += '-next'
        command = OrderCommand(timestamp=owner.idx[bar], symbol=owner.symbols[column], side=side,
            order_type=OrderType.MARKET, qty=quantity, tif=TimeInForce.IOC, reduce_only=True,
            order_id=identity, strategy_id=strategy,
            metadata=dict(system_execution='liquidation_closeout_v2', liquidation_reason=state['reason'],
                ordinary_execution_fee=ordinary, additional_liquidation_fee=additional))
        order = owner._place_order(bar, command, 'system_liquidation_place')
        if order is None:
            raise RuntimeError('account refused its preflighted mandatory capacity reduction')
        commit_execution(owner, bar, order, qty=quantity, exec_price=price, fee_cost=ordinary+additional,
                         close=quote, trade_notional=turnover, parent_fully_filled=True,
                         fill_reason='liquidation')
        state['orders'].append(dict(bar=int(bar), order_id=identity, strategy_id=strategy,
            symbol=column, side=side.sign, quantity=quantity, price=price, ordinary_fee=ordinary,
            additional_fee=additional, turnover=turnover, point=deepcopy(owner._chronology_trace)))
    if any(owner.current_pos):
        return
    raw = float(owner.equity)
    if not math.isfinite(raw):
        raise ValueError('nonfinite flat equity cannot receive a liquidation writeoff')
    credit = max(0., -raw)
    if credit:
        if owner._bar_outcome_journal is not None:
            owner._bar_outcome_journal.adjustment(bar=bar, amount=credit)
        if owner.strategy_inventory is not None:
            owner.strategy_inventory.terminate(owner._chronology_prices, raw)
        owner.equity += credit
        owner._equity_residual = 0.0
    state.update(complete=True, completed_bar=int(bar), insolvency_writeoff=credit,
                 equity_after_final_fills=raw)
    owner.liquidated = True
    owner.liquidation_bar = int(bar)
    owner.liquidation_reason = state['reason']
    owner.margin_dirty = True
    owner._active_snapshot_dirty = True
    owner._chronology_liquidation = snapshot(owner)
    owner._chronology_account_event(bar, 'account_liquidate', owner._chronology_liquidation)


def snapshot(owner):
    state = getattr(owner, '_capacity_closeout', None)
    if state is None:
        return None
    if state.get('native_origin') == 'COMMITTED_FULLSESSION_V2':
        return dict(deepcopy(state),execution_policy=owner.liquidation_execution.to_metadata(),
                    report_time_financial_executions=0)
    return dict(deepcopy(state), remaining_positions=tuple(map(float, owner.current_pos)),
                current_equity=float(owner.equity),
                execution_policy=owner.liquidation_execution.to_metadata(),
                report_time_financial_executions=0)
