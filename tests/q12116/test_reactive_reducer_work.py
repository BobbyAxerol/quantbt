"""Pure strict reducer transport tests; no installed/native package imports."""
from __future__ import annotations

import builtins
from copy import deepcopy
from dataclasses import FrozenInstanceError
import importlib.util
import json
from pathlib import Path
import pickle
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parents[2]
F1, F2, FB = "a" * 64, "b" * 64, "c" * 64


@pytest.fixture
def cold(monkeypatch):
    package = "_q121_reducer_transport_cold"
    for suffix in ("", ".optimization", ".backends"):
        module = ModuleType(package + suffix)
        module.__path__ = []
        monkeypatch.setitem(sys.modules, module.__name__, module)
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {"quantbt", "_quantbt_native", "numpy", "numba", "optuna"}, name
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)

    def load(suffix, path):
        spec = importlib.util.spec_from_file_location(package + suffix, ROOT / path)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        return module

    physical = load(".optimization.reactive_native_work", "src/quantbt/optimization/reactive_native_work.py")
    reducer = load(".optimization.reactive_reducer_work", "src/quantbt/optimization/reactive_reducer_work.py")
    load(".optimization.work_capture", "src/quantbt/optimization/work_capture.py")
    bridge = load(".backends.reactive_work", "src/quantbt/backends/reactive_work.py")
    return NS(physical=physical, reducer=reducer, bridge=bridge, package=package)


def receipt(*, finalized=True, population="bar_returns", **changes):
    value = dict(entered_marks=5, completed_marks=5, bar_samples=5, daily_samples=2,
                 finalization_attempts=int(finalized), finalized=finalized,
                 selected_population=population if finalized else None,
                 selected_samples=(5 if population == "bar_returns" else 2) if finalized else None,
                 invalid_reason=None)
    value.update(changes)
    return value


def work(fingerprint=F1, *, role="SINGLE_RUN", index=None, batch=None,
         status="COMPLETE", scoring_status="FINALIZED", **changes):
    value = dict(schema="quantbt.reactive.reducer_work.v1", request_fingerprint=fingerprint,
                 role=role, status=status, candidate_index=index, shared_callback_owner=batch,
                 scoring_status=scoring_status, owner_invalid_reason=None,
                 receipt=receipt() if scoring_status in {"FINALIZED", "PREFIX", "INVALID"} else None,
                 scored_bars=None, six_counter_complete=False)
    if scoring_status == "PREFIX":
        value["receipt"] = receipt(finalized=False)
    value.update(changes)
    return value


def batch_work(fingerprints=(F1, F2), *, status="COMPLETE"):
    value = work(FB, role="SHARED_BATCH_CALLBACK_OWNER", status=status,
                 scoring_status="NOT_APPLICABLE_CALLBACK_ONLY_OWNER")
    value["candidate_work"] = [work(fingerprint, role="BATCH_PARTICIPANT", index=index,
                                    batch=FB, status=status)
                               for index, fingerprint in enumerate(fingerprints)]
    return value


def binding(cold, *, batch=False):
    return (cold.physical.ReactiveWorkBindingV1((F1, F2), FB) if batch
            else cold.physical.ReactiveWorkBindingV1((F1,)))


def envelope(cold, *, native=True):
    return dict(schema=cold.reducer.PYTHON_CAPTURE_SCHEMA, binding=binding(cold).to_payload(),
                producer_pid=123, required=True, capture_error_type=None,
                native_work=work() if native else None, caller_lineage_qualified=False,
                six_counter_complete=False)


@pytest.mark.parametrize("batch", [False, True])
def test_snapshot_is_canonical_immutable_detached_and_pickleable(cold, batch):
    payload = batch_work() if batch else work()
    original = deepcopy(payload)
    snapshot = cold.reducer.ReactiveReducerWorkSnapshotV1.parse(payload, binding(cold, batch=batch))
    target = payload["candidate_work"][0] if batch else payload
    target["receipt"]["bar_samples"] = 999
    detached = snapshot.as_dict()
    target = detached["candidate_work"][0] if batch else detached
    target["receipt"]["selected_samples"] = 888
    assert snapshot.as_dict() == original
    assert snapshot.canonical_json == json.dumps(original, sort_keys=True, separators=(",", ":"))
    assert deepcopy(snapshot) == pickle.loads(pickle.dumps(snapshot)) == snapshot
    with pytest.raises(FrozenInstanceError):
        snapshot.canonical_json = "{}"


@pytest.mark.parametrize("execution_status", ["ACTIVE", "COMPLETE", "FAILED"])
@pytest.mark.parametrize("scoring_status", ["NOT_APPLICABLE_SCALAR_METRICS_DISABLED", "NOT_OBSERVED",
                                            "PREFIX", "FINALIZED"])
