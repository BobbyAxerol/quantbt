"""Caller-owned closed-HTF conformance example, not a generic feature engine.

The input is close-labeled hourly data. Only completed, contiguous four-hour
bins contribute; readiness, warmup and staleness are separate observations.
This deliberately small example favors visible policy over production speed.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from numbers import Real

import pandas as pd

HOUR_NS = 3_600_000_000_000


@dataclass(frozen=True, slots=True)
class HtfSnapshot:
    at_ns: int
    last_complete_ns: int | None
    base_samples: int
    complete_windows: int
    consecutive_complete_windows: int
    missing_completed_windows: int
    warmup: bool
    stale: bool
    ready: bool
    mean_close: float | None
    timezone: str = "UTC"
    period_ns: int = 4 * HOUR_NS


class ClosedHtfFeature:
    """Fixed four-hour/two-window policy over strictly causal observations."""

    def __init__(self):
        self._times: list[pd.Timestamp] = []
        self._closes: list[float] = []

    def observe(self, timestamp, close) -> HtfSnapshot:
        try:
            when = pd.Timestamp(timestamp)
        except (TypeError, ValueError) as error:
            raise ValueError("a timezone-aware hourly close timestamp is required") from error
        if pd.isna(when) or when.tzinfo is None:
            raise ValueError("a timezone-aware hourly close timestamp is required")
        when = when.tz_convert("UTC")
        if when.value % HOUR_NS or (self._times and when <= self._times[-1]):
            raise ValueError("timestamps must increase strictly on the UTC hourly grid")
        if isinstance(close, bool) or not isinstance(close, Real) or not math.isfinite(close) or close <= 0:
            raise ValueError("close must be a finite positive real number, not bool")
        # Validation precedes state mutation, including for DST-equivalent times.
        self._times.append(when)
        self._closes.append(float(close))
        series = pd.Series(self._closes, index=pd.DatetimeIndex(self._times), dtype="float64")
        bins = series.resample("4h", origin="epoch", closed="right", label="right").agg(["mean", "count"])
        matured = bins.loc[bins.index <= when]
        valid = matured["count"].eq(4)
        complete = matured.loc[valid]
        consecutive = 0
        for count in reversed(matured["count"].tolist()):
            if count != 4:
                break
            consecutive += 1
        last = int(complete.index[-1].value) if len(complete) else None
        warmup = consecutive < 2
        stale = last is not None and when.value - last > 2 * HOUR_NS
        ready = not warmup and not stale
        mean = float(matured["mean"].iloc[-2:].mean()) if ready else None
        return HtfSnapshot(at_ns=int(when.value), last_complete_ns=last,
            base_samples=len(series), complete_windows=len(complete),
            consecutive_complete_windows=consecutive, missing_completed_windows=int((~valid).sum()),
            warmup=warmup, stale=stale, ready=ready, mean_close=mean)


class ClosedHtfStrategy:
    """One fixed conformance entry; not a profitable-alpha recommendation."""

    def __init__(self):
        self.feature = ClosedHtfFeature()
        self.snapshots: list[HtfSnapshot] = []
        self.created_commands = []
        self.entered = False

    def initialize(self, context):
        return ()

    def on_bar_close(self, context):
        snapshot = self.feature.observe(context.timestamp, float(context.close[0]))
        self.snapshots.append(snapshot)
        if not self.entered and snapshot.ready and snapshot.mean_close >= 104:
            from quantbt.core.orders import OrderCommand
            from quantbt.core.schema import OrderSide, OrderType

            command = OrderCommand(timestamp=context.timestamp, symbol="X", side=OrderSide.BUY,
                order_type=OrderType.MARKET, qty=1., order_id="closed-htf-entry")
            self.created_commands.append(dict(at_ns=snapshot.at_ns, bar_index=int(context.bar_index),
                order_id=command.order_id, quantity=1., side="buy"))
            self.entered = True
            return (command,)
        return ()

    def finalize(self, context):
        return ()


def example_frame(case="utc"):
    if case not in ("utc", "new_york", "future", "gap"):
        raise ValueError("fixed conformance case required")
    index = pd.date_range("2024-11-03T01:00:00Z", periods=24, freq="h")
    closes = pd.Series([float(101+i) for i in range(24)], index=index)
    frame = pd.DataFrame(dict(open=closes-.5, high=closes+2, low=closes-2.5,
                              close=closes, volume=1000.))
    if case == "future":
        frame.loc[index > pd.Timestamp("2024-11-03T10:00:00Z"), ["open","high","low","close"]] += 1000.
    elif case == "gap":
        frame = frame.drop(pd.Timestamp("2024-11-03T12:00:00Z"))
    elif case == "new_york":
        frame.index = frame.index.tz_convert("America/New_York")
    return frame


def example_endpoint(frame=None):
    """Use the known hourly calendar of `example_frame` for V4 next-open fills."""
    from quantbt import ChronologicalOHLCV1, QuantBTEndpoint
    from quantbt.core.schema import ExecutionConfig

    frame = example_frame() if frame is None else frame
    opening_times = frame.index - pd.Timedelta(hours=1)
    chronology = ChronologicalOHLCV1(
        opening_ns=tuple(int(t.value) for t in opening_times), path="OLHC",
    )
    return QuantBTEndpoint.event_driven_chronological(
        chronology=chronology, input_mode="strategy", backend="rust", profile="audit",
        initial_capital=20_000., leverage=1., contract_size=1., fee_rate=.0004,
        use_funding=False, execution=ExecutionConfig(slippage_bps=0.),
        reactive_runtime="legacy_python_loop",
    )
