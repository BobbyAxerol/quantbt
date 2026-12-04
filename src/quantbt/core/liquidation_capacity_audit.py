"""Independent passive audit of committed capacity-limited liquidation fills."""
import math
import numpy as np


def audit_capacity_closeout(result, *, index, symbols, multipliers, fills_by_bar,
                            positions, realized, fees, funding, tolerance):
    def require(ok, label):
        if not ok:
            raise ValueError('capacity liquidation ' + label + ' fails independent accounting')

    def near(actual, expected, label):
        require(np.allclose(actual, expected, rtol=0, atol=tolerance), label)

    policy = result.metadata['liquidation_execution_v1']
    require(policy.get('schema') == 'quantbt.liquidation-closeout.v2', 'policy version')
    state = result.metadata.get('capacity_liquidation_v2')
    ordered = [(bar, fill) for bar, fills in sorted(fills_by_bar.items()) for fill in fills]
    forced = [(bar, fill) for bar, fill in ordered
              if fill.metadata.get('system_execution') == 'liquidation_closeout_v2']
    credit = np.zeros(len(index), dtype=float)
    if state is None:
        require(not forced and not result.liquidated, 'absence of an actual trigger')
        return credit, []
    require(state['schema'] == 'quantbt.capacity-closeout-progress.v2'
            and state['execution_policy'] == policy, 'original progress/policy binding')
    require(type(state['reason']) is int and state['reason'] in (1,2,3), 'original trigger reason')
    trigger = state['triggered_bar']
    require(type(trigger) is int and 0 <= trigger < len(index), 'trigger frontier')
    require(type(state['complete']) is bool and state['complete'] == bool(result.liquidated), 'completion authority')
    start = state['trigger_fill_count']
    population_authority = 'native_trigger_fill_count'
    if start is None:
        # This is an independent ledger audit, not automatic outcome authority.
        # Match the complete actual fill population before locating its forced
        # suffix. Keep the missing native count unchanged in the source metadata.
        observed = result.metadata.get('observed_total_fill_count')
        require(type(observed) is int and observed == len(ordered),
                'complete observed fill population without outcome capture')
        start = len(ordered) - len(forced)
        population_authority = 'complete_fill_ledger_and_observed_native_total'
    require(type(start) is int and 0 <= start <= len(ordered), 'actual pre-trigger fill count')
    require(all(fill.metadata.get('system_execution') == 'liquidation_closeout_v2'
                for _, fill in ordered[start:]), 'ordinary fills after a latched obligation')
    require(all(fill.metadata.get('system_execution') != 'liquidation_closeout_v2'
                for _, fill in ordered[:start]), 'forced fills before the retained prefix frontier')
    records = state['orders']
    require(len(records) == len(forced) <= 16384, 'complete actual forced-fill population')
    require(len({r['order_id'] for r in records}) == len(records), 'unique system orders')
    for row, (bar, fill) in zip(records, forced, strict=True):
        column = symbols.index(str(fill.symbol))
        require(row['bar'] == bar >= trigger and row['order_id'] == fill.order_id
                and row['symbol'] == column and row['side'] == fill.side.sign, 'actual system identity/side/frontier')
        require(row['strategy_id'] == fill.metadata.get('strategy_id'), 'actual inventory owner')
        near(row['quantity'], abs(fill.signed_qty), 'actual committed quantity')
        near(row['price'], fill.price, 'actual execution price')
        turnover = abs(fill.signed_qty) * fill.price * multipliers[column]
        near(row['turnover'], turnover, 'actual turnover')
        ordinary, additional = row['ordinary_fee'], row['additional_fee']
        require(all(math.isfinite(v) and v >= 0. for v in (ordinary, additional)), 'finite fee components')
        near(additional, turnover * policy['additional_fee_rate'], 'additional fee')
        near(fill.fee, ordinary + additional, 'once-only total execution fee')
        near(fill.metadata['ordinary_execution_fee'], ordinary, 'original ordinary fee witness')
        near(fill.metadata['additional_liquidation_fee'], additional, 'original additional fee witness')
    quantities = result.metadata['candle_fill_capacity_v1']['profile']['quantities']
    consumed = np.zeros((len(index), len(symbols)))
    running = np.zeros(len(symbols))
    for bar, fill in ordered:
        column = symbols.index(str(fill.symbol))
        amount = float(fill.signed_qty)
        quantity_tolerance = 8 * math.ulp(max(abs(running[column]), abs(amount)))
        if fill.metadata.get('system_execution') == 'liquidation_closeout_v2':
            require(running[column] != 0. and (running[column] > 0.) != (amount > 0.)
                    and abs(amount) <= abs(running[column]) + quantity_tolerance, 'actual reducing inventory')
        running[column] += amount
        if abs(running[column]) <= quantity_tolerance:
            running[column] = 0.
        consumed[bar, column] += abs(amount)
    capacity = np.asarray(quantities, dtype=float)
    require(capacity.shape == consumed.shape, 'complete shared capacity shape')
    for used, cap in zip(consumed.ravel(), capacity.ravel(), strict=True):
        require(used <= cap + 8 * math.ulp(max(used, cap)), 'shared ordinary plus mandatory capacity')
    near(consumed.sum(axis=0), result.metadata['candle_fill_capacity_v1']['consumed_total_per_symbol'],
         'actual complete capacity population')
    near(state['remaining_positions'], positions[-1], 'unfilled inventory retention')
    near(state['current_equity'], result.equity.iloc[-1], 'current equity retention')
    if not state['complete']:
        require(state['completed_bar'] is None and state['insolvency_writeoff'] == 0.
                and np.any(positions[-1] != 0.), 'pending inventory without premature debt discharge')
        return credit, [dict(bar=trigger, timestamp=index[trigger], model='capacity_closeout_v2',
            status='PENDING_ACTUAL_REDUCTIONS', actual_closeout_fills=len(forced),
            fill_population_authority=population_authority,
            insolvency_writeoff=0., remaining_positions=list(map(float, positions[-1])))]
    final = state['completed_bar']
    require(type(final) is int and trigger <= final < len(index)
            and final == int(result.liquidation_bar), 'actual flat completion frontier')
    require(forced and forced[-1][0] == final and not np.any(positions[final:]), 'final actual exit population')
    raw = float(result.initial_capital) + realized[final].sum() - fees[final] - funding[final]
    writeoff = max(0., -raw)
    near(state['equity_after_final_fills'], raw, 'pre-writeoff cash')
    near(state['insolvency_writeoff'], writeoff, 'once-only flat inventory credit')
    near(result.equity.iloc[final:], raw + writeoff, 'halted actual residual')
    credit[final] = writeoff
    return credit, [dict(bar=final, timestamp=index[final], model='capacity_closeout_v2',
        status='COMPLETE_ACTUAL_FLAT_INVENTORY', triggered_bar=trigger,
        fill_population_authority=population_authority,
        actual_closeout_fills=len(forced), equity_after_fills=float(raw),
        insolvency_writeoff=float(writeoff), residual_equity=float(raw + writeoff),
        reason_code=state['reason'],liquidation_cost=0.,
        actual_execution_fees=sum(fill.fee for _,fill in forced),
        attribution_kind='executed_closeout_with_separate_insolvency_writeoff',
        allocation_contract='separate_limited_liability_writeoff_v1',allocation_is_exchange_fee=False)]
