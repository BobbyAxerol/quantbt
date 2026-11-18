"""Mock owner/output custody and opt-in reducer capture, without native work."""
from __future__ import annotations

from copy import deepcopy
import os
import sys
from types import SimpleNamespace as NS

import pytest

from .test_reactive_native_work import work as physical_work
from .test_reactive_reducer_work import F1, F2, FB, batch_work, binding, cold, receipt, work

_PHYSICAL_METADATA_FIELDS = {"schema", "binding", "producer_pid", "execution_crossings", "execution_outcome",
                             "execution_exception_type", "capture_error_type", "post_execution_exception_type",
                             "native_work", "caller_lineage_qualified", "six_counter_complete"}
_SCORING_METADATA_FIELDS = {"schema", "binding", "producer_pid", "required", "capture_error_type",
                           "native_work", "caller_lineage_qualified", "six_counter_complete"}


def fixture(cold, *, batch=False, scoring=True, scalar=True, failure=None):
    events = []
    physical = physical_work(FB, role="SHARED_BATCH_CALLBACK_OWNER") if batch else physical_work(scalar=scalar)
    reducer = batch_work() if batch else work()
    for row in physical.get("candidate_work", [physical]):
        if row["metric_observation_unit"] is not None:
            row.update(metric_observations_entered=5, metric_observations_completed=5)
    if not scalar:
        if batch:
            physical["candidate_work"] = [physical_work(fingerprint, scalar=False,
                role="BATCH_PARTICIPANT", index=index, batch=FB) for index, fingerprint in enumerate((F1, F2))]
        for row in reducer.get("candidate_work", [reducer]):
            row.update(scoring_status="NOT_APPLICABLE_SCALAR_METRICS_DISABLED", receipt=None)
    if failure is not None:
        for row in [physical, *physical.get("candidate_work", [])]:
            row["status"] = "FAILED"
            if row["physical"] is not None:
                row["physical"]["status"] = "FAILED"
        for row in [reducer, *reducer.get("candidate_work", [])]:
            row["status"] = "FAILED"
    state = NS(physical=physical, reducer=reducer, output_physical=None, output_reducer=None,
               physical_error=None, scoring_error=None, output_scoring_error=None,
               consume_error=None, begun=False, begin_args=None, run_args=None,
               output=None, failure=failure, finance=dict(score_sharpe=1.25, score_metrics_present=scalar,
               score_total_return_pct=2.5, equity=[1000.0, 1025.0], positions=[[0.0], [1.0]]))

    class Output:
        def physical_work_snapshot(self):
            events.append("output_physical")
            return deepcopy(state.physical if state.output_physical is None else state.output_physical)

        def scoring_work_snapshot(self):
            events.append("output_scoring")
            if state.output_scoring_error is not None:
                raise state.output_scoring_error
            return deepcopy(state.reducer if state.output_reducer is None else state.output_reducer)

        def consume(self):
            events.append("consume")
            if state.consume_error is not None:
                raise state.consume_error
            result = dict(state.finance)
            if state.begun:
                result["physical_work"] = deepcopy(state.physical)
            return result

    class Core:
        def begin_physical_work_capture(self, *args):
            events.append("begin")
            state.begun, state.begin_args = True, args

        def physical_work_snapshot(self):
            events.append("owner_physical")
            if state.physical_error is not None:
                raise state.physical_error
            return deepcopy(state.physical)

        def scoring_work_snapshot(self):
            events.append("owner_scoring")
            if state.scoring_error is not None:
                raise state.scoring_error
            return deepcopy(state.reducer)

        def run(self, *args):
            events.append("run")
            state.run_args = args
            if state.failure is not None:
                raise state.failure
            if state.output is None:
                state.output = Output()
            return state.output

        run_sparse = run_block = run_window = run_sparse_window = run_block_window = run

    module = NS(REACTIVE_PHYSICAL_WORK_SCHEMA_V1=cold.physical.SCHEMA,
                REACTIVE_REDUCER_WORK_SCHEMA_V1=cold.reducer.SCHEMA,
                ReactiveNumericRunnerCore=Core, ReactiveCandidateBatchRunnerCore=Core,
                ReactiveNumericRunOutputV1=Output, ReactiveCandidateBatchRunOutputV1=Output)
    owner = NS(_core=Core(), _module=module, candidate_count=2, scalar_score=scalar)
    capture = cold.bridge.ReactiveWorkCaptureV1(binding(cold, batch=batch), scoring=scoring)
    return owner, capture, events, state


