"""Authored source-only hook witnesses; no native account or optimizer runs."""
import builtins
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import threading
from types import SimpleNamespace as NS

import pandas as pd
import pytest

from tests.q12116.carry_imports import carry_imports, carry_import_scope as carry_import_scope

ROOT = Path(__file__).resolve().parents[2]
with carry_imports():
    from quantbt.core.research_audit import ColumnarResearchTableV1
    from tools.q121_runtime import carry167_study_capture as capture


@dataclass
class Wrapper:
    native: object
    metadata: dict
    observation_history: object
    score: object
    future_field: object = ("retained", None)


@dataclass
class TrialRecord:
    trial_id: int
    params: dict
    objective: float
    fold_metrics: list
    pruned: bool = False
    selection_metadata: dict = field(default_factory=dict)
    schema_version: int = field(init=False, default=7)


class DuplicatePruned(Exception):
    pass


class OriginalFailure(Exception):
    pass


def window(*, params=None, opening=100, closing=200, first=110, parts=(), route="feedback"):
    return NS(parts=parts, period=NS(opening_at_ns=opening, closing_at_ns=closing,
        first_action_at_ns=first), params={"p": 1} if params is None else params,
        source_signature="b" * 64, schema="authored.window.v1", route=route)


class WriterSpy:
    def __init__(self, root, log):
        self.root, self.log, self.poisoned = root, log, False
        self.requests, self.accounts, self.native, self.finished, self.chunks = [], [], [], [], []
        self.fail_on, self.error = None, OriginalFailure("writer failure")

    def touch(self, stage):
        self.log.append((stage,))
        if self.fail_on == stage:
            self.poisoned = True
            raise self.error

    def admit_capacity(self, reserve_bytes, *, records=12):
        self.touch("admit")
        self.log.append(("reservation", reserve_bytes, records))

    def register_request(self, raw, *, request_identity):
        self.touch("register")
        ref = dict(request_identity=request_identity, raw_sha256=sha256(raw).hexdigest())
        self.requests.append((raw, request_identity, ref))
        return dict(ref)

    def begin_account(self, *, request, binding, native_binding):
        self.touch("begin")
        number = len(self.accounts)
        self.accounts.append(dict(number=number, request=deepcopy(request),
            binding=deepcopy(binding), native_binding=deepcopy(native_binding)))
        return number

    def publish_native(self, number, result, *, binding, provenance, limits=None):
        self.touch("publish")
        self.native.append((number, result, deepcopy(binding), deepcopy(provenance), limits))
        return dict(manifest_sha256="c" * 64)

    def finish_account(self, number, result):
        self.touch("finish")
        self.finished.append((number, result))

    def append_chunk(self, chunk):
        assert isinstance(chunk, ColumnarResearchTableV1)
        self.touch("chunk:" + chunk.table_name)
        self.chunks.append(chunk)

    def rows(self, table):
        return [row for chunk in self.chunks if chunk.table_name == table for row in chunk.to_records()]


