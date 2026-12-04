"""Injected source contracts only, not IPC/native/account qualification."""
from __future__ import annotations

from copy import deepcopy
import importlib.util
import os
from pathlib import Path
import pickle
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest

from .test_reactive_scoring_calendar import (
    CALLBACK_ONLY, DISABLED, F1, F2, FB, UNIT, batch_work as calendar_batch_work,
    binding, cold as calendar_cold, physical_work, receipt as calendar_receipt,
    work as calendar_work,
)
from .test_reactive_reducer_work import (
    batch_work as reducer_batch_work, receipt as reducer_receipt, work as reducer_work,
)
from .test_reactive_reducer_process import cold as parent_cold_base
from .test_reactive_native_work import cold as native_cold
from .test_reactive_process_work import parent_fixture

ROOT = Path(__file__).resolve().parents[2]
PID = 123


@pytest.fixture
def cold(calendar_cold, monkeypatch):
    backend = ModuleType(calendar_cold.package + ".backends")
    backend.__path__ = []
    monkeypatch.setitem(sys.modules, backend.__name__, backend)
    for name, suffix, path in (
        ("reducer", ".optimization.reactive_reducer_work", "optimization/reactive_reducer_work.py"),
        ("process", ".backends.reactive_process_work", "backends/reactive_process_work.py"),
        ("scoring", ".backends.reactive_process_scoring", "backends/reactive_process_scoring.py"),
        ("calendar_process", ".backends.reactive_process_calendar", "backends/reactive_process_calendar.py"),
    ):
        spec = importlib.util.spec_from_file_location(
            calendar_cold.package + suffix, ROOT / "src/quantbt" / path)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        setattr(calendar_cold, name, module)
    return calendar_cold


@pytest.fixture
def parent_cold(parent_cold_base, monkeypatch):
    for suffix, file in ((".optimization.reactive_scoring_calendar", "optimization/reactive_scoring_calendar.py"),
                         (".backends.reactive_process_calendar", "backends/reactive_process_calendar.py")):
        spec = importlib.util.spec_from_file_location(parent_cold_base.package + suffix,
                                                      ROOT / "src/quantbt" / file)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
    return parent_cold_base


def owner_capture(cold, native, *, calendar=True):
    schema = cold.calendar.PYTHON_CAPTURE_SCHEMA if calendar else cold.reducer.PYTHON_CAPTURE_SCHEMA
    return dict(schema=schema, binding=binding(cold).to_payload(), producer_pid=PID,
                required=True, capture_error_type=None, native_work=native,
                caller_lineage_qualified=False, six_counter_complete=False)


def calendar_packet(cold, *, failed=False, disabled=False):
    status = "FAILED" if failed else "COMPLETE"
    calendar = calendar_work(status=status,
        calendar_status=DISABLED if disabled else "PREFIX" if failed else "COMPLETE",
        **({} if disabled else {"receipt": calendar_receipt(coverage_complete=not failed)}))
    reducer = reducer_work(status=status,
        scoring_status=DISABLED if disabled else "PREFIX" if failed else "FINALIZED",
        **({} if disabled else {"receipt": reducer_receipt(finalized=not failed,
            bar_samples=4, selected_samples=None if failed else 4)}))
    physical = dict(schema="quantbt.reactive.python_work_capture.v1",
        binding=binding(cold).to_payload(), producer_pid=PID, execution_crossings=1,
        execution_outcome=status, execution_exception_type="builtins.LookupError" if failed else None,
        capture_error_type=None, post_execution_exception_type=None,
        native_work=physical_work(status=status, metrics=not disabled),
        caller_lineage_qualified=False, six_counter_complete=False)
    value = dict(schema=cold.calendar_process.SCHEMA, session_id="session", generation=2,
        request_id=3, worker_pid=PID, binding=binding(cold).to_payload(),
        capture=owner_capture(cold, calendar))
    return value, physical, owner_capture(cold, reducer, calendar=False)


def validate(cold, value, physical, scoring, **identity):
    expected = dict(session_id="session", generation=2, request_id=3, worker_pid=PID)
    expected.update(identity)
    return cold.calendar_process.validate_process_calendar_work(value, binding(cold),
        physical_capture=physical, scoring_capture=scoring, **expected)


def harvest(cold, response, physical, scoring):
    return cold.calendar_process.harvest_calendar_response(response, binding(cold), session_id="session",
        generation=2, request_id=3, worker_pid=PID, physical_capture=physical, scoring_capture=scoring)


def reducer_join(cold, calendar, reducer, *, batch=False, returned=False):
    declared = binding(cold, batch=batch)
    cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(calendar, declared)
    cold.reducer.ReactiveReducerWorkSnapshotV1.parse(reducer, declared)
    return cold.calendar.validate_calendar_reducer_join(calendar, reducer, returned=returned)


