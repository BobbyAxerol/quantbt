"""Absolute source windows and failure custody for fresh reactive accounts."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from numbers import Integral
from typing import Any, Iterator

import pandas as pd


def _integer(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise TypeError(f"{name} must be a non-bool integer")
    return int(value)


@dataclass(frozen=True)
class ReactiveWindowV1:
    """A nonempty half-open window in the immutable prepared-market clock."""

    total_bars: int
    start: int
    end: int

    def __post_init__(self) -> None:
        total = _integer(self.total_bars, "total_bars")
        start = _integer(self.start, "start_bar")
        end = _integer(self.end, "end_bar")
        if not 0 <= start < end <= total:
            raise ValueError(
                "reactive window must satisfy 0 <= start_bar < end_bar <= total_bars"
            )
        object.__setattr__(self, "total_bars", total)
        object.__setattr__(self, "start", start)
        object.__setattr__(self, "end", end)

    @classmethod
    def resolve(
        cls, total_bars: int, start_bar: int = 0, end_bar: int | None = None,
    ) -> ReactiveWindowV1:
        return cls(total_bars, start_bar, total_bars if end_bar is None else end_bar)

    @property
    def size(self) -> int:
        return self.end - self.start

    @property
    def is_full(self) -> bool:
        return self.start == 0 and self.end == self.total_bars

    @property
    def slice(self) -> slice:
        return slice(self.start, self.end)

    def local(self, bar: int) -> int:
        absolute = _integer(bar, "bar")
        if not self.start <= absolute < self.end:
            raise ValueError("bar must lie within the reactive window [start_bar, end_bar)")
        return absolute - self.start

    def result_index(self, idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
        if len(idx) != self.total_bars:
            raise ValueError("result index must use the full prepared-market clock")
        return idx[self.slice]

    def metadata(self) -> dict[str, Any]:
        return {
            "reactive_window_contract": "reactive_callback_window_v1",
            "bar_coordinate": "absolute_prepared_market",
            "prepared_market_bar_offset": self.start,
            "prepared_market_total_bars": self.total_bars,
            "window_start_bar": self.start,
            "window_end_bar": self.end,
            "window_size": self.size,
            "window_is_full": self.is_full,
            "window_account_policy": "fresh_reset_flat",
        }


@contextmanager
def retain_partial_owner(session: Any) -> Iterator[None]:
    """Attach the actual partial owner without replacing or replaying a failure."""

    try:
        yield
    except BaseException as exc:
        exc.quantbt_partial_owner = session
        raise