def test_available_unavailable_prefix_and_finalized_states(cold, execution_status, scoring_status):
    value = work(status=execution_status, scoring_status=scoring_status)
    observed = cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold)).as_dict()
    assert observed == value and observed["scored_bars"] is None
    assert observed["six_counter_complete"] is False


@pytest.mark.parametrize("population,samples", [("bar_returns", 5), ("daily_returns", 2)])
def test_selected_population_is_not_marks_minus_one_or_scored_bars(cold, population, samples):
    value = work(receipt=receipt(population=population))
    observed = cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold)).as_dict()
    assert observed["receipt"]["selected_samples"] == samples
    assert observed["receipt"]["entered_marks"] == 5 and observed["scored_bars"] is None


@pytest.mark.parametrize("field", ["entered_marks", "completed_marks", "bar_samples", "daily_samples",
                                    "finalization_attempts", "selected_samples"])
@pytest.mark.parametrize("value", [True, False, 1.0, -1, 1 << 64, "1", None])
def test_receipt_counters_are_exact_uint64(cold, field, value):
    payload = work(scoring_status="INVALID", owner_invalid_reason="WORK_LOCK_POISONED")
    payload["receipt"][field] = value
    if field == "selected_samples" and value is None:
        assert cold.reducer.ReactiveReducerWorkSnapshotV1.parse(payload, binding(cold))
    else:
        with pytest.raises(ValueError, match="exact uint64"):
            cold.reducer.ReactiveReducerWorkSnapshotV1.parse(payload, binding(cold))


def test_uint64_maxima_and_large_exact_integers_are_retained(cold):
    value = work(receipt=receipt(entered_marks=(1 << 64) - 1, completed_marks=(1 << 64) - 1,
                                bar_samples=(1 << 64) - 1, selected_samples=(1 << 64) - 1,
                                daily_samples=(1 << 53) + 1))
    assert cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold)).as_dict() == value


@pytest.mark.parametrize("change", [
    lambda p: p.update(extra=1), lambda p: p.pop("receipt"), lambda p: p.update(schema="future"),
    lambda p: p.update(request_fingerprint=F2), lambda p: p.update(role="BATCH_PARTICIPANT"),
    lambda p: p.update(status="CANCELLED"), lambda p: p.update(status=[]),
    lambda p: p.update(scoring_status="UNKNOWN"), lambda p: p.update(scoring_status=[]),
    lambda p: p.update(candidate_index=False), lambda p: p.update(shared_callback_owner=FB),
    lambda p: p.update(scored_bars=5), lambda p: p.update(six_counter_complete=0),
    lambda p: p["receipt"].update(extra=1), lambda p: p["receipt"].pop("bar_samples"),
    lambda p: p["receipt"].update(finalized=1),
    lambda p: p["receipt"].update(selected_population="marks"),
    lambda p: p["receipt"].update(selected_population=[]),
    lambda p: p["receipt"].update(selected_samples=4),
    lambda p: p["receipt"].update(selected_population=None),
    lambda p: p["receipt"].update(completed_marks=4),
    lambda p: p["receipt"].update(finalization_attempts=2),
    lambda p: p["receipt"].update(invalid_reason="DUPLICATE_FINALIZATION"),
    lambda p: p.update(owner_invalid_reason="WORK_LOCK_POISONED"),
])
def test_schema_binding_and_status_inconsistencies_reject(cold, change):
    payload = work()
    change(payload)
    with pytest.raises(ValueError):
        cold.reducer.ReactiveReducerWorkSnapshotV1.parse(payload, binding(cold))


@pytest.mark.parametrize("field", ["owner_invalid_reason", "invalid_reason"])
@pytest.mark.parametrize("value", ["", "X" * 129, "lowercase", "nonascii\u00e9", "BAD\nREASON", " BAD", "BAD ", 1, False])
def test_invalid_reasons_are_bounded_canonical_ascii(cold, field, value):
    payload = work(scoring_status="INVALID", owner_invalid_reason="KNOWN_INVALID")
    (payload if field == "owner_invalid_reason" else payload["receipt"])[field] = value
    with pytest.raises(ValueError, match="canonical ASCII"):
        cold.reducer.ReactiveReducerWorkSnapshotV1.parse(payload, binding(cold))


@pytest.mark.parametrize("reason", ["OBSERVATION_AFTER_FINALIZATION", "COUNTER_OVERFLOW",
                                      "DUPLICATE_FINALIZATION", "X" * 128])