def test_additive_exports_and_reused_harvest_type(cold):
    assert cold.calendar.PYTHON_CAPTURE_SCHEMA == "quantbt.reactive.python_scoring_calendar.v1"
    assert cold.calendar_process.SCHEMA == "quantbt.reactive.process_scoring_calendar.v1"
    assert cold.calendar.__all__[:4] == ["SCHEMA", "UNIT", "ReactiveScoringCalendarSnapshotV1",
                                      "validate_calendar_physical_join"]
    assert set(cold.calendar.__all__[4:]) == {
        "PYTHON_CAPTURE_SCHEMA", "validate_calendar_capture", "validate_calendar_reducer_join"}
    assert cold.calendar_process.ScoringHarvest is cold.scoring.ScoringHarvest


@pytest.mark.parametrize("native", [False, True])
def test_capture_envelope_is_exact_detached_pickleable_and_outcome_neutral(cold, native):
    source = owner_capture(cold, calendar_work() if native else None)
    original = deepcopy(source)
    observed = cold.calendar.validate_calendar_capture(source, binding(cold), producer_pid=PID)
    assert observed == original and observed is not source
    assert pickle.loads(pickle.dumps(observed)) == observed
    observed["binding"]["request_fingerprints"][0] = F2
    if native:
        observed["native_work"]["receipt"]["scored_bars"] = 100
    assert source == original
    source["capture_error_type"] = "builtins.ArithmeticError"
    assert cold.calendar.validate_calendar_capture(source, binding(cold)) == source


@pytest.mark.parametrize("change", [
    lambda p: p.update(extra=1), lambda p: p.pop("required"), lambda p: p.update(schema="future"),
    lambda p: p.update(producer_pid=True), lambda p: p.update(producer_pid=0),
    lambda p: p.update(producer_pid=-1), lambda p: p.update(producer_pid=PID + 1),
    lambda p: p.update(producer_pid=float(PID)), lambda p: p.update(producer_pid=1 << 64),
    lambda p: p.update(required=1), lambda p: p.update(caller_lineage_qualified=0),
    lambda p: p.update(six_counter_complete=0), lambda p: p.update(capture_error_type=""),
    lambda p: p.update(capture_error_type="x" * 1025), lambda p: p.update(capture_error_type=1),
    lambda p: p["binding"].update(extra=1),
    lambda p: p["binding"].update(request_fingerprints=[F2]),
    lambda p: p["binding"].update(request_fingerprints=(F1,)),
    lambda p: p["binding"].update(batch_fingerprint=FB),
    lambda p: p["native_work"].update(unit="reactive_online_reducer_observations_v1"),
    lambda p: p["native_work"]["receipt"].update(scored_bars=True),
])
def test_direct_capture_rejects_unknown_coerced_or_foreign_fields(cold, change):
    value = owner_capture(cold, calendar_work())
    change(value)
    with pytest.raises(ValueError):
        cold.calendar.validate_calendar_capture(value, binding(cold), producer_pid=PID)


@pytest.mark.parametrize("expected", [True, 0, -1, float(PID), "123", 1 << 64])
def test_direct_capture_expected_pid_is_exact(cold, expected):
    with pytest.raises(ValueError):
        cold.calendar.validate_calendar_capture(owner_capture(cold, calendar_work()), binding(cold),
                                                 producer_pid=expected)


def test_direct_capture_rejects_scalar_container_and_key_subclasses(cold):
    class Text(str):
        pass

    class Mapping(dict):
        pass

    class Number(int):
        pass

    source = owner_capture(cold, calendar_work())
    variants = [Mapping(source), {**source, "schema": Text(source["schema"])},
                {**source, "binding": Mapping(source["binding"])},
                {**source, "producer_pid": Number(PID)},
                {**source, "capture_error_type": Text("builtins.ValueError")},
                {**source, "native_work": Mapping(source["native_work"])}]
    keyed = deepcopy(source)
    keyed[Text("required")] = keyed.pop("required")
    variants.append(keyed)
    for value in variants:
        with pytest.raises(ValueError):
            cold.calendar.validate_calendar_capture(value, binding(cold))


def test_capture_envelope_has_its_own_encoded_bound(cold, monkeypatch):
    source = calendar_work()
    size = len(cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(
        source, binding(cold)).canonical_json)
    monkeypatch.setattr(cold.calendar, "MAX_SNAPSHOT_BYTES", size)
    assert cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(source, binding(cold))
    with pytest.raises(ValueError, match="128 KiB root bound"):
        cold.calendar.validate_calendar_capture(owner_capture(cold, source), binding(cold))


