"""Research-only joins of original meta, public artifact and actual-work owners."""
from contextlib import contextmanager
from functools import wraps
import inspect
import os
import threading
from time import perf_counter

from quantbt.core.research_audit import ColumnarResearchTableV1
from quantbt.optimization.work_capture import _exception_type, _safe_note, _task

SCHEMA = "quantbt.q121167.complete_study_provenance.v1"
_LOCK = threading.Lock()
_FORWARDED = frozenset({"admit_capacity", "register_request", "begin_account", "publish_native",
    "finish_account", "finalize", "accounts", "closed", "limits", "root"})


def _need(ok, reason):
    if not ok: raise ValueError("study provenance: " + reason)


def _project(value):
    from .carry167_public_projection import public_value
    return public_value(value)


def _write(method):
    @wraps(method)
    def guarded(self, *args, **kwargs):
        self.check()
        try: return method(self, *args, **kwargs)
        except BaseException:
            self.poisoned = True
            raise
    return guarded


class StudySink:
    """Bounded chunk publisher and census facade; never executes or selects."""

    def __init__(self, writer, *, project=None, page_rows=128):
        _need(type(page_rows) is int and 1 <= page_rows <= 1024, "finite page_rows required")
        self.writer, self.project, self.page_rows = writer, project or _project, page_rows
        self.chunks, self.counts, self.terminals, self.windows, self.completed, self.dispatches = {}, {}, {}, {}, {}, {}
        self.artifact_trials = {}
        self.snapshots, self.decisions, self.origins, self.models, self.tasks = {}, {}, {}, {}, {}
        self.policies = {}
        self.public_folds, self.public_meta = None, False
        self.native_returns, self.public_account = {}, None
        self.public, self.meta_complete, self.work_ledger = False, False, None
        self.pid, self.thread, self.task = os.getpid(), threading.get_ident(), _task()

    def __getattr__(self, name):
        if name in _FORWARDED: return getattr(self.writer, name)
        raise AttributeError(name)

    @property
    def poisoned(self): return self.writer.poisoned

    @poisoned.setter
    def poisoned(self, value): self.writer.poisoned = value

    def check(self):
        _need(os.getpid() == self.pid and threading.get_ident() == self.thread and _task() is self.task,
            "foreign process/thread/task owner")
        _need(not self.poisoned and not self.writer.closed, "closed or failed sink")

    @_write
    def append_chunk(self, chunk):
        self.check()
        _need(isinstance(chunk, ColumnarResearchTableV1) and chunk.chunk_id not in self.chunks,
            "unique typed chunk required")
        # Validate the small source census before publication; full rows live in
        # the existing archive, not another in-memory study/result copy.
        rows = chunk.to_records()
        try:
            for row in rows:
                table = chunk.table_name
                if table == "proposal_terminal":
                    study, trial = row["study"]["study_id"], row["trial"]
                    _need(type(study) is int and type(trial) is int and trial >= 0
                        and row["state"] in {"COMPLETE", "PRUNED", "FAIL"}, "terminal proposal disposition required")
                    seen = self.terminals.setdefault(study, set())
                    _need(trial not in seen, "duplicate terminal proposal")
                    seen.add(trial)
                elif table == "trials":
                    study, trial = row["study_id"], row["trial_id"]
                    _need(type(study) is int and type(trial) is int and trial >= 0,
                        "original artifact trial identity required")
                    seen = self.artifact_trials.setdefault(study, set())
                    _need(trial not in seen, "duplicate artifact attempted trial")
                    seen.add(trial)
                elif table == "window_intent":
                    _need(row["window"] not in self.windows, "duplicate financial window")
                    self.windows[row["window"]] = row["description"]
                elif table == "window_complete":
                    _need(row["window"] in self.windows and row["window"] not in self.completed,
                        "unique completed declared window required")
                    self.completed[row["window"]] = row["account"]
                elif table == "native_dispatch":
                    _need(row["window"] in self.windows and row["window"] not in self.dispatches,
                        "unique declared native dispatch required")
                    self.dispatches[row["window"]] = dict(account=row["account"],
                        invocation=row["invocation"], source_span_id=row["source_span_id"],
                        request_contract=row["request_contract"])
            self.writer.append_chunk(chunk)
            self.chunks[chunk.chunk_id] = dict(table=chunk.table_name, rows=chunk.row_count)
            self.counts[chunk.table_name] = self.counts.get(chunk.table_name, 0) + chunk.row_count
        except BaseException:
            self.poisoned = True
            raise

    append = append_chunk

    @_write
    def finish_account(self, number, result):
        self.check()
        answer = self.writer.finish_account(number, result)
        if not self.public and any(self.windows[w]["continuous"] and d["account"] == number
                for w, d in self.dispatches.items()):
            self.native_returns[number] = result.native
        return answer

    @_write
    def rows(self, table, records):
        self.check()
        # Each public metadata field may already contain a full study view.
        page_rows = 1 if table in {"public_meta_snapshots", "public_wfo_metadata", "public_result_metadata"} else self.page_rows
        page, ordinal = [], 0
        def emit():
            identity = f"provenance:{table}:{len(self.chunks):06d}:{ordinal:06d}"
            self.append_chunk(ColumnarResearchTableV1.from_records(table_name=table,
                chunk_id=identity, records=page))
        for row in records:
            page.append(self.project(row))
            if len(page) == page_rows:
                emit()
                ordinal += 1
                page = []
        if page or ordinal == 0: emit()

    @_write
    def value(self, table, key, payload):
        self.check()
        identity = f"provenance:{table}:{len(self.chunks):06d}:000000"
        self.append_chunk(ColumnarResearchTableV1.from_records(table_name=table,
            chunk_id=identity, records=[dict(key=key, payload=self.project(payload))]))

    @_write
    def export_public(self, result):
        self.check()
        _need(not self.public, "public result already exported")
        wf = result.metadata["walk_forward"]
        artifact = wf["research_audit"]
        _need(artifact is not None and len(set(artifact.table_names)) == len(artifact.table_names),
            "complete named research artifact required")
        declared = []
        for table in artifact.table_names:
            count, ids = 0, []
            for chunk in artifact.chunks(table):
                _need(chunk.table_name == table, "research artifact table identity differs")
                self.append_chunk(chunk)
                count += chunk.row_count
                ids.append(chunk.chunk_id)
            # Retain the source declaration even when it supplies no rows/chunks.
            declared.append(dict(table=table, rows=count, chunks=tuple(ids)))
        self.rows("research_table_roster", declared)
        for key in ("run_manifest", "search_space_manifest", "instrument_manifest"):
            self.value("research_manifests", key, getattr(artifact, key))
        self.rows("public_wfo_metadata", (dict(key=key, payload=value) for key, value in wf.items()
            if key not in {"research_audit", "meta_selection"}))
        self.rows("public_result_metadata", (dict(key=key, payload=value) for key, value in result.metadata.items()
            if key not in {"walk_forward", "walk_forward_result"}))
        from .carry167_public_projection import export_wfo_fields
        matches = [account for account, native in self.native_returns.items() if native is result.native]
        _need(len(matches) == 1, "original public native owner must match one retained continuous account")
        self.public_account = matches[0]
        export_wfo_fields(self, result, wf)
        original = result.metadata["walk_forward_result"]
        self.public_folds = tuple(f.fold_id for f in original.folds)
        if self.meta_complete:
            meta = wf["meta_selection"]
            _need(tuple(r["fold_id"] for r in meta["records"]) == self.public_folds
                and {r["fold_id"]: r["proposal"].decision_id for r in meta["records"]} == self.decisions
                and set(meta["models"]) == set(self.models)
                and tuple(r.revision_id for r in meta["observed_revisions"])
                    == tuple(self.origins[f] for f in self.public_folds), "final public meta identity differs")
            for key, collection in meta.items():
                if key == "models": records = (dict(key=k, payload=v) for k, v in collection.items())
                elif key in {"records", "tasks", "snapshots", "observed_revisions"}:
                    records = (dict(ordinal=i, payload=v) for i, v in enumerate(collection))
                else:
                    self.value("public_meta_metadata", key, collection)
                    continue
                self.rows("public_meta_" + key, records)
            self.public_meta = True
        self.native_returns.clear()
        self.public = True

    @_write
    def export_work(self, capture, *, require_complete=True):
        self.check()
        _need(self.work_ledger is None, "closed work already exported")
        _need(not capture._open, "closed actual source/financial/lineage ledger required")
        parts = {}
        for owner, getter in (("source", capture.snapshot), ("financial", capture.financial_snapshot),
                ("lineage", capture.lineage_snapshot), ("work", capture.financial_work_ledger_snapshot)):
            try:
                snapshot = getter()
                parts[owner] = dict(status="UNAVAILABLE_NO_SNAPSHOT") if snapshot is None else snapshot.metadata()
            except BaseException as error:
                parts[owner] = dict(status="UNAVAILABLE_SNAPSHOT_GETTER_FAILED", exception_type=_exception_type(error))
        collections = {"records", "work_units", "logical_tasks", "source_spans", "physical_accounts", "financial_records"}
        for owner, payload in parts.items():
            for key, value in payload.items():
                if key in collections:
                    self.rows("actual_" + owner + "_" + key, value)
            self.value("actual_work_summaries", owner, {k: v for k, v in payload.items() if k not in collections})
        self.work_ledger = parts["work"]
        _need(not require_complete or (all(not p.get("status", "").startswith("UNAVAILABLE") for p in parts.values())
            and parts["work"].get("capture_closed") and parts["work"].get("coverage_complete")
            and parts["work"].get("counters_available")), "incomplete or unavailable actual-work ledger; prefix retained")
        return self.work_ledger

    @_write
    def final_census(self, *, recorder, expected_fold_ids, attempts_per_fold, work_ledger):
        self.check()
        folds = tuple(expected_fold_ids)
        _need(folds and len(set(folds)) == len(folds) and all(type(f) is int for f in folds)
            and type(attempts_per_fold) is int and attempts_per_fold > 0, "explicit finite fold/attempt roster required")
        _need(self.public and self.public_meta and self.public_folds == folds and self.meta_complete and self.work_ledger == work_ledger,
            "public/meta/closed work exports required")
        _need(work_ledger["capture_closed"] and work_ledger["coverage_complete"]
            and work_ledger["counters_available"], "actual work not complete")
        expected = set(folds)
        _need(set(self.terminals) == expected and all(self.terminals[f] == set(range(attempts_per_fold)) for f in folds)
            and self.artifact_trials == self.terminals
            and recorder.proposal_count == len(folds) * attempts_per_fold,
            "full attempted-trial roster required")
        _need(set(self.snapshots) == set(self.decisions) == set(self.origins) == expected,
            "snapshot/decision/origin coverage incomplete")
        _need(len(self.windows) == len(self.completed) == len(self.dispatches) == recorder.windows
            == work_ledger["native_invocations"] == len(self.writer.accounts), "window/account/native census differs")
        physical = {p["invocation"]: p for p in work_ledger["physical_accounts"]}
        _need(len(physical) == len(work_ledger["physical_accounts"]) == len(self.dispatches)
            and {d["invocation"] for d in self.dispatches.values()} == set(physical)
            and len({d["account"] for d in self.dispatches.values()}) == len(self.dispatches)
            and {d["account"] for d in self.dispatches.values()} == set(self.writer.accounts) and all(
            d["invocation"] in physical and physical[d["invocation"]]["source_span_id"] == d["source_span_id"]
            and physical[d["invocation"]]["request_contract"] == d["request_contract"]
                == self.writer.accounts[d["account"]]["request"]["request_identity"]
            and physical[d["invocation"]]["outcome"] == "COMPLETE"
            and physical[d["invocation"]]["capture_complete"]
            and self.completed[w] == d["account"] for w, d in self.dispatches.items()),
            "original physical-account binding incomplete")
        deployment = [t for t in work_ledger["logical_tasks"] if t["role"] == "deployment"]
        _need(len(deployment) == 1 and len(deployment[0]["bridge_invocations"]) == 1,
            "exactly one continuous deployment required")
        continuous = [w for w, d in self.dispatches.items()
            if d["invocation"] == deployment[0]["bridge_invocations"][0]]
        _need(len(continuous) == 1 and self.windows[continuous[0]]["continuous"]
            and self.completed[continuous[0]] == self.public_account, "public deployment account identity differs")
        window = self.windows[continuous[0]]
        _need(len(window["policies"]) == len(folds)
            and window["policies"] == [self.policies[f] for f in folds]
            and deployment[0]["outcome"] == "COMPLETE"
            and deployment[0]["bridge_invocations"] == [self.dispatches[continuous[0]]["invocation"]],
            "continuous deployment policy/account binding differs")
        result = dict(schema=SCHEMA, status="COMPLETE_SOURCE_CENSUS_NOT_FINANCIAL_QUALIFICATION",
            folds=len(folds), attempts=recorder.proposal_count, models=len(self.models),
            windows=recorder.windows, continuous_deployments=1,
            checkpoint_recovery="NOT_PROVIDED", public_speedup_qualified=False)
        self.value("study_completion_census", "final", result)
        return result


