"""Validate explicit source eligibility before creating an executable candle."""
from __future__ import annotations

import numpy as np


_REQUIRED_FLAGS = {
    "observed": True,
    "tradable": True,
    "listed_mask": True,
    "is_final": True,
    "synthetic": False,
}


def require_executable_candles(frame, *, source: str) -> None:
    """A present row is eligible only if all supplied source flags agree."""
    flags = {}
    for column in frame.columns:
        name = str(column).lower()
        if name == "mark_px":
            raise NotImplementedError(f"{source} cannot consume mark_px. Use native account mark events.")
        if name in _REQUIRED_FLAGS:
            if name in flags:
                raise ValueError(f"{source} has duplicate {name} candle flags")
            flags[name] = column

    for name, column in flags.items():
        values = frame[column].to_numpy()
        if values.dtype.kind == "b":
            valid = True
        elif values.dtype.kind in "iuf":
            valid = bool(np.isin(values, (0, 1)).all())
        else:
            valid = all(isinstance(value, (bool, np.bool_)) for value in values)
        if not valid:
            raise ValueError(f"{source} {name} candle flag requires booleans or exact 0/1 values")
        invalid = np.flatnonzero(values.astype(np.bool_, copy=False) != _REQUIRED_FLAGS[name])
        if invalid.size:
            raise ValueError(
                f"{source} {name} candle flag at row {int(invalid[0])} is incompatible with observed FINAL data"
            )