def test_direct_capture_never_uses_arbitrary_owner_copy_or_getter_protocols(cold):
    class Hostile:
        def __deepcopy__(self, memo):
            pytest.fail("native owner deepcopy hook")

        def __copy__(self):
            pytest.fail("native owner copy hook")

        def as_dict(self):
            pytest.fail("arbitrary native owner getter")

    with pytest.raises(ValueError, match="exact scoring calendar owner fields"):
        cold.calendar.validate_calendar_capture(owner_capture(cold, Hostile()), binding(cold))


@pytest.mark.parametrize("population,samples", [("bar_returns", 4), ("daily_returns", 2)])
def test_reducer_join_compares_visits_not_return_samples(cold, population, samples):
    calendar = calendar_work()
    reducer = reducer_work(receipt=reducer_receipt(population=population,
                           bar_samples=4, daily_samples=2, selected_samples=samples))
    original = deepcopy((calendar, reducer))
    assert reducer_join(cold, calendar, reducer, returned=True) is None
    assert (calendar, reducer) == original
    assert calendar["receipt"]["scored_bars"] == 5
    assert reducer["scored_bars"] is None


def test_calendar_owner_finalized_is_not_reducer_population_finalized(cold):
    calendar = calendar_work(status="FAILED", calendar_status="PREFIX", receipt=calendar_receipt(
        entered=3, scored=2, coverage_complete=False))
    reducer = reducer_work(status="FAILED", scoring_status="PREFIX", receipt=reducer_receipt(
        finalized=False, entered_marks=3, completed_marks=2, bar_samples=1, daily_samples=0))
    assert reducer_join(cold, calendar, reducer) is None
    assert calendar["receipt"]["finalized"] is True
    assert reducer["receipt"]["finalized"] is False
    assert calendar["receipt"]["coverage_complete"] is False
    with pytest.raises(ValueError, match="returned root owner"):
        reducer_join(cold, calendar, reducer, returned=True)


@pytest.mark.parametrize("field", ["entered_marks", "completed_marks"])
def test_reducer_join_rejects_each_known_actual_count_mismatch(cold, field):
    reducer = reducer_work(status="FAILED", scoring_status="PREFIX",
        receipt=reducer_receipt(finalized=False, **{field: 6 if field == "entered_marks" else 4}))
    calendar = calendar_work(status="FAILED", calendar_status="PREFIX",
                              receipt=calendar_receipt(coverage_complete=False))
    with pytest.raises(ValueError, match="source observation mismatch"):
        reducer_join(cold, calendar, reducer)


@pytest.mark.parametrize("which", ["calendar", "reducer", "both"])
def test_invalid_failed_prefixes_are_preserved_without_numeric_repair(cold, which):
    calendar = calendar_work(status="FAILED", calendar_status="PREFIX",
                              receipt=calendar_receipt(coverage_complete=False))
    reducer = reducer_work(status="FAILED", receipt=reducer_receipt(entered_marks=6, completed_marks=6))
    if which in {"calendar", "both"}:
        calendar.update(calendar_status="INVALID", owner_invalid_reason="CALENDAR_OWNER_INVALID")
    if which in {"reducer", "both"}:
        reducer.update(scoring_status="INVALID", owner_invalid_reason="REDUCER_OWNER_INVALID")
    original = deepcopy((calendar, reducer))
    assert reducer_join(cold, calendar, reducer) is None
    assert (calendar, reducer) == original


@pytest.mark.parametrize("which", ["calendar", "reducer", "both"])
def test_returned_complete_owner_cannot_claim_invalid_calendar_or_reducer(cold, which):
    calendar, reducer = calendar_work(), reducer_work()
    if which in {"calendar", "both"}:
        calendar.update(calendar_status="INVALID", owner_invalid_reason="CALENDAR_OWNER_INVALID")
        calendar["receipt"]["coverage_complete"] = False
    if which in {"reducer", "both"}:
        reducer.update(scoring_status="INVALID", owner_invalid_reason="REDUCER_OWNER_INVALID")
    original = deepcopy((calendar, reducer))
    assert reducer_join(cold, calendar, reducer) is None
    with pytest.raises(ValueError, match="valid calendar/reducer triplet"):
        reducer_join(cold, calendar, reducer, returned=True)
    assert (calendar, reducer) == original


def test_unknown_invalid_calendar_counts_are_not_filled_from_marks(cold):
    calendar = calendar_work(status="FAILED", calendar_status="INVALID", receipt=calendar_receipt(
        entered=None, scored=None, coverage_complete=False, invalid_reason="COUNTER_OVERFLOW"))
    reducer = reducer_work(status="FAILED")
    assert reducer_join(cold, calendar, reducer) is None
    assert calendar["receipt"]["scored_bars"] is None


