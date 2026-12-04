"""Pure metric reduction from declared observations; no financial execution."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from tests.native_event.contract.scalar_report_assertions import COLD_REPORT_KEYS, assert_scalar_report_parity

from quantbt.backends.native_event import NativeEventBackend, NativeEventScoreRequirements, _OnlineScoreState
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1, EVENT_LIFECYCLE_V4_CHRONOLOGICAL
from quantbt.metrics.performance import compute_performance_metrics


@pytest.mark.parametrize("frequency", ("h", "D", "3D"))
@pytest.mark.parametrize("marks", ((1000., 1010., 990., 1020., 1015.), (1000.,)*5))
def test_streaming_v4_keeps_numeric_scores_distinct_from_cold_report_fields(frequency, marks):
    idx = pd.date_range("2024-01-01", periods=len(marks), freq=frequency, tz="UTC")
    positions = np.array([[0.], [1.], [1.], [-1.], [0.]])
    online = _OnlineScoreState(1000., 1)
    for stamp, equity, position in zip(idx, marks, positions):
        online.observe(stamp, equity, position, 0., 0.)
    session = SimpleNamespace(idx=idx, chronology=ChronologicalOHLCV1(tuple(int(t.value)-1 for t in idx), "OHLC"),
        event_contract=EVENT_LIFECYCLE_V4_CHRONOLOGICAL, equity_path=None, pos_path=None, fee_path=None,
        funding_path=None, initial_margin_path=None, maintenance_margin_path=None,
        online_score=online, current_pos=positions[-1], initial_capital=1000., fill_count=0, event_count=0,
        rejected_count=0, canceled_count=0, liquidated=False, liquidation_bar=-1)
    actual = NativeEventBackend._reactive_session_score_result(session=session, symbol_list=["A"],
        leverages=np.ones(1), requirements=NativeEventScoreRequirements(need_trade_stats=True),
        trading_days=365, metadata={})
    equity = np.asarray(marks)
    returns = np.r_[0., equity[1:]/equity[:-1]-1]
    expected = compute_performance_metrics(timestamps=idx, equity=equity, returns=returns,
        positions=positions, symbols=("A",), initial_capital=1000.)
    audit = SimpleNamespace(full_report=lambda: expected, equity=pd.Series(equity, index=idx),
        returns=pd.Series(returns, index=idx))
    assert_scalar_report_parity(actual.metrics, audit, atol=1e-9)
    assert not COLD_REPORT_KEYS.intersection(actual.metrics)
    assert expected["position_state_count"] == actual.metrics["num_trades"] == 4
