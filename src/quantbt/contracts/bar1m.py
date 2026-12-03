"""Inputs for a modeled, explicitly requested cash-spot minute close."""

from dataclasses import dataclass
from typing import Literal

from ._shared import require_identifier
from .bundle import QualifiedMiniBundle, _instant
from .data import DataIntervalV1, _check, _integer


MODELED_BAR_PATH_LIFECYCLE_POLICY = "native_limit_lifecycle_v1"


@dataclass(frozen=True, slots=True, kw_only=True)
class Bar1MCloseInputsV1:
    """Keep supplied parent information separate from minute execution data.

    The clock origin maps UTC nanoseconds to the existing financial request's
    clocks by subtraction. Receipt assumptions are explicit for synthetic data.
    This capability uses one cash-spot instrument and one parent close.
    The default uses the next trade minute. An explicit execution interval
    declares consecutive trade minutes beginning at the parent close.
    An explicit modeled path selects the private order of OHLC price touches.
    An explicit arrival policy binds in-minute orders to the eligible suffix
    of that path. The three segment durations describe the simulation model.
    The optional lifecycle policy admits ordinary GTC amend and cancel on
    that suffix. Account, latency and size limits stay in their native owners.
    """

    parent_source: QualifiedMiniBundle
    parent_minutes: QualifiedMiniBundle
    execution_minutes: QualifiedMiniBundle
    parent_interval: DataIntervalV1
    instrument_id: str
    base_asset_id: str
    quote_asset_id: str
    clock_origin_ns: int
    participation_ppm: int
    market_receipt_delay_ns: int
    parent_receipt_ns: int | None = None
    execution_interval: DataIntervalV1 | None = None
    modeled_path: Literal["OHLC", "OLHC"] | None = None
    modeled_arrival_policy: Literal["equal_thirds_v1"] | None = None
    modeled_lifecycle_policy: Literal["native_limit_lifecycle_v1"] | None = None

    def __post_init__(self):
        for name in ("parent_source", "parent_minutes", "execution_minutes"):
            _check(type(getattr(self, name)) is QualifiedMiniBundle, "INVALID_SCHEMA", name,
                   "expected an exact byte-owned qualified mini bundle")
        _check(type(self.parent_interval) is DataIntervalV1, "INVALID_SCHEMA", "parent_interval",
               "expected an explicit UTC parent interval")
        if self.execution_interval is not None:
            _check(type(self.execution_interval) is DataIntervalV1, "INVALID_SCHEMA", "execution_interval",
                   "expected an explicit UTC execution interval")
            _check(self.execution_interval.start_ns == self.parent_interval.end_ns,
                   "BAR1M_EXECUTION_INTERVAL", "execution_interval", "must begin at the UTC parent close")
        if self.modeled_path is not None:
            _check(type(self.modeled_path) is str and self.modeled_path in ("OHLC", "OLHC"),
                   "BAR1M_MODELED_PATH", "modeled_path", "select an explicit OHLC or OLHC path")
        arrival_policy = getattr(self, "modeled_arrival_policy", None)
        if arrival_policy is not None:
            _check(type(arrival_policy) is str and arrival_policy == "equal_thirds_v1"
                   and self.modeled_path is not None, "BAR1M_MODELED_ARRIVAL_POLICY",
                   "modeled_arrival_policy", "equal_thirds_v1 requires an explicit modeled path")
        lifecycle_policy = getattr(self, "modeled_lifecycle_policy", None)
        if lifecycle_policy is not None:
            _check(type(lifecycle_policy) is str and lifecycle_policy == MODELED_BAR_PATH_LIFECYCLE_POLICY
                   and arrival_policy == "equal_thirds_v1" and self.modeled_path in ("OHLC", "OLHC"),
                   "BAR1M_MODELED_LIFECYCLE_POLICY", "modeled_lifecycle_policy",
                   "native_limit_lifecycle_v1 requires equal_thirds_v1 and an explicit OHLC or OLHC path")
        for name in ("instrument_id", "base_asset_id", "quote_asset_id"):
            require_identifier(getattr(self, name), name)
        _check(self.base_asset_id != self.quote_asset_id, "MARKET_ASSET_MISMATCH", "quote_asset_id",
               "cash spot requires distinct base and quote assets")
        _instant(self.clock_origin_ns, "clock_origin_ns")
        _check(self.clock_origin_ns <= self.parent_interval.start_ns, "INVALID_TIMESTAMP", "clock_origin_ns",
               "clock origin must be at or before the parent opening")
        _integer(self.participation_ppm, "participation_ppm", maximum=1_000_000)
        _integer(self.market_receipt_delay_ns, "market_receipt_delay_ns", maximum=(1 << 63) - 1)
        if self.parent_receipt_ns is not None:
            _instant(self.parent_receipt_ns, "parent_receipt_ns")


__all__ = ["Bar1MCloseInputsV1"]