@pytest.mark.parametrize("batch", [False, True])
def test_reducer_join_preserves_disabled_and_shared_callback_scope(cold, batch):
    calendar = calendar_batch_work() if batch else calendar_work(calendar_status=DISABLED)
    reducer = reducer_batch_work() if batch else reducer_work(scoring_status=DISABLED)
    assert reducer_join(cold, calendar, reducer, batch=batch, returned=True) is None
    assert calendar["receipt"] is reducer["receipt"] is None
    assert calendar["calendar_status"] == reducer["scoring_status"] == (CALLBACK_ONLY if batch else DISABLED)


@pytest.mark.parametrize("calendar_disabled", [False, True])
def test_reducer_join_rejects_scalar_availability_mismatch(cold, calendar_disabled):
    calendar = calendar_work(calendar_status=DISABLED if calendar_disabled else "COMPLETE")
    reducer = reducer_work(scoring_status="FINALIZED" if calendar_disabled else DISABLED)
    with pytest.raises(ValueError, match="availability mismatch"):
        reducer_join(cold, calendar, reducer)


def test_reducer_join_rejects_unbound_or_unobserved_positive_visits(cold):
    calendar = calendar_work(status="FAILED", calendar_status="NOT_BOUND")
    with pytest.raises(ValueError, match="unbound calendar"):
        reducer_join(cold, calendar, reducer_work(status="FAILED"))
    reducer = reducer_work(status="FAILED", scoring_status="NOT_OBSERVED")
    assert reducer_join(cold, calendar, reducer) is None
    calendar = calendar_work(status="FAILED", calendar_status="PREFIX", receipt=calendar_receipt(
        entered=0, scored=0, coverage_complete=False))
    assert reducer_join(cold, calendar, reducer) is None
    calendar["receipt"] = calendar_receipt(entered=1, scored=0, coverage_complete=False)
    with pytest.raises(ValueError, match="unobserved reducer"):
        reducer_join(cold, calendar, reducer)


@pytest.mark.parametrize("field,bad", [("request_fingerprint", F2), ("role", "BATCH_PARTICIPANT"),
                                     ("candidate_index", False), ("shared_callback_owner", FB),
                                     ("status", "FAILED")])
def test_reducer_join_checks_each_exact_owner_identity(cold, field, bad):
    calendar, reducer = calendar_work(), reducer_work()
    reducer[field] = bad
    with pytest.raises(ValueError, match="owner binding mismatch"):
        cold.calendar.validate_calendar_reducer_join(calendar, reducer)


def test_reducer_join_checks_roster_arity_and_terminated_lifecycle(cold):
    calendar, reducer = calendar_batch_work(), reducer_batch_work((F1,))
    cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(calendar, binding(cold, batch=True))
    cold.reducer.ReactiveReducerWorkSnapshotV1.parse(
        reducer, cold.physical.ReactiveWorkBindingV1((F1,), FB))
    with pytest.raises(ValueError, match="participant roster mismatch"):
        cold.calendar.validate_calendar_reducer_join(calendar, reducer)
    calendar = calendar_work(status="ACTIVE", calendar_status="PREFIX")
    reducer = reducer_work(status="ACTIVE")
    with pytest.raises(ValueError, match="cannot remain ACTIVE"):
        reducer_join(cold, calendar, reducer)
    with pytest.raises(ValueError, match="exact returned"):
        cold.calendar.validate_calendar_reducer_join(calendar_work(), reducer_work(), returned=1)


def test_returned_batch_keeps_independently_failed_candidate_prefix(cold):
    calendar, reducer = calendar_batch_work(), reducer_batch_work()
    calendar["candidate_work"][1].update(status="FAILED", calendar_status="PREFIX",
        receipt=calendar_receipt(entered=3, scored=2, coverage_complete=False))
    reducer["candidate_work"][1].update(status="FAILED", scoring_status="PREFIX",
        receipt=reducer_receipt(finalized=False, entered_marks=3, completed_marks=2))
    assert reducer_join(cold, calendar, reducer, batch=True, returned=True) is None


@pytest.mark.parametrize("option", [None, 0, 1, "true", [], {}])
def test_request_option_is_exact_even_before_other_preconditions(cold, option):
    with pytest.raises(TypeError, match="exact boolean"):
        cold.calendar_process.check_calendar_request(option, None)


@pytest.mark.parametrize("scoring", [False, None, 0, 1, "true", []])
def test_calendar_request_requires_explicit_scoring_opt_in(cold, scoring):
    with pytest.raises(TypeError, match="scoring_work=True"):
        cold.calendar_process.check_calendar_request(True, binding(cold), scoring_work=scoring)


@pytest.mark.parametrize("physical", [None, {}, (F1,)])
def test_calendar_request_requires_typed_scalar_physical_binding(cold, physical):
    with pytest.raises(TypeError):
        cold.calendar_process.check_calendar_request(True, physical, scoring_work=True)