@pytest.fixture
def h(tmp_path, monkeypatch):
    state = NS(log=[], partial_packets=[], config=NS(report_level="audit"), window=window(),
        request=object(), raw=b"exact-typed-request\x00\xff", native=object(), score={"status": "VALID", "value": 1.25},
        preflight=None, delegate_error=None, getter_error=None, metric_error=None, partial_on_error=False,
        delegate_calls=0, getter_inputs=[], runtime_calls=0, objective_calls=[], engine_calls=[],
        callback_error=None, objective_error=None, objective_hook=None, n_trials=2, n_jobs=1, ticks=0)
    state.writer = WriterSpy(tmp_path, state.log)

    def clock():
        state.ticks += 1
        return state.ticks / 4

    def encode(request):
        assert request is state.request
        state.log.append(("encode", request))
        return state.raw

    def partial_packet(path, result, **kwargs):
        state.partial_packets.append((path, result, kwargs))
        return dict(manifest_sha256="d" * 64)

    monkeypatch.setattr(capture, "_task", lambda: None)
    monkeypatch.setattr(capture.packed, "write_output", partial_packet)

    class Invocation:
        def __init__(self, number, route):
            self.invocation, self.parent, self.request, self.route = number, 101, "a" * 64, route

        def call(self, kind, delegate, *args):
            state.log.append(("call", kind))
            return delegate(*args)

        def result(self, native):
            state.log.append(("getter",))
            state.getter_inputs.append(native)
            if state.getter_error is not None:
                raise state.getter_error
            return None

        def partial(self, error):
            partial = getattr(error, "quantbt_financial_partial", None)
            if partial is not None:
                self.result(partial)

    def execute(config, selected_window):
        state.runtime_calls += 1
        if state.preflight is not None:
            state.preflight()
        invocation = Invocation(state.runtime_calls, selected_window.route)

        def delegate(request):
            assert request is state.request
            state.delegate_calls += 1
            state.log.append(("delegate",))
            if state.delegate_error is not None:
                raise state.delegate_error
            return state.native

        try:
            native = invocation.call("construct" if selected_window.route == "feedback" else "batch",
                delegate, state.request)
        except BaseException as error:
            if state.partial_on_error:
                invocation.partial(error)
            raise
        invocation.result(native)
        state.log.append(("metric",))
        if state.metric_error is not None:
            raise state.metric_error
        state.wrapper = Wrapper(native, {"source": "original", "undefined": None},
            ("observation", {"clock": 120}), state.score)
        return state.wrapper

    class Study:
        def __init__(self):
            self.trials = []

        def optimize(self, func, n_trials=None, *, callbacks=None, n_jobs=1, show_progress_bar=False):
            state.optimize_options = dict(n_trials=n_trials, n_jobs=n_jobs, show_progress_bar=show_progress_bar)
            for number in range(n_trials):
                trial = NS(number=number, params={}, user_attrs={}, system_attrs={"origin": "authored"},
                    distributions={"p": "integer(1,2)"}, intermediate_values={3: -0.0},
                    datetime_start=datetime(2026, 1, 1, tzinfo=timezone.utc),
                    datetime_complete=datetime(2026, 1, 2, tzinfo=timezone.utc))
                try:
                    answer = func(trial)
                except DuplicatePruned:
                    trial.state, trial.values = NS(name="PRUNED"), None
                else:
                    trial.state, trial.values = NS(name="COMPLETE"), [answer]
                self.trials.append(trial)
                for callback in callbacks or ():
                    callback(self, trial)

    class Engine:
        def optimize_params(self, data, folds, param_ranges, random_seed=None, evaluate_oos_candidates=True,
                            *, study_id=0, research_context=None):
            state.engine_calls.append((data, folds, param_ranges, random_seed, evaluate_oos_candidates,
                study_id, research_context))

            def objective(trial):
                state.log.append(("objective", trial.number))
                state.objective_calls.append(trial.number)
                if state.objective_hook is not None:
                    state.objective_hook(trial)
                trial.params["p"] = 1
                if state.objective_error is not None:
                    raise state.objective_error
                if trial.number:
                    trial.user_attrs["reason"] = "DUPLICATE_EFFECTIVE_PARAMS"
                    raise DuplicatePruned("duplicate parameter set")
                return 1.25

            def old_callback(current, trial):
                state.log.append(("callback:first", trial.number))
                trial.user_attrs["old_callback_seen"] = True
                if state.callback_error is not None:
                    raise state.callback_error

            def second_callback(current, trial):
                state.log.append(("callback:second", trial.number))

            state.study = Study()
            state.study.optimize(objective, n_trials=state.n_trials, n_jobs=state.n_jobs,
                callbacks=[old_callback, second_callback], show_progress_bar=False)
            complete = TrialRecord(0, {"p": 1}, 1.25,
                [{"start": pd.Timestamp("2026-01-01", tz="UTC"), "metric": None}],
                selection_metadata={"labels": ("IS", "original")})
            duplicate = TrialRecord(1, {"p": 1}, float("-inf"), [], True,
                {"reason": "DUPLICATE_EFFECTIVE_PARAMS"})
            state.returned = (complete, [complete, duplicate], [complete])
            return state.returned

    state.runtime, state.invocation_type = NS(execute_financial_window=execute), Invocation
    state.study_type, state.engine_type, state.engine = Study, Engine, Engine()
    state.binding = {"source": "AUTHORED_INJECTED_NOT_NATIVE", "seed": 731}
    state.options = dict(run_binding=state.binding, runtime=state.runtime, invocation_type=Invocation,
        study_type=Study, engine_type=Engine, request_encoder=encode,
        distribution_encoder=lambda value: {"distribution": value}, clock=clock)
    state.context = lambda **kwargs: capture.record_study(state.writer, **dict(state.options, **kwargs))
    state.execute = lambda: state.runtime.execute_financial_window(state.config, state.window)
    state.optimize = lambda: state.engine.optimize_params({"data": 1}, ("fold0",), {"p": (1, 2)},
        random_seed=731, evaluate_oos_candidates=False, study_id=9, research_context={"role": "IS"})
    state.hooks = [(state.runtime, "execute_financial_window"), (Invocation, "call"),
        (Invocation, "result"), (Invocation, "partial"), (Engine, "optimize_params"), (Study, "optimize")]
    return state


