"""Opt-in legacy bridge observations, not certified account work totals."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
import hashlib
from itertools import islice
import json
from numbers import Integral
import weakref

from .work_capture import CaptureCapacityError, _exception_type, _finalize, _limit, _sha, _text, current_capture
from .legacy_native_work import NativeWorkBatch

SCHEMA = "quantbt.actual_work.legacy_bridge.v1"
ROUTES = frozenset({"rust_direct_target", "rust_prepared_batch", "rust_package_scenario_batch"})


def integer(value, name, *, minimum=0):
    if isinstance(value, bool) or not isinstance(value, Integral) or not minimum <= value <= (1 << 64) - 1:
        raise ValueError(f"{name}: bounded exact integer required")
    return int(value)


@dataclass(frozen=True, slots=True)
class LegacyRequestIdentity:
    route: str
    request_signatures: tuple[str, ...]
    # A batch row binds request, native binding, candidate/fold/scenario IDs.
    binding_rows: tuple[tuple[str, int, int, int], ...] = ()

    def __post_init__(self):
        if type(self.route) is not str or self.route not in ROUTES:
            raise ValueError("explicit legacy bridge route required")
        if type(self.request_signatures) is not tuple or not self.request_signatures:
            raise ValueError("nonempty immutable exact request signatures required")
        for value in self.request_signatures: _sha(value, "request signature")
        if type(self.binding_rows) is not tuple:
            raise ValueError("immutable native binding rows required")
        if self.route == "rust_direct_target":
            if len(self.request_signatures) != 1 or self.binding_rows:
                raise ValueError("direct target requires one request and no batch rows")
        elif self.route == "rust_package_scenario_batch":
            if self.binding_rows or len(self.request_signatures) > 65_536:
                raise ValueError("scenario inputs have native ordinals, not prepared candidate bindings")
        elif len(self.binding_rows) != len(self.request_signatures):
            raise ValueError("one exact binding row per prepared request required")
        for row in self.binding_rows:
            if type(row) is not tuple or len(row) != 4: raise ValueError("exact binding tuple required")
            _sha(row[0], "binding fingerprint")
            for value in row[1:]:
                if type(value) is not int: raise ValueError("canonical exact binding integer required")
                integer(value, "binding ID")
        keys = [row[1:] for row in self.binding_rows]
        if len(set(keys)) != len(keys): raise ValueError("unique prepared row identities required")

    @property
    def fingerprint(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class LegacyBridgeRecord:
    invocation: int
    task_ids: tuple[int, ...]
    request: LegacyRequestIdentity
    execution_crossings: int = 0
    execution_outcome: str = "NOT_DISPATCHED"
    execution_exception_type: str | None = None
    pre_execution_exception_type: str | None = None
    post_execution_exception_type: str | None = None
    capture_error_type: str | None = None
    raw_owner_fills: int | None = None
    raw_owner_commands: int | None = None
    raw_rows: tuple[tuple[int, int, int, int, int], ...] | None = None
    rows_complete: bool = False
    closed: bool = False
    native_work: NativeWorkBatch | None = None
    native_work_status: str = "NOT_REQUESTED"
    native_work_unavailable_reason: str | None = None
    native_work_error_type: str | None = None

    def __post_init__(self):
        if type(self.invocation) is not int or self.invocation < 1: raise ValueError("positive invocation ID required")
        if (type(self.task_ids) is not tuple or any(type(i) is not int or i < 1 for i in self.task_ids)
                or len(set(self.task_ids)) != len(self.task_ids)):
            raise ValueError("immutable unique positive task IDs required")
        if type(self.request) is not LegacyRequestIdentity: raise TypeError("typed legacy request required")
        if type(self.execution_crossings) is not int or self.execution_crossings not in (0, 1):
            raise ValueError("exact once-only execution crossing required")
        if type(self.execution_outcome) is not str or self.execution_outcome not in {"NOT_DISPATCHED", "PARTIAL", "COMPLETE", "FAILED", "CANCELLED"}:
            raise ValueError("explicit execution outcome required")
        if (self.execution_crossings == 0) != (self.execution_outcome == "NOT_DISPATCHED"):
            raise ValueError("execution outcome/crossing mismatch")
        if (self.execution_exception_type is not None) != (self.execution_outcome in {"FAILED", "CANCELLED"}):
            raise ValueError("failed execution requires original exception type")
        if type(self.closed) is not bool or type(self.rows_complete) is not bool: raise TypeError("explicit closed/rows-complete booleans required")
        for name in ("execution_exception_type", "pre_execution_exception_type", "post_execution_exception_type", "capture_error_type"):
            value = getattr(self, name)
            if value is not None: _text(value, name)
        if self.pre_execution_exception_type is not None and self.execution_outcome != "NOT_DISPATCHED":
            raise ValueError("pre-execution error cannot follow a crossing")
        if self.post_execution_exception_type is not None and self.execution_outcome != "COMPLETE":
            raise ValueError("post-execution error requires returned execution")
        for value in (self.raw_owner_fills, self.raw_owner_commands):
            if value is not None and (type(value) is not int or integer(value, "owner count") != value):
                raise ValueError("canonical optional owner count required")
        if self.raw_rows is not None:
            if type(self.raw_rows) is not tuple: raise TypeError("immutable observed rows required")
            keys = {r[1:] for r in self.request.binding_rows}
            for row in self.raw_rows:
                if type(row) is not tuple or len(row) != 5 or row[:3] not in keys:
                    raise ValueError("exact matching native row required")
                for j, value in enumerate(row):
                    if type(value) is not int: raise ValueError("canonical exact observed integer required")
                    integer(value, "observed row", minimum=-1 if j == 4 else 0)
            if len({r[:3] for r in self.raw_rows}) != len(self.raw_rows): raise ValueError("duplicate native row")
        if self.rows_complete and (self.raw_rows is None or len(self.raw_rows) != len(self.request.binding_rows)):
            raise ValueError("complete returned rows must cover every prepared binding")
        if any(v is not None for v in (self.raw_owner_fills, self.raw_owner_commands, self.raw_rows)) and self.execution_outcome != "COMPLETE":
            raise ValueError("owner observations require returned execution")
        if type(self.native_work_status) is not str or self.native_work_status not in {
                "NOT_REQUESTED", "UNAVAILABLE", "COMPLETE", "INCOMPLETE", "INVALID", "ERROR"}:
            raise ValueError("explicit native work capture status required")
        for name in ("native_work_unavailable_reason", "native_work_error_type"):
            if getattr(self, name) is not None: _text(getattr(self, name), name)
        if self.native_work is not None:
            if type(self.native_work) is not NativeWorkBatch or self.native_work_status != self.native_work.capture_status:
                raise ValueError("typed native work/status mismatch")
            if self.execution_crossings != 1 or self.execution_outcome == "PARTIAL":
                raise ValueError("native work requires a terminated execution crossing")
            if self.native_work_unavailable_reason is not None or self.native_work_error_type is not None:
                raise ValueError("parsed native work cannot have a bridge read error")
            if self.native_work.expected_rows != len(self.request.request_signatures):
                raise ValueError("native work roster must cover the Python request roster")
            if self.request.binding_rows:
                if any((native.candidate_id, native.fold_id, native.scenario_id) != binding[1:]
                       for native, binding in zip(self.native_work.rows, self.request.binding_rows, strict=True)):
                    raise ValueError("native work logical IDs disagree with prepared Python bindings")
            elif self.request.route == "rust_package_scenario_batch":
                for i, native in enumerate(self.native_work.rows):
                    if (native.scenario_id != i or native.request_fingerprint != self.request.request_signatures[i]
                            or any(value is not None for value in (native.runtime_id, native.runtime_generation,
                                                                  native.candidate_id, native.fold_id))):
                        raise ValueError("scenario native ordinal/fingerprint identity mismatch")
            elif any(value is not None for native in self.native_work.rows for value in (
                    native.runtime_id, native.runtime_generation, native.candidate_id, native.fold_id, native.scenario_id)):
                raise ValueError("direct native work cannot contain prepared runtime/binding IDs")
        elif self.native_work_status in {"COMPLETE", "INCOMPLETE", "INVALID"}:
            raise ValueError("native capture status requires its typed snapshot")
        if (self.native_work_status == "UNAVAILABLE") != (self.native_work_unavailable_reason is not None):
            raise ValueError("unavailable native work requires its reason")
        if (self.native_work_status == "ERROR") != (self.native_work_error_type is not None):
            raise ValueError("native work bridge error requires its type")


@dataclass(frozen=True, slots=True)
class LegacyCaptureSnapshot:
    run_id: str
    producer_revision: str
    records: tuple[LegacyBridgeRecord, ...]
    capture_closed: bool
    maximum_records: int = 100_000
    schema: str = SCHEMA

    def __post_init__(self):
        _text(self.run_id, "run_id")
        _sha(self.producer_revision, "producer_revision")
        _limit(self.maximum_records)
        if type(self.capture_closed) is not bool or type(self.schema) is not str or self.schema != SCHEMA:
            raise ValueError("exact capture schema/closed flag required")
        if (type(self.records) is not tuple or len(self.records) > self.maximum_records
                or any(type(r) is not LegacyBridgeRecord or r.invocation != i
                for i, r in enumerate(self.records, 1))):
            raise ValueError("immutable contiguous legacy records required")
        if sum(max(1, len(r.request.request_signatures), len(r.request.binding_rows), len(r.task_ids))
               for r in self.records) > self.maximum_records:
            raise ValueError("legacy binding row capacity exceeded")
        native_ids = [r.native_work.call_id for r in self.records if r.native_work is not None]
        if len(native_ids) != len(set(native_ids)):
            raise ValueError("native work call IDs must identify unique physical invocations")

    def metadata(self):
        value = json.loads(json.dumps(asdict(self)))
        value.update(execution_crossings=sum(r.execution_crossings for r in self.records),
            raw_owner_observations_qualified=False, full_study_qualified=False,
            missing_authorities=["legacy_physical_account_start_progress", "route_qualified_owner_counters",
                                 "numba_event_intrabar_package_owners"],
            unbound_bridge_ids=[r.invocation for r in self.records if not r.task_ids],
            unclosed_bridge_ids=[r.invocation for r in self.records if not r.closed],
            native_owner_complete_bridge_ids=[r.invocation for r in self.records
                if r.native_work is not None and r.native_work.capture_complete],
            native_owner_unavailable_bridge_ids=[r.invocation for r in self.records if r.native_work is None],
            scope="LEGACY_EXECUTION_BRIDGE_ATTEMPTS_NOT_SIX_COUNTER_COMPLETION")
        for record, row in zip(self.records, value["records"], strict=True):
            row["request_fingerprint"] = record.request.fingerprint
            row["scored_bars"] = None
            row["scored_bars_status"] = "UNAVAILABLE"
            row["native_account_starts"] = None
            row["native_account_starts_status"] = "UNAVAILABLE"
            units = sorted({native.scoring_unit for native in record.native_work.rows
                            if native.scoring_unit is not None}) if record.native_work is not None else []
            row["scoring_units"] = units
            row["scoring_unit"] = units[0] if len(units) == 1 else None
            if record.native_work is not None and record.native_work.capture_complete:
                for field, source in (("scored_bars", "scored_bars"), ("native_account_starts", "account_starts")):
                    if field == "scored_bars" and len(units) > 1:
                        row["scored_bars_status"] = "INCOMPATIBLE_NATIVE_SCORING_UNITS"
                        continue
                    counts = [getattr(native, source) for native in record.native_work.rows]
                    total = sum(counts) if all(count is not None for count in counts) else None
                    if total is not None and total <= (1 << 64) - 1:
                        row[field], row[field + "_status"] = total, "OBSERVED_NATIVE_OWNER"
            row["task_row_alignment"] = ("UNBOUND" if not record.task_ids else
                "MATCHED" if len(record.task_ids) == len(record.request.request_signatures) else "MISMATCH")
        return value


class LegacyWorkCollector:
    def __init__(self, capture):
        self._capture = weakref.ref(capture)
        self._run, self._revision, self._maximum = capture._run_id, capture._revision, capture._maximum_records
        self.records, self.closed, self._reserved_rows = [], False, 0
        self._native_call_ids = set()

    def check(self, *, live=True):
        capture = self._capture()
        if capture is None: raise RuntimeError("legacy capture owner was released")
        capture._check()
        if live and (self.closed or not capture._open): raise RuntimeError("legacy capture is closed")
        if live and current_capture() is not capture: raise RuntimeError("legacy capture is not active in this context")
        return capture

    def begin(self, identity):
        from .work_lineage import active_task_ids
        self.check()
        if type(identity) is not LegacyRequestIdentity: raise TypeError("typed legacy request identity required")
        task_ids = active_task_ids()
        rows = max(1, len(identity.request_signatures), len(identity.binding_rows), len(task_ids))
        if len(self.records) >= self._maximum or self._reserved_rows + rows > self._maximum:
            raise CaptureCapacityError("legacy bridge capacity exceeded before dispatch")
        row = LegacyBridgeRecord(len(self.records) + 1, task_ids, identity)
        self.records.append(row)
        self._reserved_rows += rows
        return _Invocation(self, row.invocation - 1)

    def snapshot(self):
        self.check(live=False)
        return LegacyCaptureSnapshot(self._run, self._revision, tuple(self.records), self.closed, self._maximum)

    def close(self):
        self.check(live=False)
        self.closed = True


class _Invocation:
    def __init__(self, owner, index):
        self.owner, self.index = owner, index
        self._output_owner = self._native_capsule = None

    def row(self):
        self.owner.check()
        row = self.owner.records[self.index]
        if row.closed: raise RuntimeError("legacy invocation is closed")
        from .work_lineage import active_task_ids
        if active_task_ids() != row.task_ids: raise RuntimeError("legacy logical task context changed")
        return row

    def put(self, **changes):
        self.owner.records[self.index] = replace(self.row(), **changes)

    def call(self, delegate, *args, **kwargs):
        if self.row().execution_crossings: raise RuntimeError("legacy invocation cannot retry execution")
        if not callable(delegate): raise TypeError("callable execution delegate required before crossing")
        self.put(execution_crossings=1, execution_outcome="PARTIAL")
        try: result = delegate(*args, **kwargs)
        except BaseException as error:
            self.put(execution_outcome="FAILED" if isinstance(error, Exception) else "CANCELLED",
                     execution_exception_type=_exception_type(error))
            raise
        self._output_owner = result
        self.put(execution_outcome="COMPLETE")
        return result

    def call_native(self, receiver, *, entries=None, dictionary=False):
        from .legacy_native_bridge import prepare_native_work
        row = self.row()
        if row.execution_crossings or row.native_work_status != "NOT_REQUESTED":
            raise RuntimeError("legacy invocation cannot retry execution or native capture setup")
        try:
            if type(dictionary) is not bool or dictionary and entries is not None:
                raise TypeError("dictionary capture is a direct-request projection only")
            plan = (prepare_native_work(receiver, entries=entries, allow_unavailable_route=True) if dictionary
                    else prepare_native_work(receiver, entries=entries))
            delegate = (receiver.execute if dictionary else receiver.execute_typed) if entries is None else receiver.execute_score
            args = () if entries is None else ([entry.native_binding for entry in entries],)
            if row.request.route == "rust_package_scenario_batch" and plan is not None:
                if tuple(item.request_fingerprint for item in plan.expected) != row.request.request_signatures:
                    raise ValueError("scenario roster changed before native dispatch")
        except BaseException as error:
            self.put(native_work_status="ERROR", native_work_error_type=_exception_type(error))
            raise
        if plan is None:
            reason = ("PACKAGE_SCENARIO_NATIVE_CAPABILITY_UNAVAILABLE" if row.request.route == "rust_package_scenario_batch"
                      else "NATIVE_CAPABILITY_UNAVAILABLE")
            self.put(native_work_status="UNAVAILABLE", native_work_unavailable_reason=reason)
            return self.call(delegate, *args)
        self._native_capsule = plan.capsule
        original = None
        try:
            return self.call(delegate, *args, work_capture=plan.capsule)
        except BaseException as error:
            original = error
            raise
        finally:
            _finalize(lambda: self._native_observation(plan), original)

    def _native_observation(self, plan):
        try:
            batch = plan.read()
            if self.row().execution_outcome == "COMPLETE" and batch.call_status != "COMPLETE":
                raise ValueError("returned native execution has non-complete call capture")
            if batch.call_id in self.owner._native_call_ids:
                raise ValueError("native work call ID reused by a different physical invocation")
            self.put(native_work=batch, native_work_status=batch.capture_status)
            self.owner._native_call_ids.add(batch.call_id)
        except BaseException as error:
            self.put(native_work_status="ERROR", native_work_error_type=_exception_type(error))
            raise

    def owner_counts(self, fills, commands):
        try:
            row = self.row()
            if row.execution_outcome != "COMPLETE" or row.raw_owner_fills is not None or row.raw_owner_commands is not None:
                raise RuntimeError("one same-pass owner observation after execution required")
            self.put(raw_owner_fills=integer(fills, "owner fills"), raw_owner_commands=integer(commands, "owner commands"))
        except BaseException as error:
            self.put(capture_error_type=_exception_type(error))
            raise

    def rows(self, rows):
        parsed = []
        try:
            row = self.row()
            if row.execution_outcome != "COMPLETE" or row.raw_rows is not None:
                raise RuntimeError("one returned batch observation after execution required")
            expected = {r[1:] for r in row.request.binding_rows}
            seen = set()
            for values in rows:
                if len(parsed) >= len(expected): raise ValueError("too many returned native rows")
                values = tuple(islice(values, 6))
                if len(values) != 5: raise ValueError("exact returned native row width required")
                values = tuple(integer(v, "row integer", minimum=-1 if j == 4 else 0) for j, v in enumerate(values))
                if values[:3] not in expected or values[:3] in seen:
                    raise ValueError("returned rows must uniquely match exact prepared bindings")
                seen.add(values[:3])
                parsed.append(values)
            self.put(raw_rows=tuple(parsed), rows_complete=len(parsed) == len(expected))
            if self.row().native_work is not None:
                from .legacy_native_bridge import check_output_rows
                check_output_rows(self.row().native_work, tuple(parsed))
        except BaseException as error:
            # A later bad row/getter must not erase a valid returned prefix.
            changes = dict(capture_error_type=_exception_type(error))
            if self.row().execution_outcome == "COMPLETE" and self.row().raw_rows is None:
                changes.update(raw_rows=tuple(parsed), rows_complete=False)
            self.put(**changes)
            raise

    def finish(self, error):
        try:
            row = self.row()
            if error is not None:
                for name, value in (("quantbt_native_output_owner", self._output_owner),
                                    ("quantbt_native_work_capture", self._native_capsule)):
                    if value is not None:
                        _finalize(lambda n=name, v=value: setattr(error, n, v), error)
            self.put(closed=True, pre_execution_exception_type=(
                _exception_type(error) if error is not None and row.execution_outcome == "NOT_DISPATCHED" else None), post_execution_exception_type=(
                _exception_type(error) if error is not None and row.execution_outcome == "COMPLETE" else None))
        finally:
            self._output_owner = self._native_capsule = None


def direct_identity(request):
    return LegacyRequestIdentity("rust_direct_target", (request.signature,))


def scenario_identity(request):
    from .legacy_native_bridge import scenario_request_fingerprints
    fingerprints = scenario_request_fingerprints(request.core)
    return LegacyRequestIdentity("rust_package_scenario_batch",
                                 (request.signature,) if fingerprints is None else fingerprints)


def batch_identity(entries):
    return LegacyRequestIdentity("rust_prepared_batch", tuple(e.request.signature for e in entries),
        tuple((e.binding_fingerprint, integer(e.candidate_id, "candidate"), integer(e.fold_id, "fold"),
               integer(e.scenario_id, "scenario")) for e in entries))


@contextmanager
def prepared_score_invocation(runtime, entries, *, columns=False):
    """Observe the shared execution and getters; keep adaptation in the scope."""
    with legacy_invocation(lambda: batch_identity(entries)) as work:
        matrix = (runtime.execute_score([entry.native_binding for entry in entries]) if work is None
                  else work.call_native(runtime, entries=entries))
        if columns:
            getter = getattr(matrix, "score_columns", None)
            if getter is None:
                raise RuntimeError(
                    "installed quantbt-native extension lacks the scalar-columns prepared-score API; "
                    "install a matching native wheel or use the explicit compatibility scorer"
                )
            payload = getter()
            if work is not None:
                work.rows(zip(*(payload[i] for i in (0, 1, 2, 3, 9)), strict=True))
        else:
            payload = dict(matrix.as_dict())
            if work is not None:
                work.rows(zip(*(payload[name] for name in ("candidate_id", "fold_id", "scenario_id", "status", "error_slot")), strict=True))
        yield matrix, payload


@contextmanager
def legacy_invocation(identity_factory):
    capture = current_capture()
    collector = None if capture is None else capture._legacy_work
    if collector is None:
        yield None
        return
    handle = collector.begin(identity_factory())
    original = None
    try: yield handle
    except BaseException as error:
        original = error
        raise
    finally: _finalize(lambda: handle.finish(original), original)
