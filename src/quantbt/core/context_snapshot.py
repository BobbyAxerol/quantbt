"""Owned visible-row arrays for the generic callback's immutable context."""
from __future__ import annotations

import numpy as np

MARKET_FIELDS = ("open", "high", "low", "close", "volume")


def seal_context_market(context) -> None:
    for name in MARKET_FIELDS:
        value = np.asarray(getattr(context, name))
        if value.dtype.hasobject:
            raise TypeError("callback market arrays require a numeric dtype")
        # Copy only the visible row, never the full prepared tape. bytes owns
        # the snapshot and cannot be made WRITEABLE through ndarray.setflags.
        payload = value.tobytes(order="C")
        snapshot = np.ndarray(value.shape, dtype=value.dtype, buffer=payload, order="C")
        object.__setattr__(context, name, snapshot)
