"""Independent U10 triangle projection; no I/O, execution or account reduction.

The caller authenticates the packet and input-builder pins before passing a
parsed mapping. Metadata inside that mapping is not hash verification. Nonzero
report deltas lack report-kind/mask evidence in the retained packet: matching
them does not certify fill classification, prices, fees or full accounting.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass


TRIANGLE_INPUT_SOURCE = "tests/packages_q12111/test_public_packages.py"
TRIANGLE_INPUT_SHA256 = "fa96928d545d14b1ab476c85a3b3a84bd5c9bfda9b165df7f01aece745b09208"
TRIANGLE_PACKET_SOURCE = ".maturin/q121-12/attempt-001/family-evidence-v3/triangle.json"
TRIANGLE_PACKET_SHA256 = "f842a09dd586dff25db9616f91fb6b268c868673c8e9a2fa0c0d118d5edb4b69"
TRIANGLE_REQUEST_SHA256 = "0de4b52315fbf8bf7def4e2494cfce249be3b5d60483dd5fe60a5fd603a3d13a"
SCOPE = "TRIANGLE_NONZERO_REPORT_PROJECTION_V1_NOT_FULL_TRACE"
MAX_REPORTS = 4096

_FIELDS = ("economic_at", "available_at", "received_at", "order_id", "task_id",
           "command_id", "revision_id", "symbol", "account", "fill_delta_lots")
_UNCHECKED = ("report_ids_valid", "report_keys_valid", "report_codes",
              "report_codes_valid", "report_fill_price_ticks", "report_fill_price_valid",
              "report_fee_report_ids", "report_fee_currencies", "report_fee_counts",
              "full_account_event_trace", "risk_event_trace")
_I64 = (-(2**63), 2**63 - 1)
_U64 = (0, 2**64 - 1)
_U32 = (0, 2**32 - 1)


class TraceFormatError(ValueError):
    """Missing or malformed projection; never a successful empty trace."""


def _integer(value: object, name: str, bounds: tuple[int, int]) -> int:
    if type(value) is not int or not bounds[0] <= value <= bounds[1]:
        raise TraceFormatError(f"{name}: exact integer in {bounds} required")
    return value


@dataclass(frozen=True, slots=True)
class TraceEvent:
    economic_at: int
    available_at: int
    received_at: int
    order_id: int
    task_id: int
    command_id: int
    revision_id: int
    symbol: int
    account: int
    fill_delta_lots: int
    side: int | None = None
    report_id: int | None = None
    source_row: int | None = None

    def __post_init__(self) -> None:
        for name in ("economic_at", "available_at", "received_at", "fill_delta_lots"):
            _integer(getattr(self, name), name, _I64)
        for name in ("order_id", "task_id", "command_id", "revision_id"):
            _integer(getattr(self, name), name, _U64)
        for name in ("symbol", "account"):
            _integer(getattr(self, name), name, _U32)
        if self.side is not None:
            _integer(self.side, "side", (-1, 1))
            if self.side == 0:
                raise TraceFormatError("side: nonzero side required for a nonzero delta")
        if self.report_id is not None:
            _integer(self.report_id, "report_id", _U64)
        if self.source_row is not None:
            _integer(self.source_row, "source_row", (0, MAX_REPORTS - 1))
        if self.fill_delta_lots == 0:
            raise TraceFormatError("TraceEvent requires a nonzero report delta")

    @property
    def clock(self) -> tuple[int, int, int]:
        return self.economic_at, self.available_at, self.received_at

    @property
    def identity(self) -> tuple[int, int, int, int]:
        return self.order_id, self.revision_id, self.symbol, self.account


@dataclass(frozen=True, slots=True)
class TraceProjection:
    events: tuple[TraceEvent, ...]
    report_rows: int
    missing_fields: tuple[str, ...]

    def __post_init__(self) -> None:
        _integer(self.report_rows, "report_rows", (0, MAX_REPORTS))
        if type(self.events) is not tuple or not all(isinstance(e, TraceEvent) for e in self.events):
            raise TraceFormatError("events must be an immutable tuple of TraceEvent")
        if len(self.events) > self.report_rows:
            raise TraceFormatError("projected event count exceeds report rows")
        if len({event.side is None for event in self.events}) > 1:
            raise TraceFormatError("mixed side availability requires an explicit projection contract")
        if (type(self.missing_fields) is not tuple
                or not all(type(name) is str for name in self.missing_fields)):
            raise TraceFormatError("missing_fields must be an immutable tuple of names")


@dataclass(frozen=True, slots=True)
class TraceDivergence:
    event_index: int
    field: str
    expected: int | TraceEvent | None
    actual: int | TraceEvent | None
    units: str
    cause: str
    expected_clock: tuple[int, int, int] | None
    actual_clock: tuple[int, int, int] | None
    expected_event: TraceEvent | None
    actual_event: TraceEvent | None


@dataclass(frozen=True, slots=True)
class TraceComparison:
    status: str
    scope: str
    compared_fields: tuple[str, ...]
    expected_event_count: int
    actual_event_count: int
    matched_prefix: tuple[TraceEvent, ...]
    first_divergence: TraceDivergence | None
    missing_fields: tuple[str, ...]
    unverified_fields: tuple[str, ...]
    full_trace_status: str = "NOT_QUALIFIED"
    provenance_status: str = "CALLER_MUST_VERIFY_SOURCE_AND_PACKET_PINS"

    def to_dict(self) -> dict[str, object]:
        """JSON-compatible values; no reducer or output persistence."""
        return asdict(self)


def triangle_expected_trace() -> tuple[TraceEvent, ...]:
    """Literal projection from the pinned input, not a saved result.

    100 A sells at 2, then net 198 B sells at 3; net 588.06 C buys
    98.01 A at 6 before the last 1% output fee. Quantity quantum is
    0.0001, so gross execution lots are 1000000, 1980000 and 980100.
    Zero latencies in this fixture make all three clocks equal.
    """
    return (
        TraceEvent(5, 5, 5, 100000, 1, 100000, 1, 0, 0, 1000000, -1),
        TraceEvent(15, 15, 15, 200000, 2, 200000, 1, 1, 0, 1980000, -1),
        TraceEvent(25, 25, 25, 300000, 3, 300000, 1, 2, 0, 980100, 1),
    )


def _vector(orders: Mapping[str, object], name: str, width: int,
            rows: int | None = None) -> list[object] | tuple[object, ...]:
    value = orders.get(name)
    if type(value) not in (list, tuple):
        raise TraceFormatError(f"{name}: flat parsed JSON vector required")
    if len(value) > MAX_REPORTS * width or len(value) % width:
        raise TraceFormatError(f"{name}: invalid or over-budget vector length")
    if rows is not None and len(value) != rows * width:
        raise TraceFormatError(f"{name}: inconsistent report row count")
    return value


def project_triangle_packet(packet: Mapping[str, object]) -> TraceProjection:
    """Read only raw nonzero deltas, in original row order, from verified input.

    Zero-delta rows are outside this projection, not validated accepted reports.
    Side is never inferred from an order ID. Without both side and validity
    arrays, it remains unavailable. Existing ID/key masks, if supplied, must
    validate the fields used here; absent masks remain a recorded limitation.
    """
    if not isinstance(packet, Mapping):
        raise TraceFormatError("parsed packet mapping required")
    if (packet.get("id"), packet.get("family"), packet.get("request_sha256")) != (
            "triangle", "triangular", TRIANGLE_REQUEST_SHA256):
        raise TraceFormatError("packet identity is not the pinned triangle request")
    orders = packet.get("orders")
    if not isinstance(orders, Mapping):
        raise TraceFormatError("orders mapping required; terminal NAV is insufficient")
    deltas = _vector(orders, "report_fill_delta_lots", 1)
    rows = len(deltas)
    ids = _vector(orders, "report_ids", 6, rows)
    keys = _vector(orders, "report_keys", 2, rows)
    times = _vector(orders, "report_times", 3, rows)
    for name, values, bounds in (("report_ids", ids, _U64),
                                 ("report_keys", keys, _U32),
                                 ("report_times", times, _I64),
                                 ("report_fill_delta_lots", deltas, _I64)):
        for index, value in enumerate(values):
            _integer(value, f"{name}[{index}]", bounds)
    masks = {}
    for name, width in (("report_ids_valid", 6), ("report_keys_valid", 2),
                        ("report_sides_valid", 1)):
        if name in orders:
            masks[name] = _vector(orders, name, width, rows)
            if any(type(value) is not bool for value in masks[name]):
                raise TraceFormatError(f"{name}: exact boolean mask required")
    sides = _vector(orders, "report_sides", 1, rows) if "report_sides" in orders else None
    if sides is not None:
        for index, value in enumerate(sides):
            _integer(value, f"report_sides[{index}]", (-1, 1))
    events = []
    for row, delta in enumerate(deltas):
        if delta == 0:
            continue
        for name, width, columns in (("report_ids_valid", 6, (0, 1, 2, 3, 4)),
                                     ("report_keys_valid", 2, (0, 1))):
            if name in masks and any(not masks[name][row * width + col] for col in columns):
                raise TraceFormatError(f"{name}: invalid projected identity at row {row}")
        side = None
        if sides is not None and "report_sides_valid" in masks:
            if not masks["report_sides_valid"][row]:
                raise TraceFormatError(f"report_sides_valid: invalid side at row {row}")
            side = sides[row]
        ident = ids[6 * row:6 * row + 6]
        symbol, account = keys[2 * row:2 * row + 2]
        events.append(TraceEvent(*times[3 * row:3 * row + 3], *ident[1:5],
                                 symbol, account, delta, side, ident[0], row))
    missing = tuple(name for name in (*_UNCHECKED, "report_sides", "report_sides_valid")
                    if name not in orders)
    return TraceProjection(tuple(events), rows, missing)


def _cause(expected: tuple[TraceEvent, ...], actual: tuple[TraceEvent, ...], index: int) -> str:
    wanted, observed = expected[index].identity, actual[index].identity
    if wanted == observed:
        return "field_mismatch"
    wanted_later = any(event.identity == wanted for event in actual[index + 1:])
    observed_later = any(event.identity == observed for event in expected[index + 1:])
    if wanted_later and observed_later:
        return "reordered_event"
    if observed_later:
        return "missing_event"
    if wanted_later:
        return "extra_event"
    return "field_mismatch"


def compare_triangle_trace(actual: TraceProjection) -> TraceComparison:
    """Compare exact declared fields; preserve first mismatch and matched prefix."""
    if not isinstance(actual, TraceProjection):
        raise TraceFormatError("typed TraceProjection required")
    expected = triangle_expected_trace()
    fields = _FIELDS + (("side",) if actual.events and all(e.side is not None for e in actual.events) else ())
    unverified = _UNCHECKED + (() if "side" in fields else ("side",))
    divergence = None
    matched = []
    for index in range(max(len(expected), len(actual.events))):
        wanted = expected[index] if index < len(expected) else None
        observed = actual.events[index] if index < len(actual.events) else None
        if wanted is None or observed is None:
            cause = "extra_event" if wanted is None else "missing_event"
            field, want_value, got_value, units = "event", wanted, observed, "event"
        else:
            field = next((name for name in fields if getattr(wanted, name) != getattr(observed, name)), None)
            if field is None:
                matched.append(observed)
                continue
            cause = _cause(expected, actual.events, index)
            if cause in ("missing_event", "extra_event"):
                field, want_value, got_value, units = "event", wanted, observed, "event"
            else:
                want_value, got_value = getattr(wanted, field), getattr(observed, field)
                units = ("ns" if field.endswith("_at") else
                         "lot_counts(quantity_quantum=0.0001)" if field == "fill_delta_lots" else
                         "side(-1=sell,+1=buy)" if field == "side" else "identifier")
        divergence = TraceDivergence(index, field, want_value, got_value, units, cause,
            None if wanted is None else wanted.clock, None if observed is None else observed.clock,
            wanted, observed)
        break
    return TraceComparison("MATCH_LIMITED_PROJECTION" if divergence is None else "DIVERGED_LIMITED_PROJECTION",
        SCOPE, fields, len(expected), len(actual.events), tuple(matched), divergence,
        actual.missing_fields, unverified)


def compare_triangle_packet(packet: Mapping[str, object]) -> TraceComparison:
    """Convenience entrypoint; the parent still owns source/hash admission."""
    return compare_triangle_trace(project_triangle_packet(packet))
