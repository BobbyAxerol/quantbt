"""Generic callback views must not expose writable/overwriteable engine arrays."""
from copy import deepcopy
import pickle

import numpy as np
import pandas as pd
import pytest

from quantbt.core.reactive import NativeStrategyContext


def context(source):
    return NativeStrategyContext(bar_index=0, timestamp=pd.Timestamp("2024-01-01", tz="UTC"),
        open=source[0], high=source[0], low=source[0], close=source[0], volume=source[0],
        equity=20_000., available_equity=20_000., initial_margin=0., maintenance_margin=0.,
        positions={"X": 0.}, fills_this_bar=(), order_events_this_bar=(), active_orders=(),
        liquidated=False, symbols=("X",), size_order=None)


@pytest.mark.parametrize("transport", [lambda x: x, deepcopy, lambda x: pickle.loads(pickle.dumps(x))])
def test_generic_context_has_owned_immutable_visible_row_after_copy_or_pickle(transport):
    source = np.array([[100.], [101.], [999.]])
    value = transport(context(source))
    source[0, 0] = 1.
    for name in ("open", "high", "low", "close", "volume"):
        array = getattr(value, name)
        assert array.tolist() == [100.]
        with pytest.raises(ValueError):
            array[0] = 2.
        with pytest.raises(ValueError):
            array.setflags(write=True)
        # A row snapshot cannot expose the unseen suffix via ndarray.base.
        owner = array
        while isinstance(owner, np.ndarray) and owner.base is not None:
            owner = owner.base
        assert isinstance(owner, bytes)
        assert len(owner) == array.nbytes


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_public_generic_context_reports_visible_snapshot_copy_bytes(backend):
    from quantbt import QuantBTEndpoint
    class Idle:
        def on_bar_close(self, context): return ()
    index = pd.date_range("2024-01-01", periods=5, freq="h", tz="UTC")
    frame = pd.DataFrame({"open":100., "high":101., "low":99., "close":100., "volume":100.}, index=index)
    result = QuantBTEndpoint.native_event_strategy(initial_capital=20_000., use_funding=False,
        native_backend=backend, report_level="minimal", reactive_runtime="legacy_python_loop").simulate(
            data=frame, symbols=["X"], strategy=Idle())
    counters = result.metadata["execution_counters"]
    assert counters["context_market_snapshot_copy_bytes"] == counters["contexts_materialized"] * 40


@pytest.mark.parametrize("dtype", [np.float64, np.float32, np.int64, np.bool_])
def test_context_snapshot_keeps_shape_dtype_and_values_for_nonstandard_rows(dtype):
    source = np.asarray([[0,1],[1,0]], dtype=dtype)
    value = context(source.reshape(1,2,2))
    assert value.close.shape == (2,2)
    assert value.close.dtype == source.dtype
    np.testing.assert_array_equal(value.close, source)
    with pytest.raises(ValueError): value.close.setflags(write=True)