def test_request_default_off_has_no_probes_and_capability_is_exact(cold):
    class NoProbe:
        def __getattribute__(self, name):
            pytest.fail("default-off capability probe")

    check = cold.calendar_process.check_calendar_request
    assert check(False, NoProbe(), scoring_work=object(), executor=NoProbe()) is None
    assert check(True, binding(cold), scoring_work=True) is None
    assert check(True, binding(cold), scoring_work=True,
                 executor=NS(calendar_work_schema=cold.calendar.SCHEMA)) is None
    for executor in (NS(), NS(calendar_work_schema="future"), NS(calendar_work_schema=1)):
        with pytest.raises(TypeError, match="metric executor"):
            check(True, binding(cold), scoring_work=True, executor=executor)
    with pytest.raises(TypeError, match="single-request"):
        check(True, binding(cold, batch=True), scoring_work=True)


@pytest.mark.parametrize("failed,disabled", [(False, False), (True, False), (False, True), (True, True)])
def test_exact_process_triplet_is_detached_pickleable_and_preserves_scope(cold, failed, disabled):
    value, physical, scoring = calendar_packet(cold, failed=failed, disabled=disabled)
    original = deepcopy((value, physical, scoring))
    observed = validate(cold, value, physical, scoring)
    assert observed == value and observed is not value
    assert pickle.loads(pickle.dumps(observed)) == observed
    assert observed["capture"]["caller_lineage_qualified"] is False
    assert observed["capture"]["six_counter_complete"] is False
    observed["binding"]["request_fingerprints"][0] = F2
    if disabled:
        assert observed["capture"]["native_work"]["receipt"] is None
    else:
        observed["capture"]["native_work"]["receipt"]["scored_bars"] = 999
    assert (value, physical, scoring) == original


@pytest.mark.parametrize("change", [
    lambda p: p.update(extra=1), lambda p: p.pop("capture"), lambda p: p.update(schema="future"),
    lambda p: p.update(session_id="foreign"), lambda p: p.update(session_id=""),
    lambda p: p.update(generation=True), lambda p: p.update(generation=3),
    lambda p: p.update(request_id=4), lambda p: p.update(worker_pid=-1),
    lambda p: p.update(worker_pid=float(PID)), lambda p: p.update(capture=None),
    lambda p: p["binding"].update(request_fingerprints=[F2]),
    lambda p: p["binding"].update(request_fingerprints=(F1,)),
    lambda p: p["binding"].update(extra=1),
    lambda p: p["capture"].update(producer_pid=PID + 1),
    lambda p: p["capture"].update(producer_pid=True),
    lambda p: p["capture"].update(native_work=None),
    lambda p: p["capture"].update(capture_error_type="builtins.ValueError"),
    lambda p: p["capture"]["native_work"].update(unit="bar_returns"),
    lambda p: p["capture"]["native_work"].update(status="FAILED", calendar_status="PREFIX",
        receipt=calendar_receipt(coverage_complete=False)),
    lambda p: p["capture"]["native_work"].update(calendar_status="INVALID",
        owner_invalid_reason="KNOWN_INVALID", receipt=calendar_receipt(coverage_complete=False)),
    lambda p: p["capture"]["native_work"]["receipt"].update(scored_bars=5.0),
])
def test_process_rejects_stale_foreign_coerced_missing_or_invalid_calendar(cold, change):
    value, physical, scoring = calendar_packet(cold)
    change(value)
    with pytest.raises((ValueError, TypeError)):
        validate(cold, value, physical, scoring)


@pytest.mark.parametrize("field,bad", [("session_id", ""), ("session_id", 1),
    ("generation", True), ("generation", 0), ("generation", 2.0),
    ("request_id", -1), ("request_id", 1 << 64), ("worker_pid", True), ("worker_pid", 0)])
def test_expected_process_identity_cannot_authorize_coerced_or_invalid_values(cold, field, bad):
    value, physical, scoring = calendar_packet(cold)
    value[field] = bad
    with pytest.raises(ValueError):
        validate(cold, value, physical, scoring, **{field: bad})


def test_process_schema_and_binding_subclasses_are_not_normalized(cold):
    class Text(str):
        pass

    class Mapping(dict):
        pass

    value, physical, scoring = calendar_packet(cold)
    keyed = deepcopy(value)
    keyed[Text("schema")] = keyed.pop("schema")
    variants = [Mapping(value), {**value, "schema": Text(value["schema"])}, keyed,
                {**value, "binding": Mapping(value["binding"])}]
    for candidate in variants:
        with pytest.raises(ValueError):
            validate(cold, candidate, physical, scoring)
    physical["schema"] = Text(physical["schema"])
    with pytest.raises(ValueError):
        validate(cold, value, physical, scoring)