def invoke(cold, owner, capture, method="run", *args):
    return cold.bridge.consume_reactive_output(owner, method, *args, work_capture=capture)


@pytest.mark.parametrize("value", [None, 0, 1, 0.0, 1.0, "true", [], {}])
def test_scoring_option_is_keyword_only_exact_bool(cold, value):
    with pytest.raises(TypeError, match="exact bool"):
        cold.bridge.ReactiveWorkCaptureV1(binding(cold), scoring=value)
    with pytest.raises(TypeError):
        cold.bridge.ReactiveWorkCaptureV1(binding(cold), True)


def test_unrequested_and_requested_metadata_before_dispatch_are_separate(cold):
    for scoring in (False, True):
        capture = cold.bridge.ReactiveWorkCaptureV1(binding(cold), scoring=scoring)
        assert capture.snapshot() is capture.scoring_snapshot() is None
        original = capture.metadata()
        assert set(original) == _PHYSICAL_METADATA_FIELDS
        assert original["schema"] == "quantbt.reactive.python_work_capture.v1"
        assert original["execution_outcome"] == "NOT_DISPATCHED"
        if not scoring:
            assert capture.scoring_metadata() is None
            continue
        metadata = capture.scoring_metadata()
        assert set(metadata) == _SCORING_METADATA_FIELDS
        assert metadata["schema"] == cold.reducer.PYTHON_CAPTURE_SCHEMA
        assert metadata["required"] is True and metadata["native_work"] is None
        assert metadata["producer_pid"] == os.getpid() and metadata["capture_error_type"] is None
        metadata["binding"]["request_fingerprints"][0] = F2
        assert capture.metadata() == original
        assert capture.scoring_metadata()["binding"]["request_fingerprints"] == [F1]


@pytest.mark.parametrize("batch", [False, True])
@pytest.mark.parametrize("method", ["run", "run_window"])
def test_false_keeps_physical_v1_calls_and_metadata_without_new_module(cold, monkeypatch, batch, method):
    owner, capture, events, state = fixture(cold, batch=batch, scoring=False)
    del owner._module.REACTIVE_REDUCER_WORK_SCHEMA_V1
    delattr(type(owner._core), "scoring_work_snapshot")
    delattr(owner._module.ReactiveNumericRunOutputV1, "scoring_work_snapshot")
    monkeypatch.delitem(sys.modules, cold.package + ".optimization.reactive_reducer_work")
    result = invoke(cold, owner, capture, method, "strategy", "policy")
    assert events == ["begin", "run", "owner_physical", "output_physical", "consume"]
    assert set(result) == {*state.finance, "physical_work"}
    assert set(capture.metadata()) == _PHYSICAL_METADATA_FIELDS
    assert capture.metadata()["native_work"] == state.physical
    assert capture.scoring_snapshot() is capture.scoring_metadata() is None


def test_no_capture_off_path_keeps_original_payload_and_never_probes(cold):
    owner, _, events, state = fixture(cold)
    owner._module = NS()
    delattr(type(owner._core), "scoring_work_snapshot")
    result = invoke(cold, owner, None)
    assert events == ["run", "consume"] and result == state.finance
    assert result["equity"] is state.finance["equity"]


@pytest.mark.parametrize("batch", [False, True])
@pytest.mark.parametrize("fault", ["missing_marker", "wrong_marker", "bool_marker", "subclass_marker",
                                  "owner_getter", "output_getter", "instance_only_owner_getter",
                                  "wrong_owner_class", "rust_output_alias"])
