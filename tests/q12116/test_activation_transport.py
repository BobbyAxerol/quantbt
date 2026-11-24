"""Final assembly carries typed activation; default routes remain separate."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.core.reactive import NativeStrategyContext
from quantbt.walkforward import WalkForwardFold
from quantbt.wfo_execution import WfoExecutionWindow,_FoldCallbacks,assemble_final_execution
from tests.q12116.activation_handoff_fixtures import activation_window

def test_final_execution_assembly_preserves_typed_activation_without_constructing_actors():
    window,tape,created=activation_window();idx=window.index
    folds=(WalkForwardFold(0,idx[0],idx[0],idx[1],idx[2],idx[:1],idx[1:3]),
        WalkForwardFold(1,idx[0],idx[2],idx[3],idx[4],idx[:3],idx[3:5]))
    diagnostic=tuple(WfoExecutionWindow('event_driven',f.test_index,strategy_factory=lambda:None) for f in folds)
    adapter=SimpleNamespace(assemble_wfo_execution=lambda request:window)
    result,metadata=assemble_final_execution(adapter,route='event_driven',index=idx,folds=folds,
        params_by_fold={0:{'qty':1},1:{'qty':3}},windows=diagnostic,
        data=pd.DataFrame({'close':100.},index=idx))
    assert result.callback_activation is window.callback_activation and result.index.equals(idx)
    assert metadata['wfo_execution_assembly']['scope']=='final_only'
    assert not created and not tape

def test_typed_activation_dispatch_rejects_backward_callbacks():
    window,_,_=activation_window();scheduler=_FoldCallbacks(window)
    def context(bar):
        return NativeStrategyContext(bar_index=bar,timestamp=window.index[bar],
            **{k:np.array([100.]) for k in ('open','high','low','close','volume')},
            equity=1000.,available_equity=1000.,initial_margin=0.,maintenance_margin=0.,
            positions={'X':0.},fills_this_bar=(),order_events_this_bar=(),active_orders=(),
            liquidated=False,symbols=('X',))
    scheduler.on_bar_close(context(0));scheduler.on_bar_close(context(1))
    with pytest.raises(ValueError,match='clock cannot move backwards'):
        scheduler.on_bar_close(context(0))

def test_activation_clock_equality_is_eligible_not_one_bar_late():
    window,_,_=activation_window(ready='2026-01-02T02:00:00Z')
    parts,_=window.callback_activation.bind(window.index,WfoExecutionWindow)
    assert parts[1].index[0]==window.index[2]
