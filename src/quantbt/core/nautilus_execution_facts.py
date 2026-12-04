"""Immutable committed optional-engine facts shared with outcome producers."""
from dataclasses import dataclass
import math
from numbers import Real
from decimal import Decimal
from .native_money import NativeCashChangeV1

@dataclass(frozen=True)
class NautilusExecutionFactV1:
    timestamp_ns: int
    instrument_id: str
    signed_quantity: float
    price: float
    commission: float
    commission_currency: str
    client_order_id: str
    trade_id: str
    liquidity: str
    strategy_id: str | None = None
    group_id: str | None = None
    requested_order_id: str | None = None
    cash_change: NativeCashChangeV1 | None = None
    def __post_init__(self):
        if (isinstance(self.timestamp_ns,bool) or not isinstance(self.timestamp_ns,int)
                or not self.instrument_id or not self.client_order_id or not self.trade_id):
            raise ValueError('execution requires actual timestamp/instrument/order/trade identity')
        if (any(isinstance(x,bool) or not isinstance(x,Real) or not math.isfinite(x)
                for x in (self.signed_quantity,self.price,self.commission))
                or self.signed_quantity==0. or self.price<=0. or self.commission<0.):
            raise ValueError('finite execution quantity/price and nonnegative commission required')
        if self.liquidity not in ('MAKER','TAKER'):raise ValueError('actual execution liquidity role required')
        if not isinstance(self.commission_currency,str) or not self.commission_currency:
            raise ValueError('actual commission currency required')
        if self.cash_change is not None and (type(self.cash_change) is not NativeCashChangeV1
                or Decimal(str(self.commission)) != Decimal(self.cash_change.commission)):
            raise ValueError('native wallet commission witness differs from actual fill')

@dataclass(frozen=True)
class NautilusExecutionFactsV1:
    rows: tuple[NautilusExecutionFactV1,...]
    overflow: NautilusExecutionFactV1 | None = None
    observed_count: int | None = None
    details_retained: bool = True
    def __post_init__(self):
        if type(self.rows) is not tuple or any(type(x) is not NautilusExecutionFactV1 for x in self.rows):
            raise TypeError('execution facts require an immutable typed tuple')
        if self.overflow is not None and type(self.overflow) is not NautilusExecutionFactV1:
            raise TypeError('typed actual overflow fact required')
        if type(self.details_retained) is not bool:raise TypeError('explicit retention boolean required')
        count=len(self.rows)+(self.overflow is not None)
        if self.observed_count is not None and (type(self.observed_count) is not int or self.observed_count<count
                or self.details_retained and self.observed_count!=count):raise ValueError('execution coverage count mismatch')
        if not self.details_retained and self.rows:raise ValueError('score execution tape must not retain audit rows')
        keys=[(x.instrument_id,x.trade_id) for x in self.rows]
        if len(keys)!=len(set(keys)):raise ValueError('duplicate actual execution identity')
        if any(a.timestamp_ns>b.timestamp_ns for a,b in zip(self.rows,self.rows[1:])):
            raise ValueError('actual execution facts must preserve committed time order')
        cash=[getattr(row,'cash_change',None) for row in self.rows]
        if any(x is not None for x in cash):
            if any(type(x) is not NativeCashChangeV1 for x in cash):
                raise ValueError('complete per-execution native cash witnesses required')
            if any(Decimal(a.wallet_after)!=Decimal(b.wallet_before) or a.precision!=b.precision
                   for a,b in zip(cash,cash[1:])):
                raise ValueError('native wallet witness chain is discontinuous')
    def table(self):
        import pandas as pd
        if not self.details_retained:raise ValueError('execution details were not retained by the selected profile')
        if self.overflow is not None:raise ValueError('overflowed execution tape cannot certify a complete result')
        columns=['instrument_id','side','filled_qty','avg_px','commissions','ts_last',
            'client_order_id','trade_id','execution_sequence','commission_currency']
        return pd.DataFrame([dict(instrument_id=x.instrument_id,side='BUY' if x.signed_quantity>0 else 'SELL',
            filled_qty=abs(x.signed_quantity),avg_px=x.price,commissions=x.commission,
            ts_last=pd.Timestamp(x.timestamp_ns,unit='ns',tz='UTC'),client_order_id=x.client_order_id,
            trade_id=x.trade_id,execution_sequence=i,commission_currency=x.commission_currency)
            for i,x in enumerate(self.rows)],columns=columns)
    def fills(self,calendar,symbols):
        import numpy as np
        from .orders import Fill
        from .schema import OrderSide,LiquiditySide
        if self.overflow is not None or not self.details_retained:raise ValueError('incomplete execution tape')
        result=[]
        for i,x in enumerate(self.rows):
            if x.instrument_id not in symbols:raise ValueError('execution instrument outside result universe')
            bar=int(np.searchsorted(calendar.asi8,x.timestamp_ns,side='left'))
            if bar>=len(calendar):raise ValueError('execution occurs after the requested close calendar')
            result.append(Fill(timestamp=calendar[bar],symbol=x.instrument_id,
                side=OrderSide.BUY if x.signed_quantity>0 else OrderSide.SELL,qty=abs(x.signed_quantity),
                price=x.price,fee=x.commission,order_id=x.requested_order_id or x.client_order_id,
                trade_id=x.trade_id,liquidity=LiquiditySide.MAKER if x.liquidity=='MAKER' else LiquiditySide.TAKER,
                metadata=dict(source='nautilus_committed_execution_v1',actual_execution_timestamp_ns=x.timestamp_ns,
                    native_client_order_id=x.client_order_id,execution_sequence=i,strategy_id=x.strategy_id,group_id=x.group_id,
                    commission_currency=x.commission_currency,timestamp_semantics='close_label_actual_ns_retained')))
        return result
