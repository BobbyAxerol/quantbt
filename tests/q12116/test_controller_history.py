"""Independent history audit rejects shifted costs even with identical totals."""
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest

from quantbt.backends.native_bar_controller_history import validate_history
from quantbt.backends.native_reactive_window import ReactiveWindowV1
from quantbt.core.reactive import NativeFillEvent
from .test_native_capacity_closeout_facts import literal_result
from quantbt.core.capacity_closeout import LiquidationCloseoutV2
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.candle_capacity import CandleFillCapacityV1


def owner(start=0):
    result=literal_result(True);state=dict(result.metadata['capacity_liquidation_v2'])
    state['native_origin']='COMMITTED_FULLSESSION_V2';state['trigger_fill_count']=None
    fills=[NativeFillEvent(timestamp=f.timestamp,symbol=f.symbol,side=f.side,qty=f.qty,
        price=f.price,fee=f.fee,order_id=f.order_id,metadata=f.metadata) for f in result.fills]
    result_idx = result.equity.index
    prefix = pd.to_datetime(tuple(range(10 - 10 * start, 10, 10)), unit="ns", utc=True)
    idx = prefix.append(result_idx)
    close_values = np.concatenate((np.full((start, 1), 100.), result.closes.to_numpy()))
    return SimpleNamespace(processed_bar=start+3,online_score=None,idx=idx,result_idx=result_idx,
        window=ReactiveWindowV1.resolve(len(idx), start_bar=start),
        symbols=result.symbols,initial_capital=30.,equity=0.,total_fee=1.6,total_funding=.75,total_turnover=360.,
        fee_path=result.fees.to_numpy().copy(),funding_path=result.funding.to_numpy().copy(),turnover_path=None,
        retain_fill_ledger=True,retain_event_ledger=False,fills=fills,events=[],fill_count=3,event_count=0,
        equity_path=result.equity.to_numpy().copy(),pos_path=result.positions.to_numpy().copy(),
        market_arrays=SimpleNamespace(closes=close_values),contract_sizes=np.ones(1),constraints=SimpleNamespace(qty_step=np.ones(1)),
        liquidated=True,liquidation_bar=start+3,liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=.01),
        chronology=ChronologicalOHLCV1(tuple(range(-10 * start, 40, 10)),'OHLC',
            fill_capacity=CandleFillCapacityV1(((9.,),) * start + ((0.,),(2.,),(1.,),(1.,)))),
        _capacity_closeout=state,_capacity_total=np.array([4.]))


@pytest.mark.parametrize("start", [0, 2])
def test_actual_complete_history_without_outcome_capture_still_audits(start):
    value=owner(start);validate_history(value)
    assert value._capacity_closeout['trigger_fill_count'] is None


@pytest.mark.parametrize("start", [0, 2])
def test_shifting_fee_between_bars_cannot_hide_behind_unchanged_total(start):
    value=owner(start);value.fee_path[0]+=.1;value.fee_path[2]-=.1
    assert value.fee_path.sum()==pytest.approx(1.6)
    with pytest.raises((ValueError,AssertionError),match='accounting'):
        validate_history(value)