def names(h):
    return [entry[0] for entry in h.log]


def test_all_bindings_injected_without_backend_or_optuna_import(h, monkeypatch):
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert not (name.startswith(("optuna", "_quantbt_native"))
            or name in {"quantbt.walkforward", "quantbt.backends.financial_wfo_runtime",
                        "quantbt.backends.financial_wfo_scorer"}), name
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    with h.context():
        h.execute()
        h.optimize()
    assert h.writer.native[0][3] == {"kind": "synthetic_test", "fidelity": "AUTHORED_INJECTED_NOT_NATIVE"}


def test_exact_once_delegation_and_same_full_postscore_object(h):
    with h.context() as recorder:
        answer = h.execute()
        assert recorder.windows == 1
    assert answer is h.wrapper and h.writer.finished == [(0, answer)]
    assert answer.native is h.native and answer.score is h.score
    assert answer.metadata == {"source": "original", "undefined": None}
    assert answer.observation_history == ("observation", {"clock": 120})
    assert answer.future_field == ("retained", None)
    assert h.delegate_calls == 1 and h.getter_inputs == [h.native]
    assert h.writer.native[0][1].native is h.native
    assert h.writer.native[0][1].observation_history is None


def test_source_clock_params_prebound_and_original_read_sequence(h):
    with h.context():
        h.execute()
    binding = h.writer.accounts[0]["binding"]
    assert binding["description"] == dict(schema=h.window.schema, route="feedback",
        source_signature="b" * 64, params={"p": 1}, continuous=False,
        policies=[dict(params={"p": 1}, opening_at_ns=100, closing_at_ns=200, first_action_at_ns=110)])
    assert binding["source_span_id"] == 101 and binding["request_contract"] == "a" * 64
    assert binding["retention"] == "audit" and binding == h.writer.accounts[0]["native_binding"]
    assert h.writer.requests[0][:2] == (h.raw, "a" * 64)
    stages = names(h)
    ordered = ["chunk:window_intent", "admit", "encode", "register", "begin",
        "chunk:native_dispatch", "delegate", "getter", "publish", "chunk:native_retained", "metric", "finish"]
    assert [stages.index(stage) for stage in ordered] == sorted(stages.index(stage) for stage in ordered)
    assert stages.count("admit") == 2
    assert all(entry[1:] == (16 * 1024**2, 12) for entry in h.log if entry[0] == "reservation")


def test_continuous_window_uses_each_policy_clock_and_freezes_parameters(h):
    first, second = window(params={"p": 2}), window(params={"p": 3}, opening=200, closing=300, first=220)
    h.window = window(parts=(first, second), params={"combined": True})
    with h.context():
        h.execute()
    first.params["p"] = 99
    description = h.writer.accounts[0]["binding"]["description"]
    assert description["continuous"] is True and description["params"] == {"combined": True}
    assert description["policies"] == [dict(params={"p": 2}, opening_at_ns=100, closing_at_ns=200,
        first_action_at_ns=110), dict(params={"p": 3}, opening_at_ns=200, closing_at_ns=300, first_action_at_ns=220)]


def test_shared_native_input_keeps_independent_account_slots_and_policy(h):
    with h.context():
        h.execute()
        h.window = window(params={"p": 20}, first=130, route="static")
        h.execute()
    a, b = h.writer.accounts
    assert a["request"] == b["request"] and a["number"] != b["number"]
    assert a["native_binding"] != b["native_binding"]
    assert [row["binding"]["description"]["params"] for row in h.writer.accounts] == [{"p": 1}, {"p": 20}]
    assert h.delegate_calls == 2 and len(h.writer.native) == 2
    assert [entry[1] for entry in h.log if entry[0] == "call"] == ["construct", "batch"]


