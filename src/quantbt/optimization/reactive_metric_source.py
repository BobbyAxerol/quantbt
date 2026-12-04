"""Original local/worker Python metric custody, separate from scoring bars."""
from __future__ import annotations

from dataclasses import dataclass, replace
import json

from .reactive_native_work import ReactiveWorkBindingV1
from .work_capture import _exception_type, _sha, _text
from .metric_work_source import binding_id, metric_request

SCHEMA = "quantbt.actual_work.reactive_python_metrics.v1"


def _need(value, reason):
    if not value:
        raise ValueError("reactive Python metric work: " + reason)


@dataclass(frozen=True, slots=True)
class MetricSourceRecord:
    invocation: int
    task_ids: tuple[int, ...]
    binding: ReactiveWorkBindingV1
    route: str
    producer_pid: int
    outcome: str = "NOT_DISPATCHED"
    closed: bool = False
    capture_status: str = "NOT_OBSERVED"
    local_json: str | None = None
    remote_json: str | None = None
    transport_json: str | None = None
    errors: tuple[tuple[str, str], ...] = ()

    def __post_init__(self):
        _need(type(self.invocation) is int and self.invocation > 0 and type(self.producer_pid) is int
              and self.producer_pid > 0 and type(self.binding) is ReactiveWorkBindingV1, "exact owner identity")
        _need(type(self.task_ids) is tuple and all(type(i) is int and i > 0 for i in self.task_ids)
              and len(set(self.task_ids)) == len(self.task_ids), "immutable original task roster")
        _need(type(self.route) is str and self.route in
              {"scalar", "process", "metric", "metric_process", "batch", "cold_oos"}, "known route")
        _need(type(self.closed) is bool and type(self.outcome) is str and self.outcome in
              {"NOT_DISPATCHED", "PARTIAL", "COMPLETE", "FAILED", "CANCELLED"}
              and type(self.capture_status) is str
              and self.capture_status in {"NOT_OBSERVED", "CAPTURED", "MISSING", "ERROR"}, "explicit state")
        for value in (self.local_json, self.remote_json, self.transport_json):
            _need(value is None or type(value) is str and len(value.encode()) <= 2*1024**2,
                  "bounded immutable metric custody")
        _need(type(self.errors) is tuple and all(type(p) is tuple and len(p) == 2
              and all(type(s) is str and 0 < len(s) <= 1024 for s in p) for p in self.errors), "error identities")

    def metadata(self):
        local = None if self.local_json is None else json.loads(self.local_json)
        remote = None if self.remote_json is None else json.loads(self.remote_json)
        complete = False
        if self.capture_status == "CAPTURED":
            scopes = _validated_views(self, local, remote)
            complete = self.closed and all(scope is not None and scope["capture_closed"]
                and scope["capture_error_type"] is None and
                all(record["outcome"] != "PARTIAL" for record in scope["records"]) for scope in scopes)
        return dict(invocation=self.invocation, task_ids=list(self.task_ids), binding=self.binding.to_payload(),
            route=self.route, producer_pid=self.producer_pid, outcome=self.outcome, closed=self.closed,
            capture_status=self.capture_status, capture_complete=complete, local=local, remote=remote,
            transport=None if self.transport_json is None else json.loads(self.transport_json),
            errors=[list(p) for p in self.errors], scored_bars=None)


@dataclass(frozen=True, slots=True)
class MetricSourceSnapshot:
    run_id: str
    producer_revision: str
    records: tuple[MetricSourceRecord, ...]
    capture_closed: bool

    def __post_init__(self):
        _text(self.run_id, "run_id")
        _sha(self.producer_revision, "producer_revision")
        _need(type(self.capture_closed) is bool and type(self.records) is tuple and
              all(type(r) is MetricSourceRecord and r.invocation == i
                  for i, r in enumerate(self.records, 1)), "contiguous immutable source metric roster")

    def metadata(self):
        records = [r.metadata() for r in self.records]
        for row in records:
            if row["capture_status"] == "CAPTURED":
                local = row["local"]
                _need(local["run_id"] == f"{self.run_id}/metric/{row['invocation']}"
                      and local["producer_revision"] == self.producer_revision,
                      "local metric source identity mismatch")
        return dict(schema=SCHEMA, run_id=self.run_id, producer_revision=self.producer_revision,
            capture_closed=self.capture_closed, records=records,
            coverage_complete=self.capture_closed and all(row["capture_complete"] for row in records),
            scored_bars=None, six_counter_complete=False, whole_study_qualified=False,
            scope="ORIGINAL_PYTHON_METRIC_DISPATCHES_NOT_NATIVE_SCORING_BARS")


