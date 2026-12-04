"""Immutable multi-target intent for the existing compiled OHLC account owner.

Levels and quotas are resolved from actual admitted entry facts by execution,
not from hypothetical prices or quantities during preparation.
"""
from __future__ import annotations

from dataclasses import dataclass
from numbers import Integral

import numpy as np

from .contingent import LevelSpecV1, QuantitySpecV1, allocate_targets_v1
from .numeric import RoundingMode


_LEVEL_CODES = {"absolute_ticks": 0, "distance_ticks": 1, "fraction": 2}
_QUANTITY_CODES = {"fixed_lots": 0, "share": 1}
_ROUNDING_CODES = {mode: index for index, mode in enumerate(RoundingMode)}


@dataclass(frozen=True, slots=True)
class MultiTpTargetV1:
    level: LevelSpecV1
    quantity: QuantitySpecV1
    rounding: RoundingMode

    def __post_init__(self):
        if not isinstance(self.level, LevelSpecV1):
            raise TypeError("multi-TP level must be LevelSpecV1")
        if not isinstance(self.quantity, QuantitySpecV1):
            raise TypeError("multi-TP quantity must be QuantitySpecV1")
        if not isinstance(self.rounding, RoundingMode):
            raise TypeError("multi-TP rounding must be an explicit RoundingMode")


@dataclass(frozen=True, slots=True)
class IntrabarMultiTpPlanV1:
    rows: tuple[tuple[MultiTpTargetV1, ...], ...]

    def __post_init__(self):
        if not isinstance(self.rows, tuple) or not self.rows:
            raise ValueError("multi-TP requires a nonempty immutable tuple of rows")
        width = len(self.rows[0]) if isinstance(self.rows[0], tuple) else 0
        if not 1 <= width <= 64:
            raise ValueError("multi-TP requires fixed target count 1..64")
        for row in self.rows:
            if not isinstance(row, tuple) or len(row) != width:
                raise ValueError("multi-TP requires immutable rows of equal target count")
            if any(not isinstance(target, MultiTpTargetV1) for target in row):
                raise TypeError("multi-TP rows must contain MultiTpTargetV1")
            shares = tuple(target.quantity for target in row if target.quantity.kind == "share")
            if shares:
                # Validate only exact share totals; actual Q0 owns fixed-lot feasibility.
                allocate_targets_v1(1, shares)

    @classmethod
    def for_bars(cls, targets: tuple[MultiTpTargetV1, ...], bars: int) -> IntrabarMultiTpPlanV1:
        if isinstance(bars, bool) or not isinstance(bars, Integral) or bars < 1:
            raise ValueError("multi-TP bars must be a positive integer")
        if not isinstance(targets, tuple):
            raise TypeError("multi-TP targets must be an immutable tuple")
        return cls((targets,) * int(bars))

    @property
    def bars(self) -> int:
        return len(self.rows)

    @property
    def target_count(self) -> int:
        return len(self.rows[0])

    def as_native(self) -> np.ndarray:
        values = np.empty((self.bars, self.target_count, 7), dtype=np.int64)
        for bar, row in enumerate(self.rows):
            for index, target in enumerate(row):
                values[bar, index] = (
                    _LEVEL_CODES[target.level.kind], target.level.numerator, target.level.denominator,
                    _QUANTITY_CODES[target.quantity.kind], target.quantity.numerator,
                    target.quantity.denominator, _ROUNDING_CODES[target.rounding],
                )
        # Bytes ownership prevents callers from re-enabling WRITEABLE on this view.
        return np.frombuffer(values.tobytes(), dtype=np.int64).reshape(values.shape)