@pytest.mark.parametrize("sidecar", ["physical", "scoring"])
@pytest.mark.parametrize("change", [
    lambda c: c.update(producer_pid=True), lambda c: c.update(producer_pid=PID + 1),
    lambda c: c["binding"].update(request_fingerprints=[F2]),
    lambda c: c.update(schema="future"), lambda c: c.update(native_work=None),
    lambda c: c.update(capture_error_type="builtins.ValueError"),
])
def test_process_requires_exact_valid_full_companion_captures_on_return(cold, sidecar, change):
    value, physical, scoring = calendar_packet(cold)
    change(physical if sidecar == "physical" else scoring)
    with pytest.raises((ValueError, TypeError)):
        validate(cold, value, physical, scoring)


@pytest.mark.parametrize("sidecar", ["calendar", "physical", "scoring"])
def test_all_capture_identities_precede_every_native_parser(cold, monkeypatch, sidecar):
    value, physical, scoring = calendar_packet(cold)
    target = {"calendar": value["capture"], "physical": physical, "scoring": scoring}[sidecar]
    target["producer_pid"] = PID + 1

    def forbidden(*args, **kwargs):
        pytest.fail("native snapshot parse preceded triplet identity validation")

    for cls in (cold.physical.ReactiveWorkSnapshotV1, cold.reducer.ReactiveReducerWorkSnapshotV1,
                cold.calendar.ReactiveScoringCalendarSnapshotV1):
        monkeypatch.setattr(cls, "parse", forbidden)
    with pytest.raises(ValueError, match="producer PID mismatch"):
        validate(cold, value, physical, scoring)


@pytest.mark.parametrize("sidecar", ["physical", "scoring"])
def test_triplet_companion_count_and_unit_mismatches_reject(cold, sidecar):
    value, physical, scoring = calendar_packet(cold)
    if sidecar == "physical":
        physical["native_work"].update(metric_observations_entered=6, metric_observations_completed=6,
                                         last_metric_entered_bar=12, last_metric_completed_bar=12)
    else:
        scoring["native_work"]["receipt"].update(entered_marks=6, completed_marks=6)
    with pytest.raises(ValueError, match="observation.*mismatch|counts disagree"):
        validate(cold, value, physical, scoring)
    value, physical, scoring = calendar_packet(cold)
    physical["native_work"]["metric_observation_unit"] = UNIT
    with pytest.raises(ValueError):
        validate(cold, value, physical, scoring)


def test_successful_early_stop_prefix_does_not_invent_full_calendar_coverage(cold):
    value, physical, scoring = calendar_packet(cold)
    value["capture"]["native_work"].update(calendar_status="PREFIX", receipt=calendar_receipt(
        entered=3, scored=3, coverage_complete=False))
    physical["native_work"].update(metric_observations_entered=3, metric_observations_completed=3,
                                     last_metric_entered_bar=9, last_metric_completed_bar=9)
    scoring["native_work"]["receipt"].update(entered_marks=3, completed_marks=3)
    result = validate(cold, value, physical, scoring)
    assert result["capture"]["native_work"]["calendar_status"] == "PREFIX"
    assert result["capture"]["native_work"]["receipt"]["coverage_complete"] is False


@pytest.mark.parametrize("which", ["calendar", "physical", "scoring", "all"])
def test_failed_missing_receipts_require_and_retain_explicit_errors(cold, which):
    value, physical, scoring = calendar_packet(cold, failed=True)
    sidecars = {"calendar": value["capture"], "physical": physical, "scoring": scoring}
    for label, capture in sidecars.items():
        if which in {label, "all"}:
            capture.update(native_work=None, capture_error_type="builtins.ArithmeticError")
    assert validate(cold, value, physical, scoring) == value
    target = sidecars["calendar" if which == "all" else which]
    target["capture_error_type"] = None
    with pytest.raises(ValueError, match="explicit|capture failure"):
        validate(cold, value, physical, scoring)


def test_failed_pending_prefix_is_valid_but_not_complete(cold):
    value, physical, scoring = calendar_packet(cold, failed=True)
    value["capture"]["native_work"]["receipt"] = calendar_receipt(
        entered=3, scored=2, coverage_complete=False)
    physical["native_work"].update(metric_observations_entered=3, metric_observations_completed=2,
        last_metric_entered_bar=9, last_metric_completed_bar=8, metric_observation_failed=True)
    scoring["native_work"]["receipt"] = reducer_receipt(finalized=False,
        entered_marks=3, completed_marks=2, bar_samples=1, daily_samples=0)
    observed = validate(cold, value, physical, scoring)
    assert observed["capture"]["native_work"]["status"] == "FAILED"
    assert observed["capture"]["native_work"]["receipt"]["pending_bar"] == 9
    assert observed["capture"]["native_work"]["receipt"]["finalized"] is True
    assert scoring["native_work"]["receipt"]["finalized"] is False
    physical.update(execution_outcome="COMPLETE", execution_exception_type=None)
    with pytest.raises(ValueError):
        validate(cold, value, physical, scoring)


