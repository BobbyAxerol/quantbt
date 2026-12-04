"""Regression for the actually accepted boolean score counter, without finance."""
import numpy as np
import pytest
from quantbt.backends.native_event import _OnlineScoreState
from quantbt.backends.native_bar_controller_state import _score_capture,score_restore


def data():return _score_capture(_OnlineScoreState(1000.,1))


def test_pristine_reducer_sentinels_roundtrip_without_observations():
    original=data();restored=score_restore(original)
    assert restored.bar_count==0 and restored.peak==-np.inf and restored.daily_peak==-np.inf
    assert original['peak'] is None and original['daily_peak'] is None


@pytest.mark.parametrize('field',['bar_count','daily_points','bar_win_count','bar_loss_count','trade_count','n_symbols','trading_days'])
def test_boolean_counter_cannot_enter_restored_score(field):
    snapshot=data();snapshot[field]=True
    with pytest.raises(ValueError,match='non-bool'):score_restore(snapshot)


@pytest.mark.parametrize('field,value',[
 ('bar_count',-1),('trading_days',0),('last_timestamp_ns',True),('bar_mean',float('nan')),
 ('bar_m2',-1.),('daily_dd_runs',[0]),('prev_positions',np.zeros(2)),('long_wins',np.ones(1,dtype=np.int64)),
 ('bar_win_count',1),('peak',1.),('daily_peak',1.),('bar_gain',1.)])
def test_inconsistent_or_untyped_reducer_state_is_refused(field,value):
    snapshot=data();snapshot[field]=value
    with pytest.raises(ValueError):score_restore(snapshot)


def test_valid_observed_reducer_keeps_every_numeric_state_field():
    original=_OnlineScoreState(1000.,1)
    original.observe(60_000_000_000,1000.,np.array([0.]),0.,0.)
    original.observe(120_000_000_000,999.,np.array([1.]),10.,.5)
    snapshot=_score_capture(original);restored=score_restore(snapshot)
    for name in original.__slots__:
        a,b=getattr(original,name),getattr(restored,name)
        assert np.array_equal(a,b) if isinstance(a,np.ndarray) else a==b