def test_invalid_receipts_preserve_stale_selected_prefix_without_resealing(cold, reason):
    value = work(scoring_status="INVALID", receipt=receipt(entered_marks=6, completed_marks=6,
                 bar_samples=6, finalization_attempts=2, invalid_reason=reason))
    observed = cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold)).as_dict()
    assert observed == value and observed["receipt"]["selected_samples"] == 5
    assert observed["scoring_status"] == "INVALID" and observed["scored_bars"] is None
    value["scoring_status"] = "FINALIZED"
    with pytest.raises(ValueError):
        cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold))


@pytest.mark.parametrize("native_receipt", [None, receipt(finalized=False), receipt()])
def test_owner_invalidation_preserves_nullable_typed_prefix(cold, native_receipt):
    value = work(scoring_status="INVALID", owner_invalid_reason="WORK_LOCK_POISONED", receipt=native_receipt)
    assert cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold)).as_dict() == value


def test_invalid_requires_evidence_and_inconsistent_terminal_is_invalid(cold):
    value = work(scoring_status="INVALID")
    with pytest.raises(ValueError, match="requires invalidation"):
        cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold))
    value["receipt"]["selected_samples"] = 4
    assert cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold))


@pytest.mark.parametrize("change", [
    lambda p: p.update(receipt=None), lambda p: p["receipt"].update(finalized=True),
    lambda p: p["receipt"].update(finalization_attempts=1),
    lambda p: p["receipt"].update(selected_samples=0),
    lambda p: p["receipt"].update(selected_population="bar_returns"),
    lambda p: p["receipt"].update(completed_marks=6),
    lambda p: p["receipt"].update(entered_marks=0, completed_marks=0, bar_samples=0, daily_samples=0),
])
def test_prefix_never_claims_finalization_selection_or_impossible_counts(cold, change):
    value = work(scoring_status="PREFIX")
    change(value)
    with pytest.raises(ValueError):
        cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold))


@pytest.mark.parametrize("status", ["NOT_APPLICABLE_SCALAR_METRICS_DISABLED", "NOT_OBSERVED"])
def test_unavailable_is_not_an_invented_zero_receipt(cold, status):
    value = work(scoring_status=status, receipt=receipt(finalized=False, entered_marks=0,
                 completed_marks=0, bar_samples=0, daily_samples=0))
    with pytest.raises(ValueError):
        cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold))


@pytest.mark.parametrize("change", [
    lambda p: p["candidate_work"].reverse(), lambda p: p["candidate_work"].pop(),
    lambda p: p["candidate_work"].append(deepcopy(p["candidate_work"][0])),
    lambda p: p["candidate_work"][0].update(candidate_index=False),
    lambda p: p["candidate_work"][0].update(shared_callback_owner=F1),
    lambda p: p["candidate_work"][0].update(request_fingerprint=F2),
    lambda p: p["candidate_work"][0].update(candidate_work=[]),
    lambda p: p.update(receipt=receipt()),
    lambda p: p.update(scoring_status="FINALIZED"),
    lambda p: p.update(candidate_work=tuple(p["candidate_work"])),
])
def test_shared_callback_and_exact_participant_order_cannot_alias(cold, change):
    value = batch_work()
    change(value)
    with pytest.raises(ValueError):
        cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold, batch=True))


def test_maximum_64_participants_and_independent_detached_children(cold):
    roster = tuple(f"{index:064x}" for index in range(64))
    declared = cold.physical.ReactiveWorkBindingV1(roster, FB)
    value = batch_work(roster)
    snapshot = cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, declared)
    result = snapshot.as_dict()
    result["candidate_work"][0]["receipt"]["bar_samples"] = 100
    assert result["candidate_work"][1]["receipt"]["bar_samples"] == 5
    assert snapshot.as_dict() == value
    with pytest.raises(ValueError):
        cold.physical.ReactiveWorkBindingV1((*roster, F1), FB)
    value["candidate_work"].append(deepcopy(value["candidate_work"][0]))
    with pytest.raises(ValueError):
        cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, declared)


def test_raw_subclasses_and_noncanonical_constructor_cannot_be_normalized(cold):
    class Text(str):
        pass

    class Mapping(dict):
        pass

    class Number(int):
        pass

    for value in (Mapping(work()), work(schema=Text(cold.reducer.SCHEMA)),
                  work(receipt=Mapping(receipt())), work(receipt=receipt(entered_marks=Number(5)))):
        with pytest.raises(ValueError):
            cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold))
    value = work()
    value[Text("schema")] = value.pop("schema")
    with pytest.raises(ValueError):
        cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold))
    with pytest.raises(ValueError, match="canonical"):
        cold.reducer.ReactiveReducerWorkSnapshotV1(binding(cold), json.dumps(work()))
    with pytest.raises(ValueError, match="bounded canonical"):
        cold.reducer.ReactiveReducerWorkSnapshotV1(binding(cold), " " * (128 * 1024 + 1))
    with pytest.raises(ValueError, match="typed reactive"):
        cold.reducer.ReactiveReducerWorkSnapshotV1.parse(work(), binding(cold).to_payload())