def test_failed_full_visits_after_finalization_still_do_not_claim_success(cold):
    value, physical, scoring = calendar_packet(cold, failed=True)
    scoring["native_work"].update(scoring_status="FINALIZED", receipt=reducer_receipt())
    observed = validate(cold, value, physical, scoring)
    native = observed["capture"]["native_work"]
    assert native["status"] == "FAILED" and native["calendar_status"] == "PREFIX"
    assert native["receipt"]["scored_bars"] == 5
    assert native["receipt"]["coverage_complete"] is False
    assert scoring["native_work"]["receipt"]["finalized"] is True


def test_not_dispatched_does_not_invent_any_native_receipt(cold):
    value, physical, scoring = calendar_packet(cold)
    physical.update(execution_crossings=0, execution_outcome="NOT_DISPATCHED", native_work=None)
    value["capture"]["native_work"] = scoring["native_work"] = None
    assert validate(cold, value, physical, scoring) == value


@pytest.mark.parametrize("option", [None, False, 0, 1, "true"])
def test_worker_only_probes_for_exact_true_request(cold, option):
    class Owner:
        def calendar_work_snapshot(self):
            pytest.fail("unrequested calendar getter")

    assert cold.calendar_process.worker_calendar_sidecar({"calendar_work": option}, Owner(), "session", 2) == {}


def test_worker_getter_is_called_once_and_only_calendar_field_is_returned(cold):
    value, _, _ = calendar_packet(cold)
    calls = []

    def snapshot():
        calls.append("snapshot")
        return value["capture"]

    sidecar = cold.calendar_process.worker_calendar_sidecar(dict(calendar_work=True, request_id=3,
        physical_work=binding(cold).to_payload()), NS(calendar_work_snapshot=snapshot), "session", 2)
    assert calls == ["snapshot"] and set(sidecar) == {"calendar_work"}
    assert sidecar["calendar_work"] == {**value, "worker_pid": os.getpid()}


@pytest.mark.parametrize("control", [False, True])
def test_worker_getter_error_retains_identity_without_masking_original(cold, control):
    calls = []
    original = LookupError("original financial error")
    getter_error = KeyboardInterrupt("private getter") if control else ArithmeticError("private getter")

    def snapshot():
        calls.append("snapshot")
        raise getter_error

    sidecar = cold.calendar_process.worker_calendar_sidecar(dict(calendar_work=True, request_id=3,
        physical_work=binding(cold).to_payload()), NS(calendar_work_snapshot=snapshot), "session", 2,
        original=original)
    assert calls == ["snapshot"] and sidecar["calendar_work"]["capture"] is None
    assert sidecar["calendar_work_error_type"] == "builtins." + type(getter_error).__qualname__
    assert "private getter" not in str(sidecar) and str(original) == "original financial error"
    if control:
        with pytest.raises(KeyboardInterrupt) as caught:
            cold.calendar_process.worker_calendar_sidecar(dict(calendar_work=True, request_id=3),
                NS(calendar_work_snapshot=snapshot), "session", 2)
        assert caught.value is getter_error


@pytest.mark.parametrize("failed,malformed", [(False, False), (True, False), (False, True), (True, True)])
def test_harvest_keeps_raw_transport_before_validation_and_original_error(cold, failed, malformed):
    value, physical, scoring = calendar_packet(cold, failed=failed)
    if malformed:
        value["generation"] = 4
    original = LookupError("original financial error")
    response = dict(kind="error" if failed else "score", calendar_work=value,
                    error=original, error_type="LookupError", message="original financial error")
    result = harvest(cold, response, physical, scoring)
    assert type(result) is cold.scoring.ScoringHarvest
    assert result.raw_owner is value and response["error"] is original
    assert (result.error is not None) == malformed
    assert (result.snapshot is None) == malformed
    assert result.transport["response"]["calendar_work"] == value
    assert (result.transport["validation_error_type"] is not None) == malformed
    assert "scoring_work" not in result.transport["response"]
    value["binding"]["request_fingerprints"][0] = F2
    assert result.transport["response"]["calendar_work"]["binding"]["request_fingerprints"] == [F1]


@pytest.mark.parametrize("companion", ["physical", "scoring"])
def test_harvest_retains_calendar_when_another_capture_is_invalid(cold, companion):
    value, physical, scoring = calendar_packet(cold)
    target = physical if companion == "physical" else scoring
    target["producer_pid"] = PID + 1
    result = harvest(cold, dict(kind="score", calendar_work=value), physical, scoring)
    assert result.raw_owner is value and result.snapshot is None and result.error is not None
    assert result.transport["response"]["calendar_work"] == value


