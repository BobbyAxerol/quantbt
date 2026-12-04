"""Detached scalar parsing of the legacy Rust actual-work capture v1 export.

Call outcome, native probe completeness and transport completeness are separate
facts. No missing observation is reconstructed from an account or score row.
"""

from dataclasses import dataclass, fields
from types import MappingProxyType


SCHEMA = "quantbt.execution.actual_work_capture.v1"
PROBE_SCHEMA = "quantbt.execution.actual_work.v1"
SCORING_UNIT = "target_metric_calendar_steps_including_opening_v1"
ROUTE_UNITS = MappingProxyType({
    "DIRECT_TARGET": SCORING_UNIT,
    "SHARED_PORTFOLIO_TARGET": SCORING_UNIT,
    "GENERIC_EXECUTION": "full_session_metric_calendar_steps_including_opening_v1",
    "INTRABAR": "intrabar_delayed_metric_calendar_steps_including_opening_v1",
})
MAX_ROWS = 65_536
_U64_MAX = (1 << 64) - 1
_U32_MAX = (1 << 32) - 1
_ROUTES = frozenset(ROUTE_UNITS)
_TERMINAL = frozenset({"COMPLETE", "FAILED", "UNWOUND", "ABANDONED"})
_SLOT_REASONS = frozenset({
    "DUPLICATE_PUBLICATION", "MALFORMED_PUBLICATION", "NATIVE_PROGRESS_INVALID",
    "DUPLICATE_RECEIPT", "RECEIPT_WITHOUT_PUBLICATION",
    "OUTPUT_MAPPING_BEFORE_RECEIPT", "DUPLICATE_OUTPUT_ROW_MAPPING",
    "DUPLICATE_OUTPUT_ORDINAL",
})
_BATCH_REASONS = _SLOT_REASONS | frozenset({
    "LOCK_POISONED", "RECEIPT_ORDINAL_OUT_OF_RANGE",
    "OUTPUT_MAPPING_ORDINAL_OUT_OF_RANGE", "INVALID_FINALIZATION_STATE",
})
_UNAVAILABLE_REASONS = _SLOT_REASONS | frozenset({
    "NOT_RECEIVED", "MISSING_PUBLICATION", "UNQUALIFIED_OWNER",
    "NATIVE_PROBE_UNAVAILABLE", "NATIVE_CAPTURE_INCOMPLETE",
    "MISSING_OUTPUT_MAPPING",
})
_IDENTITY_FIELDS = (
    "input_ordinal", "request_fingerprint", "route", "runtime_id",
    "runtime_generation", "candidate_id", "fold_id", "scenario_id",
)
_COUNTERS = (
    "account_starts", "entered_scoring_bars", "scored_bars",
    "opening_baseline_observations", "commands", "fills",
)
_BARS = ("last_entered_bar", "last_completed_bar")
_PROBE_FIELDS = (
    "native_status", "native_capture_complete", "progress_valid", "scoring_unit",
)


def _uint(value, name, maximum=_U64_MAX, *, optional=False, minimum=0):
    if optional and value is None:
        return
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name} requires a strict unsigned integer in range")


def _boolean(value, name, *, optional=False):
    if optional and value is None:
        return
    if type(value) is not bool:
        raise ValueError(f"{name} requires a strict boolean")


def _choice(value, name, choices, *, optional=False):
    if optional and value is None:
        return
    if type(value) is not str or value not in choices:
        raise ValueError(f"{name} has an unsupported value")


def _identity(value):
    _uint(value.input_ordinal, "input_ordinal", MAX_ROWS - 1)
    fingerprint = value.request_fingerprint
    if (type(fingerprint) is not str or len(fingerprint) != 64
            or any(char not in "0123456789abcdef" for char in fingerprint)):
        raise ValueError("request_fingerprint requires canonical lowercase SHA-256")
    _choice(value.route, "route", _ROUTES, optional=True)
    for name in ("runtime_id", "runtime_generation", "candidate_id"):
        _uint(getattr(value, name), name, optional=True)
    for name in ("fold_id", "scenario_id"):
        _uint(getattr(value, name), name, _U32_MAX, optional=True)