@pytest.mark.parametrize("native", [False, True])
def test_capture_envelope_is_exact_bounded_detached_and_pid_bound(cold, native):
    value = envelope(cold, native=native)
    result = cold.reducer.validate_scoring_capture(value, binding(cold), producer_pid=123)
    assert result == value and result is not value
    result["binding"]["request_fingerprints"][0] = F2
    if native:
        result["native_work"]["receipt"]["bar_samples"] = 100
        assert value["native_work"]["receipt"]["bar_samples"] == 5
    assert value["binding"]["request_fingerprints"] == [F1]
    assert cold.reducer.validate_scoring_capture(value, binding(cold)) == value


@pytest.mark.parametrize("change", [
    lambda p: p.update(extra=1), lambda p: p.pop("required"), lambda p: p.update(schema="future"),
    lambda p: p.update(producer_pid=True), lambda p: p.update(producer_pid=0),
    lambda p: p.update(producer_pid=-1), lambda p: p.update(producer_pid=124),
    lambda p: p.update(producer_pid=1.0), lambda p: p.update(producer_pid=1 << 64),
    lambda p: p.update(required=1), lambda p: p.update(caller_lineage_qualified=0),
    lambda p: p.update(six_counter_complete=0), lambda p: p.update(capture_error_type=""),
    lambda p: p.update(capture_error_type="x" * 1025), lambda p: p.update(capture_error_type=1),
    lambda p: p["binding"].update(request_fingerprints=[F2]),
    lambda p: p["binding"].update(request_fingerprints=(F1,)),
    lambda p: p["binding"].update(extra=1), lambda p: p["native_work"].update(scored_bars=5),
])
def test_capture_envelope_rejects_unknown_lossy_foreign_or_complete_claims(cold, change):
    value = envelope(cold)
    change(value)
    with pytest.raises(ValueError):
        cold.reducer.validate_scoring_capture(value, binding(cold), producer_pid=123)


@pytest.mark.parametrize("producer_pid", [True, 0, -1, 1.0, "123", 1 << 64])
def test_expected_producer_pid_is_also_exact(cold, producer_pid):
    with pytest.raises(ValueError):
        cold.reducer.validate_scoring_capture(envelope(cold), binding(cold), producer_pid=producer_pid)


def test_null_native_and_explicit_error_are_not_outcome_inferences(cold):
    value = envelope(cold, native=False)
    assert cold.reducer.validate_scoring_capture(value, binding(cold)) == value
    value["capture_error_type"] = "builtins.ValueError"
    assert cold.reducer.validate_scoring_capture(value, binding(cold)) == value


def test_invalid_missing_receipt_and_invalid_callback_root_are_retained(cold):
    value = work(scoring_status="INVALID", receipt=None)
    assert cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold)).as_dict() == value
    value = batch_work()
    value.update(scoring_status="INVALID", owner_invalid_reason="WORK_LOCK_POISONED")
    assert cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold, batch=True)).as_dict() == value


@pytest.mark.parametrize("index", [True, False, -1, 1, 64, 1 << 64, 0.0, None, "0"])
def test_participant_index_requires_exact_declared_position(cold, index):
    value = batch_work()
    value["candidate_work"][0]["candidate_index"] = index
    with pytest.raises(ValueError):
        cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold, batch=True))


def test_even_aliased_input_receipts_become_independent_output_containers(cold):
    value = batch_work()
    shared = value["candidate_work"][0]["receipt"]
    value["candidate_work"][1]["receipt"] = shared
    snapshot = cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold, batch=True))
    detached = snapshot.as_dict()
    detached["candidate_work"][0]["receipt"]["entered_marks"] = 999
    assert detached["candidate_work"][1]["receipt"]["entered_marks"] == 5
    assert shared["entered_marks"] == 5


def test_root_byte_bound_is_applied_to_snapshot_and_envelope(cold, monkeypatch):
    assert cold.reducer.MAX_SNAPSHOT_BYTES == 128 * 1024
    value = work()
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"))
    monkeypatch.setattr(cold.reducer, "MAX_SNAPSHOT_BYTES", len(encoded))
    assert cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold))
    with pytest.raises(ValueError, match="128 KiB root bound"):
        cold.reducer.validate_scoring_capture(envelope(cold), binding(cold))
    monkeypatch.setattr(cold.reducer, "MAX_SNAPSHOT_BYTES", len(encoded) - 1)
    with pytest.raises(ValueError, match="128 KiB root bound"):
        cold.reducer.ReactiveReducerWorkSnapshotV1.parse(value, binding(cold))