def test_undefined_score_remains_original_none_not_manufactured_zero(h):
    h.score = {"status": "ZERO_VARIANCE", "value": None, "reason": "undefined"}
    with h.context():
        answer = h.execute()
    assert h.writer.finished[0][1].score is h.score and answer.score["value"] is None


def test_preflight_exception_preserved_without_request_or_account(h):
    error = OriginalFailure("preflight")

    def fail():
        raise error

    h.preflight = fail
    with h.context() as recorder:
        with pytest.raises(OriginalFailure) as caught:
            h.execute()
        assert recorder.failed
    assert caught.value is error and h.delegate_calls == 0
    assert not h.writer.requests and not h.writer.accounts and not h.writer.native
    assert h.writer.rows("window_failure")[0]["account"] is None


def test_metric_exception_keeps_native_and_original_error_without_retry(h):
    h.metric_error = OriginalFailure("metric")
    with h.context():
        with pytest.raises(OriginalFailure) as caught:
            h.execute()
    assert caught.value is h.metric_error and h.delegate_calls == 1
    assert len(h.writer.native) == 1 and not h.writer.finished and not h.partial_packets
    assert h.writer.rows("window_failure")[0]["original_error_preserved"] is True


def test_native_getter_failure_retains_attached_original_only(h):
    h.getter_error = OriginalFailure("getter")
    with h.context():
        with pytest.raises(OriginalFailure) as caught:
            h.execute()
    assert caught.value is h.getter_error
    assert caught.value.quantbt_financial_partial is h.native
    assert h.delegate_calls == 1 and h.getter_inputs == [h.native]
    assert not h.writer.native and not h.writer.finished
    path, partial, kwargs = h.partial_packets[0]
    assert path == h.writer.root / "failed-native-000001"
    assert partial.native is h.native and kwargs["exception"] is h.getter_error
    assert h.writer.rows("window_failure")[0]["partial_custody"] == "ATTACHED_ORIGINAL_NATIVE_RETAINED_UNCERTIFIED"


def test_callback_partial_is_failure_custody_never_successful_native(h):
    error = h.delegate_error = OriginalFailure("user callback")
    error.quantbt_financial_partial = h.native
    h.partial_on_error = True
    with h.context():
        with pytest.raises(OriginalFailure) as caught:
            h.execute()
    assert caught.value is error and h.delegate_calls == 1 and h.getter_inputs == [h.native]
    assert not h.writer.native and not h.writer.finished and len(h.partial_packets) == 1
    assert h.partial_packets[0][1].native is h.native


@pytest.mark.parametrize("stage", ["admit", "register", "publish", "finish"])
def test_writer_failure_blocks_further_dispatch_without_retry(h, stage):
    h.writer.fail_on = stage
    with h.context():
        with pytest.raises(OriginalFailure) as caught:
            h.execute()
        assert caught.value is h.writer.error
        count = h.delegate_calls
        with pytest.raises(ValueError, match="closed or failed"):
            h.execute()
        assert h.delegate_calls == count
    assert count == (0 if stage in {"admit", "register"} else 1)
    assert len(h.writer.native) == (1 if stage == "finish" else 0)


def test_unsupported_route_and_window_budget_rejected_before_dispatch(h):
    with h.context(maximum_windows=1):
        h.execute()
        with pytest.raises(ValueError, match="capacity"):
            h.execute()
    assert h.delegate_calls == 1
    h.writer.poisoned = False
    h.window.route = "unsupported"
    with h.context():
        with pytest.raises(ValueError, match="route"):
            h.execute()
    assert h.delegate_calls == 1


def test_nested_financial_window_refused_before_inner_dispatch(h):
    h.preflight = h.execute
    with h.context():
        with pytest.raises(ValueError, match="nested/window"):
            h.execute()
    assert h.delegate_calls == 0


def test_nested_and_concurrent_recorder_refused_without_clobbering_owner(h):
    errors = []
    with h.context() as recorder:
        owned = h.runtime.execute_financial_window
        with pytest.raises(ValueError, match="nested/concurrent"):
            with h.context():
                pass

        def enter():
            try:
                with h.context():
                    pass
            except BaseException as error:
                errors.append(error)

        thread = threading.Thread(target=enter)
        thread.start()
        thread.join(timeout=2)
        assert not thread.is_alive() and len(errors) == 1
        assert isinstance(errors[0], ValueError) and "nested/concurrent" in str(errors[0])
        assert h.runtime.execute_financial_window is owned
        recorder._check()