class _MetaTap:
    def __init__(self, sink, folds, *, synthetic, clock):
        _need(folds and len(set(folds)) == len(folds) and all(type(f) is int for f in folds),
            "unique explicit meta fold roster required")
        self.sink, self.folds, self.synthetic, self.clock = sink, tuple(folds), synthetic, clock
        self.runtime, self.stages, self.open = None, {}, True

    def check(self, runtime):
        self.sink.check()
        _need(self.open, "closed meta tap")
        if self.runtime is None: self.runtime = runtime
        _need(self.runtime is runtime, "one original meta runtime owner required")

    def _deadline(self, runtime, fold):
        if self.synthetic: return
        limit = (fold.test_index[0] - fold.train_index[-1]).total_seconds()
        _need(0 <= self.clock() - runtime.started < limit,
            "decision custody missed original first-action clock; no shift/backdate")

    def call(self, name, delegate, runtime, *args, **kwargs):
        self.check(runtime)
        bound = inspect.signature(delegate).bind(runtime, *args, **kwargs)
        fold = None if name == "finalize" else bound.arguments["fold"]
        number = None if fold is None else fold.fold_id
        if number is not None:
            _need(type(number) is int and number in self.folds, "unknown meta fold")
            expected = {"begin_fold": None, "select": "snapshot", "observe": "decision"}[name]
            _need(self.stages.get(number) == expected, "duplicate or out-of-order meta stage")
            if name == "begin_fold":
                _need(number == self.folds[len(self.stages)] and all(s == "origin" for s in self.stages.values()),
                    "chronological completed-origin order required")
        else:
            _need(set(self.stages) == set(self.folds) and all(s == "origin" for s in self.stages.values())
                and not self.sink.meta_complete, "complete original meta origins required before finalize")
        try:
            answer = delegate(runtime, *args, **kwargs)
            if name == "begin_fold":
                snapshot = runtime.snapshot
                self.sink.value("meta_snapshots", str(number), dict(snapshot_id=snapshot.snapshot_id, snapshot=snapshot))
                self.sink.snapshots[number] = snapshot.snapshot_id
                self.stages[number] = "snapshot"
                self._deadline(runtime, fold)
            elif name == "select":
                record, task = runtime.records[-1], runtime.tasks[-1]
                _need(record["fold_id"] == number and record["training_snapshot_id"] == self.sink.snapshots[number],
                    "decision fold/snapshot identity differs")
                _need(record["task_id"] == task.task_id, "decision/task identity differs")
                self.sink.tasks[number] = task.task_id
                _need(len(fold.test_index) >= 2, "explicit financial policy interval required")
                first, last = fold.test_index[0], fold.test_index[-1]
                interval = fold.test_index[1].value - first.value
                self.sink.policies[number] = dict(params=self.sink.project(record["selected_params"]),
                    opening_at_ns=first.value - interval, closing_at_ns=last.value, first_action_at_ns=first.value)
                for identity, model in runtime.models.items():
                    if identity not in self.sink.models:
                        if self.synthetic: payload = self.sink.project(model)
                        else:
                            from quantbt.optimization.meta_selection.artifacts import dumps_model
                            payload = dumps_model(model)
                        self.sink.value("meta_models", identity, payload)
                        self.sink.models[identity] = payload
                proposal = record["proposal"]
                _need(proposal.model_id is None or proposal.model_id in self.sink.models,
                    "decision references missing original model")
                if self.synthetic: bundle = self.sink.project(proposal)
                else:
                    from quantbt.optimization.meta_selection.artifacts import dumps_decision
                    bundle = dumps_decision(proposal)
                self.sink.value("meta_decisions", str(number), dict(record=record, decision_bundle=bundle,
                    task=task, panel=runtime.panel, provenance="AUTHORED_INJECTED" if self.synthetic else "ORIGINAL_META_OWNER"))
                self.sink.decisions[number] = proposal.decision_id
                self.stages[number] = "decision"
                self._deadline(runtime, fold)
            elif name == "observe":
                revision = runtime.observed_revisions[-1]
                _need(revision.task.task_id == self.sink.tasks[number], "origin/task identity differs")
                self.sink.value("meta_origins", str(number), dict(revision_id=revision.revision_id,
                    revision=revision, completed_record=runtime.records[-1]))
                self.sink.origins[number] = revision.revision_id
                self.stages[number] = "origin"
            else:
                meta = bound.arguments["result"].metadata["meta_selection"]
                _need(len(meta["records"]) == len(meta["tasks"]) == len(meta["snapshots"])
                    == len(meta["observed_revisions"]) == len(self.folds)
                    and set(meta["models"]) == set(self.sink.models)
                    and {int(r["fold_id"]): r["proposal"].decision_id for r in meta["records"]} == self.sink.decisions
                    and tuple(r.revision_id for r in meta["observed_revisions"])
                        == tuple(self.sink.origins[f] for f in self.folds)
                    and tuple(s.snapshot_id for s in meta["snapshots"])
                        == tuple(self.sink.snapshots[f] for f in self.folds)
                    and tuple(t.task_id for t in meta["tasks"])
                        == tuple(self.sink.tasks[f] for f in self.folds), "final meta source census differs")
                collections = {"records", "models", "tasks", "snapshots", "observed_revisions"}
                if not meta["models"]: self.sink.rows("meta_models", [])
                self.sink.rows("meta_runtime_metadata", (dict(key=k, payload=v) for k, v in meta.items() if k not in collections))
                self.sink.meta_complete = True
            return answer
        except BaseException as error:
            try:
                if not self.sink.poisoned:
                    self.sink.value("meta_failure", name, dict(fold_id=number, exception_type=_exception_type(error),
                        completed_stages=dict((str(k), v) for k, v in self.stages.items()), original_error_preserved=True))
            except BaseException as auxiliary:
                _safe_note(error, "meta provenance failure custody: " + _exception_type(auxiliary))
            self.sink.poisoned = True
            raise


