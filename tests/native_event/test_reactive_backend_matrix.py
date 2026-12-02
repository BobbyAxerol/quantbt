from __future__ import annotations

import importlib.util
from types import ModuleType

import numpy as np
import pandas as pd
import pytest

from quantbt import OrderCommand, OrderSide, OrderType, TimeInForce
from quantbt.backends._native_event_rust import (
    probe_native_event_rust_extension,
    resolve_native_event_backend,
)
from quantbt.core.native_event_parity import assert_native_event_full_parity as certify_backend_parity

from .conftest import SEED, ScheduledCommandStrategy, assert_native_event_full_parity, bars, run_reactive


def _randomized_commands():
    rng = np.random.default_rng(SEED)
    df = bars(64)
    schedule = {}
    long = False
    order_seq = 0
    for bar in range(0, len(df) - 2):
        commands = []
        if not long and rng.random() < 0.22:
            order_seq += 1
            order_type = OrderType.MARKET if rng.random() < 0.7 else OrderType.LIMIT
            commands.append(
                OrderCommand(
                    timestamp=df.index[bar],
                    symbol="BTC",
                    side=OrderSide.BUY,
                    order_type=order_type,
                    qty=float(rng.choice([0.25, 0.5, 1.0])),
                    price=float(df["close"].iloc[bar]) if order_type is OrderType.LIMIT else None,
                    tif=TimeInForce.IOC,
                    order_id=f"rnd-entry-{order_seq}",
                )
            )
            long = True
        elif long and rng.random() < 0.25:
            order_seq += 1
            commands.append(
                OrderCommand(
                    timestamp=df.index[bar],
                    symbol="BTC",
                    side=OrderSide.SELL,
                    order_type=OrderType.MARKET,
                    qty=0.25,
                    tif=TimeInForce.IOC,
                    reduce_only=True,
                    order_id=f"rnd-exit-{order_seq}",
                )
            )
            long = False
        if commands:
            schedule[bar] = commands
    return df, schedule


def test_native_event_python_vs_replay_randomized():
    df, schedule = _randomized_commands()
    strategy = ScheduledCommandStrategy(schedule)
    oracle = run_reactive("replay_certified", strategy, data=df)
    candidate = run_reactive("single_pass", ScheduledCommandStrategy(schedule), data=df)
    try:
        assert_native_event_full_parity(candidate, oracle)
    except AssertionError as exc:
        raise AssertionError(f"seed={SEED}") from exc


@pytest.mark.skipif(
    importlib.util.find_spec("_quantbt_native") is None,
    reason="quantbt-native wheel is required for reactive Rust parity",
)
def test_native_event_rust_vs_replay_randomized():
    df, schedule = _randomized_commands()
    oracle = run_reactive("replay_certified", ScheduledCommandStrategy(schedule), data=df)
    candidate = run_reactive(
        "single_pass", ScheduledCommandStrategy(schedule), data=df, native_backend="rust",
    )
    assert candidate.metadata["native_event_backend_resolved"] == "rust"
    assert oracle.fills
    # Compare the public lifecycle audit rows directly.
    certificate = certify_backend_parity(candidate, oracle, require_full=False)
    assert certificate["passed"] is True
    assert "fills" in certificate["compared_fields"]
    pd.testing.assert_series_equal(candidate.returns, oracle.returns, check_exact=True)
    for key in ("command_report", "order_events"):
        assert not oracle.metadata[key].empty
        pd.testing.assert_frame_equal(
            candidate.metadata[key].reset_index(drop=True),
            oracle.metadata[key].reset_index(drop=True),
            check_exact=True,
            check_like=True,
        )


def test_native_event_backend_fallback_without_extension():
    df = bars(8)
    strategy = ScheduledCommandStrategy(
        {
            0: [
                OrderCommand(
                    timestamp=df.index[0],
                    symbol="BTC",
                    side=OrderSide.BUY,
                    order_type=OrderType.MARKET,
                    qty=1.0,
                    tif=TimeInForce.IOC,
                    order_id="entry",
                )
            ]
        }
    )

    result = run_reactive("single_pass", strategy, data=df)
    assert result.metadata["engine"] == "event_v2_reactive_single_pass"
    assert result.metadata["reactive_kernel_mode"] == "single_pass"


def test_native_event_backend_version_mismatch_falls_back():
    module = ModuleType("_quantbt_native")
    module.api_version = lambda: "0.2"
    module.capabilities = lambda: {"reactive_session": True}
    status = probe_native_event_rust_extension(module=module)
    selection = resolve_native_event_backend("auto", extension_status=status, environment={})
    assert selection.resolved == "python"
    assert selection.extension.available
    assert not selection.extension.compatible
    assert "version mismatch" in selection.extension.reason