def test_required_capability_preflight_precedes_every_native_mutation(cold, batch, fault):
    owner, capture, events, state = fixture(cold, batch=batch)
    module = owner._module
    if fault == "missing_marker":
        del module.REACTIVE_REDUCER_WORK_SCHEMA_V1
    elif fault == "wrong_marker":
        module.REACTIVE_REDUCER_WORK_SCHEMA_V1 = "future"
    elif fault == "bool_marker":
        module.REACTIVE_REDUCER_WORK_SCHEMA_V1 = True
    elif fault == "subclass_marker":
        class Text(str):
            pass
        module.REACTIVE_REDUCER_WORK_SCHEMA_V1 = Text(cold.reducer.SCHEMA)
    elif fault in {"owner_getter", "instance_only_owner_getter"}:
        delattr(type(owner._core), "scoring_work_snapshot")
        if fault == "instance_only_owner_getter":
            owner._core.scoring_work_snapshot = lambda: state.reducer
    elif fault == "output_getter":
        delattr(module.ReactiveNumericRunOutputV1, "scoring_work_snapshot")
    elif fault == "wrong_owner_class":
        class Other(type(owner._core)):
            pass
        owner._core = Other()
    else:
        name = "ReactiveCandidateBatchRunOutputV1" if batch else "ReactiveNumericRunOutputV1"
        setattr(module, name.removesuffix("V1") + "Core", getattr(module, name))
        delattr(module, name)
    with pytest.raises((ValueError, TypeError)):
        invoke(cold, owner, capture)
    assert events == [] and not state.begun
    assert capture.execution_crossings == 0 and capture.execution_outcome == "NOT_DISPATCHED"
    assert capture.metadata()["capture_error_type"] is None
    if fault not in {"wrong_owner_class", "rust_output_alias"}:
        assert capture.scoring_metadata()["capture_error_type"] is not None


@pytest.mark.parametrize("method", ["run", "run_sparse", "run_block", "run_window", "run_sparse_window", "run_block_window"])
def test_owner_and_output_receipts_compared_before_once_only_consume(cold, method):
    owner, capture, events, state = fixture(cold)
    result = invoke(cold, owner, capture, method, "strategy", "policy")
    assert events == ["begin", "run", "owner_physical", "output_physical",
                      "owner_scoring", "output_scoring", "consume"]
    assert state.begin_args == (F1,) and state.run_args == ("strategy", "policy")
    assert set(result) == {*state.finance, "physical_work"}
    assert all(result[key] is value for key, value in state.finance.items())
    assert capture.scoring_snapshot().as_dict() == state.reducer
    assert capture.scoring_metadata()["native_work"] == state.reducer
    assert capture.metadata()["capture_error_type"] is None
    assert capture.scoring_metadata()["capture_error_type"] is None
    with pytest.raises(RuntimeError, match="fresh capture"):
        invoke(cold, owner, capture, method)
    assert events.count("run") == events.count("consume") == 1


@pytest.mark.parametrize("batch", [False, True])
@pytest.mark.parametrize("scalar", [False, True])
def test_batch_roster_and_disabled_scorers_have_separate_receipts(cold, batch, scalar):
    owner, capture, events, state = fixture(cold, batch=batch, scalar=scalar)
    invoke(cold, owner, capture)
    observed = capture.scoring_snapshot().as_dict()
    assert observed == state.reducer and observed["scored_bars"] is None
    if batch:
        assert state.begin_args == (FB, [F1, F2])
        assert observed["receipt"] is None
        assert observed["scoring_status"] == "NOT_APPLICABLE_CALLBACK_ONLY_OWNER"
    assert events.count("consume") == 1


@pytest.mark.parametrize("batch", [False, True])
@pytest.mark.parametrize("scoring_status", ["NOT_OBSERVED", "PREFIX", "INVALID", "NOT_APPLICABLE_SCALAR_METRICS_DISABLED"])
def test_returned_scored_execution_cannot_silently_lose_required_receipt(cold, batch, scoring_status):
    owner, capture, events, state = fixture(cold, batch=batch)
    row = state.reducer["candidate_work"][0] if batch else state.reducer
    replacement = work(row["request_fingerprint"], role=row["role"], index=row["candidate_index"],
                       batch=row["shared_callback_owner"], scoring_status=scoring_status)
    if scoring_status == "INVALID":
        replacement["receipt"]["invalid_reason"] = "COUNTER_OVERFLOW"
    row.update(replacement)
    with pytest.raises(ValueError) as caught:
        invoke(cold, owner, capture)
    assert capture.snapshot() is not None and capture.scoring_snapshot() is not None
    assert capture.metadata()["capture_error_type"] is None
    assert capture.scoring_metadata()["capture_error_type"] == "builtins.ValueError"
    assert caught.value.quantbt_reactive_work_capture is capture
    assert caught.value.quantbt_native_output_owner is capture.output_owner is state.output
    assert events[-1] == "output_scoring" and "consume" not in events


