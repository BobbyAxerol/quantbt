"""Strict strategy startup and explicit compatibility runs."""

from dataclasses import replace
import warnings

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint, RetiredExecutionWarning
from quantbt.core.ohlcv_sequence_notice import sequence_assumptions, warn_legacy_sequence
from quantbt.engines import PortfolioBacktestEngine
from .test_dca_cycle_policy import clock, spec


@pytest.mark.parametrize(
    "name",
    [
        "event_v1",
        "event_lifecycle_v2_next_bar_close",
        "dca_ladder_legacy_v1",
        "dca_ladder_close_ingress_v2",
    ],
)
def test_retired_warning_can_stop_compatibility(name):
    with warnings.catch_warnings():
        warnings.simplefilter("error", RetiredExecutionWarning)
        with pytest.raises(RetiredExecutionWarning, match="RETIRED"):
            warn_legacy_sequence(name)
    assert sequence_assumptions(name)["lifecycle_status"] == "RETIRED"


@pytest.mark.parametrize("alias", ["legacy", "legacy_portfolio", "portfolio", "native_vectorized"])
def test_portfolio_guard_precedes_account(alias):
    engine = PortfolioBacktestEngine(positions={}, closes={}, datetime_index=None, backend=alias, auto_run=False)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RetiredExecutionWarning)
        with pytest.raises(RetiredExecutionWarning, match="RETIRED"):
            engine.run()
    assert engine.result is None


def test_static_guard_covers_even_a_chronological_clock_but_spares_active_profile():
    values = dict(execution_contract=clock(), native_backend="python")
    with warnings.catch_warnings():
        warnings.simplefilter("error", RetiredExecutionWarning)
        with pytest.raises(RetiredExecutionWarning, match="RETIRED"):
            QuantBTEndpoint.native_event_dca_grid(replace(spec(), cycle_policy="static_legacy"), **values)
        QuantBTEndpoint.native_event_dca_grid(spec(), **values)
        assert "lifecycle_status" not in sequence_assumptions("event_lifecycle_v4_chronological")


@pytest.mark.parametrize("backend", ["native_portfolio", "native_vectorized", "legacy_portfolio"])
def test_retired_status_only_belongs_to_compatibility_portfolio(backend):
    dates = pd.date_range("2026-01-01", periods=5, freq="1h", tz="UTC")
    frame = pd.DataFrame(100.0, index=dates, columns=["open", "high", "low", "close"])
    endpoint = QuantBTEndpoint.portfolio(
        backend=backend,
        initial_capital=1000.0,
        alloc_per_trade=100.0,
        fee_rate=0.0,
        use_funding=False,
        hedge_type="signal_notional",
    )
    with warnings.catch_warnings(record=True) as logs:
        warnings.simplefilter("always")
        result = endpoint.backtest(
            data={"A": frame}, positions=pd.DataFrame({"A": [0.0, 1.0, 1.0, 0.0, 0.0]}, index=dates)
        )
    retired = backend != "native_portfolio"
    assert any(issubclass(w.category, RetiredExecutionWarning) for w in logs) == retired
    assert ("retired_execution_model" in result.metadata) == retired
    if backend == "native_vectorized":
        assert result.metadata["ohlcv_execution_assumptions_v1"]["lifecycle_status"] == "RETIRED"
