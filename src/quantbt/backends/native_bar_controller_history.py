"""Validate retained callback history through the existing passive accounting audit."""
import math
import numpy as np
import pandas as pd

from ..core.position_episodes import near
from .native_bar_controller_state import need


def validate_history(owner):
    at = owner.processed_bar
    start = owner.window.start
    length = at - start + 1
    if owner.online_score is not None:
        score = owner.online_score
        need(score.n_symbols == len(owner.symbols) and score.initial_capital == owner.initial_capital,
             "restored score dimensions/capital")
        if length:
            need(score.last_equity == score.prev_equity == owner.equity
                 and score.last_timestamp_ns == int(owner.idx.asi8[at])
                 and np.array_equal(score.prev_positions,owner.current_pos), "restored score/account frontier")
    for path,total in (('fee_path','total_fee'),('funding_path','total_funding'),('turnover_path','total_turnover')):
        values = getattr(owner,path)
        if values is not None:
            near(math.fsum(map(float,values[:length])),getattr(owner,total),'restored callback path '+path)
    if owner.retain_fill_ledger:
        need(len(owner.fills) == owner.fill_count, "complete retained original fill population")
    if owner.retain_event_ledger:
        need(len(owner.events) == owner.event_count, "complete retained original event population")
    if not length or not owner.retain_fill_ledger or owner.equity_path is None:
        return
    from .native_event import NativeEventBackend
    from ..core.results import BacktestResultV2
    from ..core.accounting_contracts import build_native_accounting_audit
    n = length; idx = owner.result_idx[:n]
    costs, turnover = ([[] for _ in range(n)] for _ in range(2))
    for fill in owner.fills:
        bar = int(idx.searchsorted(fill.timestamp))
        need(bar < n and idx[bar] == fill.timestamp and fill.symbol in owner.symbols,
             "retained fill clock/symbol belongs to committed input")
        symbol = owner.symbols.index(fill.symbol)
        costs[bar].append(float(fill.fee))
        turnover[bar].append(abs(float(fill.qty))*float(fill.price)*float(owner.contract_sizes[symbol]))
    for bar in range(n):
        near(math.fsum(costs[bar]),float(owner.fee_path[bar]),'restored fill/fee accounting bar')
        if owner.turnover_path is not None:
            near(math.fsum(turnover[bar]),float(owner.turnover_path[bar]),'restored fill/turnover accounting bar')
    if owner.retain_event_ledger:
        funding = [[] for _ in range(n)]
        for event in owner.events:
            if event.event_name == 'funding_settlement':
                need(type(event.bar) is int and start <= event.bar <= at, "retained funding event frontier")
                funding[event.bar-start].append(float(event.metadata['amount']))
        for bar in range(n):
            near(math.fsum(funding[bar]),float(owner.funding_path[bar]),'restored event/funding accounting bar')
    metadata = dict(observed_total_fill_count=owner.fill_count)
    if owner.liquidation_execution is not None:
        from ..core.capacity_closeout import is_capacity_closeout
        metadata['liquidation_quantity_steps_v1'] = tuple(map(float, owner.constraints.qty_step))
        metadata['liquidation_execution_v1'] = owner.liquidation_execution.to_metadata()
        if is_capacity_closeout(owner.liquidation_execution):
            from .native_capacity_closeout import snapshot
            metadata.update(capacity_liquidation_v2=snapshot(owner),candle_fill_capacity_v1=dict(
                profile=dict(quantities=owner.chronology.fill_capacity.quantities[start:at+1]),
                consumed_total_per_symbol=tuple(map(float, owner._capacity_total))))
        else:
            metadata['chronological_liquidation_v1'] = owner._chronology_liquidation
    result = BacktestResultV2(equity=pd.Series(owner.equity_path[:n],index=idx),
        returns=pd.Series(np.zeros(n),index=idx),symbols=owner.symbols,initial_capital=owner.initial_capital,
        liquidated=owner.liquidated,
        liquidation_bar=owner.liquidation_bar - start if owner.liquidation_bar >= start else -1,
        positions=pd.DataFrame({f'Position_{s}':owner.pos_path[:n,i] for i,s in enumerate(owner.symbols)},index=idx),
        closes=pd.DataFrame({f'Close_{s}':owner.market_arrays.closes[start:at+1,i] for i,s in enumerate(owner.symbols)},index=idx),
        fills=NativeEventBackend._fills_from_reactive_session(owner),
        fees=pd.Series(owner.fee_path[:n],index=idx),funding=pd.Series(owner.funding_path[:n],index=idx),metadata=metadata)
    audit = build_native_accounting_audit(result,contract_sizes=owner.contract_sizes)
    need(audit.invariants['passed'], "restored retained history fails independent accounting: " + repr(audit.invariants))
