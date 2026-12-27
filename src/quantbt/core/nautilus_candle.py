"""Declared candle-vertex quote model for the existing optional engine."""
from dataclasses import dataclass, field
import math
from .event_chronology_contract import ChronologicalOHLCV1

@dataclass(frozen=True)
class NautilusCandleExecutionV1:
    chronology: ChronologicalOHLCV1
    quote_size: float = 1000.
    max_vertices: int = 16384
    price_ceiling: float | None = None
    settlement_pulses: int = 8
    price_grid_policy: str = field(default="strict", kw_only=True)

    def __post_init__(self):
        if type(self.chronology) is not ChronologicalOHLCV1:raise TypeError('typed opening clocks/path required')
        if type(self.price_grid_policy) is not str or self.price_grid_policy not in ("strict", "round_to_tick"):
            raise ValueError("price_grid_policy must be 'strict' or 'round_to_tick'")
        if self.chronology.fill_capacity is not None:
            raise NotImplementedError('Nautilus vertex profile has full eligible quotes; CandleFillCapacityV1 is not transported')
        if isinstance(self.quote_size,bool) or not math.isfinite(self.quote_size) or self.quote_size<=0.:
            raise ValueError('predeclared positive quote size required')
        if type(self.settlement_pulses) is not int or not 2<=self.settlement_pulses<=64:
            raise ValueError('bounded settlement pulses from2to64 required')
        if type(self.max_vertices) is not int or not 0<self.max_vertices<=1_000_000:
            raise ValueError('bounded positive vertex limit required')
        if self.price_ceiling is not None and (isinstance(self.price_ceiling,bool)
                or not math.isfinite(self.price_ceiling) or self.price_ceiling<=0.):
            raise ValueError('predeclared positive scenario price ceiling required')
    def to_metadata(self):return dict(schema='nautilus-candle-vertices-v1',
        path=self.chronology.path,opening_ns=self.chronology.opening_ns,
        price_model='four_discrete_vertex_quotes_with_gaps',price_grid_policy=self.price_grid_policy,
        observed_ticks=False,spread=0.,
        quote_size=self.quote_size,max_vertices=self.max_vertices,settlement_pulses=self.settlement_pulses,
        settlement_model='predeclared_identical_quote_pulses_no_interpolation',
        native_reduce_only_autoresize=False,reduce_authority='actual_shared_owner_inventory_before_submit_and_after_every_fill',
        gtd_authority='native_clock_deadline_cancel_ack_before_later_quotes_equal_quote_deadline_refused',quantity_model='predeclared_full_eligible',
        future_observed_bar_volume_used=False,command_timestamp='effective_bar_close_label',
        opening_quote_offset_ns='1+symbol_rank',extreme_offsets='one_third_and_two_thirds_plus_symbol_rank',
        close_quote_timestamp='close_label',symbol_order='input_order_with_native_sequence_retained',
        native_message_queue=False,latency_ns=0,fees='native_instrument_maker_taker',
        trigger_source='modeled_bid_ask_at_equal_bid_and_ask',
        marketable_stops='native_immediate_execution_at_current_quote',
        resting_limit_fills='native_maker_limit_price',within_quote_order='native_bid_before_ask_snapshot_price_order',
        protection_reprice='native_cancel_ack_then_replace_loses_priority',
        risk='fully_collateralized_predeclared_price_envelope',price_ceiling=self.price_ceiling,
        protection='actual_owned_fill_vwap',generated_protection_price_model='native_tick_from_actual_owned_vwap',
        cancel_authority='actual_native_terminal_ack')

def plan_vertex_quotes(data,symbols,profile):
    """Finite immutable feed plan; no optional engine import or account state."""
    import numpy as np
    import pandas as pd
    if not isinstance(data,dict) or set(data)!=set(symbols) or not symbols:
        raise ValueError('vertex profile needs exact per-symbol OHLCV frames')
    index=pd.DatetimeIndex(data[symbols[0]].index)
    if index.tz is None or str(index.tz)!='UTC' or not index.is_monotonic_increasing or not index.is_unique:
        raise ValueError('one strictly ordered UTC close calendar required')
    index=index.as_unit('ns');n=len(index);count=len(symbols)*(1+4*max(0,n-1)*profile.settlement_pulses)
    if n<2 or count>profile.max_vertices:raise ValueError('vertex forecast exceeds the finite profile')
    opening=profile.chronology.opening_ns
    if len(opening)!=n:raise ValueError('opening clocks must align with every close')
    for b in range(n):
        if opening[b]>=int(index.asi8[b]) or (b and opening[b]<int(index.asi8[b-1])):
            raise ValueError('opening clocks overlap prior closes or follow their own close')
        if int(index.asi8[b])-opening[b]<12*len(symbols)*profile.settlement_pulses:raise ValueError('bar too short for ordered model frontiers')
    for symbol in symbols:
        frame=data[symbol]
        if (not isinstance(frame.index, pd.DatetimeIndex) or not frame.index.as_unit('ns').equals(index)
                or not {'open','high','low','close'}.issubset(frame.columns)):
            raise ValueError('exact aligned full OHLCV required for each instrument')
        values=frame[['open','high','low','close']].to_numpy(dtype=float)
        if not np.isfinite(values).all() or np.any(values<=0.):raise ValueError('positive finite candle prices required')
        o,h,l,c=values.T
        if np.any(h<np.maximum(o,c)) or np.any(l>np.minimum(o,c)) or np.any(h<l):raise ValueError('invalid candle geometry')
    rows=[]
    for rank,symbol in enumerate(symbols):rows.append((int(index.asi8[0]),0,symbol,'CLOSE',float(data[symbol].close.iloc[0])))
    phases=('OPEN','HIGH','LOW','CLOSE') if profile.chronology.path=='OHLC' else ('OPEN','LOW','HIGH','CLOSE')
    keys={'OPEN':'open','HIGH':'high','LOW':'low','CLOSE':'close'}
    for bar in range(1,n):
        width=int(index.asi8[bar])-opening[bar]
        for phase_no,phase in enumerate(phases):
            for pulse in range(profile.settlement_pulses):
                last=pulse==profile.settlement_pulses-1
                for rank,symbol in enumerate(symbols):
                    offset=pulse*len(symbols)+rank
                    timestamp=(opening[bar]+1+offset if phase_no==0
                        else int(index.asi8[bar])-(profile.settlement_pulses-1-pulse)*len(symbols) if phase_no==3
                        else opening[bar]+phase_no*width//3+offset)
                    label=phase if (phase=='OPEN' and pulse==0 or phase=='CLOSE' and last or phase in ('HIGH','LOW') and last) else phase+'_SETTLE'
                    rows.append((timestamp,bar,symbol,label,float(data[symbol][keys[phase]].iloc[bar])))
    return index,tuple(rows)