@pytest.mark.parametrize("producer_error", ["builtins.ArithmeticError", "", "x" * 1025, 1])
def test_harvest_retains_detached_raw_even_with_producer_error(cold, producer_error):
    value, physical, scoring = calendar_packet(cold)
    result = harvest(cold, dict(kind="score", calendar_work=value,
        calendar_work_error_type=producer_error), physical, scoring)
    assert result.raw_owner is value and result.snapshot is None and result.error is not None
    assert result.transport["response"]["calendar_work"] == value
    if producer_error == "builtins.ArithmeticError":
        assert result.transport["producer_capture_error_type"] == producer_error


def test_harvest_preserves_explicit_failed_getter_error_and_missing_capture(cold):
    value, physical, scoring = calendar_packet(cold, failed=True)
    value["capture"] = None
    result = harvest(cold, dict(kind="error", calendar_work=value,
        calendar_work_error_type="builtins.ArithmeticError"), physical, scoring)
    assert result.raw_owner is value and result.error is not None
    assert result.transport["response"]["calendar_work"]["capture"] is None
    assert result.transport["producer_capture_error_type"] == "builtins.ArithmeticError"


@pytest.mark.parametrize("nested", [False, True])
def test_hostile_raw_never_invokes_copy_pickle_mapping_or_serialization_hooks(cold, nested):
    calls = []

    class Hostile:
        def __copy__(self):
            calls.append("copy")
            raise AssertionError("copy hook")

        def __deepcopy__(self, memo):
            calls.append("deepcopy")
            raise AssertionError("deepcopy hook")

        def __reduce_ex__(self, protocol):
            calls.append("pickle")
            raise AssertionError("pickle hook")

        def __iter__(self):
            calls.append("iteration")
            raise AssertionError("iteration hook")

    value, physical, scoring = calendar_packet(cold, failed=True)
    raw = Hostile()
    if nested:
        value["capture"]["native_work"]["receipt"]["scored_bars"] = raw
        raw = value
    original = LookupError("original financial error")
    response = dict(kind="error", calendar_work=raw, error=original, state_fingerprint=Hostile(),
                    calendar_work_error_type="builtins.ArithmeticError")
    result = harvest(cold, response, physical, scoring)
    assert result.raw_owner is raw and result.snapshot is None and result.error is not None
    assert result.transport["response"]["calendar_work"] is None
    assert result.transport["producer_capture_error_type"] == "builtins.ArithmeticError"
    assert response["error"] is original and calls == []


def test_harvest_rejects_deep_or_oversized_raw_without_losing_ownership(cold):
    _, physical, scoring = calendar_packet(cold, failed=True)
    raw = {"children": []}
    cursor = raw["children"]
    for _ in range(10):
        cursor.append([])
        cursor = cursor[0]
    for candidate in (raw, {"oversized": "x" * 2049}):
        result = harvest(cold, dict(kind="error", calendar_work=candidate), physical, scoring)
        assert result.raw_owner is candidate and result.error is not None and result.snapshot is None


def test_default_missing_calendar_harvest_keeps_absence_explicit(cold):
    _, physical, scoring = calendar_packet(cold)
    result = harvest(cold, {"kind": "score"}, physical, scoring)
    assert result.raw_owner is result.snapshot is None and result.error is not None
    assert result.transport["response"]["calendar_work"] is None


@pytest.mark.parametrize("field,bad", [("request_id", 4), ("generation", 3),
                                     ("request_id", 3.0), ("generation", 2.0)])
@pytest.mark.parametrize("hostile", [False, True])
def test_parent_stale_outer_response_keeps_rejection_before_discard(parent_cold, field, bad, hostile):
    calls = []
    class Hostile:
        def __deepcopy__(self, memo):
            pytest.fail("stale raw owner copy protocol")
    raw = Hostile() if hostile else {"retained": [1, 2, 3]}
    response = dict(kind="score", request_id=3, generation=2, calendar_work=raw)
    response[field] = bad
    parent, sent, _ = parent_fixture(parent_cold, response)
    parent._response_connection.recv = lambda: response
    def discard(**kwargs):
        calls.append(parent.calendar_work_transport_snapshot())
        assert parent.calendar_work_snapshot() is None
        assert parent._last_calendar_work_owner is raw
    parent._discard = discard
    with pytest.raises(parent_cold.workers.ReactiveWfoWorkerError, match="out-of-order/stale"):
        parent.score(NS(), canceled=lambda: False,
                     physical_work=parent_cold.codec.ReactiveWorkBindingV1((F1,)),
                     scoring_work=True, calendar_work=True)
    assert len(calls) == len(sent) == 1
    evidence = calls[0]
    assert evidence["validation_error_type"] == "builtins.ValueError"
    assert evidence["response"]["calendar_work"] == (None if hostile else raw)
    assert evidence["response"][field] == (None if type(bad) is float else bad)
    if not hostile:
        evidence["response"]["calendar_work"]["retained"].append(4)
        assert parent.calendar_work_transport_snapshot()["response"]["calendar_work"] == raw
