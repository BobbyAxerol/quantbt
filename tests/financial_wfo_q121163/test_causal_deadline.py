"""Meta-off financial studies cannot backdate a slow selection."""
from types import SimpleNamespace

import pandas as pd
import pytest

from quantbt.core import financial_wfo_clock as clocks
from . import test_public_runtime as fixture


def fold():
    return SimpleNamespace(fold_id=3,train_index=pd.DatetimeIndex(["2022-01-01T00:00Z"]),
        test_index=pd.DatetimeIndex(["2022-01-01T01:00Z"]))


@pytest.mark.parametrize("elapsed",[3600.,3601.])
def test_exact_action_frontier_is_already_too_late(monkeypatch,elapsed):
    ticks = iter((10.,10.+elapsed))
    monkeypatch.setattr(clocks.time,"monotonic",lambda:next(ticks))
    deadline = clocks.FinancialCausalDeadlineV1()
    deadline.begin(fold())
    with pytest.raises(ValueError,match="too late"):
        deadline.seal(fold())
    assert deadline.records[-1]["completed_at_ns"] >= deadline.records[-1]["first_permitted_action_ns"]


def test_meta_off_actual_shared_scheduler_checks_deadline_before_oos_execution(monkeypatch):
    from quantbt.backends.financial_wfo_scorer import FinancialWfoEndpointScorerV1
    original = FinancialWfoEndpointScorerV1.seal_causal_fold
    calls = []
    def force_late(self,value):
        self._deadline._started -= 3601.
        calls.append(value.fold_id)
        return original(self,value)
    monkeypatch.setattr(FinancialWfoEndpointScorerV1,"seal_causal_fold",force_late)
    fixture.BUILDS.clear()
    with pytest.raises(ValueError,match="too late"):
        fixture.run(mode="mode_4_is_only_robust")
    assert calls == [0]
    assert not any(getattr(value,"account_role","") == "continuous_deployment" for value in fixture.BUILDS)
