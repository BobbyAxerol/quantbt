"""Forced close-out orchestration; the account's shared fill commit is authority."""
import math

from ..core.quantity_lattice import signed_grid_value
from ..core.event import ORDER_STATUS_CANCELED
from ..core.orders import OrderCommand
from ..core.schema import OrderSide, OrderType, TimeInForce
from .native_event_commit import commit_execution


def execute_closeout(owner, bar, reason):
    policy = owner.liquidation_execution
    if owner.chronology is None or policy is None:
        raise RuntimeError('actual closeout requires its preflighted chronological policy')
    prices = tuple(map(float, owner._chronology_prices))
    before = float(owner.equity)
    maintenance = float(owner._refresh_close_margin(bar)[1])
    positions = tuple(map(float, owner.current_pos))
    if not all(math.isfinite(v) for v in (*prices, before, maintenance, *positions)) or any(p <= 0. for p in prices):
        raise ValueError('finite observed account state and positive closeout quotes required')
    # Original conditional/entry work is retired before the account-owned exit.
    for state in tuple(owner.pending):
        if owner._is_pending(state):
            owner._cancel_state(bar, state, 'liquidate', ORDER_STATUS_CANCELED, state.command)
    start = owner.fill_count
    for column, symbol in enumerate(owner.symbols):
        book = owner.strategy_inventory
        if book is not None and book.enabled:
            lots = [(strategy, float(lot.quantity)) for (strategy, col), lot in tuple(book.lots.items())
                    if col == column and lot.quantity]
        else:
            lots = [(None, float(owner.current_pos[column]))] if owner.current_pos[column] else []
        for strategy, quantity in lots:
            from ..core.strategy_inventory import ACCOUNT_OWNER
            strategy = None if strategy == ACCOUNT_OWNER else strategy
            side = OrderSide.SELL if quantity > 0 else OrderSide.BUY
            price = prices[column] * (1. + side.sign * owner.slippage)
            notional = float(signed_grid_value(abs(quantity), price, owner.contract_sizes[column], owner.constraints.qty_step[column]))
            ordinary_fee = notional * float(owner.fee_rates[column])
            liquidation_fee = notional * policy.additional_fee_rate
            total_fee = ordinary_fee + liquidation_fee
            if not all(math.isfinite(v) and v >= 0. for v in (notional, ordinary_fee, liquidation_fee, total_fee)) or price <= 0.:
                raise ValueError('nonfinite/nonpositive actual closeout execution')
            identity = f'quantbt-liquidation-{policy.identity[:16]}-{bar}-{owner.command_seq}'
            while identity in owner.id_to_order:
                identity += '-next'
            command = OrderCommand(timestamp=owner.idx[bar], symbol=symbol, side=side,
                order_type=OrderType.MARKET, qty=abs(quantity), tif=TimeInForce.IOC,
                reduce_only=True, order_id=identity, strategy_id=strategy,
                metadata=dict(system_execution='liquidation_closeout_v1', liquidation_reason=int(reason),
                    ordinary_execution_fee=ordinary_fee, additional_liquidation_fee=liquidation_fee))
            state = owner._place_order(bar, command, 'system_liquidation_place')
            if state is None:
                raise RuntimeError('actual forced closeout order was refused by its owning account')
            commit_execution(owner, bar, state, qty=abs(quantity), exec_price=price,
                fee_cost=total_fee, close=prices[column],
                trade_notional=notional, parent_fully_filled=True, fill_reason='liquidation')
    if any(owner.current_pos):
        raise RuntimeError('actual full-quantity closeout left physical inventory')
    pre_writeoff = float(owner.equity)
    if not math.isfinite(pre_writeoff):
        raise ValueError('nonfinite closeout equity cannot receive an insolvency writeoff')
    writeoff = max(0., -pre_writeoff)
    if writeoff:
        journal = owner._bar_outcome_journal
        if journal is not None:
            journal.adjustment(bar=bar, amount=writeoff)
        book = owner.strategy_inventory
        if book is not None:
            book.terminate(prices, pre_writeoff)
        owner.equity += writeoff
        owner._equity_residual = 0.0
    owner.liquidated = True
    owner.liquidation_bar = int(bar)
    owner.liquidation_reason = int(reason)
    owner.actual_fill_groups.clear()
    owner.owned_protection_groups.clear()
    owner.margin_dirty = True
    owner._active_snapshot_dirty = True
    owner._chronology_liquidation = dict(pre_liquidation_equity=before,
        maintenance_margin=maintenance, positions=positions, prices=prices,
        reason=int(reason), **owner._chronology_trace,
        execution_policy=policy.to_metadata(), actual_closeout_fills=owner.fill_count-start,
        equity_after_fills=pre_writeoff, insolvency_writeoff=writeoff,
        residual_equity=float(owner.equity), after_liquidation='halt_account')
    owner._chronology_account_event(bar, 'account_liquidate', owner._chronology_liquidation)
