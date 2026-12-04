"""Owned visible-row arrays for the generic callback's immutable context."""
from __future__ import annotations

import numpy as np

MARKET_FIELDS = ("open", "high", "low", "close", "volume")


def seal_context_market(context) -> None:
    array_type, frombuffer, asarray = np.ndarray, np.frombuffer, np.asarray
    assign = object.__setattr__
    for name in MARKET_FIELDS:
        value = getattr(context, name)
        if not isinstance(value, array_type):
            value = asarray(value)
        if value.dtype.hasobject:
            raise TypeError("callback market arrays require a numeric dtype")
        # Copy only the visible row, never the full prepared tape. bytes owns
        # the snapshot and cannot be made WRITEABLE through ndarray.setflags.
        payload = value.tobytes()
        snapshot = (
            frombuffer(payload, dtype=value.dtype)
            if value.ndim == 1 and value.dtype.itemsize
            else array_type(value.shape, dtype=value.dtype, buffer=payload, order="C")
        )
        assign(context, name, snapshot)