def _exact_dict(payload, names, name):
    if (type(payload) is not dict or any(type(key) is not str for key in payload)
            or payload.keys() != set(names)):
        raise ValueError(f"{name} requires the exact Rust v1 dictionary fields")


@dataclass(frozen=True, slots=True)
class ExpectedWorkRow:
    input_ordinal: int
    request_fingerprint: str
    route: str | None
    runtime_id: int | None = None
    runtime_generation: int | None = None
    candidate_id: int | None = None
    fold_id: int | None = None
    scenario_id: int | None = None

    def __post_init__(self):
        _identity(self)


@dataclass(frozen=True, slots=True)
class NativeWorkRow:
    input_ordinal: int
    output_ordinal: int | None
    request_fingerprint: str
    route: str | None
    runtime_id: int | None
    runtime_generation: int | None
    candidate_id: int | None
    fold_id: int | None
    scenario_id: int | None
    received: bool
    outcome: str | None
    native_status: str | None
    native_capture_complete: bool | None
    progress_valid: bool | None
    scoring_unit: str | None
    capture_status: str
    capture_complete: bool
    unavailable_reason: str | None
    account_starts: int | None
    entered_scoring_bars: int | None
    scored_bars: int | None
    opening_baseline_observations: int | None
    commands: int | None
    fills: int | None
    last_entered_bar: int | None
    last_completed_bar: int | None

    def __post_init__(self):
        _identity(self)
        _uint(self.output_ordinal, "output_ordinal", MAX_ROWS - 1, optional=True)
        _boolean(self.received, "received")
        _boolean(self.capture_complete, "capture_complete")
        _boolean(self.native_capture_complete, "native_capture_complete", optional=True)
        _boolean(self.progress_valid, "progress_valid", optional=True)
        _choice(self.native_status, "native_status", _TERMINAL, optional=True)
        _choice(self.scoring_unit, "scoring_unit", set(ROUTE_UNITS.values()), optional=True)
        if self.scoring_unit is not None and self.scoring_unit != ROUTE_UNITS.get(self.route):
            raise ValueError("native scoring unit disagrees with route authority")
        _choice(self.capture_status, "capture_status", {
            "UNRECEIVED", "UNAVAILABLE", "COMPLETE", "INCOMPLETE", "INVALID",
        })
        _choice(self.unavailable_reason, "unavailable_reason", _UNAVAILABLE_REASONS,
                optional=True)
        if self.outcome is not None:
            if (type(self.outcome) is not str or not 1 <= len(self.outcome) <= 64
                    or any(not 33 <= ord(char) <= 126 for char in self.outcome)):
                raise ValueError("outcome requires 1..64 ASCII graphic characters")
        for name in _COUNTERS + _BARS:
            _uint(getattr(self, name), name, optional=True)
        _validate_row_local(self)

    def metadata(self) -> dict:
        return {field.name: getattr(self, field.name) for field in fields(self)}


def _validate_progress(row):
    """Check valid progress only; invalid probes deliberately retain raw facts."""
    if row.progress_valid is not True:
        return
    if row.account_starts not in (0, 1):
        raise ValueError("valid native progress requires zero or one account start")
    entered, completed = row.last_entered_bar, row.last_completed_bar
    if entered is None:
        if completed is not None:
            raise ValueError("valid completion requires a bar entry")
    elif row.account_starts != 1 or (
        completed != entered and completed != (entered - 1 if entered else None)
    ):
        raise ValueError("valid native progress requires a sequential bar frontier")
    for count, last in ((row.entered_scoring_bars, entered), (row.scored_bars, completed)):
        # At usize/u64::MAX the next count is unknown, never wrapped or saturated.
        observed = 0 if last is None else last + 1
        if count != (observed if observed <= _U64_MAX else None):
            raise ValueError("native bar counter disagrees with its progress frontier")
    if row.opening_baseline_observations != (0 if completed is None else 1):
        raise ValueError("native opening baseline disagrees with completed progress")


