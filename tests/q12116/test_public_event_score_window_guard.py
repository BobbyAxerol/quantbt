"""Window routing preflight; a spy prohibits creating any account/session."""
from dataclasses import replace
import numpy as np
import pandas as pd
import pytest

from quantbt import AccountConfig
from quantbt.backends.native_event import NativeEventBackend, NativeEventConfig, NativeEventScoreRequirements
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.event_contracts import EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE, EVENT_LIFECYCLE_V3_NEXT_OPEN
from quantbt.core.runtime_governance import RuntimeBudgetError, RuntimeBudgetV1


WINDOW_CLOCKS = (EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE, EVENT_LIFECYCLE_V3_NEXT_OPEN, "chronological")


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


@pytest.mark.parametrize("contract", WINDOW_CLOCKS)
@pytest.mark.parametrize("start,end", [(1, None), (0, 3), (1, 3)])
def test_legacy_callback_window_routes_exact_bounds_to_same_session_factory(monkeypatch, contract, start, end):
    if contract == EVENT_LIFECYCLE_V3_NEXT_OPEN:
        with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
            inputs(contract)
        return
    backend, kwargs = inputs(contract); strategy = Strategy(); sessions = []
    def forbidden(**kw):
        sessions.append(kw)
        raise RuntimeError("fixture: stop before account construction")
    monkeypatch.setattr(backend, "_create_reactive_session", forbidden)
    with pytest.raises(RuntimeError, match="fixture: stop before account construction"):
        backend.run_strategy_score(strategy=strategy, _start_bar=start, _end_bar=end, **kwargs)
    assert len(sessions) == 1 and strategy.callbacks == 0
    assert sessions[0]["start_bar"] == start
    assert sessions[0]["end_bar"] == (4 if end is None else end)


@pytest.mark.parametrize("contract", WINDOW_CLOCKS)
def test_full_window_still_reaches_the_same_session_factory_without_running_it(monkeypatch, contract):
    if contract == EVENT_LIFECYCLE_V3_NEXT_OPEN:
        with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
            inputs(contract)
        return
    backend, kwargs = inputs(contract); strategy = Strategy(); sessions = []
    def stopped(**kw):
        sessions.append(kw)
        raise RuntimeError("fixture: stop before account construction")
    monkeypatch.setattr(backend, "_create_reactive_session", stopped)
    with pytest.raises(RuntimeError, match="fixture: stop before account construction"):
        backend.run_strategy_score(strategy=strategy, _start_bar=0, _end_bar=4, **kwargs)
    assert len(sessions) == 1 and strategy.callbacks == 0
    assert "start_bar" not in sessions[0] and "end_bar" not in sessions[0]


@pytest.mark.parametrize("start,end", [(True, 3), (1.2, 3), (1, False), (1, 3.5), (-1, 3), (2, 2), (1, 5)])
def test_invalid_bounds_reject_before_account(monkeypatch, start, end):
    backend, kwargs = inputs("event_lifecycle_v2_next_bar_close")
    monkeypatch.setattr(backend, "_create_reactive_session", lambda **kw: pytest.fail("account forbidden"))
    with pytest.raises((TypeError, ValueError)):
        backend.run_strategy_score(strategy=Strategy(), _start_bar=start, _end_bar=end, **kwargs)


@pytest.mark.parametrize("audit_mode", ["verify_against_oracle", "dual_run_sampled"])
def test_nonfull_callback_windows_refuse_hidden_replay(monkeypatch, audit_mode):
    backend, kwargs = inputs("event_lifecycle_v2_next_bar_close")
    backend = NativeEventBackend(replace(backend.config, audit_mode=audit_mode))
    monkeypatch.setattr(backend, "_create_reactive_session", lambda **kw: pytest.fail("account forbidden"))
    with pytest.raises(NotImplementedError, match="without hidden replay"):
        backend.run_strategy_score(strategy=Strategy(), _start_bar=1, _end_bar=3, **kwargs)


def test_window_bar_budget_uses_requested_horizon_before_account(monkeypatch):
    backend, kwargs = inputs("event_lifecycle_v2_next_bar_close")
    backend = NativeEventBackend(replace(backend.config, runtime_budget=RuntimeBudgetV1(max_bars=2)))
    monkeypatch.setattr(backend, "_create_reactive_session", lambda **kw: pytest.fail("account forbidden"))
    with pytest.raises(RuntimeBudgetError) as error:
        backend.run_strategy_score(strategy=Strategy(), _start_bar=1, _end_bar=4, **kwargs)
    assert error.value.code == "MAX_BARS"
