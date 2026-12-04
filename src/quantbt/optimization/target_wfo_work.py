"""Detached target-WFO work custody, not a six-counter qualification ledger."""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import ClassVar

from .legacy_native_work import NativeWorkRow, PROBE_SCHEMA, SCORING_UNIT

SCHEMA = "quantbt.target_wfo.actual_work_capture.v1"
MAX_ROWS = 65_536
_U64 = (1 << 64) - 1
_U32 = (1 << 32) - 1
_NONEXECUTION = frozenset({"QUEUED_CANCELED", "DEADLINE_EXCEEDED", "CONSTRUCTION_FAILED"})
_KNOWN_NONEXECUTION = _NONEXECUTION | {"BUDGET_EXCEEDED"}
_NATIVE = {"NATIVE_SUCCESS": "COMPLETE", "NATIVE_FAILED": "FAILED",
           "NATIVE_UNWOUND": "UNWOUND", "NATIVE_ABANDONED": "ABANDONED"}
_COUNTS = ("account_starts", "entered_scoring_bars", "scored_bars",
           "opening_baseline_observations", "commands", "fills")
_PROBE_FIELDS = frozenset({"schema", "route", "request_fingerprint", "scoring_unit", "status",
                          *_COUNTS, "last_entered_bar", "last_completed_bar",
                          "progress_valid", "capture_complete"})
_INVALID_REASONS = frozenset({"LOCK_POISONED", "ROW_ORDINAL_OUT_OF_RANGE",
                              "DUPLICATE_ROW_PUBLICATION", "FOREIGN_OUTPUT_ROW",
                              "INVALID_OUTPUT_MAPPING"})


def _uint(value, name, maximum=_U64, *, minimum=0):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name}: exact bounded integer required")
    return value


def _hash(value, name):
    if (type(value) is not str or len(value) != 64
            or any(char not in "0123456789abcdef" for char in value)):
        raise ValueError(f"{name}: canonical SHA-256 required")


def _choice(value, name, choices):
    if type(value) is not str or value not in choices:
        raise ValueError(f"{name}: explicit supported value required")


def _exact(value, names, name):
    if type(value) is not dict or any(type(key) is not str for key in value) or value.keys() != set(names):
        raise ValueError(f"{name}: exact versioned dictionary required")


@dataclass(frozen=True, slots=True)
class ExpectedTargetWfoWork:
    LABEL: ClassVar[str] = "target-WFO"
    ROUTES: ClassVar[frozenset[str]] = frozenset({"DIRECT_TARGET", "SHARED_PORTFOLIO_TARGET"})

    runtime_id: int
    runtime_generation: int
    plan_fingerprint: str
    intent_fingerprint: str
    retention: str
    route: str
    roster: tuple[tuple[int, int], ...]

    def __post_init__(self):
        _uint(self.runtime_id, "runtime_id", minimum=1)
        _uint(self.runtime_generation, "runtime_generation", minimum=1)
        _hash(self.plan_fingerprint, "plan_fingerprint")
        _hash(self.intent_fingerprint, "intent_fingerprint")
        _choice(self.retention, "retention", {"score", "audit"})
        _choice(self.route, "route", self.ROUTES)
        if type(self.roster) is not tuple or not 1 <= len(self.roster) <= MAX_ROWS:
            raise ValueError(f"bounded immutable physical {self.LABEL} roster required")
        for key in self.roster:
            if type(key) is not tuple or len(key) != 2:
                raise ValueError("exact candidate/fold tuple required")
            _uint(key[0], "candidate_id")
            _uint(key[1], "fold_id", _U32)
        if len(set(self.roster)) != len(self.roster):
            raise ValueError("unique physical candidate/fold rows required")


