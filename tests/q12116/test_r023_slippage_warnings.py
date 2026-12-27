"""AG-R023: a slippage setting that a route cannot apply is reported at the caller's line."""
import warnings

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint

IDX = pd.date_range("2026-01-01", periods=3, freq="4h", tz="UTC")
BARS = pd.DataFrame({c: [100.0, 100.0, 110.0] for c in ("open", "high", "low", "close")}, index=IDX).assign(volume=1e6)
FILLS = pd.DataFrame({"bar_index": [1, 2], "side": [1, -1], "qty": [10.0, 10.0], "price": [100.0, 108.0]})


def _caught(call):
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        value = call()
    return value, [w for w in seen if "slippage" in str(w.message)]


@pytest.mark.parametrize("factory,owner", [
    (lambda **k: QuantBTEndpoint.fill_replay(**k), "supplied fills"),
    (lambda **k: QuantBTEndpoint.nautilus_validation(**k), "Nautilus matcher"),
])
def test_routes_with_their_own_prices_report_both_spellings(factory, owner):
    for costs in (dict(slippage_bps=10.0), dict(slippage=0.001)):
        _, seen = _caught(lambda: factory(initial_capital=10_000.0, **costs))
        assert len(seen) == 1 and seen[0].category is UserWarning
        assert owner in str(seen[0].message)
        # Moving to slippage_bps would not help here, so the message must not advise it.
        assert "Pass `slippage_bps`" not in str(seen[0].message)
        assert seen[0].filename == __file__
    for costs in ({}, dict(slippage_bps=0.0), dict(slippage=0.0)):
        assert _caught(lambda: factory(initial_capital=10_000.0, **costs))[1] == []


def test_options_do_not_recommend_a_setting_they_refuse():
    _, seen = _caught(lambda: QuantBTEndpoint.options(initial_capital=10_000.0, slippage=0.001))
    assert len(seen) == 1 and "option_execution" in str(seen[0].message)
    assert "Pass `slippage_bps`" not in str(seen[0].message)


@pytest.mark.parametrize("factory", [
    lambda: QuantBTEndpoint.signal_notional(alloc_per_trade=1_000.0, slippage=0.001),
    lambda: QuantBTEndpoint.event_driven(input_mode="orders", slippage=0.001),
    lambda: QuantBTEndpoint.portfolio(alloc_per_trade=1_000.0, slippage=0.001),
    lambda: QuantBTEndpoint.train_test_split(lambda **_: None, test_start=IDX[1], slippage=0.001),
], ids=["signal", "event_driven", "portfolio", "train_test_split"])
def test_warning_names_the_calling_file(factory):
    _, seen = _caught(factory)
    assert len(seen) == 1 and seen[0].filename == __file__


@pytest.mark.parametrize("bps", (0.0, 10.0))
def test_fill_replay_metadata_reports_the_applied_slippage(bps):
    # Buy 10 @ 100, sell 10 @ 108, fees 1 + 1.08: 10,000 + 80 - 2.08 = 10,077.92 for either setting.
    result, _ = _caught(lambda: QuantBTEndpoint.fill_replay(
        initial_capital=10_000.0, fee_rate=0.001, use_funding=False, slippage_bps=bps,
    ).backtest(data=BARS, symbols=["X"], fill_replay=FILLS))
    assert float(result.equity.iloc[-1]) == pytest.approx(10_077.92, abs=1e-6)
    config = result.metadata["run_config"]
    assert config["execution"]["slippage_bps"] == 0.0
    assert result.metadata["slippage_bps"] == 0.0
    assert ("requested_execution" in config) is bool(bps)
    if bps:
        assert config["requested_execution"]["slippage_bps"] == bps
