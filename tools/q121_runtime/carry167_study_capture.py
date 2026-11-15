"""Opt-in research custody around existing owners; never another execution route."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, is_dataclass
import inspect
import os
from pathlib import Path
import threading
from time import perf_counter
from types import SimpleNamespace

from quantbt.core.research_audit import ColumnarResearchTableV1
from quantbt.contracts._shared import canonical_json
from quantbt.optimization.work_capture import _exception_type, _safe_note, _task, current_capture

from . import campaign164_store as store
from . import carry167_packed_archive as packed

SCHEMA = "quantbt.q121167.live_study_capture.v1"
_LOCK = threading.Lock()
_WINDOW = ContextVar("carry167_writer_window", default=None)
_STUDY = ContextVar("carry167_writer_study", default=None)
_PARTIAL = ContextVar("carry167_writer_partial", default=None)


def _need(ok, reason):
    store.require(ok, "study capture: " + reason)


def _period(window):
    parts = window.parts or (window,)
    return dict(schema=window.schema, route=window.route, source_signature=window.source_signature,
        params=dict(window.params), continuous=bool(window.parts), policies=[dict(params=dict(p.params),
            opening_at_ns=p.period.opening_at_ns, closing_at_ns=p.period.closing_at_ns,
            first_action_at_ns=p.period.first_action_at_ns) for p in parts])


def _request_bytes(request):
    return canonical_json(request).encode("utf-8")


class StudyRecorder:
    def __init__(self, writer, *, run_binding, maximum_windows, maximum_proposals,
                 request_encoder, distribution_encoder, clock, synthetic, result_reserve_bytes,
                 expected_request_sha256=None):
        for value in (maximum_windows, maximum_proposals):
            _need(type(value) is int and 0 < value <= 100000, "finite work capacity required")
        _need(type(run_binding) is dict, "explicit run binding required")
        # Freeze only immutable provenance, never strategy/account/model state.
        self.binding = store.json_object(store.json_bytes(run_binding))
        self.writer, self.maximum_windows, self.maximum_proposals = writer, maximum_windows, maximum_proposals
        self.request_encoder, self.distribution_encoder, self.clock = request_encoder, distribution_encoder, clock
        self.pid, self.thread, self.task = os.getpid(), threading.get_ident(), _task()
        self.open, self.failed, self.windows, self.proposal_count = False, False, 0, 0
        self.chunks, self.native_bindings = {}, set()
        self.synthetic = synthetic
        _need(type(result_reserve_bytes) is int and 4 * 1024**2 + 5 * packed.base.HEADER_CAP <= result_reserve_bytes <= 192 * 1024**2,
            "explicit finite result reservation required")
        self.result_reserve_bytes = result_reserve_bytes
        _need(expected_request_sha256 is None or (type(expected_request_sha256) is str
            and len(expected_request_sha256) == 64 and all(c in "0123456789abcdef" for c in expected_request_sha256)),
            "expected original request must be a canonical SHA256")
        self.expected_request_sha256 = expected_request_sha256
        self.provenance = dict(kind="synthetic_test", fidelity="AUTHORED_INJECTED_NOT_NATIVE") if synthetic else dict(
            kind="actual_native", fidelity="REAL_PRICES_AND_RATES_MODELED_EXECUTION")

    def _check(self):
        _need(self.open and not self.failed and not self.writer.poisoned, "closed or failed recorder cannot dispatch")
        _need(os.getpid() == self.pid and threading.get_ident() == self.thread and _task() is self.task,
            "foreign process/thread/task ownership")

    def _financial_owner(self):
        if not self.synthetic:
            capture = current_capture()
            _need(capture is not None and capture._financial_work is not None and capture._lineage is not None,
                "native financial work and lineage must be active before dispatch")

    def _event(self, table, row):
        self._check()
        identity = f"capture:{table}:{len(self.chunks):06d}"
        chunk = ColumnarResearchTableV1.from_records(table_name=table, chunk_id=identity,
            records=[dict(schema=SCHEMA, **row)])
        self.writer.append_chunk(chunk)
        self.chunks[identity] = dict(table=table, rows=1)

    def _failure(self, frame, error):
        """Available original partial only; never rerun an account for custody."""
        try:
            partial = frame.deferred_partial
            if partial is None: partial = getattr(error, "quantbt_financial_partial", None)
            status = ("ORIGINAL_COMPLETE_NATIVE_ALREADY_RETAINED" if frame.native_published else
                "NATIVE_CAPTURE_ATTEMPT_RETAINED_NOT_SUCCESS" if frame.native_seen else
                "UNAVAILABLE_NO_ATTACHED_NATIVE_NOT_INVENTED")
            if partial is not None and not frame.native_seen:
                native = getattr(partial, "native", partial)
                path = Path(self.writer.root) / f"failed-native-{frame.number:06d}"
                packed.write_output(path, SimpleNamespace(native=native, metadata=dict(window=frame.number),
                    observation_history=None), binding=dict(self.binding, window=frame.number),
                    provenance=self.provenance, exception=error,
                    limits=packed.Limits(max_encoded_bytes=4 * 1024**2, max_segments=64))
                frame.native_seen = True
                status = "ATTACHED_ORIGINAL_NATIVE_RETAINED_UNCERTIFIED"
            if not self.writer.poisoned:
                self._event("window_failure", dict(window=frame.number, account=frame.account,
                    exception_type=_exception_type(error), partial_custody=status,
                    seconds=self.clock() - frame.started, original_error_preserved=True))
        except BaseException as auxiliary:
            _safe_note(error, "study writer failure custody: " + _exception_type(auxiliary))
        self.failed, self.writer.poisoned = True, True

    def window_call(self, delegate, config, window):
        self._check()
        self._financial_owner()
        _need(window.route in ({"event_driven", "feedback", "static"} if self.synthetic else {"event_driven"}),
            "unsupported financial window route")
        _need(_WINDOW.get() is None and self.windows < self.maximum_windows, "nested/window capacity before dispatch")
        self.windows += 1
        description = _period(window)
        frame = SimpleNamespace(number=self.windows, description=description, retention=config.report_level,
            account=None, native_seen=False, binding=None, deferred_partial=None, started=self.clock(),
            native_published=False, dispatch_at=None, native_at=None, retained_at=None, bridge={})
        self._event("window_intent", dict(window=frame.number, description=description, retention=config.report_level,
            study=_STUDY.get(), native_start_status="NOT_INFERRED_FROM_WINDOW_INTENT"))
        token = _WINDOW.set(frame)
        try:
            result = delegate(config, window)
            _need(frame.account is not None and frame.native_seen, "exact native output missing before score supplement")
            started = self.clock()
            self.writer.finish_account(frame.account, result)
            self._event("window_complete", dict(window=frame.number, account=frame.account,
                seconds=self.clock() - frame.started, supplement_seconds=self.clock() - started,
                pre_dispatch_seconds=None if frame.dispatch_at is None else frame.dispatch_at - frame.started,
                bridge_owner_span_seconds=None if frame.native_at is None else frame.native_at - frame.dispatch_at,
                bridge_calls=frame.bridge,
                phase_cost_scope="INSTRUMENTED_BRIDGE_AND_PYTHON_NOT_NATIVE_ONLY_OR_MATCHED_LATENCY",
                measurement_status="DECLARED_ORIGINAL_SCORE_NOT_RECOMPUTED"))
            return result
        except BaseException as error:
            self._failure(frame, error)
            raise
        finally:
            _WINDOW.reset(token)

    def invocation_call(self, delegate, invocation, kind, operation, *args):
        self._check()
        frame = _WINDOW.get()
        if kind in {"batch", "construct"}:
            _need(frame is not None and frame.account is None and args,
                "one native invocation per declared window required")
            self.writer.admit_capacity(self.result_reserve_bytes, records=12)
            started = self.clock()
            raw = self.request_encoder(args[0])
            _need(self.expected_request_sha256 is None or store.digest(raw) == self.expected_request_sha256,
                "actual request differs from prepared identity before native dispatch")
            ref = self.writer.register_request(raw, request_identity=invocation.request)
            binding = dict(run=self.binding, window=frame.number, invocation=invocation.invocation,
                source_span_id=invocation.parent, route=invocation.route, request_contract=invocation.request,
                description=frame.description, retention=frame.retention)
            identity = store.digest(store.json_bytes(binding))
            _need(identity not in self.native_bindings, "duplicate invocation binding")
            frame.account = self.writer.begin_account(request=ref, binding=binding, native_binding=binding)
            frame.binding = binding
            self.native_bindings.add(identity)
            self._event("native_dispatch", dict(window=frame.number, account=frame.account,
                source_span_id=invocation.parent, invocation=invocation.invocation,
                request_contract=invocation.request, request_bytes=len(raw), request_custody_seconds=self.clock() - started,
                native_start_status="INTENT_ONLY_ACTUAL_WORK_OWNER_REQUIRED"))
            self.writer.admit_capacity(self.result_reserve_bytes, records=12)
            frame.dispatch_at = self.clock()
        else:
            _need(frame is not None and frame.account is not None and frame.binding is not None
                and frame.binding["invocation"] == invocation.invocation
                and frame.binding["source_span_id"] == invocation.parent,
                "every native crossing requires its declared invocation")
        started = self.clock()
        try:
            return delegate(invocation, kind, operation, *args)
        finally:
            if frame is not None:
                row = frame.bridge.setdefault(kind, dict(calls=0, seconds=0.0))
                row["calls"] += 1
                row["seconds"] += self.clock() - started

    def invocation_result(self, delegate, invocation, native):
        self._check()
        frame = _WINDOW.get()
        _need(frame is not None and frame.account is not None and not frame.native_seen
            and frame.binding["invocation"] == invocation.invocation
            and frame.binding["source_span_id"] == invocation.parent, "native output/invocation binding")
        frame.native_at = self.clock()
        if _PARTIAL.get() is not None:
            frame.deferred_partial = native
        try:
            answer = delegate(invocation, native)
        except BaseException as error:
            # The original owner is available even if its telemetry getter failed.
            try: error.quantbt_financial_partial = native
            except BaseException: pass
            raise
        if _PARTIAL.get() is not None:
            return answer
        frame.native_seen = True
        started = self.clock()
        self.writer.publish_native(frame.account, SimpleNamespace(native=native,
            metadata=frame.binding, observation_history=None), binding=frame.binding,
            provenance=self.provenance,
            limits=packed.Limits(max_encoded_bytes=4 * 1024**2, max_segments=64))
        frame.native_published = True
        frame.retained_at = self.clock()
        self._event("native_retained", dict(window=frame.number, account=frame.account,
            capture_seconds=self.clock() - started, scope="ORIGINAL_NATIVE_BEFORE_MEASUREMENT"))
        return answer

    def invocation_partial(self, delegate, invocation, original):
        self._check()
        token = _PARTIAL.set(original)
        try:
            return delegate(invocation, original)
        finally:
            _PARTIAL.reset(token)

    def engine_call(self, delegate, engine, *args, **kwargs):
        self._check()
        self._financial_owner()
        _need(getattr(engine, "_mode5_runtime", None) is None, "ordered ask/tell runtime is not covered")
        if not self.synthetic:
            from quantbt.backends.financial_wfo_scorer import FinancialWfoEndpointScorerV1
            _need(type(engine.scorer) is FinancialWfoEndpointScorerV1
                and engine.config.optimization_mode == "mode_4_is_only_robust"
                and engine.config.optimization_schedule == "per_fold_causal",
                "only registered financial Mode4/per-fold-causal engine is covered")
        _need(_STUDY.get() is None, "nested optimizer study forbidden")
        supplied = inspect.signature(delegate).bind(engine, *args, **kwargs)
        supplied.apply_defaults()
        study = dict(study_id=supplied.arguments.get("study_id", 0),
            random_seed=supplied.arguments.get("random_seed"),
            evaluate_oos_candidates=supplied.arguments.get("evaluate_oos_candidates", True))
        token = _STUDY.set(study)
        try:
            result = delegate(engine, *args, **kwargs)
            _need(type(result) is tuple and len(result) == 3, "original study record tuple required")
            selected, trials, candidates = result
            for table, records in (("returned_trials", trials), ("returned_candidates", candidates),
                                   ("returned_selection", (selected,))):
                for ordinal, record in enumerate(records):
                    # The shared research codec retains original Timestamp
                    # fields; score-declaration records have a different codec.
                    payload = asdict(record) if is_dataclass(record) and not isinstance(record, type) else record
                    self._event(table, dict(study=study, record_ordinal=ordinal, record=payload,
                        record_type=type(record).__module__ + "." + type(record).__qualname__))
            return result
        except BaseException:
            self.failed, self.writer.poisoned = True, True
            raise
        finally:
            _STUDY.reset(token)

    def optimize_call(self, delegate, study, objective, *args, **kwargs):
        self._check()
        scope = _STUDY.get()
        _need(scope is not None and not args and kwargs.get("n_jobs", 1) == 1,
            "declared sequential WFO study required")
        def observed(trial):
            self._check()
            _need(self.proposal_count < self.maximum_proposals, "proposal capacity before sampling")
            self.proposal_count += 1
            self._event("proposal_intent", dict(study=scope, trial=trial.number,
                status="BEFORE_ORIGINAL_SAMPLING", params=None, native_starts="NOT_INFERRED"))
            try:
                answer = objective(trial)
            except BaseException as error:
                try:
                    self._event("objective_raised", dict(study=scope, trial=trial.number,
                        exception_type=_exception_type(error), params=dict(trial.params)))
                except BaseException as auxiliary:
                    self.failed, self.writer.poisoned = True, True
                    _safe_note(error, "study objective failure custody: " + _exception_type(auxiliary))
                raise
            self._event("objective_returned", dict(study=scope, trial=trial.number,
                value=answer, params=dict(trial.params)))
            return answer
        def terminal(current, trial):
            self._check()
            self._event("proposal_terminal", dict(study=scope, trial=trial.number, state=trial.state.name,
                values=None if trial.values is None else tuple(trial.values), params=dict(trial.params),
                user_attrs=dict(trial.user_attrs), system_attrs=dict(trial.system_attrs),
                distributions={key: self.distribution_encoder(value) for key, value in trial.distributions.items()},
                intermediate_values={str(key): value for key, value in trial.intermediate_values.items()},
                datetime_start=None if trial.datetime_start is None else trial.datetime_start.isoformat(),
                datetime_complete=None if trial.datetime_complete is None else trial.datetime_complete.isoformat(),
                wall_clock_scope="OPTUNA_METADATA_NOT_ECONOMIC_AVAILABILITY"))
        original_callbacks = tuple(kwargs.get("callbacks") or ())
        def completion(current, trial):
            original = None
            try:
                for callback in original_callbacks:
                    callback(current, trial)
            except BaseException as error:
                original = error
                raise
            finally:
                try: terminal(current, trial)
                except BaseException as auxiliary:
                    self.failed, self.writer.poisoned = True, True
                    if original is None: raise
                    _safe_note(original, "study terminal failure custody: " + _exception_type(auxiliary))
        forwarded = dict(kwargs, callbacks=[completion])
        return delegate(study, observed, **forwarded)


@contextmanager
def record_study(writer, *, run_binding, runtime=None, invocation_type=None,
                 study_type=None, engine_type=None, request_encoder=None,
                 distribution_encoder=None, maximum_windows=5000, maximum_proposals=4096,
                 clock=perf_counter, result_reserve_bytes=16 * 1024**2, expected_request_sha256=None):
    injected = any(value is not None for value in (runtime, invocation_type, study_type, engine_type))
    if injected:
        _need(all(value is not None for value in (runtime, invocation_type, study_type, engine_type)),
            "complete authored binding injection required")
    else:
        _need(request_encoder is None and distribution_encoder is None and clock is perf_counter,
            "actual capture requires canonical encoders and clock")
        from quantbt.backends import financial_wfo_runtime as runtime
        from quantbt.optimization.financial_work_capture import _FinancialInvocation as invocation_type
        from quantbt.walkforward import WalkForwardEngine as engine_type
        from optuna.study import Study as study_type
    if distribution_encoder is None:
        from optuna.distributions import distribution_to_json
        distribution_encoder = distribution_to_json
    _need(_LOCK.acquire(blocking=False), "nested/concurrent recorder forbidden")
    recorder = None
    installed, original = [], None
    try:
        recorder = StudyRecorder(writer, run_binding=run_binding, maximum_windows=maximum_windows,
            maximum_proposals=maximum_proposals, request_encoder=request_encoder or _request_bytes,
            distribution_encoder=distribution_encoder, clock=clock, synthetic=injected,
            result_reserve_bytes=result_reserve_bytes, expected_request_sha256=expected_request_sha256)
        hooks = ((runtime, "execute_financial_window", recorder.window_call),
            (invocation_type, "call", recorder.invocation_call),
            (invocation_type, "result", recorder.invocation_result),
            (invocation_type, "partial", recorder.invocation_partial),
            (engine_type, "optimize_params", recorder.engine_call),
            (study_type, "optimize", recorder.optimize_call))
        for owner, name, observe in hooks:
            delegate = getattr(owner, name)
            def wrapper(*args, _delegate=delegate, _observe=observe, **kwargs):
                return _observe(_delegate, *args, **kwargs)
            setattr(owner, name, wrapper)
            installed.append((owner, name, delegate, wrapper))
        recorder.open = True
        yield recorder
    except BaseException as error:
        original = error
        raise
    finally:
        changed = []
        for owner, name, delegate, wrapper in reversed(installed):
            if getattr(owner, name) is wrapper:
                setattr(owner, name, delegate)
            else:
                changed.append(name)
        if recorder is not None: recorder.open = False
        _LOCK.release()
        if changed:
            if original is not None: _safe_note(original, "study capture externally replaced hooks: " + ",".join(changed))
            else: raise RuntimeError("study capture: externally replaced hooks: " + ",".join(changed))
