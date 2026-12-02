"""Inputs for a modeled, explicitly requested cash-spot minute close."""

from dataclasses import dataclass

from ._shared import require_identifier
from .bundle import QualifiedMiniBundle, _instant
from .data import DataIntervalV1, _check, _integer


@dataclass(frozen=True, slots=True, kw_only=True)
class Bar1MCloseInputsV1:
    """Keep supplied parent information separate from minute execution data.

    The clock origin maps UTC nanoseconds to the existing financial request's
    clocks by subtraction. Receipt assumptions are explicit for synthetic data.
    This capability uses one cash-spot instrument, one parent close and one
    subsequent trade minute. Account, latency and size limits stay in their
    existing native request owners.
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

    def __post_init__(self):
        for name in ("parent_source", "parent_minutes", "execution_minutes"):
            _check(type(getattr(self, name)) is QualifiedMiniBundle, "INVALID_SCHEMA", name,
                   "expected an exact byte-owned qualified mini bundle")
        _check(type(self.parent_interval) is DataIntervalV1, "INVALID_SCHEMA", "parent_interval",
               "expected an explicit UTC parent interval")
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
