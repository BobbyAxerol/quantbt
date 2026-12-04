"""Strict detached reactive observations, not a complete WFO work ledger."""
from __future__ import annotations

from dataclasses import dataclass
import json
import re

SCHEMA = "quantbt.reactive.physical_work.v1"
PHYSICAL_SCHEMA = "quantbt.session.physical_work.v1"
OBSERVATION_UNIT = "reactive_online_reducer_observations_v1"
_COUNTS = ("account_starts", "execution_attempts", "successful_attempts", "committed_steps",
           "commands", "committed_fills", "pending_fills")
_PHYSICAL_FIELDS = {"schema", "request_fingerprint", "status", *_COUNTS, "last_committed_bar",
                    "transaction_active", "uncertain_step", "physical_capture_complete",
                    "scored_bars", "scoring_status", "six_counter_complete"}
_FIELDS = {"schema", "request_fingerprint", "role", "status", "candidate_index",
           "shared_callback_owner", "python_callback_dispatches", "callback_unavailable_reason",
           "metric_observations_entered", "metric_observations_completed", "metric_observation_unit",
           "metric_unavailable_reason", "last_metric_entered_bar", "last_metric_completed_bar",
           "metric_observation_failed", "invalid_reason", "physical", "six_counter_complete"}


def _need(condition, reason):
    if not condition:
        raise ValueError(reason)


def _sha(value):
    _need(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None,
          "exact lowercase SHA256 identity required")


def _uint(value):
    _need(value is None or (type(value) is int and 0 <= value <= (1 << 64) - 1),
          "nullable exact uint64 required; never coerce bool/float")


@dataclass(frozen=True, slots=True)
class ReactiveWorkBindingV1:
    """Caller-declared identities; construction is not a source-lineage proof."""

    request_fingerprints: tuple[str, ...]
    batch_fingerprint: str | None = None

    def __post_init__(self):
        _need(type(self.request_fingerprints) is tuple and 1 <= len(self.request_fingerprints) <= 64,
              "immutable bounded request identity roster required")
        for item in self.request_fingerprints:
            _sha(item)
        if self.batch_fingerprint is None:
            _need(len(self.request_fingerprints) == 1, "single capture requires one identity")
        else:
            _sha(self.batch_fingerprint)
            _need(len(set(self.request_fingerprints)) == len(self.request_fingerprints)
                  and self.batch_fingerprint not in self.request_fingerprints,
                  "distinct participant and shared callback identities required")

    def to_payload(self):
        return dict(request_fingerprints=list(self.request_fingerprints), batch_fingerprint=self.batch_fingerprint)

    @classmethod
    def from_payload(cls, value):
        _need(type(value) is dict and set(value) == {"request_fingerprints", "batch_fingerprint"}
              and type(value["request_fingerprints"]) is list, "exact work binding transport required")
        return cls(tuple(value["request_fingerprints"]), value["batch_fingerprint"])


def _physical(value, fingerprint):
    _need(type(value) is dict and set(value) == _PHYSICAL_FIELDS, "exact physical owner fields required")
    _need(value["schema"] == PHYSICAL_SCHEMA and value["request_fingerprint"] == fingerprint,
          "physical owner schema/identity mismatch")
    _need(value["status"] in {"ACTIVE", "COMPLETE", "FAILED"}, "unknown physical status")
    for name in (*_COUNTS, "last_committed_bar"):
        _uint(value[name])
    for name in ("transaction_active", "uncertain_step", "physical_capture_complete"):
        _need(type(value[name]) is bool, "explicit physical boolean required")
    _need(value["scored_bars"] is None and value["six_counter_complete"] is False
          and value["scoring_status"] == "UNAVAILABLE_EXTERNAL_REDUCER_NOT_OBSERVED",
          "interactive execution cannot invent scored bars/full ledger")
    starts = value["account_starts"]
    _need(starts is None or starts <= 1, "one account per physical owner")
    if value["physical_capture_complete"]:
        _need(value["status"] != "ACTIVE" and not value["transaction_active"]
              and not value["uncertain_step"] and all(value[name] is not None for name in _COUNTS)
              and value["pending_fills"] == 0, "false complete physical prefix")
    steps, last = value["committed_steps"], value["last_committed_bar"]
    if steps is not None:
        _need((steps == 0) == (last is None), "committed step/watermark disagreement")
    attempts, succeeded = value["execution_attempts"], value["successful_attempts"]
    if attempts is not None and succeeded is not None:
        _need(succeeded <= attempts, "successful attempts exceed entered attempts")


