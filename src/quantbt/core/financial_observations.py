"""Opt-in NAV observation inputs; no financial execution or metric policy."""
from __future__ import annotations

from dataclasses import dataclass, field

__all__ = ["FinancialObservationPlan", "FinancialObservationPlanV2"]

_I64_MIN, _I64_MAX = -(1 << 63), (1 << 63) - 1


def _i64(value: object, name: str) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be a Python int, not bool or float")
    if not _I64_MIN <= value <= _I64_MAX:
        raise ValueError(f"{name} must fit signed int64")


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialObservationPlan:
    """Bound collection without changing account, retention or score behavior.

    Times are signed int64 UTC nanoseconds. Call validate_horizon before native
    dispatch. The native collector owns the actual snapshot capacity, including
    opening, event and pre/post-flow observations.
    """

    opening_at: int
    grid_times: tuple[int, ...] = ()
    capture_events: bool = True
    maximum_snapshots: int = 100_000
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("observation plan schema_version must be 1")
        _i64(self.opening_at, "opening_at")
        if type(self.grid_times) is not tuple:
            raise TypeError("grid_times must be an immutable tuple")
        if type(self.capture_events) is not bool:
            raise TypeError("capture_events must be a bool")
        _i64(self.maximum_snapshots, "maximum_snapshots")
        if not 2 <= self.maximum_snapshots <= 100_000:
            raise ValueError("maximum_snapshots must be in [2, 100000]")
        if len(self.grid_times) + 2 > self.maximum_snapshots:
            raise ValueError("grid_times plus opening and closing exceeds maximum_snapshots")
        previous = None
        for index, timestamp in enumerate(self.grid_times):
            _i64(timestamp, f"grid_times[{index}]")
            if timestamp < self.opening_at:
                raise ValueError("grid_times must not precede opening_at")
            if previous is not None and timestamp <= previous:
                raise ValueError("grid_times must be strictly increasing")
            previous = timestamp

    def validate_horizon(self, as_of: int) -> None:
        """Fail before execution if the request cannot contain this plan."""
        self.__post_init__()
        _i64(as_of, "as_of")
        if self.opening_at > as_of:
            raise ValueError("opening_at must not exceed request.as_of")
        if self.grid_times and self.grid_times[-1] > as_of:
            raise ValueError("grid_times must lie within opening_at and request.as_of")

    def __reduce__(self):
        return (_restore_plan, (
            self.opening_at, self.grid_times, self.capture_events,
            self.maximum_snapshots,
        ))


def _restore_plan(opening_at, grid_times, capture_events, maximum_snapshots):
    return FinancialObservationPlan(
        opening_at=opening_at, grid_times=grid_times,
        capture_events=capture_events, maximum_snapshots=maximum_snapshots,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialObservationPlanV2:
    """Opt-in snapshot and conceptual-cell budgets with the V1 clock contract.

    Native collection enforces both budgets; observation output stays schema 1.
    """

    opening_at: int
    grid_times: tuple[int, ...] = ()
    capture_events: bool = True
    maximum_snapshots: int = 200_000
    maximum_cells: int = 2_000_000
    schema_version: int = field(default=2, init=False)

    def __post_init__(self) -> None:
        if type(self.schema_version) is not int or self.schema_version != 2:
            raise ValueError("observation plan schema_version must be 2")
        _i64(self.opening_at, "opening_at")
        if type(self.grid_times) is not tuple:
            raise TypeError("grid_times must be an immutable tuple")
        if type(self.capture_events) is not bool:
            raise TypeError("capture_events must be a bool")
        _i64(self.maximum_snapshots, "maximum_snapshots")
        if not 2 <= self.maximum_snapshots <= 200_000:
            raise ValueError("maximum_snapshots must be in [2, 200000]")
        _i64(self.maximum_cells, "maximum_cells")
        if not 1 <= self.maximum_cells <= 2_000_000:
            raise ValueError("maximum_cells must be in [1, 2000000]")
        if len(self.grid_times) + 2 > self.maximum_snapshots:
            raise ValueError("grid_times plus opening and closing exceeds maximum_snapshots")
        previous = None
        for index, timestamp in enumerate(self.grid_times):
            _i64(timestamp, f"grid_times[{index}]")
            if timestamp < self.opening_at:
                raise ValueError("grid_times must not precede opening_at")
            if previous is not None and timestamp <= previous:
                raise ValueError("grid_times must be strictly increasing")
            previous = timestamp

    def validate_horizon(self, as_of: int) -> None:
        """Fail before execution if the request cannot contain this plan."""
        self.__post_init__()
        _i64(as_of, "as_of")
        if self.opening_at > as_of:
            raise ValueError("opening_at must not exceed request.as_of")
        if self.grid_times and self.grid_times[-1] > as_of:
            raise ValueError("grid_times must lie within opening_at and request.as_of")

    def __reduce__(self):
        return (_restore_plan_v2, (
            self.opening_at, self.grid_times, self.capture_events,
            self.maximum_snapshots, self.maximum_cells,
        ))


def _restore_plan_v2(opening_at, grid_times, capture_events, maximum_snapshots, maximum_cells):
    return FinancialObservationPlanV2(
        opening_at=opening_at, grid_times=grid_times,
        capture_events=capture_events, maximum_snapshots=maximum_snapshots,
        maximum_cells=maximum_cells,
    )