def _validate_probe(row):
    if row.route is None or any(getattr(row, name) is None for name in _PROBE_FIELDS):
        raise ValueError("native probe requires a qualified route and all probe flags")
    if row.outcome in (None, "QUEUED_CANCELED"):
        raise ValueError("native probe requires a received non-cancellation publication")
    _validate_progress(row)
    if row.native_capture_complete:
        if (not row.progress_valid or row.native_status not in {"COMPLETE", "FAILED"}
                or any(getattr(row, name) is None for name in _COUNTERS)):
            raise ValueError("complete native capture requires valid terminal known counters")
        if row.native_status == "COMPLETE" and not (
            row.account_starts == 1 and row.entered_scoring_bars > 0
            and row.entered_scoring_bars == row.scored_bars
            and row.opening_baseline_observations == 1
            and row.last_completed_bar is not None
            and row.last_entered_bar == row.last_completed_bar
        ):
            raise ValueError("complete native success requires finished scoring progress")


def _validate_row(row, call_status, invalid_reason):
    if not row.received:
        private = ("output_ordinal", "outcome") + _PROBE_FIELDS + _COUNTERS + _BARS
        if (any(getattr(row, name) is not None for name in private)
                or row.capture_status != "UNRECEIVED" or row.capture_complete
                or row.unavailable_reason != "NOT_RECEIVED"):
            raise ValueError("unreceived row exposes private publication information")
        return
    if call_status != "COMPLETE" and row.output_ordinal is not None:
        raise ValueError("failed, unwound or abandoned calls must hide output mappings")

    slot_reason = None
    if row.capture_status == "INVALID":
        if row.unavailable_reason not in _SLOT_REASONS or invalid_reason is None:
            raise ValueError("invalid row requires a native slot and batch invalid reason")
        slot_reason = row.unavailable_reason
    if slot_reason == "NATIVE_PROGRESS_INVALID" and row.progress_valid is not False:
        raise ValueError("native progress invalidity requires the retained invalid probe")
    if slot_reason == "MALFORMED_PUBLICATION" and (
        row.native_status is not None or row.outcome != "INVALID_PUBLICATION"
    ):
        raise ValueError("malformed publication must hide the rejected probe")
    if slot_reason == "RECEIPT_WITHOUT_PUBLICATION" and row.outcome is not None:
        raise ValueError("receipt without publication cannot expose a later publication")

    status, complete, reason = "UNAVAILABLE", False, slot_reason
    if row.native_status is not None:
        _validate_probe(row)
        if not row.progress_valid and slot_reason is None:
            raise ValueError("invalid native progress must invalidate the received slot")
        complete = row.native_capture_complete and slot_reason is None
        status = "COMPLETE" if complete else "INCOMPLETE"
        if not row.native_capture_complete and reason is None:
            reason = "NATIVE_CAPTURE_INCOMPLETE"
    else:
        if any(getattr(row, name) is not None for name in _PROBE_FIELDS):
            raise ValueError("absent native probe must not expose probe flags")
        if row.outcome == "QUEUED_CANCELED":
            if (any(getattr(row, name) != 0 for name in _COUNTERS)
                    or any(getattr(row, name) is not None for name in _BARS)):
                raise ValueError("queued cancellation requires exact measured nonexecution")
            complete = slot_reason is None
            status = "COMPLETE" if complete else "INVALID"
        else:
            if any(getattr(row, name) is not None for name in _COUNTERS + _BARS):
                raise ValueError("unavailable native owner must not invent work counters")
            if reason is None:
                reason = ("MISSING_PUBLICATION" if row.outcome is None else
                          "UNQUALIFIED_OWNER" if row.route is None else
                          "NATIVE_PROBE_UNAVAILABLE")

    if slot_reason is not None:
        status = "INVALID"
    if call_status == "COMPLETE" and row.output_ordinal is None:
        complete = False
        if status == "COMPLETE":
            status = "INCOMPLETE"
        if reason is None:
            reason = "MISSING_OUTPUT_MAPPING"
    if (row.capture_status, row.capture_complete, row.unavailable_reason) != (
        status, complete, reason,
    ):
        raise ValueError("row capture facts disagree with Rust publication/freeze rules")