@pytest.mark.parametrize("owner", ["pid", "thread", "task"])
def test_foreign_owner_refused_and_original_owner_restored(h, monkeypatch, owner):
    with h.context() as recorder:
        with monkeypatch.context() as patch:
            if owner == "pid":
                patch.setattr(capture.os, "getpid", lambda: recorder.pid + 1)
            elif owner == "thread":
                patch.setattr(capture.threading, "get_ident", lambda: recorder.thread + 1)
            else:
                patch.setattr(capture, "_task", lambda: object())
            with pytest.raises(ValueError, match="foreign process/thread/task"):
                recorder._check()
        recorder._check()
        h.execute()
    assert h.delegate_calls == 1


def test_all_owned_hooks_restored_and_closed_recorder_refused(h):
    originals = [getattr(owner, name) for owner, name in h.hooks]
    with h.context() as recorder:
        assert all(getattr(owner, name) is not original for (owner, name), original in zip(h.hooks, originals))
        h.execute()
        assert recorder.chunks == {chunk.chunk_id: dict(table=chunk.table_name, rows=chunk.row_count)
            for chunk in h.writer.chunks}
    assert not recorder.open
    assert [getattr(owner, name) for owner, name in h.hooks] == originals
    with pytest.raises(ValueError, match="closed or failed"):
        recorder._check()


def test_external_replacement_never_clobbered_on_normal_or_exception_exit(h):
    original = h.runtime.execute_financial_window
    replacement = lambda *args: None
    with pytest.raises(RuntimeError, match="externally replaced hooks"):
        with h.context():
            h.runtime.execute_financial_window = replacement
    assert h.runtime.execute_financial_window is replacement
    h.runtime.execute_financial_window = original
    error = OriginalFailure("body")
    with pytest.raises(OriginalFailure) as caught:
        with h.context():
            h.runtime.execute_financial_window = replacement
            raise error
    assert caught.value is error and h.runtime.execute_financial_window is replacement
    assert any("externally replaced hooks" in note for note in error.__notes__)


def test_engine_returns_exact_full_records_including_timestamp_fields(h):
    with h.context():
        answer = h.optimize()
    assert answer is h.returned and answer[0] is answer[1][0] is answer[2][0]
    for table, records in (("returned_trials", answer[1]), ("returned_candidates", answer[2]),
                           ("returned_selection", (answer[0],))):
        rows = h.writer.rows(table)
        assert [row["record"] for row in rows] == [asdict(record) for record in records]
        assert [row["record_ordinal"] for row in rows] == list(range(len(records)))
    restored = h.writer.rows("returned_trials")[0]["record"]
    assert restored["schema_version"] == 7
    assert restored["fold_metrics"][0]["start"] == pd.Timestamp("2026-01-01", tz="UTC")


def test_proposals_precede_sampling_and_pruned_frozen_fields_are_complete(h):
    with h.context() as recorder:
        h.optimize()
        assert recorder.proposal_count == 2 and recorder.windows == 0
    intents, terminals = h.writer.rows("proposal_intent"), h.writer.rows("proposal_terminal")
    assert [row["trial"] for row in intents] == [0, 1]
    assert all(row["params"] is None and row["status"] == "BEFORE_ORIGINAL_SAMPLING" for row in intents)
    assert [row["state"] for row in terminals] == ["COMPLETE", "PRUNED"]
    for row, trial in zip(terminals, h.study.trials):
        assert row["params"] == trial.params and row["user_attrs"] == trial.user_attrs
        assert row["system_attrs"] == trial.system_attrs
        assert row["values"] == (None if trial.values is None else tuple(trial.values))
        assert row["distributions"] == {"p": {"distribution": "integer(1,2)"}}
        assert row["intermediate_values"] == {"3": -0.0}
        assert row["datetime_start"] == trial.datetime_start.isoformat()
        assert row["datetime_complete"] == trial.datetime_complete.isoformat()
    assert terminals[1]["user_attrs"]["reason"] == "DUPLICATE_EFFECTIVE_PARAMS"
    assert len(h.writer.rows("objective_raised")) == 1
    assert not h.writer.accounts and h.delegate_calls == 0


