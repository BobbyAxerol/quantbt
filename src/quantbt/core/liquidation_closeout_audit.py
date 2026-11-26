"""Independent forced-fill liquidation audit; no engine or mutable account."""
import math
import numpy as np


def audit_closeout(result, *, point, bar, index, symbols, multipliers,
                   fills, positions, realized, fees, funding, tolerance):
    def near(actual, expected, label):
        if not np.allclose(actual, expected, rtol=0, atol=tolerance):
            raise ValueError('executed liquidation '+label+' fails independent accounting')
    policy = result.metadata['liquidation_execution_v1']
    if point.get('execution_policy') != policy or policy.get('schema') != 'quantbt.liquidation-closeout.v1':
        raise ValueError('executed liquidation policy witness mismatch')
    quotes = np.asarray(point['prices'], dtype=float)
    held = np.asarray(point['positions'], dtype=float)
    if (quotes.shape != (len(symbols),) or held.shape != quotes.shape
            or not np.isfinite(quotes).all() or not np.isfinite(held).all() or np.any(quotes<=0)
            or point['close_timestamp_ns'] != int(index[bar].value)):
        raise ValueError('executed liquidation inventory/clock witness invalid')
    forced = [f for f in fills if f.metadata.get('system_execution')=='liquidation_closeout_v1']
    if not forced or len(forced)!=point['actual_closeout_fills']:
        raise ValueError('executed liquidation requires its complete actual forced fills')
    delta = np.zeros(len(symbols)); effect=0.; total_fee=0.
    for fill in forced:
        col = symbols.index(str(fill.symbol))
        ordinary=float(fill.metadata['ordinary_execution_fee'])
        additional=float(fill.metadata['additional_liquidation_fee'])
        if any(not math.isfinite(v) or v<0 for v in (ordinary,additional,fill.fee)):
            raise ValueError('executed liquidation fee witness invalid')
        near(fill.fee,ordinary+additional,'execution fee components')
        near(additional,abs(fill.signed_qty)*fill.price*multipliers[col]*policy['additional_fee_rate'],'additional fee')
        delta[col]+=fill.signed_qty
        effect+=fill.signed_qty*(quotes[col]-fill.price)*multipliers[col]-fill.fee
        total_fee+=fill.fee
    near(delta,-held,'forced inventory closure')
    near(positions[bar],0.,'flat executed inventory')
    raw=float(result.initial_capital)+realized[bar].sum()-fees[bar]-funding[bar]
    before=raw-effect;writeoff=max(0.,-raw);residual=raw+writeoff
    near(point['pre_liquidation_equity'],before,'pre-close equity')
    near(point['equity_after_fills'],raw,'actual fill cash')
    near(point['insolvency_writeoff'],writeoff,'separate insolvency credit')
    near(point['residual_equity'],residual,'residual equity')
    return writeoff,dict(bar=bar,timestamp=index[bar],model='actual_fill_closeout_v1',
        reason_code=int(point['reason']),liquidation_cost=0.,residual_equity=residual,
        pre_liquidation_equity=before,equity_after_fills=raw,actual_closeout_fills=len(forced),
        actual_execution_fees=total_fee,insolvency_writeoff=writeoff,
        attribution_kind='executed_closeout_with_separate_insolvency_writeoff',
        allocation_is_exchange_fee=False,allocation_contract='separate_limited_liability_writeoff_v1')