def _validate_row_local(row):
    # Without its header a row can belong to either terminal mapping policy.
    reason = row.unavailable_reason if row.capture_status == "INVALID" else None
    if row.output_ordinal is not None:
        _validate_row(row, "COMPLETE", reason)
        return
    try:
        _validate_row(row, "FAILED", reason)
    except ValueError:
        _validate_row(row, "COMPLETE", reason)


@dataclass(frozen=True, slots=True)
class NativeWorkBatch:
    schema: str
    probe_schema: str
    call_id: int
    call_status: str
    capture_status: str
    capture_complete: bool
    invalid_reason: str | None
    expected_rows: int
    received_rows: int
    rows: tuple[NativeWorkRow, ...]

    def __post_init__(self):
        _choice(self.schema, "schema", {SCHEMA})
        _choice(self.probe_schema, "probe_schema", {PROBE_SCHEMA})
        _uint(self.call_id, "call_id", minimum=1)
        _choice(self.call_status, "call_status", _TERMINAL)
        _choice(self.capture_status, "capture_status", {"COMPLETE", "INCOMPLETE", "INVALID"})
        _boolean(self.capture_complete, "capture_complete")
        _choice(self.invalid_reason, "invalid_reason", _BATCH_REASONS, optional=True)
        _uint(self.expected_rows, "expected_rows", MAX_ROWS, minimum=1)
        _uint(self.received_rows, "received_rows", self.expected_rows)
        if (type(self.rows) is not tuple or len(self.rows) != self.expected_rows
                or any(type(row) is not NativeWorkRow for row in self.rows)):
            raise ValueError("batch requires a bounded immutable exact native row roster")
        outputs = set()
        for ordinal, row in enumerate(self.rows):
            if row.input_ordinal != ordinal:
                raise ValueError("native input ordinals must be ordered and contiguous from zero")
            _validate_row(row, self.call_status, self.invalid_reason)
            if row.output_ordinal is not None:
                if row.output_ordinal >= self.expected_rows or row.output_ordinal in outputs:
                    raise ValueError("output ordinals must be bounded and unique")
                outputs.add(row.output_ordinal)
        if self.received_rows != sum(row.received for row in self.rows):
            raise ValueError("received_rows disagrees with the received roster")
        complete = self.invalid_reason is None and all(row.capture_complete for row in self.rows)
        status = "INVALID" if self.invalid_reason is not None else (
            "COMPLETE" if complete else "INCOMPLETE"
        )
        if (self.capture_complete, self.capture_status) != (complete, status):
            raise ValueError("batch capture facts disagree with Rust freeze rules")

    @classmethod
    def parse(cls, payload: dict, expected: tuple[ExpectedWorkRow, ...]) -> "NativeWorkBatch":
        if (type(expected) is not tuple or not 1 <= len(expected) <= MAX_ROWS
                or any(type(row) is not ExpectedWorkRow for row in expected)):
            raise ValueError("expected requires a bounded immutable typed native roster")
        roster = sorted(expected, key=lambda row: row.input_ordinal)
        for ordinal, identity in enumerate(roster):
            _identity(identity)
            if identity.input_ordinal != ordinal:
                raise ValueError("expected input ordinals must be unique and contiguous from zero")
        _exact_dict(payload, (field.name for field in fields(cls)), "batch")
        values = dict(payload)
        raw_rows = values["rows"]
        if type(raw_rows) is not list or len(raw_rows) != len(roster):
            raise ValueError("rows requires the exact Rust list matching the expected roster")
        parsed = []
        for raw, identity in zip(raw_rows, roster, strict=True):
            _exact_dict(raw, (field.name for field in fields(NativeWorkRow)), "row")
            row = NativeWorkRow(**raw)
            if any(getattr(row, name) != getattr(identity, name) for name in _IDENTITY_FIELDS):
                raise ValueError("native row does not match the frozen expected identity")
            parsed.append(row)
        values["rows"] = tuple(parsed)
        return cls(**values)

    def metadata(self) -> dict:
        value = {field.name: getattr(self, field.name) for field in fields(self)
                 if field.name != "rows"}
        value["rows"] = [row.metadata() for row in self.rows]
        return value