def _validated_views(row, local, remote):
    from ..metrics.work_capture import MetricWorkSnapshotV1

    snapshot = MetricWorkSnapshotV1.from_payload(local)
    permitted = {*row.binding.request_fingerprints, binding_id(row.binding)}
    _need(snapshot.binding == binding_id(row.binding) and snapshot.producer_pid == row.producer_pid
          and snapshot.capture_closed and snapshot.maximum_records <= 256
          and all(record.binding in permitted for record in snapshot.records),
          "local metric request/producer identity mismatch")
    scopes = [snapshot.metadata()]
    if row.route in {"process", "metric_process"}:
        from ..backends.reactive_process_metric_work import validate_process_metric_work

        _need(type(remote) is dict, "captured worker metric envelope missing")
        settings = dict(schema="quantbt.metric_work.request.v1", producer_revision=snapshot.producer_revision,
                        maximum_records=snapshot.maximum_records)
        validated = validate_process_metric_work(remote, row.binding, settings,
            session_id=remote.get("session_id"), generation=remote.get("generation"),
            request_id=remote.get("request_id"), worker_pid=remote.get("worker_pid"),
            physical_capture=dict(binding=row.binding.to_payload(), producer_pid=remote.get("worker_pid")))
        scopes.append(None if validated["capture_error_type"] is not None else validated["capture"])
    return scopes


def validate_physical_metric_join(observed, physical, revision):
    """Detached process views must rejoin the original physical epoch, not themselves."""
    if observed.capture_status != "CAPTURED" or observed.route not in {"process", "metric_process"}:
        return
    from ..backends.reactive_process_metric_work import validate_process_metric_work

    local = json.loads(observed.local_json)
    remote = json.loads(observed.remote_json)
    raw = None if physical.raw_capture_json is None else json.loads(physical.raw_capture_json)
    _need(type(raw) is dict and "capture" in raw, "original process physical source missing")
    validate_process_metric_work(remote, observed.binding,
        dict(schema="quantbt.metric_work.request.v1", producer_revision=revision,
             maximum_records=local["maximum_records"]),
        session_id=physical.session_id, generation=physical.generation, request_id=physical.request_id,
        worker_pid=physical.worker_pid, physical_capture=raw["capture"])


def new_record(row):
    return MetricSourceRecord(row.invocation, row.task_ids, row.binding, row.route, row.producer_pid)


def harvest(handle, original):
    from ..backends.reactive_process_metric_work import detach_metric_payload, validate_process_metric_work
    from ..metrics.work_capture import MetricWorkSnapshotV1

    collector = handle.collector
    capture = collector.check(live=False)
    physical = collector.records[handle.index]
    row = collector.metric_records[handle.index]
    changes = dict(outcome=physical.outcome, closed=True)
    errors, first, detached = [], None, {}

    def attempt(stage, function):
        nonlocal first
        try:
            return function()
        except BaseException as error:
            errors.append((stage, _exception_type(error)))
            if first is None:
                first = error
            return None

    def freeze(stage, value):
        copied = detach_metric_payload(value)
        changes[stage + "_json"] = json.dumps(copied, sort_keys=True, separators=(",", ":"), allow_nan=False)
        detached[stage] = copied
        return copied

    local_owner = getattr(handle, "_local_metric_owner", None)
    if local_owner is not None:
        attempt("local_getter", lambda: freeze("local", local_owner.snapshot().metadata()))
    if row.route in {"process", "metric_process"}:
        for stage, getter in (("remote", handle._metric_getter), ("transport", handle._metric_transport)):
            attempt(stage + "_getter", lambda stage=stage, getter=getter: freeze(stage, getter()))

    def validate_local():
        value = detached.get("local")
        _need(value is not None, "local metric scope was not observed")
        snapshot = MetricWorkSnapshotV1.from_payload(value)
        _need(snapshot.run_id == f"{capture._run_id}/metric/{row.invocation}"
              and snapshot.producer_revision == capture._revision and snapshot.binding == binding_id(row.binding)
              and snapshot.producer_pid == row.producer_pid and snapshot.capture_closed,
              "local metric source identity/closure mismatch")
        _need(snapshot.maximum_records == metric_request(collector)["maximum_records"], "local record capacity mismatch")
        permitted = {*row.binding.request_fingerprints, binding_id(row.binding)}
        _need(all(r.binding in permitted for r in snapshot.records), "foreign local metric participant")
        if original is None:
            _need(snapshot.capture_error_type is None and all(r.outcome == "COMPLETE" for r in snapshot.records),
                  "returned local metric prefix incomplete")

    attempt("local_validation", validate_local)

    def validate_remote():
        value = detached.get("remote")
        physical_raw = None if physical.raw_capture_json is None else json.loads(physical.raw_capture_json)
        _need(type(physical_raw) is dict and "capture" in physical_raw, "original process physical source missing")
        validated = validate_process_metric_work(value, row.binding, metric_request(collector),
            session_id=physical.session_id, generation=physical.generation, request_id=physical.request_id,
            worker_pid=physical.worker_pid, physical_capture=physical_raw["capture"])
        _need(validated == value, "worker metric snapshot changed during validation")
        handle._transport(detached.get("transport"), value, key="metric_work")

    if row.route in {"process", "metric_process"}:
        attempt("remote_validation", validate_remote)
    changes["capture_status"] = "CAPTURED" if not errors else "ERROR"
    changes["errors"] = tuple(errors)
    collector.metric_records[handle.index] = replace(row, **changes)
    if first is not None:
        raise first
