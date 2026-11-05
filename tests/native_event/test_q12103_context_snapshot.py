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