@dataclass(frozen=True, slots=True)
class TargetWfoWorkRow:
    input_ordinal: int
    output_ordinal: int | None
    candidate_id: int
    fold_id: int
    scenario_id: int
    request_fingerprint: str | None
    received: bool
    outcome: str | None
    native_work: NativeWorkRow | None

    def counts(self):
        if self.received and self.outcome in _KNOWN_NONEXECUTION:
            return {name: 0 for name in _COUNTS}
        return {name: None if self.native_work is None else getattr(self.native_work, name)
                for name in _COUNTS}

    def complete(self, *, require_mapping):
        if not self.received or (require_mapping and self.output_ordinal is None):
            return False
        return (self.outcome in _KNOWN_NONEXECUTION
                or self.native_work is not None and self.native_work.native_capture_complete
                and self.native_work.progress_valid)


def _probe(raw, row, expected, *, scoring_unit=SCORING_UNIT, label="target-WFO"):
    _exact(raw, _PROBE_FIELDS, "native probe")
    if (type(raw["schema"]) is not str or raw["schema"] != PROBE_SCHEMA or raw["route"] != expected.route
            or raw["request_fingerprint"] != row["request_fingerprint"]
            or raw["scoring_unit"] != scoring_unit
            or raw["status"] != _NATIVE[row["outcome"]]):
        raise ValueError(f"{label} native probe identity/outcome mismatch")
    complete, valid = raw["capture_complete"], raw["progress_valid"]
    reason = ("NATIVE_PROGRESS_INVALID" if valid is False else
              None if complete is True else "NATIVE_CAPTURE_INCOMPLETE")
    # Reuse the direct/prepared producer's progress and checked-counter contract.
    return NativeWorkRow(
        input_ordinal=row["input_ordinal"], output_ordinal=None,
        request_fingerprint=raw["request_fingerprint"], route=raw["route"],
        runtime_id=expected.runtime_id, runtime_generation=expected.runtime_generation,
        candidate_id=row["candidate_id"], fold_id=row["fold_id"], scenario_id=0,
        received=True, outcome=row["outcome"], native_status=raw["status"],
        native_capture_complete=complete, progress_valid=valid, scoring_unit=raw["scoring_unit"],
        capture_status="INVALID" if valid is False else "COMPLETE" if complete is True else "INCOMPLETE",
        capture_complete=complete is True and valid is True, unavailable_reason=reason,
        **{name: raw[name] for name in (*_COUNTS, "last_entered_bar", "last_completed_bar")},
    )


