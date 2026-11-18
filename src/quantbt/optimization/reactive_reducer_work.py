"""Strict reducer receipts, not account success or a scored-bar conversion."""
from __future__ import annotations

from dataclasses import dataclass
import json

from .reactive_native_work import ReactiveWorkBindingV1

SCHEMA = "quantbt.reactive.reducer_work.v1"
PYTHON_CAPTURE_SCHEMA = "quantbt.reactive.python_reducer_capture.v1"
MAX_SNAPSHOT_BYTES = 128 * 1024
MAX_PARTICIPANTS = 64
_UINT64_MAX = (1 << 64) - 1
_FIELDS = {"schema", "request_fingerprint", "role", "status", "candidate_index",
           "shared_callback_owner", "scoring_status", "owner_invalid_reason", "receipt",
           "scored_bars", "six_counter_complete"}
_COUNTS = ("entered_marks", "completed_marks", "bar_samples", "daily_samples",
           "finalization_attempts")
_RECEIPT_FIELDS = {*_COUNTS, "finalized", "selected_population", "selected_samples", "invalid_reason"}
_CAPTURE_FIELDS = {"schema", "binding", "producer_pid", "required", "capture_error_type",
                   "native_work", "caller_lineage_qualified", "six_counter_complete"}
_CALLBACK_ONLY = "NOT_APPLICABLE_CALLBACK_ONLY_OWNER"
_DISABLED = "NOT_APPLICABLE_SCALAR_METRICS_DISABLED"
_SCORING_STATUSES = {_CALLBACK_ONLY, _DISABLED, "NOT_OBSERVED", "PREFIX", "FINALIZED", "INVALID"}


def _need(condition, reason):
    if not condition:
        raise ValueError(reason)


def _fields(value, expected, reason):
    _need(type(value) is dict and all(type(key) is str for key in value)
          and set(value) == expected, reason)


def _binding(value):
    _need(type(value) is ReactiveWorkBindingV1, "typed reactive work binding required")
    _need(1 <= len(value.request_fingerprints) <= MAX_PARTICIPANTS,
          "bounded reactive participant roster required")


def _uint(value, *, nullable=False):
    _need((nullable and value is None) or (type(value) is int and 0 <= value <= _UINT64_MAX),
          "exact uint64 required; never coerce bool/float")


