"""Strict actual scoring-bar receipts, not inferred work or whole-study lineage."""
from __future__ import annotations

from dataclasses import dataclass
import json

from .reactive_native_work import ReactiveWorkBindingV1

SCHEMA = "quantbt.reactive.scoring_calendar.v1"
PYTHON_CAPTURE_SCHEMA = "quantbt.reactive.python_scoring_calendar.v1"
UNIT = "reactive_scalar_reducer_calendar_bar_visits_v1"
MAX_SNAPSHOT_BYTES = 128 * 1024
MAX_PARTICIPANTS = 64
_UINT64_MAX = (1 << 64) - 1
_FIELDS = {"schema", "request_fingerprint", "role", "status", "candidate_index",
           "shared_callback_owner", "calendar_status", "owner_invalid_reason", "unit",
           "receipt", "six_counter_complete"}
_COUNTS = ("entered_scoring_bars", "scored_bars")
_WATERMARKS = ("last_entered_bar", "last_completed_bar", "pending_bar")
_RECEIPT_FIELDS = {"window_start_bar", "window_end_bar", *_COUNTS, *_WATERMARKS,
                   "invalid_reason", "finalized", "coverage_complete"}
_CAPTURE_FIELDS = {"schema", "binding", "producer_pid", "required", "capture_error_type",
                   "native_work", "caller_lineage_qualified", "six_counter_complete"}
_CALLBACK_ONLY = "NOT_APPLICABLE_CALLBACK_ONLY_OWNER"
_DISABLED = "NOT_APPLICABLE_SCALAR_METRICS_DISABLED"
_CALENDAR_STATUSES = {_CALLBACK_ONLY, _DISABLED, "NOT_BOUND", "PREFIX", "COMPLETE", "INVALID"}


def _need(condition, reason):
    if not condition:
        raise ValueError(reason)


def _fields(value, expected, reason):
    _need(type(value) is dict and len(value) == len(expected) and all(type(key) is str for key in value)
          and set(value) == expected, reason)


def _binding(value):
    _need(type(value) is ReactiveWorkBindingV1, "typed reactive work binding required")
    _need(1 <= len(value.request_fingerprints) <= MAX_PARTICIPANTS,
          "bounded calendar participant roster required")


def _same(value, expected, reason):
    _need(type(value) is type(expected) and value == expected, reason)


def _uint(value, *, nullable=False):
    _need((nullable and value is None) or (type(value) is int and 0 <= value <= _UINT64_MAX),
          "exact uint64 required; never coerce bool/float")


