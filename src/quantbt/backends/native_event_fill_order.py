"""Join static fills to their authoritative lifecycle-event order."""
from __future__ import annotations

import operator

import numpy as np


def fill_order_from_events(*, fill_bar, fill_qty, event_count, event_bar, event_command, event_type, fill_event_code):
    """Require complete one-fill-per-slot evidence; never infer same-bar order."""
    arrays = tuple(np.asarray(value) for value in (fill_bar, fill_qty, event_bar, event_command, event_type))
    bars, quantities, event_bars, commands, kinds = arrays
    if any(value.ndim != 1 for value in arrays) or len(bars) != len(quantities):
        raise ValueError("fill/event arrays must have matching one-dimensional shapes")
    if any(value.dtype.kind not in "iu" for value in (bars, event_bars, commands, kinds)):
        raise TypeError("fill/event indices must be integer arrays")
    if isinstance(event_count, (bool, np.bool_)):
        raise TypeError("event_count must be an integer, not bool")
    count = operator.index(event_count)
    if count < 0 or any(count > len(value) for value in (event_bars, commands, kinds)):
        raise ValueError("event_count exceeds retained event coverage")
    filled = (bars >= 0) & (quantities != 0.)
    if np.any((bars < 0) & (quantities != 0.)) or np.any(~np.isfinite(quantities[filled])) or np.any(quantities[filled] <= 0.):
        raise ValueError("fill quantities contradict terminal fill state")
    mask = kinds[:count] == fill_event_code
    order = commands[:count][mask]
    if len(order) != int(np.count_nonzero(filled)):
        raise ValueError("FILL events do not cover every completed command fill")
    if np.any(order < 0) or np.any(order >= len(bars)):
        raise ValueError("FILL event command index is outside the command tape")
    order = np.ascontiguousarray(order, dtype=np.int64)
    frequencies = np.bincount(order, minlength=len(bars))
    if not np.array_equal(frequencies, filled.astype(np.int64)):
        raise ValueError("FILL events must identify each filled command exactly once")
    times = event_bars[:count][mask]
    if not np.array_equal(times, bars[order]) or np.any(times[1:] < times[:-1]):
        raise ValueError("FILL event chronology contradicts command fill bars")
    order.flags.writeable = False
    return order