def _reason(value):
    _need(value is None or (type(value) is str and 0 < len(value) <= 128
          and all(char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_" for char in value)),
          "bounded canonical ASCII invalid reason required")


def _same(value, expected, reason):
    _need(type(value) is type(expected) and value == expected, reason)


def _receipt(value):
    _fields(value, _RECEIPT_FIELDS, "exact reducer receipt fields required")
    for name in _COUNTS:
        _uint(value[name])
    _uint(value["selected_samples"], nullable=True)
    _need(type(value["finalized"]) is bool, "exact reducer finalized boolean required")
    population = value["selected_population"]
    _need(population is None or (type(population) is str
          and population in {"bar_returns", "daily_returns"}), "unknown reducer selected population")
    _reason(value["invalid_reason"])


def _consistent_counts(receipt):
    return receipt["completed_marks"] <= receipt["entered_marks"]


def _prefix(receipt):
    return (_consistent_counts(receipt) and not receipt["finalized"]
            and receipt["finalization_attempts"] == 0
            and receipt["selected_population"] is None and receipt["selected_samples"] is None
            and (receipt["entered_marks"] != 0
                 or (receipt["bar_samples"] == 0 and receipt["daily_samples"] == 0)))


def _finalized(receipt):
    population = receipt["selected_population"]
    return (_consistent_counts(receipt) and receipt["finalized"]
            and receipt["finalization_attempts"] == 1
            and receipt["entered_marks"] == receipt["completed_marks"]
            and population is not None and receipt["selected_samples"] is not None
            and receipt["selected_samples"] == receipt[
                "bar_samples" if population == "bar_returns" else "daily_samples"])


def _row(value, fingerprint, role, *, index=None, batch=None):
    root = role == "SHARED_BATCH_CALLBACK_OWNER"
    _fields(value, _FIELDS | ({"candidate_work"} if root else set()),
            "exact reducer work fields required")
    for name, expected in (("schema", SCHEMA), ("request_fingerprint", fingerprint),
                           ("role", role), ("candidate_index", index), ("shared_callback_owner", batch)):
        _same(value[name], expected, "reducer schema/identity/role binding mismatch: " + name)
    _need(type(value["status"]) is str and value["status"] in {"ACTIVE", "COMPLETE", "FAILED"},
          "unknown reducer execution status")
    status = value["scoring_status"]
    _need(type(status) is str and status in _SCORING_STATUSES, "unknown reducer scoring status")
    _need(value["scored_bars"] is None and value["six_counter_complete"] is False,
          "reducer receipt cannot invent scored bars or a complete six-counter ledger")
    _reason(value["owner_invalid_reason"])
    receipt = value["receipt"]
    if receipt is not None:
        _receipt(receipt)
    if root:
        _need(receipt is None and ((status == _CALLBACK_ONLY and value["owner_invalid_reason"] is None)
              or (status == "INVALID" and value["owner_invalid_reason"] is not None)),
              "shared callback owner has no reducer receipt")
        return
    _need(status != _CALLBACK_ONLY, "only the shared callback owner is callback-only")
    if status in {_DISABLED, "NOT_OBSERVED"}:
        _need(receipt is None and value["owner_invalid_reason"] is None,
              "disabled/unobserved reducer must remain unavailable and valid")
        return
    if status == "INVALID":
        # Invalid receipts are bounded prefixes. Selection may predate later marks
        # or overflow, so do not require it to equal the current sample streams.
        invalid_receipt = receipt is None or receipt["invalid_reason"] is not None or (
            not _prefix(receipt) and not _finalized(receipt))
        _need(value["owner_invalid_reason"] is not None or invalid_receipt,
            "invalid reducer status requires invalidation or inconsistent receipt")
        return
    _need(receipt is not None and value["owner_invalid_reason"] is None
          and receipt["invalid_reason"] is None, "valid reducer status requires a valid receipt")
    if status == "PREFIX":
        _need(_prefix(receipt) and receipt["entered_marks"] > 0, "inconsistent reducer prefix")
    else:
        _need(_finalized(receipt), "inconsistent finalized reducer receipt")


def _validate(payload, binding):
    _binding(binding)
    if binding.batch_fingerprint is None:
        _row(payload, binding.request_fingerprints[0], "SINGLE_RUN")
        return
    _row(payload, binding.batch_fingerprint, "SHARED_BATCH_CALLBACK_OWNER")
    children = payload["candidate_work"]
    _need(type(children) is list and len(children) == len(binding.request_fingerprints)
          and len(children) <= MAX_PARTICIPANTS, "exact bounded reducer participant roster required")
    for index, (child, fingerprint) in enumerate(zip(children, binding.request_fingerprints, strict=True)):
        _row(child, fingerprint, "BATCH_PARTICIPANT", index=index, batch=binding.batch_fingerprint)


def _canonical(value):
    result = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    _need(len(result) <= MAX_SNAPSHOT_BYTES, "reducer work exceeds 128 KiB root bound")
    return result


@dataclass(frozen=True, slots=True)
class ReactiveReducerWorkSnapshotV1:
    """Validated canonical JSON; no native owner or mutable payload is retained."""

    binding: ReactiveWorkBindingV1
    canonical_json: str

    def __post_init__(self):
        _binding(self.binding)
        _need(type(self.canonical_json) is str and len(self.canonical_json) <= MAX_SNAPSHOT_BYTES,
              "bounded canonical reducer snapshot required")
        try:
            value = json.loads(self.canonical_json)
        except (ValueError, RecursionError) as error:
            raise ValueError("canonical reducer JSON required") from error
        _validate(value, self.binding)
        _need(self.canonical_json == _canonical(value), "canonical lossless reducer JSON required")

    @classmethod
    def parse(cls, payload, binding):
        # Validate before JSON encoding so subclasses and tuples cannot be
        # normalized into apparently exact native scalars/containers.
        _validate(payload, binding)
        return cls(binding, _canonical(payload))

    def as_dict(self):
        return json.loads(self.canonical_json)


def validate_scoring_capture(value, binding, *, producer_pid=None):
    """Return a bounded detached eight-field envelope, without outcome inference.

    A null native receipt is valid before dispatch or after capture failure;
    the process caller must join this envelope to the physical outcome.
    """
    _binding(binding)
    _fields(value, _CAPTURE_FIELDS, "exact Python reducer capture fields required")
    _same(value["schema"], PYTHON_CAPTURE_SCHEMA, "Python reducer capture schema mismatch")
    declared = value["binding"]
    _fields(declared, {"request_fingerprints", "batch_fingerprint"}, "exact reducer capture binding required")
    _need(type(declared["request_fingerprints"]) is list
          and len(declared["request_fingerprints"]) == len(binding.request_fingerprints)
          and all(type(item) is str for item in declared["request_fingerprints"])
          and (declared["batch_fingerprint"] is None or type(declared["batch_fingerprint"]) is str)
          and ReactiveWorkBindingV1.from_payload(declared) == binding, "reducer capture binding mismatch")
    _uint(value["producer_pid"])
    _need(value["producer_pid"] > 0, "positive reducer capture producer PID required")
    if producer_pid is not None:
        _uint(producer_pid)
        _need(producer_pid > 0, "positive expected producer PID required")
        _same(value["producer_pid"], producer_pid, "foreign reducer capture producer PID")
    _need(value["required"] is True and value["caller_lineage_qualified"] is False
          and value["six_counter_complete"] is False, "explicit incomplete required reducer capture required")
    error = value["capture_error_type"]
    _need(error is None or (type(error) is str and 0 < len(error) <= 1024),
          "bounded capture exception type required")
    native = value["native_work"]
    if native is not None:
        ReactiveReducerWorkSnapshotV1.parse(native, binding)
    return json.loads(_canonical(value))


def validate_reducer_physical_join(native, physical, *, returned):
    """Join already validated snapshots, without turning prefix work into totals."""
    if type(returned) is not bool:
        raise TypeError("exact returned-execution boolean required")
    rows = [native, *native.get("candidate_work", [])]
    originals = [physical, *physical.get("candidate_work", [])]
    for row, original in zip(rows, originals, strict=True):
        _need(row["status"] != "ACTIVE" and row["status"] == original["status"],
              "reducer and physical work execution statuses disagree")
        local_failure = returned and row["role"] == "BATCH_PARTICIPANT" and row["status"] == "FAILED"
        if returned and not local_failure:
            _need(row["status"] == "COMPLETE" and row["scoring_status"] != "INVALID",
                  "returned invocation requires valid work and a valid finalized reducer receipt")
        if row["role"] == "SHARED_BATCH_CALLBACK_OWNER":
            continue
        enabled = original["metric_observation_unit"] is not None
        status = row["scoring_status"]
        if status == "INVALID":
            continue
        _need(enabled != (status == "NOT_APPLICABLE_SCALAR_METRICS_DISABLED"),
              "reducer and physical scorer availability disagree")
        if status == "NOT_OBSERVED":
            _need(original["metric_observations_entered"] == 0,
                  "unobserved reducer has entered physical metric observations")
        receipt = row["receipt"]
        if receipt is not None:
            _need(receipt["entered_marks"] == original["metric_observations_entered"]
                  and receipt["completed_marks"] == original["metric_observations_completed"],
                  "reducer and physical metric observation counts disagree")
        if returned and enabled and not local_failure:
            _need(status == "FINALIZED", "returned scored invocation requires a valid finalized reducer receipt")


__all__ = ["SCHEMA", "PYTHON_CAPTURE_SCHEMA", "ReactiveReducerWorkSnapshotV1", "validate_scoring_capture"]