def _reason(value):
    _need(value is None or (type(value) is str and 0 < len(value) <= 128
          and all(char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_" for char in value)),
          "bounded canonical ASCII invalid reason required")


def _receipt(value, *, invalid, owner_status):
    _fields(value, _RECEIPT_FIELDS, "exact scoring calendar receipt fields required")
    for name in ("window_start_bar", "window_end_bar"):
        _uint(value[name])
    start, end = value["window_start_bar"], value["window_end_bar"]
    _need(start < end, "nonempty scoring calendar window required")
    for name in (*_COUNTS, *_WATERMARKS):
        _uint(value[name], nullable=True)
    for name in ("finalized", "coverage_complete"):
        _need(type(value[name]) is bool, "exact scoring calendar boolean required: " + name)
    _reason(value["invalid_reason"])
    _need(value["finalized"] is (owner_status != "ACTIVE"),
          "calendar receipt finalization must match owner lifecycle")
    width = end - start
    for name in _WATERMARKS:
        bar = value[name]
        _need(bar is None or start <= bar < end, "calendar watermark outside bound window")
    for count_name, bar_name in zip(_COUNTS, _WATERMARKS[:2], strict=True):
        count, bar = value[count_name], value[bar_name]
        _need(invalid or count is not None, "valid calendar requires actual non-null counts")
        if count is not None:
            _need(count <= width, "calendar count exceeds bound window width")
            expected = start + count - 1 if count else None
            _same(bar, expected, "calendar count/watermark prefix disagreement")
    entered, scored = value["entered_scoring_bars"], value["scored_bars"]
    pending = value["pending_bar"]
    _need(pending is None or (pending == value["last_entered_bar"]
          and (entered is None or scored is None or entered > scored)),
          "pending calendar bar must be the unmatched last entered bar")
    if not invalid:
        _need(scored <= entered <= scored + 1, "calendar entered/completed prefix disagreement")
        expected = value["last_entered_bar"] if entered > scored else None
        _same(pending, expected, "calendar pending bar disagrees with actual prefix")


def _row(value, fingerprint, role, *, index=None, batch=None):
    root = role == "SHARED_BATCH_CALLBACK_OWNER"
    _fields(value, _FIELDS | ({"candidate_work"} if root else set()),
            "exact scoring calendar owner fields required")
    for name, expected in (("schema", SCHEMA), ("request_fingerprint", fingerprint),
                           ("role", role), ("candidate_index", index), ("shared_callback_owner", batch)):
        _same(value[name], expected, "calendar schema/identity/role binding mismatch: " + name)
    owner_status = value["status"]
    _need(type(owner_status) is str and owner_status in {"ACTIVE", "COMPLETE", "FAILED"},
          "unknown calendar owner status")
    status = value["calendar_status"]
    _need(type(status) is str and status in _CALENDAR_STATUSES, "unknown scoring calendar status")
    _need(value["six_counter_complete"] is False,
          "calendar snapshot is not a complete six-counter ledger")
    _reason(value["owner_invalid_reason"])
    unit, receipt = value["unit"], value["receipt"]
    _need(unit is None or (type(unit) is str and unit == UNIT), "scoring calendar unit mismatch")
    if root:
        _need(unit is None and receipt is None
              and ((status == _CALLBACK_ONLY and value["owner_invalid_reason"] is None)
                   or (status == "INVALID" and value["owner_invalid_reason"] is not None)),
              "shared callback owner has no scoring calendar unit or receipt")
        return
    _need(status != _CALLBACK_ONLY, "only the shared batch owner is callback-only")
    if receipt is not None:
        _need(unit == UNIT, "bound scalar calendar requires its declared unit")
        _receipt(receipt, invalid=status == "INVALID", owner_status=owner_status)
    if status == "INVALID":
        _need(value["owner_invalid_reason"] is not None
              or (receipt is not None and receipt["invalid_reason"] is not None),
              "INVALID calendar requires explicit owner or receipt invalid reason")
        _need(receipt is None or receipt["coverage_complete"] is False,
              "invalid calendar cannot claim complete coverage")
        return
    _need(value["owner_invalid_reason"] is None, "valid calendar cannot carry owner invalid reason")
    if status == _DISABLED:
        _need(unit is None and receipt is None, "disabled scalar calendar must remain unavailable")
        return
    _need(unit == UNIT, "applicable scalar calendar requires its declared unit")
    if status == "NOT_BOUND":
        _need(receipt is None and owner_status != "COMPLETE",
              "unbound calendar cannot certify a successful scalar owner")
        return
    _need(receipt is not None and receipt["invalid_reason"] is None,
          "valid bound calendar requires a receipt without invalid reason")
    width = receipt["window_end_bar"] - receipt["window_start_bar"]
    successful_coverage = (owner_status == "COMPLETE" and receipt["finalized"]
                           and receipt["entered_scoring_bars"] == width
                           and receipt["scored_bars"] == width and receipt["pending_bar"] is None)
    _need(receipt["coverage_complete"] is (status == "COMPLETE"),
          "calendar coverage flag must match calendar status")
    _need(successful_coverage is (status == "COMPLETE"),
          "COMPLETE calendar requires full successful actual coverage; otherwise PREFIX")


def _validate(payload, binding):
    _binding(binding)
    if binding.batch_fingerprint is None:
        _row(payload, binding.request_fingerprints[0], "SINGLE_RUN")
        return
    _row(payload, binding.batch_fingerprint, "SHARED_BATCH_CALLBACK_OWNER")
    children = payload["candidate_work"]
    _need(type(children) is list and len(children) == len(binding.request_fingerprints)
          and len(children) <= MAX_PARTICIPANTS, "exact bounded calendar participant roster required")
    for index, (child, fingerprint) in enumerate(zip(children, binding.request_fingerprints, strict=True)):
        _row(child, fingerprint, "BATCH_PARTICIPANT", index=index, batch=binding.batch_fingerprint)


def _canonical(value):
    result = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    _need(len(result) <= MAX_SNAPSHOT_BYTES, "scoring calendar exceeds 128 KiB root bound")
    return result


@dataclass(frozen=True, slots=True)
class ReactiveScoringCalendarSnapshotV1:
    """Immutable canonical JSON; every read returns detached scalar containers."""

    binding: ReactiveWorkBindingV1
    canonical_json: str

    def __post_init__(self):
        _binding(self.binding)
        _need(type(self.canonical_json) is str and len(self.canonical_json) <= MAX_SNAPSHOT_BYTES
              and self.canonical_json.isascii(), "bounded canonical scoring calendar JSON required")
        try:
            value = json.loads(self.canonical_json)
        except (ValueError, RecursionError) as error:
            raise ValueError("canonical scoring calendar JSON required") from error
        _validate(value, self.binding)
        _need(self.canonical_json == _canonical(value), "canonical lossless scoring calendar JSON required")

    @classmethod
    def parse(cls, payload, binding):
        # Validate raw containers/scalars before JSON can normalize subclasses.
        _validate(payload, binding)
        return cls(binding, _canonical(payload))

    def as_dict(self):
        return json.loads(self.canonical_json)


def validate_calendar_physical_join(calendar_payload, physical_payload, *, returned=False):
    """Cross-check validated terminal owners without filling unknown source work.

    Invalid prefixes keep their explicit invalidity and may disagree in numeric
    telemetry. This join neither repairs those prefixes nor certifies an account
    result, complete six-counter ledger or caller lineage.
    """
    _need(type(returned) is bool, "exact returned-execution boolean required")
    rows = [calendar_payload, *calendar_payload.get("candidate_work", [])]
    originals = [physical_payload, *physical_payload.get("candidate_work", [])]
    _need(len(rows) == len(originals), "calendar/physical participant roster mismatch")
    if returned:
        _need(calendar_payload["status"] == "COMPLETE", "returned root owner must be COMPLETE")
    for row, original in zip(rows, originals, strict=True):
        for name in ("request_fingerprint", "role", "candidate_index", "shared_callback_owner", "status"):
            _same(row[name], original[name], "calendar/physical owner binding mismatch: " + name)
        _need(row["status"] != "ACTIVE", "terminated calendar/physical owner cannot remain ACTIVE")
        receipt = row["receipt"]
        if original["metric_observation_unit"] is None:
            _need(row["unit"] is None and receipt is None,
                  "disabled/shared physical owner has no calendar unit or receipt")
            continue
        _need(row["unit"] == UNIT, "applicable physical owner requires the calendar unit")
        if row["calendar_status"] == "INVALID" or original["invalid_reason"] is not None:
            continue
        if row["calendar_status"] == "NOT_BOUND":
            _need(all(original[name] is None or original[name] == 0 for name in
                      ("metric_observations_entered", "metric_observations_completed")),
                  "unbound calendar has actual physical metric observations")
        if receipt is None:
            continue
        for calendar_name, physical_name in (
                ("entered_scoring_bars", "metric_observations_entered"),
                ("scored_bars", "metric_observations_completed"),
                ("last_entered_bar", "last_metric_entered_bar"),
                ("last_completed_bar", "last_metric_completed_bar")):
            observed, actual = receipt[calendar_name], original[physical_name]
            if observed is not None and actual is not None:
                _same(observed, actual, "calendar/physical source observation mismatch: " + calendar_name)


def validate_calendar_capture(value, binding, *, producer_pid=None):
    """Validate and detach the exact Python owner envelope without inferring success."""
    _binding(binding)
    _fields(value, _CAPTURE_FIELDS, "exact Python scoring calendar capture fields required")
    _same(value["schema"], PYTHON_CAPTURE_SCHEMA, "Python scoring calendar capture schema mismatch")
    declared = value["binding"]
    _fields(declared, {"request_fingerprints", "batch_fingerprint"},
            "exact calendar capture binding required")
    _need(type(declared["request_fingerprints"]) is list
          and len(declared["request_fingerprints"]) == len(binding.request_fingerprints)
          and all(type(item) is str for item in declared["request_fingerprints"])
          and (declared["batch_fingerprint"] is None or type(declared["batch_fingerprint"]) is str)
          and ReactiveWorkBindingV1.from_payload(declared) == binding, "calendar capture binding mismatch")
    _uint(value["producer_pid"])
    _need(value["producer_pid"] > 0, "positive calendar capture producer PID required")
    if producer_pid is not None:
        _uint(producer_pid)
        _need(producer_pid > 0, "positive expected calendar producer PID required")
        _same(value["producer_pid"], producer_pid, "foreign calendar capture producer PID")
    _need(value["required"] is True and value["caller_lineage_qualified"] is False
          and value["six_counter_complete"] is False, "explicit incomplete required calendar capture required")
    error = value["capture_error_type"]
    _need(error is None or (type(error) is str and 0 < len(error) <= 1024),
          "bounded calendar capture exception type required")
    native = value["native_work"]
    if native is not None:
        native = ReactiveScoringCalendarSnapshotV1.parse(native, binding).as_dict()
    return json.loads(_canonical({**value, "native_work": native}))


def validate_calendar_reducer_join(calendar_payload, reducer_payload, *, returned=False):
    """Join validated terminal owners by actual marks, never by return samples.

    Calendar finalization records owner termination. Reducer finalization records
    population selection, so the two receipt flags are deliberately independent.
    """
    _need(type(returned) is bool, "exact returned-execution boolean required")
    rows = [calendar_payload, *calendar_payload.get("candidate_work", [])]
    reducers = [reducer_payload, *reducer_payload.get("candidate_work", [])]
    _need(len(rows) == len(reducers), "calendar/reducer participant roster mismatch")
    if returned:
        _need(calendar_payload["status"] == "COMPLETE", "returned root owner must be COMPLETE")
    for row, reducer in zip(rows, reducers, strict=True):
        for name in ("request_fingerprint", "role", "candidate_index", "shared_callback_owner", "status"):
            _same(row[name], reducer[name], "calendar/reducer owner binding mismatch: " + name)
        _need(row["status"] != "ACTIVE", "terminated calendar/reducer owner cannot remain ACTIVE")
        local_failure = returned and row["role"] == "BATCH_PARTICIPANT" and row["status"] == "FAILED"
        if returned and not local_failure:
            _need(row["status"] == "COMPLETE" and row["calendar_status"] != "INVALID"
                  and reducer["scoring_status"] != "INVALID", "returned invocation requires a valid calendar/reducer triplet")
        if row["calendar_status"] == "INVALID" or reducer["scoring_status"] == "INVALID":
            continue
        if row["role"] == "SHARED_BATCH_CALLBACK_OWNER":
            _need(row["calendar_status"] == reducer["scoring_status"] == _CALLBACK_ONLY,
                  "shared calendar/reducer owner must remain callback-only")
            continue
        disabled = row["calendar_status"] == _DISABLED
        _need(disabled is (reducer["scoring_status"] == _DISABLED),
              "calendar/reducer scorer availability mismatch")
        if disabled:
            continue
        receipt, marks = row["receipt"], reducer["receipt"]
        if row["calendar_status"] == "NOT_BOUND" and marks is not None:
            _need(marks["entered_marks"] == marks["completed_marks"] == 0,
                  "unbound calendar has actual reducer marks")
        if reducer["scoring_status"] == "NOT_OBSERVED" and receipt is not None:
            _need(all(receipt[name] is None or receipt[name] == 0 for name in _COUNTS),
                  "unobserved reducer has actual calendar visits")
        if receipt is None or marks is None:
            continue
        for calendar_name, reducer_name in (("entered_scoring_bars", "entered_marks"),
                                             ("scored_bars", "completed_marks")):
            observed, actual = receipt[calendar_name], marks[reducer_name]
            if observed is not None and actual is not None:
                _same(observed, actual, "calendar/reducer source observation mismatch: " + calendar_name)


__all__ = ["SCHEMA", "UNIT", "ReactiveScoringCalendarSnapshotV1", "validate_calendar_physical_join",
           "PYTHON_CAPTURE_SCHEMA", "validate_calendar_capture", "validate_calendar_reducer_join"]