@dataclass(frozen=True, slots=True)
class TargetWfoWorkSnapshot:
    SCHEMA: ClassVar[str] = SCHEMA
    SCORING_UNIT: ClassVar[str] = SCORING_UNIT
    EXPECTED_TYPE: ClassVar[type[ExpectedTargetWfoWork]] = ExpectedTargetWfoWork
    NONEXECUTION: ClassVar[frozenset[str]] = _NONEXECUTION
    LABEL: ClassVar[str] = "target-WFO"

    schema: str
    probe_schema: str
    call_id: int
    call_status: str
    runtime_id: int
    runtime_generation: int
    plan_fingerprint: str
    intent_fingerprint: str
    retention: str
    route: str
    capture_complete: bool
    capture_status: str
    invalid_reason: str | None
    expected_rows: int
    received_rows: int
    rows: tuple[TargetWfoWorkRow, ...]

    @classmethod
    def parse(cls, payload, expected):
        if type(expected) is not cls.EXPECTED_TYPE:
            raise TypeError(f"typed {cls.LABEL} expected roster required")
        _exact(payload, (field.name for field in fields(cls)), f"{cls.LABEL} capture")
        if (type(payload["schema"]) is not str or type(payload["probe_schema"]) is not str
                or payload["schema"] != cls.SCHEMA or payload["probe_schema"] != PROBE_SCHEMA):
            raise ValueError(f"unsupported {cls.LABEL} work schema")
        _uint(payload["call_id"], "call_id", minimum=1)
        _choice(payload["call_status"], "call_status", {"COMPLETE", "FAILED", "UNWOUND", "ABANDONED"})
        for name in ("runtime_id", "runtime_generation", "plan_fingerprint", "intent_fingerprint", "retention", "route"):
            if type(payload[name]) is not type(getattr(expected, name)) or payload[name] != getattr(expected, name):
                raise ValueError(f"{cls.LABEL} expected {name} mismatch")
        _uint(payload["expected_rows"], "expected_rows", MAX_ROWS, minimum=1)
        _uint(payload["received_rows"], "received_rows", payload["expected_rows"])
        if payload["expected_rows"] != len(expected.roster):
            raise ValueError(f"{cls.LABEL} expected roster size mismatch")
        if payload["invalid_reason"] is not None:
            _choice(payload["invalid_reason"], "invalid_reason", _INVALID_REASONS)
        raw_rows = payload["rows"]
        if type(raw_rows) is not list or len(raw_rows) != len(expected.roster):
            raise ValueError(f"{cls.LABEL} rows must retain the entire expected roster")
        parsed, outputs = [], set()
        sorted_outputs = {key: ordinal for ordinal, key in enumerate(sorted(expected.roster))}
        for ordinal, (raw, key) in enumerate(zip(raw_rows, expected.roster, strict=True)):
            _exact(raw, (field.name for field in fields(TargetWfoWorkRow)), f"{cls.LABEL} row")
            for name, maximum in (("input_ordinal", MAX_ROWS - 1), ("candidate_id", _U64), ("fold_id", _U32), ("scenario_id", _U32)):
                _uint(raw[name], name, maximum)
            if (raw["input_ordinal"] != ordinal or (raw["candidate_id"], raw["fold_id"]) != key
                    or raw["scenario_id"] != 0 or type(raw["received"]) is not bool):
                raise ValueError(f"{cls.LABEL} row physical identity mismatch")
            output = raw["output_ordinal"]
            if output is not None:
                _uint(output, "output_ordinal", len(expected.roster) - 1)
                if (payload["call_status"] != "COMPLETE" or output in outputs
                        or output != sorted_outputs[key]):
                    raise ValueError(f"{cls.LABEL} output mapping mismatch")
                outputs.add(output)
            native = raw["native_work"]
            if not raw["received"]:
                if any(raw[name] is not None for name in ("output_ordinal", "outcome", "request_fingerprint", "native_work")):
                    raise ValueError(f"unreturned {cls.LABEL} row must retain unknown work")
            else:
                _choice(raw["outcome"], "outcome", cls.NONEXECUTION | _NATIVE.keys())
                if raw["outcome"] in cls.NONEXECUTION:
                    if native is not None or raw["request_fingerprint"] is not None:
                        raise ValueError(f"{cls.LABEL} nonexecution cannot claim a native request/probe")
                else:
                    _hash(raw["request_fingerprint"], "request_fingerprint")
                    native = _probe(native, raw, expected, scoring_unit=cls.SCORING_UNIT, label=cls.LABEL)
            parsed.append(TargetWfoWorkRow(**{**raw, "native_work": native}))
        if payload["received_rows"] != sum(row.received for row in parsed):
            raise ValueError(f"{cls.LABEL} received count mismatch")
        complete = payload["invalid_reason"] is None and all(
            row.complete(require_mapping=payload["call_status"] == "COMPLETE") for row in parsed)
        status = "INVALID" if payload["invalid_reason"] is not None else "COMPLETE" if complete else "INCOMPLETE"
        if (type(payload["capture_complete"]) is not bool or type(payload["capture_status"]) is not str
                or (payload["capture_complete"], payload["capture_status"]) != (complete, status)):
            raise ValueError(f"{cls.LABEL} capture completeness mismatch")
        return cls(**{**payload, "rows": tuple(parsed)})

    def metadata(self):
        value = asdict(self)
        value["rows"] = list(value["rows"])
        for original, row in zip(self.rows, value["rows"], strict=True):
            native = original.native_work
            if native is not None:
                row["native_work"] = dict(schema=PROBE_SCHEMA, route=native.route,
                    request_fingerprint=native.request_fingerprint, scoring_unit=native.scoring_unit,
                    status=native.native_status, progress_valid=native.progress_valid,
                    capture_complete=native.native_capture_complete,
                    **{name: getattr(native, name) for name in (
                        *_COUNTS, "last_entered_bar", "last_completed_bar")})
        return value
