"""Certified in-process session continuation, not arbitrary strategy pickling."""
import pickle

import numpy as np
import pandas as pd
import pytest

from quantbt import AccountConfig, NativeEventBackend, NativeEventConfig


def prepared():
    index = pd.date_range("2024-01-01", periods=5, freq="h", tz="UTC")
    close = pd.Series([100., 100., 101., 102., 103.], index=index)
    backend = NativeEventBackend(NativeEventConfig(account=AccountConfig(initial_capital=20_000., leverage=3.),
        fee_rate=0.0004, use_funding=False, native_backend="rust", execution_contract="event_lifecycle_v2_next_bar_close"))
    runner = backend.prepare_rust_batched_runner(index, closes={"X": close}, highs={"X": close+1},
        lows={"X": close-1}, opens={"X": close}, symbols=["X"], contract_size=1.)
    return runner


def step(session, bar, *, entry=False):
    count = int(entry)
    codes = np.zeros((count, 16), dtype=np.int64)
    values = np.zeros((count, 3), dtype=np.float64)
    expiry = np.full(count, -1, dtype=np.int64)
    if entry:
        codes[0, 2] = 1
        codes[0, 6] = 123
        codes[0, 7:11] = -1
        values[0, 0] = 2.
    session.begin(bar)
    output = session.step(codes, values, expiry)
    session.commit()
    return output


@pytest.mark.parametrize("cut", range(5))
def test_native_checkpoint_resumes_without_replaying_or_terminal_flatten(cut):
    runner = prepared()
    factory = runner._module.NativeFeedbackSessionCore
    original = factory.from_template(runner._typed_template)
    for bar in range(cut+1):
        step(original, bar, entry=bar == 1)
    snapshot = original.checkpoint("certified.synthetic_driver.v1", bytes([cut, 17]))
    with pytest.raises(TypeError, match="not a durable"):
        pickle.dumps(snapshot)
    resumed = factory.from_template(runner._typed_template)
    assert resumed.restore(snapshot, "certified.synthetic_driver.v1") == bytes([cut, 17])
    assert resumed.runtime_status()["committed_bar"] == cut
    for bar in range(cut+1, 5):
        a = step(original, bar, entry=bar == 1)
        b = step(resumed, bar, entry=bar == 1)
        for field in ("equity", "positions", "fee", "funding", "fill_order_id", "fill_qty", "fill_price", "event_kind"):
            assert getattr(a, field) == getattr(b, field), field
    assert original.runtime_status()["next_bar"] == resumed.runtime_status()["next_bar"] == 5


def test_native_checkpoint_rejects_dirty_target_wrong_codec_and_tentative_state():
    runner = prepared()
    factory = runner._module.NativeFeedbackSessionCore
    original = factory.from_template(runner._typed_template)
    step(original, 0)
    snapshot = original.checkpoint("certified.synthetic_driver.v1", b"state")
    target = factory.from_template(runner._typed_template)
    with pytest.raises(ValueError, match="same immutable market"):
        target.restore(snapshot, "unknown.codec")
    step(target, 0)
    with pytest.raises(ValueError, match="pristine target"):
        target.restore(snapshot, "certified.synthetic_driver.v1")
    original.begin(1)
    with pytest.raises(ValueError, match="ready committed"):
        original.checkpoint("certified.synthetic_driver.v1", b"state")
    original.abort()
    assert original.runtime_status()["next_bar"] == 1
    original.close()
    with pytest.raises(RuntimeError, match="closed"):
        original.runtime_status()