@contextmanager
def capture_meta(sink, *, expected_fold_ids, runtime_type=None, project=None, clock=None):
    synthetic = runtime_type is not None
    if not synthetic:
        _need(project is None and clock is None and sink.project is _project,
            "actual meta tap requires original serializers/clock")
        from quantbt.optimization.meta_selection.runtime import PublicMetaRuntime
        runtime_type = PublicMetaRuntime
    elif project is not None:
        _need(project is sink.project, "injected projection must match sink")
    _need(_LOCK.acquire(blocking=False), "nested/concurrent meta tap forbidden")
    installed, tap, original = [], None, None
    try:
        tap = _MetaTap(sink, tuple(expected_fold_ids), synthetic=synthetic, clock=clock or perf_counter)
        for name in ("begin_fold", "select", "observe", "finalize"):
            delegate = getattr(runtime_type, name)
            @wraps(delegate)
            def wrapper(runtime, *args, _name=name, _delegate=delegate, **kwargs):
                return tap.call(_name, _delegate, runtime, *args, **kwargs)
            setattr(runtime_type, name, wrapper)
            installed.append((name, delegate, wrapper))
        yield tap
    except BaseException as error:
        original = error
        raise
    finally:
        changed = []
        for name, delegate, wrapper in reversed(installed):
            if getattr(runtime_type, name) is wrapper: setattr(runtime_type, name, delegate)
            else: changed.append(name)
        if tap is not None: tap.open = False
        _LOCK.release()
        if changed:
            message = "meta provenance externally replaced hooks: " + ",".join(changed)
            if original is not None: _safe_note(original, message)
            else: raise RuntimeError(message)
