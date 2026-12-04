"""Exact typed reducer admission; no financial simulation or result inference."""
import math
import numpy as np

_COUNTS = set('''n_symbols trading_days drawdown_count bar_count bar_downside_count bar_win_count bar_loss_count
 daily_points daily_downside_count daily_win_count daily_loss_count daily_dd_run trade_count'''.split())
_ARRAYS = {'prev_positions','long_total','short_total','long_wins','short_wins'}
_TIME = {'last_timestamp_ns','daily_day'}
_OPTIONAL = {'prev_equity','first_equity','daily_close','last_daily_close','peak','daily_peak'}
_NONNEGATIVE = set('''initial_capital max_drawdown drawdown_sum bar_m2 bar_downside_sq bar_gain bar_loss
 bar_win_sum daily_m2 daily_downside_sq daily_gain daily_loss daily_win_sum max_initial_margin max_maintenance_margin'''.split())


def validate_score_data(data):
    from .native_event import _OnlineScoreState
    def need(ok,message):
        if not ok:raise ValueError('callback score state: '+message)
    need(type(data) is dict and set(data)==set(_OnlineScoreState.__slots__),'exact reducer fields')
    for key in _COUNTS:
        value=data[key];need(type(value) is int and 0<=value<(1<<64),'non-bool unsigned counter '+key)
    need(data['n_symbols']>0 and data['trading_days']>0,'positive dimensions/trading calendar')
    value=data['last_observed_bar'];need(type(value) is int and -1<=value<(1<<63),'exact observed bar')
    for key in _TIME:
        value=data[key]
        need(value is None or type(value) is int and -(1<<63)<value<(1<<63),'exact optional clock '+key)
    for key in _ARRAYS:
        value=data[key];dtype=np.float64 if key=='prev_positions' else np.int64
        need(type(value) is np.ndarray and value.dtype==dtype and value.shape==(data['n_symbols'],)
             and np.isfinite(value).all(),'typed symbol array '+key)
        need(key=='prev_positions' or np.all(value>=0),'nonnegative symbol counter '+key)
    runs=data['daily_dd_runs'];need(type(runs) is list and all(type(v) is int and 0<v<(1<<64) for v in runs),'drawdown run counts')
    numbers=set(data)-_COUNTS-_ARRAYS-_TIME-{'last_observed_bar','daily_dd_runs'}
    for key in numbers:
        value=data[key]
        if value is None and key in _OPTIONAL:continue
        need(isinstance(value,(float,np.floating)) and math.isfinite(value),'finite f64 reducer field '+key)
        need(key not in _NONNEGATIVE or value>=0.,'nonnegative reducer field '+key)
    need(data['initial_capital']>0.,'positive opening capital')
    need((data['peak'] is None)==(data['bar_count']==0),'observed peak presence')
    need((data['daily_peak'] is None)==(data['daily_points']==0),'daily peak presence')
    for prefix,maximum in (('bar',data['bar_count']),('daily',max(0,data['daily_points']-1))):
        wins,losses=data[prefix+'_win_count'],data[prefix+'_loss_count']
        need(wins+losses<=maximum and data[prefix+'_downside_count']==losses,'return population counters')
        need(data[prefix+'_win_sum']==data[prefix+'_gain'] and data[prefix+'_loss_sum']==-data[prefix+'_loss'],
             'signed return sums')
    need(data['drawdown_count']<=data['bar_count'],'drawdown population')
    for long,wins in (('long_total','long_wins'),('short_total','short_wins')):
        need(np.all(data[wins]<=data[long]),'symbol win population')
