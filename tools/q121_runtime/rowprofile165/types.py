"""Immutable source identities, exact native levels and explicit model choices."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
import re


PROFILE = "q121165.archive_row_order.v1"
Level = tuple[str, str, str]


def integer(value, name, *, minimum=0):
    if type(value) is not int or not minimum <= value <= 2**63 - 1:
        raise ValueError(name)
    return value


def sha256(value):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("SOURCE_DIGEST_REQUIRED")


def decimal(value, *, positive=False):
    if (not isinstance(value, str) or len(value) > 128
            or re.fullmatch(r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,3})?", value) is None):
        raise ValueError("EXACT_NATIVE_DECIMAL_REQUIRED")
    result = Decimal(value)
    if not result.is_finite() or result < 0 or positive and result == 0:
        raise ValueError("NONNEGATIVE_NATIVE_QUANTITY_OR_POSITIVE_PRICE_REQUIRED")
    return result


def levels(value):
    if type(value) is not tuple or len(value) > 20000:
        raise ValueError("IMMUTABLE_BOUNDED_LEVELS_REQUIRED")
    seen = set()
    for level in value:
        if type(level) is not tuple or len(level) != 3 or not all(isinstance(x, str) for x in level):
            raise ValueError("THREE_IMMUTABLE_NATIVE_FIELDS_REQUIRED")
        price = decimal(level[0], positive=True)
        decimal(level[1])
        if price in seen:
            raise ValueError("DUPLICATE_NATIVE_PRICE")
        seen.add(price)


@dataclass(frozen=True)
class SourceRef:
    archive_sha256: str
    member: str
    row: int

    def __post_init__(self):
        sha256(self.archive_sha256)
        if (not isinstance(self.member, str) or not self.member or len(self.member) > 512
                or "/" in self.member or "\\" in self.member or self.member in {".", ".."}):
            raise ValueError("REGISTERED_MEMBER_REQUIRED")
        integer(self.row, "POSITIVE_SOURCE_ROW_REQUIRED", minimum=1)


@dataclass(frozen=True)
class BookRow:
    ref: SourceRef
    event_ms: int
    action: str
    bids: tuple[Level, ...]
    asks: tuple[Level, ...]
    instrument: str = "ETH-USDT"
    received_ms: None = None

    def __post_init__(self):
        if type(self.ref) is not SourceRef or self.action not in {"snapshot", "update"}:
            raise ValueError("BOOK_ROW_SCHEMA")
        integer(self.event_ms, "NATIVE_EPOCH_MS_REQUIRED")
        if self.instrument != "ETH-USDT" or self.received_ms is not None:
            raise ValueError("WRONG_INSTRUMENT_OR_FABRICATED_RECEIVE_CLOCK")
        levels(self.bids); levels(self.asks)


@dataclass(frozen=True)
class Model:
    max_age_ms: int
    max_gap_ms: int
    availability: str
    profile: str = field(default=PROFILE, init=False)

    def __post_init__(self):
        integer(self.max_age_ms, "EXPLICIT_MAX_AGE_REQUIRED", minimum=1)
        integer(self.max_gap_ms, "EXPLICIT_MAX_GAP_REQUIRED", minimum=1)
        if self.availability != "MODELED_EVENT_TIME_NO_RECEIVE_V1":
            raise ValueError("EXPLICIT_MODELED_AVAILABILITY_REQUIRED")


@dataclass(frozen=True)
class Window:
    start_ms: int
    end_ms: int

    def __post_init__(self):
        integer(self.start_ms, "WINDOW_START_REQUIRED")
        integer(self.end_ms, "WINDOW_END_REQUIRED")
        if self.start_ms >= self.end_ms:
            raise ValueError("POSITIVE_HALF_OPEN_WINDOW_REQUIRED")


@dataclass(frozen=True)
class DerivedBootstrap:
    snapshot: SourceRef
    snapshot_ms: int
    tail: SourceRef
    last_ms: int
    cutoff_ms: int
    prefix_sha256: str
    bids: tuple[Level, ...]
    asks: tuple[Level, ...]

    def __post_init__(self):
        if type(self.snapshot) is not SourceRef or type(self.tail) is not SourceRef:
            raise ValueError("BOOTSTRAP_SOURCE_REFERENCES_REQUIRED")
        for stamp in (self.snapshot_ms, self.last_ms, self.cutoff_ms):
            integer(stamp, "BOOTSTRAP_CLOCK_REQUIRED")
        if (self.snapshot.archive_sha256 != self.tail.archive_sha256
                or self.snapshot.member != self.tail.member
                or self.snapshot.row > self.tail.row
                or not self.snapshot_ms <= self.last_ms <= self.cutoff_ms):
            raise ValueError("BOOTSTRAP_PREFIX_BOUNDS")
        sha256(self.prefix_sha256)
        levels(self.bids); levels(self.asks)