def _row(value, fingerprint, role, *, index=None, batch=None):
    expected = _FIELDS | ({"candidate_work"} if role == "SHARED_BATCH_CALLBACK_OWNER" else set())
    _need(type(value) is dict and set(value) == expected, "exact reactive work fields required")
    _need(value["schema"] == SCHEMA and value["request_fingerprint"] == fingerprint
          and value["role"] == role, "reactive schema/identity/role mismatch")
    _need(value["status"] in {"ACTIVE", "COMPLETE", "FAILED"}, "unknown reactive status")
    _need(value["candidate_index"] == index and type(value["candidate_index"]) is type(index)
          and value["shared_callback_owner"] == batch, "candidate/shared callback binding mismatch")
    _need(value["six_counter_complete"] is False, "reactive snapshot is not a complete six-counter ledger")
    _uint(value["python_callback_dispatches"])
    if role == "BATCH_PARTICIPANT":
        _need(value["python_callback_dispatches"] is None
              and value["callback_unavailable_reason"] == "SHARED_BATCH_CALLBACK_NOT_ALLOCATED_TO_CANDIDATE",
              "shared batch callback cannot be allocated to a candidate")
    else:
        _need(value["callback_unavailable_reason"] is None, "unexpected callback unavailable reason")
    for name in ("metric_observations_entered", "metric_observations_completed",
                 "last_metric_entered_bar", "last_metric_completed_bar"):
        _uint(value[name])
    _need(type(value["metric_observation_failed"]) is bool, "explicit metric failure flag required")
    reason = value["invalid_reason"]
    _need(reason is None or (type(reason) is str and 0 < len(reason) <= 128), "bounded invalid reason required")
    if value["metric_observation_unit"] is None:
        reason = "CALLBACK_ONLY_OWNER" if role == "SHARED_BATCH_CALLBACK_OWNER" else "SCALAR_METRICS_DISABLED"
        _need(value["metric_unavailable_reason"] == reason
              and all(value[name] is None for name in ("metric_observations_entered",
                  "metric_observations_completed", "last_metric_entered_bar", "last_metric_completed_bar"))
              and not value["metric_observation_failed"], "disabled reducer must remain unavailable")
    else:
        _need(role != "SHARED_BATCH_CALLBACK_OWNER" and value["metric_observation_unit"] == OBSERVATION_UNIT
              and value["metric_unavailable_reason"] is None, "reactive reducer unit mismatch")
        entered, completed = value["metric_observations_entered"], value["metric_observations_completed"]
        if entered is not None and completed is not None:
            _need(completed <= entered, "completed observations exceed entered observations")
        for count, bar in ((entered, value["last_metric_entered_bar"]),
                           (completed, value["last_metric_completed_bar"])):
            if count is not None:
                _need((count == 0) == (bar is None), "metric count/watermark disagreement")
    if role == "SHARED_BATCH_CALLBACK_OWNER":
        _need(value["physical"] is None, "batch callback owner cannot invent an account")
    elif value["physical"] is not None:
        _physical(value["physical"], fingerprint)
        _need(value["physical"]["status"] == value["status"], "physical/reactive terminal status mismatch")


@dataclass(frozen=True, slots=True)
class ReactiveWorkSnapshotV1:
    """Validated immutable JSON scalars; every read returns detached containers."""

    binding: ReactiveWorkBindingV1
    canonical_json: str

    def __post_init__(self):
        _need(type(self.binding) is ReactiveWorkBindingV1 and type(self.canonical_json) is str,
              "typed work binding/canonical snapshot required")
        value = json.loads(self.canonical_json)
        _need(self.canonical_json == json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False),
              "canonical lossless work JSON required")
        if self.binding.batch_fingerprint is None:
            _row(value, self.binding.request_fingerprints[0], "SINGLE_RUN")
        else:
            _row(value, self.binding.batch_fingerprint, "SHARED_BATCH_CALLBACK_OWNER")
            children = value["candidate_work"]
            _need(type(children) is list and len(children) == len(self.binding.request_fingerprints),
                  "exact candidate work roster required")
            for index, (child, fingerprint) in enumerate(zip(children, self.binding.request_fingerprints, strict=True)):
                _row(child, fingerprint, "BATCH_PARTICIPANT", index=index, batch=self.binding.batch_fingerprint)

    @classmethod
    def parse(cls, payload, binding):
        _need(type(payload) is dict, "exact native work dict required")
        return cls(binding, json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False))

    def as_dict(self):
        return json.loads(self.canonical_json)


__all__ = ["ReactiveWorkBindingV1", "ReactiveWorkSnapshotV1"]
