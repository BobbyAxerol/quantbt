"""The one committed-fill path for ordinary and forced linear executions."""
from ..core.equity_accumulation import post_fill
from ..core.quantity_lattice import signed_grid_value
from ..core.event import ORDER_STATUS_FILLED
from ..core.venue_command import snapshot_metadata
from ..core.reactive import NativeFillEvent


def commit_execution(owner, bar, state, *, qty, exec_price, fee_cost, close,
                     trade_notional, parent_fully_filled, fill_reason='fill'):
    from .chronological_capacity import validate_commit
    validate_commit(owner,state,float(qty))
    command = state.command
    delta = qty * command.side.sign
    cs = float(owner.contract_sizes[state.symbol_col])
    step = float(owner.constraints.qty_step[state.symbol_col])
    if owner._bar_outcome_journal is not None:
        owner._bar_outcome_journal.fill(bar=bar, symbol=state.symbol_col,
            before=float(owner.current_pos[state.symbol_col]), quantity=float(delta),
            price=float(exec_price), fee=float(fee_cost), reason=fill_reason)
    pnl = signed_grid_value(
        delta, close - float(exec_price), cs, step if owner.chronology is not None else 0.)
    owner.equity, owner._equity_residual = post_fill(
        owner.equity, owner._equity_residual, float(pnl), float(fee_cost), owner.chronology is not None)
    owner.current_pos[state.symbol_col] += delta
    if owner.chronology is not None and step>0.:
        from ..core.quantity_lattice import normalize_lot_quantity
        owner.current_pos[state.symbol_col]=normalize_lot_quantity(float(owner.current_pos[state.symbol_col]),step)
    if owner.strategy_inventory is not None:
        owner.strategy_inventory.fill(strategy_id=command.strategy_id,symbol=state.symbol_col,
            delta=float(delta),price=float(exec_price),fee=float(fee_cost),bar=bar,order_id=command.order_id)
    owner.margin_dirty = True
    if owner.fee_path is not None:
        owner.fee_path[owner.window.local(bar)] += fee_cost
    if owner.turnover_path is not None:
        owner.turnover_path[owner.window.local(bar)] += trade_notional
    owner.total_fee += float(fee_cost)
    owner.total_turnover += float(trade_notional)
    from .chronological_capacity import commit as commit_capacity,update_state
    commit_capacity(owner,state,float(qty))
    update_state(owner,state,float(qty),float(exec_price),float(fee_cost))
    if state.parent_facts is not None:
        state.parent_facts.ever_filled = True
        state.parent_facts.full_fill_reached = parent_fully_filled
    fill = None
    if owner.emit_context_fills or owner.retain_fill_ledger:
        fill = NativeFillEvent(
            timestamp=owner.idx[bar],
            symbol=command.symbol or owner.symbols[state.symbol_col],
            side=command.side,
            qty=float(qty),
            price=float(exec_price),
            fee=float(fee_cost),
            order_id=command.order_id,
            tag=command.tag,
            campaign_id=command.metadata.get("campaign_id"),
            cycle_id=command.metadata.get("cycle_id"),
            level_id=command.metadata.get("level_id"),
            parent_order_id=command.parent_order_id,
            oco_group_id=command.oco_group_id,
            metadata={**snapshot_metadata(command), **owner._chronology_trace,
                      **({'strategy_id':command.strategy_id} if command.strategy_id is not None else {}),
                      **({"chronological_event_sequence": owner.event_count} if owner.chronology is not None else {})},
        )
    if owner.emit_context_fills:
        owner.fills_by_bar.setdefault(bar, []).append(fill)
    owner.fill_count += 1
    if owner.retain_fill_ledger and fill is not None:
        owner.fills.append(fill)
    owner._event(bar, command, "fill", state.status)
    if state.status==ORDER_STATUS_FILLED:owner._terminalize_state(state)
    return fill