@pytest.mark.parametrize("batch", [False, True])
def test_null_invalid_receipt_on_return_is_retained_but_not_success(cold, batch):
    owner, capture, events, state = fixture(cold, batch=batch)
    row = state.reducer["candidate_work"][0] if batch else state.reducer
    row.update(scoring_status="INVALID", receipt=None)
    with pytest.raises(ValueError, match="finalized reducer receipt"):
        invoke(cold, owner, capture)
    assert capture.scoring_snapshot().as_dict() == state.reducer
    assert "consume" not in events


def test_invalid_shared_callback_owner_cannot_be_a_successful_required_capture(cold):
    owner, capture, events, state = fixture(cold, batch=True)
    state.reducer.update(scoring_status="INVALID", owner_invalid_reason="WORK_LOCK_POISONED")
    with pytest.raises(ValueError, match="valid work"):
        invoke(cold, owner, capture)
    assert capture.scoring_snapshot().as_dict() == state.reducer
    assert capture.snapshot() is not None and "consume" not in events


@pytest.mark.parametrize("fault", ["different_output", "foreign_binding", "getter_failure", "output_getter_failure",
                                  "unknown_field", "active_owner", "failed_owner", "output_subclass"])
def test_reducer_capture_failure_keeps_physical_prefix_and_native_output(cold, fault):
    owner, capture, events, state = fixture(cold)
    if fault == "different_output":
        state.output_reducer = deepcopy(state.reducer)
        state.output_reducer["receipt"]["daily_samples"] = 3
    elif fault == "foreign_binding":
        state.reducer["request_fingerprint"] = F2
    elif fault == "getter_failure":
        state.scoring_error = TypeError("private getter failure")
    elif fault == "output_getter_failure":
        state.output_scoring_error = TypeError("private output getter failure")
    elif fault == "unknown_field":
        state.reducer["extra"] = 1
    elif fault == "active_owner":
        state.reducer["status"] = "ACTIVE"
    elif fault == "failed_owner":
        state.reducer["status"] = "FAILED"
    else:
        class Other(owner._module.ReactiveNumericRunOutputV1):
            pass
        state.output = Other()
    with pytest.raises((ValueError, TypeError)) as caught:
        invoke(cold, owner, capture)
    assert capture.snapshot().as_dict() == state.physical
    assert capture.execution_outcome == "COMPLETE" and capture.execution_crossings == 1
    assert caught.value.quantbt_native_output_owner is capture.output_owner is state.output
    assert "consume" not in events
    if fault != "output_subclass":
        assert capture.metadata()["capture_error_type"] is None
    assert capture.scoring_metadata()["capture_error_type"] is not None
    assert "private" not in str(capture.scoring_metadata())


@pytest.mark.parametrize("original", [LookupError("private original failure"), KeyboardInterrupt("cancel")])
@pytest.mark.parametrize("physical_bad,scoring_bad", [(False, False), (False, True), (True, False), (True, True)])
def test_original_execution_error_wins_over_both_capture_failures(cold, original, physical_bad, scoring_bad):
    owner, capture, events, state = fixture(cold, failure=original)
    state.reducer.update(scoring_status="PREFIX", receipt=receipt(finalized=False, entered_marks=5,
                                                                 completed_marks=4, bar_samples=4))
    state.physical["metric_observations_completed"] = 4
    if physical_bad:
        state.physical_error = ArithmeticError("physical getter failure")
    if scoring_bad:
        state.scoring_error = TypeError("reducer getter failure")
    with pytest.raises(type(original)) as caught:
        invoke(cold, owner, capture)
    assert caught.value is original and caught.value.quantbt_reactive_work_capture is capture
    assert capture.execution_outcome == ("FAILED" if isinstance(original, Exception) else "CANCELLED")
    assert capture.execution_exception_type.endswith(type(original).__name__)
    assert (capture.snapshot() is None) == physical_bad
    assert (capture.scoring_snapshot() is None) == scoring_bad
    assert (capture.metadata()["capture_error_type"] is not None) == physical_bad
    assert (capture.scoring_metadata()["capture_error_type"] is not None) == scoring_bad
    assert events == ["begin", "run", "owner_physical", "owner_scoring"]
    assert capture.output_owner is None and "private" not in str(capture.metadata())


