import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    ExecutionConfig,
    NativeEventBackend,
    NativeEventConfig,
    OrderCommand,
    OrderSide,
    OrderType,
    TimeInForce,
)


class EnterOnFirstClose:
    def __init__(self, order):
        self.order = order
        self.bars = []

    def on_bar_close(self, context):
        self.bars.append(context.bar_index)
        return (self.order,) if context.bar_index == 0 else ()


@pytest.fixture
def calendar():
    return pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")


def _backend(calendar, runtime, version, mode="single_pass"):
    if runtime == "rust":
        pytest.importorskip("_quantbt_native")
    chronology = {}
    if version in (4, 5):
        profile = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
        chronology["execution_contract"] = profile(
            opening_ns=tuple((calendar - pd.Timedelta(hours=1)).asi8), path="OHLC",
        )
    return NativeEventBackend(NativeEventConfig(
        account=AccountConfig(initial_capital=1000., leverage=10.),
        execution=ExecutionConfig(slippage_bps=0.),
        use_funding=True, native_backend=runtime, reactive_kernel_mode=mode, **chronology,
    ))


def _series(calendar, values=100.):
    return {"A": pd.Series(values, index=calendar, dtype=float)}


def _order(calendar, *, limit=None):
    return OrderCommand(
        calendar[1], symbol="A", order_id="enter", side=OrderSide.BUY,
        order_type=OrderType.MARKET if limit is None else OrderType.LIMIT,
        qty=8. if limit is None else 1., price=limit,
        tif=TimeInForce.IOC if limit is None else TimeInForce.GTC,
    )


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize(("version", "mode"), [(2, "single_pass"), (2, "replay_certified"),
                                                 (4, "single_pass"), (5, "single_pass")])
def test_reactive_funding_snapshot_binds_before_callback(calendar, runtime, version, mode):
    engine = _backend(calendar, runtime, version, mode)
    flat = _series(calendar)
    rate = _series(calendar, [0., 0., .02, 0., 0.])
    source = dict(closes=flat, highs=flat, lows=flat, funding_rate=rate)
    matched = engine.prepare_market_arrays(calendar, **source)
    stale = engine.prepare_market_arrays(calendar, flat, highs=flat, lows=flat)
    command = _order(calendar)
    strategy = EnterOnFirstClose(command)

    with pytest.raises(ValueError, match="contradict.*funding"):
        engine.run_strategy(calendar, strategy, **source, opens=flat, market_arrays=stale)
    assert strategy.bars == []

    for raw in (source, {"closes": None}):
        result = engine.run_strategy(
            calendar, EnterOnFirstClose(command), **raw, opens=flat, market_arrays=matched,
        )
        assert result.funding.sum() == 16.
        assert result.equity.iloc[-1] == 984.
        assert [(fill.qty, fill.price) for fill in result.fills] == [(8., 100.)]


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
def test_reactive_wick_uses_bound_snapshot(calendar, runtime, version):
    engine = _backend(calendar, runtime, version)
    flat = _series(calendar)
    lows = _series(calendar, [100., 100., 90., 100., 100.])
    matched = engine.prepare_market_arrays(calendar, flat, highs=flat, lows=lows)
    stale = engine.prepare_market_arrays(calendar, flat, highs=flat, lows=flat)
    command = _order(calendar, limit=95.)
    strategy = EnterOnFirstClose(command)

    with pytest.raises(ValueError, match="contradict.*lows"):
        engine.run_strategy(calendar, strategy, flat, flat, lows, opens=flat, market_arrays=stale)
    assert strategy.bars == []
    result = engine.run_strategy(
        calendar, EnterOnFirstClose(command), flat, flat, lows, opens=flat, market_arrays=matched,
    )
    assert [(fill.qty, fill.price) for fill in result.fills] == [(1., 95.)]
    assert result.equity.iloc[-1] == 1005.


@pytest.mark.parametrize("runtime", ["python", "rust"])
def test_reactive_observed_close_binds_even_when_marks_are_identical(calendar, runtime):
    engine = _backend(calendar, runtime, 2)
    observed = _series(calendar, [100., np.nan, 120., 120., 120.])
    invented = _series(calendar, [100., 100., 120., 120., 120.])
    stale = engine.prepare_market_arrays(calendar, invented)
    strategy = EnterOnFirstClose(_order(calendar, limit=110.))

    with pytest.raises(ValueError, match="contradict.*observed_close"):
        engine.run_strategy(calendar, strategy, observed, market_arrays=stale)
    assert strategy.bars == []
    result = engine.run_strategy(calendar, strategy, observed)
    assert not result.fills
    assert result.equity.iloc[-1] == 1000.


@pytest.mark.parametrize("field", ["opens", "volumes"])
def test_reactive_rejects_two_sources_for_market_side_arrays(calendar, field):
    engine = _backend(calendar, "python", 2)
    flat = _series(calendar)
    strategy = EnterOnFirstClose(_order(calendar))
    raw = _series(calendar, 99.)
    packed = np.full((len(calendar), 1), 100.)
    with pytest.raises(ValueError, match=f"contradicts raw market data \\({field}\\)"):
        engine.run_strategy(calendar, strategy, flat, **{field: raw, field + "_arr": packed})
    assert strategy.bars == []
