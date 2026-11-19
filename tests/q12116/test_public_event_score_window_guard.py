"""Actual public preflight; a spy prohibits creating any account/session."""
import numpy as np
import pandas as pd
import pytest

from quantbt import AccountConfig
from quantbt.backends.native_event import NativeEventBackend, NativeEventConfig, NativeEventScoreRequirements
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1


class Strategy:
    def __init__(self): self.callbacks = 0
    def on_bar_close(self, context):
        self.callbacks += 1
        return ()


def inputs(contract):
    idx = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC")
    if contract == "chronological":
        contract = ChronologicalOHLCV1(tuple(int(value) for value in idx.asi8 - 3_600_000_000_000), "OHLC")
    backend = NativeEventBackend(NativeEventConfig(account=AccountConfig(initial_capital=1000.0),
        fee_rate=0.0, use_funding=False, native_backend="python", execution_contract=contract,
        reactive_kernel_mode="single_pass", reactive_runtime="legacy_python_loop", audit_mode="native_trace"))
    values = {"A": pd.Series(np.full(4, 100.0), index=idx)}
    kwargs = dict(datetime_index=idx, closes=values, highs=values, lows=values, opens=values,
        symbols=["A"], execution_mode="fast", score_requirements=NativeEventScoreRequirements.scalar_score_contract())
    return backend, kwargs


@pytest.mark.parametrize("contract", ["event_lifecycle_v2_next_bar_close", "event_lifecycle_v3_next_open", "chronological"])
@pytest.mark.parametrize("start,end", [(1, None), (0, 3), (1, 3)])
def test_unimplemented_legacy_callback_window_rejects_instead_of_scoring_whole_tape(monkeypatch, contract, start, end):
    backend, kwargs = inputs(contract); strategy = Strategy(); sessions = []
    def forbidden(**kw):
        sessions.append(kw)
        raise AssertionError("account creation is forbidden in this preflight test")
    monkeypatch.setattr(backend, "_create_reactive_session", forbidden)
    with pytest.raises(NotImplementedError, match="legacy_python_loop does not support non-full prepared windows"):
        backend.run_strategy_score(strategy=strategy, _start_bar=start, _end_bar=end, **kwargs)
    assert not sessions and strategy.callbacks == 0


@pytest.mark.parametrize("contract", ["event_lifecycle_v2_next_bar_close", "event_lifecycle_v3_next_open", "chronological"])
def test_full_window_still_reaches_the_same_session_factory_without_running_it(monkeypatch, contract):
    backend, kwargs = inputs(contract); strategy = Strategy(); sessions = []
    def stopped(**kw):
        sessions.append(kw)
        raise RuntimeError("fixture: stop before account construction")
    monkeypatch.setattr(backend, "_create_reactive_session", stopped)
    with pytest.raises(RuntimeError, match="fixture: stop before account construction"):
        backend.run_strategy_score(strategy=strategy, _start_bar=0, _end_bar=4, **kwargs)
    assert len(sessions) == 1 and strategy.callbacks == 0