def test_physical_capture_error_precedes_scoring_error_and_both_are_recorded(cold):
    owner, capture, events, state = fixture(cold)
    original = state.physical_error = ArithmeticError("original physical getter failure")
    state.scoring_error = TypeError("secondary scoring getter failure")
    with pytest.raises(ArithmeticError) as caught:
        invoke(cold, owner, capture)
    assert caught.value is original and caught.value.quantbt_native_output_owner is state.output
    assert capture.metadata()["capture_error_type"] == "builtins.ArithmeticError"
    assert capture.scoring_metadata()["capture_error_type"] == "builtins.TypeError"
    assert events == ["begin", "run", "owner_physical", "owner_scoring"]


def test_valid_scoring_prefix_survives_physical_getter_failure(cold):
    original = LookupError("original callback")
    owner, capture, events, state = fixture(cold, failure=original)
    state.physical_error = ArithmeticError("physical getter")
    with pytest.raises(LookupError) as caught:
        invoke(cold, owner, capture)
    assert caught.value is original and capture.snapshot() is None
    assert capture.scoring_snapshot().as_dict() == state.reducer
    assert capture.scoring_metadata()["capture_error_type"] is None
    assert "owner_scoring" in events and "consume" not in events


def test_post_execution_consume_error_retains_original_error_output_and_both_snapshots(cold):
    owner, capture, events, state = fixture(cold)
    original = state.consume_error = ArithmeticError("original consume failure")
    with pytest.raises(ArithmeticError) as caught:
        invoke(cold, owner, capture)
    assert caught.value is original and caught.value.quantbt_native_output_owner is state.output
    assert capture.snapshot() is not None and capture.scoring_snapshot() is not None
    assert capture.metadata()["post_execution_exception_type"] == "builtins.ArithmeticError"
    assert capture.metadata()["capture_error_type"] is capture.scoring_metadata()["capture_error_type"] is None
    assert events[-1] == "consume" and events.count("run") == 1


def test_capture_snapshots_and_metadata_share_no_mutable_containers(cold):
    owner, capture, _, state = fixture(cold, batch=True)
    invoke(cold, owner, capture)
    before = capture.scoring_snapshot().as_dict()
    state.reducer["candidate_work"][0]["receipt"]["selected_samples"] = 999
    metadata = capture.scoring_metadata()
    metadata["native_work"]["candidate_work"][1]["receipt"]["bar_samples"] = 888
    metadata["binding"]["request_fingerprints"][0] = F2
    physical = capture.metadata()
    physical["native_work"]["candidate_work"][0]["physical"]["commands"] = 777
    assert capture.scoring_snapshot().as_dict() == before
    assert capture.scoring_metadata()["native_work"] == before
    assert capture.metadata()["native_work"] == state.physical
    assert capture.scoring_metadata()["binding"] == binding(cold, batch=True).to_payload()


@pytest.mark.parametrize("identity", ["pid", "thread"])
def test_capture_and_both_readers_reject_foreign_ownership_before_native_calls(cold, monkeypatch, identity):
    owner, capture, events, _ = fixture(cold)
    if identity == "pid":
        monkeypatch.setattr(cold.bridge.os, "getpid", lambda: -1)
    else:
        monkeypatch.setattr(cold.bridge.threading, "get_ident", lambda: -1)
    for read in (capture.snapshot, capture.metadata, capture.scoring_snapshot, capture.scoring_metadata):
        with pytest.raises(RuntimeError, match="ownership"):
            read()
    with pytest.raises(RuntimeError, match="ownership"):
        invoke(cold, owner, capture)
    assert events == []