def test_callbacks_keep_order_before_terminal_and_objective_exactly_once(h):
    with h.context():
        h.optimize()
    assert h.objective_calls == [0, 1]
    log = h.log
    for trial in (0, 1):
        objective = log.index(("objective", trial))
        first, second = log.index(("callback:first", trial)), log.index(("callback:second", trial))
        intents = [i for i, entry in enumerate(log) if entry[0] == "chunk:proposal_intent"]
        terminal = [i for i, entry in enumerate(log) if entry[0] == "chunk:proposal_terminal"]
        assert intents[trial] < objective < first < second < terminal[trial]
    assert h.writer.rows("objective_returned")[0]["value"] == 1.25
    assert h.optimize_options == dict(n_trials=2, n_jobs=1, show_progress_bar=False)
    assert h.engine_calls[0][3:] == (731, False, 9, {"role": "IS"})
    assert all(row["study"] == dict(study_id=9, random_seed=731, evaluate_oos_candidates=False)
        for row in h.writer.rows("proposal_intent"))


def test_objective_exception_identity_survives_error_custody_failure(h):
    h.objective_error = OriginalFailure("objective")
    h.writer.fail_on = "chunk:objective_raised"
    with h.context():
        with pytest.raises(OriginalFailure) as caught:
            h.optimize()
    assert caught.value is h.objective_error and h.objective_calls == [0]
    assert not h.writer.accounts and not h.writer.rows("returned_trials")
    assert any("failure custody" in note for note in caught.value.__notes__)


def test_callback_exception_still_captures_terminal_and_preserves_original(h):
    h.callback_error = OriginalFailure("callback")
    with h.context():
        with pytest.raises(OriginalFailure) as caught:
            h.optimize()
    assert caught.value is h.callback_error and h.objective_calls == [0]
    assert ("callback:second", 0) not in h.log
    terminal = h.writer.rows("proposal_terminal")
    assert len(terminal) == 1 and terminal[0]["state"] == "COMPLETE"
    assert terminal[0]["user_attrs"]["old_callback_seen"] is True
    assert not h.writer.accounts


def test_frozen_distribution_capture_failure_preserves_callback_exception(h):
    h.callback_error = OriginalFailure("callback")

    def distribution_failure(value):
        raise OriginalFailure("frozen distribution")

    with h.context(distribution_encoder=distribution_failure):
        with pytest.raises(OriginalFailure) as caught:
            h.optimize()
    assert caught.value is h.callback_error
    assert any("terminal failure custody" in note for note in caught.value.__notes__)
    assert h.objective_calls == [0] and not h.writer.accounts


def test_proposal_budget_stops_before_next_objective_without_account_claim(h):
    with h.context(maximum_proposals=1) as recorder:
        with pytest.raises(ValueError, match="proposal capacity before sampling"):
            h.optimize()
        assert recorder.proposal_count == 1
    assert h.objective_calls == [0] and not h.writer.accounts
    assert len(h.writer.rows("proposal_terminal")) == 1


def test_outside_engine_parallel_and_mode5_studies_refused_before_objective(h):
    with h.context():
        with pytest.raises(ValueError, match="sequential WFO study"):
            h.study_type().optimize(lambda trial: pytest.fail("objective dispatched"), n_trials=1)
        h.n_jobs = 2
        with pytest.raises(ValueError, match="sequential WFO study"):
            h.optimize()
    assert h.objective_calls == []
    h.writer.poisoned = False
    h.engine._mode5_runtime = object()
    with h.context():
        with pytest.raises(ValueError, match="ordered ask/tell"):
            h.optimize()
    assert len(h.engine_calls) == 1


@pytest.mark.parametrize("name", ["quantbt.walkforward", "quantbt.endpoint",
    "quantbt.optimization.financial_work_capture", "quantbt.backends.financial_wfo_runtime"])
def test_source_boundary_allows_only_telemetry_and_keeps_execution_denied(name):
    from tools.q121_runtime.carry167_live_capture_lane import CaptureSourceBoundary, SOURCE_ALLOWED
    boundary = CaptureSourceBoundary()
    assert SOURCE_ALLOWED == frozenset({"quantbt.optimization.work_capture", "quantbt.backends.financial_observations"})
    for allowed in SOURCE_ALLOWED:
        assert boundary.find_spec(allowed) is None
    with pytest.raises(RuntimeError, match="LONG_INPUT_EXECUTION_IMPORT_DENIED"):
        boundary.find_spec(name)
    assert boundary.denied == [name]
