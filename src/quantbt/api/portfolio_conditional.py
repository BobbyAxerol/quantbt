"""Lower close-observed targets into the existing prepared event-order route."""
from dataclasses import replace
import numpy as np
import pandas as pd
from ..core.orders import OrderCommand
from ..core.schema import OrderSide,OrderType
from ..core.portfolio_conditional import PortfolioTargetV1

def lower_targets(spec,targets,index,symbols):
    if isinstance(targets,dict):targets=pd.DataFrame(targets)
    if (not isinstance(targets, pd.DataFrame) or not targets.index.equals(index)
            or not targets.columns.is_unique or set(targets.columns) != set(symbols)):
        raise ValueError("conditional targets require the exact OHLCV calendar and matching symbol columns")
    raw = targets.loc[:, list(symbols)].to_numpy(dtype=object)
    if any(isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating))
           for value in raw.flat):
        raise ValueError("conditional targets must be real numbers")
    values = np.asarray(raw, dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError("conditional targets must be finite; no implicit fill")
    rows=[];previous={}
    for observed in range(len(index)-1):
        for column, symbol in enumerate(symbols):
            value = float(values[observed, column])
            if spec.reentry=='on_target_change' and previous.get(symbol)==value:continue
            previous[symbol]=value;identifier=f'portfolio-target-{observed}-{symbol}'
            rows.append(OrderCommand(timestamp=index[observed+1],symbol=symbol,
                side=OrderSide.BUY if value>=0 else OrderSide.SELL,
                order_type=OrderType.MARKET if spec.limit_offset_pct is None else OrderType.LIMIT,
                qty=1.,price=None if spec.limit_offset_pct is None else 1.,order_id=identifier,
                strategy_id=spec.strategy_id,group_id=identifier,owned_protection=spec.protection,
                portfolio_target=PortfolioTargetV1(value,spec.basis,spec.limit_offset_pct),
                metadata={'target_observed_timestamp_ns':int(index[observed].value)}))
    return tuple(rows)

def run_conditional_portfolio(endpoint,data,positions,datetime_index,symbols):
    if not isinstance(data,dict) or not data:raise ValueError('conditional portfolio needs {symbol: OHLCV}')
    if set(symbols) != set(data):
        raise ValueError("conditional portfolio data and symbols must contain the same keys")
    index = data[symbols[0]].index
    if datetime_index is not None and not pd.DatetimeIndex(datetime_index).equals(index):
        raise ValueError('conditional portfolio calendar cannot be overridden')
    spec=endpoint.config.portfolio_execution
    commands=lower_targets(spec,positions,index,symbols)
    route=type(endpoint)(replace(endpoint.config,mode='orders',portfolio_execution=None,
        execution_contract=spec.chronology,event_engine_version='v2',symbols=symbols))
    result=route._run_orders(data,None,commands,index,symbols)
    endpoint.engine=route.engine;endpoint.result=result
    result.metadata['portfolio_conditional_v1']=spec.to_metadata()
    result.metadata["portfolio_conditional_v1"]["symbols"] = list(symbols)
    result.metadata['portfolio_conditional_v1']['last_close_observation']='no_next_bar_no_execution'
    return result
