"""Pure cold scoring calendar contracts; no installed/native package imports."""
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
SCHEMA = "quantbt.reactive.scoring_calendar.v1"
UNIT = "reactive_scalar_reducer_calendar_bar_visits_v1"
F1, F2, FB = "a" * 64, "b" * 64, "c" * 64
UINT64_MAX = (1 << 64) - 1
CALLBACK_ONLY = "NOT_APPLICABLE_CALLBACK_ONLY_OWNER"
DISABLED = "NOT_APPLICABLE_SCALAR_METRICS_DISABLED"
OWNER_FIELDS = ("schema", "request_fingerprint", "role", "status", "candidate_index",
                "shared_callback_owner", "calendar_status", "owner_invalid_reason", "unit",
                "receipt", "six_counter_complete")
RECEIPT_FIELDS = ("window_start_bar", "window_end_bar", "entered_scoring_bars", "scored_bars",
                  "last_entered_bar", "last_completed_bar", "pending_bar", "invalid_reason",
                  "finalized", "coverage_complete")
UINT_FIELDS = ("window_start_bar", "window_end_bar", "entered_scoring_bars", "scored_bars",
               "last_entered_bar", "last_completed_bar", "pending_bar")


@pytest.fixture
def cold(monkeypatch):
    package = "_q121_scoring_calendar_cold"
    for suffix in ("", ".optimization"):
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
    calendar = load(".optimization.reactive_scoring_calendar",
                    "src/quantbt/optimization/reactive_scoring_calendar.py")
    return NS(physical=physical, calendar=calendar, package=package)


def receipt(*, start=7, end=12, entered=5, scored=5, finalized=True,
            coverage_complete=True, **changes):
    value = dict(window_start_bar=start, window_end_bar=end,
                 entered_scoring_bars=entered, scored_bars=scored,
                 last_entered_bar=start + entered - 1 if entered else None,
                 last_completed_bar=start + scored - 1 if scored else None,
                 pending_bar=start + entered - 1 if (entered is not None and scored is not None
                                                    and entered == scored + 1) else None,
                 invalid_reason=None, finalized=finalized, coverage_complete=coverage_complete)
    value.update(changes)
    return value


def work(fingerprint=F1, *, role="SINGLE_RUN", index=None, batch=None,
         status="COMPLETE", calendar_status="COMPLETE", **changes):
    applicable = calendar_status not in {CALLBACK_ONLY, DISABLED}
    bound = applicable and calendar_status != "NOT_BOUND"
    counts = 2 if calendar_status == "PREFIX" else 5
    value = dict(schema=SCHEMA, request_fingerprint=fingerprint, role=role, status=status,
                 candidate_index=index, shared_callback_owner=batch,
                 calendar_status=calendar_status, owner_invalid_reason=None,
                 unit=UNIT if applicable else None,
                 receipt=receipt(entered=counts, scored=counts, finalized=status != "ACTIVE",
                                 coverage_complete=calendar_status == "COMPLETE") if bound else None,
                 six_counter_complete=False)
    value.update(changes)
    return value


def batch_work(fingerprints=(F1, F2), *, status="COMPLETE"):
    value = work(FB, role="SHARED_BATCH_CALLBACK_OWNER", status=status, calendar_status=CALLBACK_ONLY)
    value["candidate_work"] = [work(fingerprint, role="BATCH_PARTICIPANT", index=index,
                                    batch=FB, status=status,
                                    calendar_status="COMPLETE" if status == "COMPLETE" else "PREFIX")
                               for index, fingerprint in enumerate(fingerprints)]
    return value


def binding(cold, *, batch=False):
    return (cold.physical.ReactiveWorkBindingV1((F1, F2), FB) if batch
            else cold.physical.ReactiveWorkBindingV1((F1,)))


def parse(cold, payload, *, batch=False):
    return cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(payload, binding(cold, batch=batch))


def physical_work(fingerprint=F1, *, role="SINGLE_RUN", index=None, batch=None,
                  status="COMPLETE", metrics=True, entered=5, completed=5,
                  last_entered=11, last_completed=11, **changes):
    enabled = metrics and role != "SHARED_BATCH_CALLBACK_OWNER"
    participant = role == "BATCH_PARTICIPANT"
    value = dict(schema="quantbt.reactive.physical_work.v1", request_fingerprint=fingerprint,
                 role=role, status=status, candidate_index=index, shared_callback_owner=batch,
                 python_callback_dispatches=None if participant else 0,
                 callback_unavailable_reason="SHARED_BATCH_CALLBACK_NOT_ALLOCATED_TO_CANDIDATE"
                 if participant else None,
                 metric_observations_entered=entered if enabled else None,
                 metric_observations_completed=completed if enabled else None,
                 metric_observation_unit="reactive_online_reducer_observations_v1" if enabled else None,
                 metric_unavailable_reason=None if enabled else (
                     "CALLBACK_ONLY_OWNER" if role == "SHARED_BATCH_CALLBACK_OWNER"
                     else "SCALAR_METRICS_DISABLED"),
                 last_metric_entered_bar=last_entered if enabled else None,
                 last_metric_completed_bar=last_completed if enabled else None,
                 metric_observation_failed=False, invalid_reason=None, physical=None,
                 six_counter_complete=False)
    value.update(changes)
    return value


def physical_batch_work(fingerprints=(F1, F2), *, status="COMPLETE", batch=FB):
    value = physical_work(batch, role="SHARED_BATCH_CALLBACK_OWNER", status=status)
    value["candidate_work"] = [physical_work(fingerprint, role="BATCH_PARTICIPANT", index=index,
                                             batch=batch, status=status)
                               for index, fingerprint in enumerate(fingerprints)]
    return value


def join(cold, calendar, physical, *, batch=False, returned=False):
    declared = binding(cold, batch=batch)
    cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(calendar, declared)
    cold.physical.ReactiveWorkSnapshotV1.parse(physical, declared)
    return cold.calendar.validate_calendar_physical_join(calendar, physical, returned=returned)


def test_exact_public_contract_reuses_existing_cold_binding(cold):
    assert cold.calendar.SCHEMA == SCHEMA
    assert cold.calendar.UNIT == UNIT
    assert cold.calendar.ReactiveWorkBindingV1 is cold.physical.ReactiveWorkBindingV1
    assert cold.calendar.__all__ == ["SCHEMA", "UNIT", "ReactiveScoringCalendarSnapshotV1",
                                    "validate_calendar_physical_join", "PYTHON_CAPTURE_SCHEMA",
                                    "validate_calendar_capture", "validate_calendar_reducer_join"]
    observed = parse(cold, work()).as_dict()
    assert set(observed) == set(OWNER_FIELDS)
    assert set(observed["receipt"]) == set(RECEIPT_FIELDS)
    assert observed["six_counter_complete"] is False
    assert "caller_lineage_qualified" not in observed


@pytest.mark.parametrize("batch", [False, True])
def test_canonical_snapshot_is_detached_frozen_slotted_deepcopy_and_pickle_safe(cold, batch):
    payload = batch_work() if batch else work()
    original = deepcopy(payload)
    snapshot = parse(cold, payload, batch=batch)
    target = payload["candidate_work"][0] if batch else payload
    target["receipt"]["scored_bars"] = 999
    result = snapshot.as_dict()
    target = result["candidate_work"][0] if batch else result
    target["receipt"]["entered_scoring_bars"] = 888
    assert snapshot.as_dict() == original
    assert snapshot.binding == binding(cold, batch=batch)
    assert snapshot.canonical_json == json.dumps(original, sort_keys=True, separators=(",", ":"),
                                                 ensure_ascii=True, allow_nan=False)
    assert deepcopy(snapshot) == pickle.loads(pickle.dumps(snapshot)) == snapshot
    assert hash(snapshot) == hash(deepcopy(snapshot))
    assert not hasattr(snapshot, "__dict__")
    with pytest.raises(FrozenInstanceError):
        snapshot.canonical_json = "{}"
    with pytest.raises(FrozenInstanceError):
        snapshot.binding = binding(cold)


@pytest.mark.parametrize("start", [0, 7, (1 << 53) + 1, UINT64_MAX - 5])
def test_direct_complete_retains_first_absolute_scoring_bar_without_opening_event(cold, start):
    value = work(receipt=receipt(start=start, end=start + 5))
    observed = parse(cold, value).as_dict()
    assert observed == value
    assert observed["receipt"]["entered_scoring_bars"] == observed["receipt"]["scored_bars"] == 5
    assert observed["receipt"]["last_entered_bar"] == start + 4
    assert observed["receipt"]["last_completed_bar"] == start + 4
    assert observed["receipt"]["coverage_complete"] is True


def test_first_nonzero_absolute_bar_is_one_actual_visit_even_for_zero_return(cold):
    value = work(receipt=receipt(start=41, end=42, entered=1, scored=1))
    observed = parse(cold, value).as_dict()["receipt"]
    assert observed["scored_bars"] == 1
    assert observed["last_entered_bar"] == observed["last_completed_bar"] == 41
    assert observed["pending_bar"] is None
    assert not {"returns", "marks", "samples", "selected_samples"} & set(observed)


@pytest.mark.parametrize("owner_status", ["ACTIVE", "COMPLETE", "FAILED"])
@pytest.mark.parametrize("entered,scored", [(0, 0), (1, 0), (1, 1), (4, 3), (4, 4)])
def test_actual_zero_and_nonzero_normal_prefixes(cold, owner_status, entered, scored):
    value = work(status=owner_status, calendar_status="PREFIX",
                 receipt=receipt(entered=entered, scored=scored, finalized=owner_status != "ACTIVE",
                                 coverage_complete=False))
    assert parse(cold, value).as_dict() == value
    if entered == 0:
        assert value["receipt"]["last_entered_bar"] is None
        assert value["receipt"]["last_completed_bar"] is None
        assert value["receipt"]["pending_bar"] is None


def test_early_stop_uses_actual_prefix_not_requested_tail_or_mark_sample_population(cold):
    value = work(calendar_status="PREFIX", receipt=receipt(start=17, end=1000, entered=3,
                 scored=3, coverage_complete=False))
    observed = parse(cold, value).as_dict()["receipt"]
    assert observed["entered_scoring_bars"] == observed["scored_bars"] == 3
    assert observed["last_completed_bar"] == 19
    assert observed["window_end_bar"] == 1000
    assert observed["coverage_complete"] is False
    value["calendar_status"] = "COMPLETE"
    value["receipt"]["coverage_complete"] = True
    with pytest.raises(ValueError):
        parse(cold, value)


def test_scored_count_is_not_inferred_from_entered_count_or_pending_bar(cold):
    value = work(status="FAILED", calendar_status="PREFIX",
                 receipt=receipt(start=37, end=42, entered=3, scored=2, coverage_complete=False))
    observed = parse(cold, value).as_dict()["receipt"]
    assert observed["entered_scoring_bars"] == 3 and observed["scored_bars"] == 2
    assert observed["last_entered_bar"] == observed["pending_bar"] == 39
    assert observed["last_completed_bar"] == 38
    value["receipt"]["scored_bars"] = None
    with pytest.raises(ValueError, match="non-null counts"):
        parse(cold, value)


def test_failed_full_counts_after_callback_or_finalizer_error_are_not_success(cold):
    value = work(status="FAILED", calendar_status="PREFIX",
                 receipt=receipt(coverage_complete=False))
    assert parse(cold, value).as_dict() == value
    value["calendar_status"] = "COMPLETE"
    value["receipt"]["coverage_complete"] = True
    with pytest.raises(ValueError, match="full successful actual coverage"):
        parse(cold, value)


def test_active_full_counts_are_unfinalized_prefix_until_successful_owner_terminal(cold):
    value = work(status="ACTIVE", calendar_status="PREFIX",
                 receipt=receipt(finalized=False, coverage_complete=False))
    assert parse(cold, value).as_dict() == value
    value["status"] = "COMPLETE"
    value["receipt"]["finalized"] = True
    with pytest.raises(ValueError, match="otherwise PREFIX"):
        parse(cold, value)
    value["calendar_status"] = "COMPLETE"
    value["receipt"]["coverage_complete"] = True
    assert parse(cold, value).as_dict() == value


@pytest.mark.parametrize("owner_status", ["ACTIVE", "FAILED"])
def test_not_bound_keeps_unit_without_manufacturing_a_receipt(cold, owner_status):
    value = work(status=owner_status, calendar_status="NOT_BOUND")
    assert parse(cold, value).as_dict() == value
    assert value["unit"] == UNIT and value["receipt"] is None


def test_not_bound_cannot_certify_successful_scalar_complete(cold):
    with pytest.raises(ValueError, match="successful scalar owner"):
        parse(cold, work(calendar_status="NOT_BOUND"))


@pytest.mark.parametrize("owner_status", ["ACTIVE", "COMPLETE", "FAILED"])
def test_scalar_disabled_is_distinct_from_a_real_zero_visit_receipt(cold, owner_status):
    disabled = parse(cold, work(status=owner_status, calendar_status=DISABLED)).as_dict()
    zero = parse(cold, work(status=owner_status, calendar_status="PREFIX",
                 receipt=receipt(entered=0, scored=0, finalized=owner_status != "ACTIVE",
                                 coverage_complete=False))).as_dict()
    assert disabled["unit"] is None and disabled["receipt"] is None
    assert zero["unit"] == UNIT and zero["receipt"]["scored_bars"] == 0
    assert zero["receipt"]["coverage_complete"] is False


@pytest.mark.parametrize("owner_status", ["ACTIVE", "COMPLETE", "FAILED"])
def test_callback_only_batch_owner_has_no_fake_calendar_counts(cold, owner_status):
    value = batch_work(status=owner_status)
    assert parse(cold, value, batch=True).as_dict() == value
    assert value["calendar_status"] == CALLBACK_ONLY
    assert value["unit"] is None and value["receipt"] is None
    assert all(child["unit"] == UNIT for child in value["candidate_work"])


@pytest.mark.parametrize("batch", [False, True])
def test_disabled_or_callback_only_owner_invalidation_does_not_create_counts(cold, batch):
    value = batch_work() if batch else work(calendar_status=DISABLED)
    value.update(calendar_status="INVALID", owner_invalid_reason="WORK_LOCK_POISONED")
    assert parse(cold, value, batch=batch).as_dict() == value
    assert value["unit"] is None and value["receipt"] is None
    value["receipt"] = receipt(entered=0, scored=0, coverage_complete=False)
    with pytest.raises(ValueError):
        parse(cold, value, batch=batch)


def test_batch_children_can_independently_be_complete_failed_disabled_and_not_bound(cold):
    roster = tuple(f"{index:064x}" for index in range(4))
    declared = cold.physical.ReactiveWorkBindingV1(roster, FB)
    value = batch_work(roster)
    value["candidate_work"][1].update(status="FAILED", calendar_status="PREFIX",
                                      receipt=receipt(coverage_complete=False))
    value["candidate_work"][2].update(calendar_status=DISABLED, unit=None, receipt=None)
    value["candidate_work"][3].update(status="FAILED", calendar_status="NOT_BOUND", receipt=None)
    assert cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(value, declared).as_dict() == value


@pytest.mark.parametrize("entered,scored,last_entered,last_completed,pending", [
    (None, None, None, None, None), (None, None, 11, 10, 11),
    (None, 3, 11, 9, 11), (3, None, 9, 8, 9), (0, None, None, None, None),
])
def test_invalid_overflow_preserves_null_unknown_counts_and_known_watermarks(
        cold, entered, scored, last_entered, last_completed, pending):
    value = work(calendar_status="INVALID", receipt=receipt(entered=entered, scored=scored,
                 last_entered_bar=last_entered, last_completed_bar=last_completed,
                 pending_bar=pending, coverage_complete=False, invalid_reason="COUNTER_OVERFLOW"))
    observed = parse(cold, value).as_dict()
    assert observed == value
    assert observed["receipt"]["entered_scoring_bars"] is entered
    assert observed["receipt"]["scored_bars"] is scored
    assert observed["receipt"]["coverage_complete"] is False


@pytest.mark.parametrize("owner_status", ["ACTIVE", "COMPLETE", "FAILED"])
@pytest.mark.parametrize("unit", [None, UNIT])
def test_explicit_owner_invalidation_can_preserve_missing_disabled_or_unbound_receipt(cold, owner_status, unit):
    value = work(status=owner_status, calendar_status="INVALID", unit=unit, receipt=None,
                 owner_invalid_reason="WORK_LOCK_POISONED")
    assert parse(cold, value).as_dict() == value


@pytest.mark.parametrize("owner_reason,receipt_reason", [
    ("WORK_LOCK_POISONED", None), (None, "COUNTER_OVERFLOW"), ("OWNER_INVALID", "BAD_SEQUENCE"),
])
def test_invalid_bound_receipt_requires_explicit_source_reason(cold, owner_reason, receipt_reason):
    value = work(calendar_status="INVALID", owner_invalid_reason=owner_reason,
                 receipt=receipt(coverage_complete=False, invalid_reason=receipt_reason))
    assert parse(cold, value).as_dict() == value


@pytest.mark.parametrize("bound", [False, True])
def test_invalid_cannot_be_inferred_merely_from_missing_or_inconsistent_data(cold, bound):
    value = work(calendar_status="INVALID")
    if not bound:
        value["receipt"] = None
    with pytest.raises(ValueError, match="explicit owner or receipt invalid reason"):
        parse(cold, value)


@pytest.mark.parametrize("field", ["owner_invalid_reason", "invalid_reason"])
@pytest.mark.parametrize("reason", ["A", "0", "_", "COUNTER_OVERFLOW", "X" * 128])
def test_canonical_ascii_invalid_reasons_are_retained_exactly(cold, field, reason):
    value = work(calendar_status="INVALID")
    target = value if field == "owner_invalid_reason" else value["receipt"]
    target[field] = reason
    assert parse(cold, value).as_dict() == value


@pytest.mark.parametrize("field", ["owner_invalid_reason", "invalid_reason"])
@pytest.mark.parametrize("reason", ["", "X" * 129, "lowercase", "nonascii\u00e9", "BAD\nREASON",
                                     " BAD", "BAD ", "BAD-REASON", "BAD.REASON", 1, False, [], {}])
def test_invalid_reasons_reject_noncanonical_unbounded_and_wrong_types(cold, field, reason):
    value = work(calendar_status="INVALID", owner_invalid_reason="KNOWN_INVALID")
    target = value if field == "owner_invalid_reason" else value["receipt"]
    target[field] = reason
    with pytest.raises(ValueError, match="canonical ASCII"):
        parse(cold, value)


@pytest.mark.parametrize("field", UINT_FIELDS)
@pytest.mark.parametrize("bad", [True, False, 1.0, 0.0, -1, 1 << 64, "1", [], {}])
def test_all_coordinates_and_counts_are_exact_uint64_without_coercion(cold, field, bad):
    value = work(calendar_status="INVALID", owner_invalid_reason="KNOWN_INVALID")
    value["receipt"][field] = bad
    with pytest.raises(ValueError, match="exact uint64"):
        parse(cold, value)


@pytest.mark.parametrize("field", ["window_start_bar", "window_end_bar"])
def test_window_bounds_are_never_nullable_even_for_invalid_receipts(cold, field):
    value = work(calendar_status="INVALID", owner_invalid_reason="KNOWN_INVALID")
    value["receipt"][field] = None
    with pytest.raises(ValueError, match="exact uint64"):
        parse(cold, value)


@pytest.mark.parametrize("field", ["entered_scoring_bars", "scored_bars"])
def test_noninvalid_counter_null_is_unknown_not_zero_or_requested_width(cold, field):
    value = work(calendar_status="PREFIX")
    value["receipt"][field] = None
    with pytest.raises(ValueError, match="non-null counts"):
        parse(cold, value)


def test_exact_uint64_maximum_counts_and_large_absolute_coordinates_are_lossless(cold):
    value = work(receipt=receipt(start=0, end=UINT64_MAX, entered=UINT64_MAX, scored=UINT64_MAX))
    assert parse(cold, value).as_dict() == value
    assert str(UINT64_MAX) in parse(cold, value).canonical_json
    value = work(receipt=receipt(start=UINT64_MAX - 1, end=UINT64_MAX, entered=1, scored=1))
    assert parse(cold, value).as_dict() == value


@pytest.mark.parametrize("start,end", [(7, 7), (8, 7), (0, 0), (UINT64_MAX, UINT64_MAX)])
def test_bound_window_is_nonempty_and_ordered(cold, start, end):
    value = work(calendar_status="INVALID", owner_invalid_reason="KNOWN_INVALID")
    value["receipt"].update(window_start_bar=start, window_end_bar=end)
    with pytest.raises(ValueError, match="nonempty"):
        parse(cold, value)


@pytest.mark.parametrize("calendar_status", ["PREFIX", "INVALID"])
@pytest.mark.parametrize("field,bad", [
    ("entered_scoring_bars", 6), ("scored_bars", 6),
    ("last_entered_bar", 6), ("last_completed_bar", 12), ("pending_bar", 12),
    ("last_entered_bar", 7), ("last_completed_bar", 7),
    ("last_entered_bar", None), ("last_completed_bar", None),
])
def test_known_counts_and_watermarks_obey_range_and_prefix_even_when_invalid(cold, calendar_status, field, bad):
    value = work(calendar_status=calendar_status,
                 owner_invalid_reason="KNOWN_INVALID" if calendar_status == "INVALID" else None,
                 receipt=receipt(entered=3, scored=3, coverage_complete=False))
    value["receipt"][field] = bad
    with pytest.raises(ValueError):
        parse(cold, value)


@pytest.mark.parametrize("field", ["last_entered_bar", "last_completed_bar", "pending_bar"])
def test_zero_count_has_null_watermark_and_no_pending_bar(cold, field):
    value = work(calendar_status="PREFIX", receipt=receipt(entered=0, scored=0, coverage_complete=False))
    value["receipt"][field] = 7
    with pytest.raises(ValueError):
        parse(cold, value)


@pytest.mark.parametrize("entered,scored,pending", [(1, 2, None), (3, 1, 9), (3, 3, 9),
                                                   (3, 2, None), (3, 2, 8)])
def test_normal_prefix_allows_only_one_unmatched_entered_bar(cold, entered, scored, pending):
    value = work(calendar_status="PREFIX", receipt=receipt(entered=entered, scored=scored,
                 pending_bar=pending, coverage_complete=False))
    with pytest.raises(ValueError):
        parse(cold, value)


@pytest.mark.parametrize("owner_status", ["ACTIVE", "COMPLETE", "FAILED"])
@pytest.mark.parametrize("calendar_status", ["PREFIX", "INVALID"])
def test_bound_finalization_always_matches_owner_lifecycle(cold, owner_status, calendar_status):
    value = work(status=owner_status, calendar_status=calendar_status,
                 owner_invalid_reason="KNOWN_INVALID" if calendar_status == "INVALID" else None)
    value["receipt"]["finalized"] = owner_status == "ACTIVE"
    with pytest.raises(ValueError, match="owner lifecycle"):
        parse(cold, value)


@pytest.mark.parametrize("field", ["finalized", "coverage_complete"])
@pytest.mark.parametrize("bad", [0, 1, 0.0, 1.0, None, "true", [], {}])
def test_lifecycle_and_coverage_flags_are_exact_booleans(cold, field, bad):
    value = work()
    value["receipt"][field] = bad
    with pytest.raises(ValueError, match="exact scoring calendar boolean"):
        parse(cold, value)


@pytest.mark.parametrize("change", [
    lambda p: p.update(status="ACTIVE"), lambda p: p.update(status="FAILED"),
    lambda p: p.update(owner_invalid_reason="OWNER_INVALID"),
    lambda p: p["receipt"].update(finalized=False),
    lambda p: p["receipt"].update(coverage_complete=False),
    lambda p: p["receipt"].update(invalid_reason="RECEIPT_INVALID"),
    lambda p: p["receipt"].update(entered_scoring_bars=4, scored_bars=4,
                                  last_entered_bar=10, last_completed_bar=10),
    lambda p: p["receipt"].update(scored_bars=4, last_completed_bar=10, pending_bar=11),
    lambda p: p.update(calendar_status="PREFIX"),
])
def test_complete_requires_exact_success_finalization_full_counts_and_no_invalid_or_pending(cold, change):
    value = work()
    change(value)
    with pytest.raises(ValueError):
        parse(cold, value)


@pytest.mark.parametrize("calendar_status", ["PREFIX", "INVALID"])
def test_noncomplete_calendar_never_claims_complete_coverage(cold, calendar_status):
    value = work(calendar_status=calendar_status,
                 owner_invalid_reason="KNOWN_INVALID" if calendar_status == "INVALID" else None)
    value["receipt"]["coverage_complete"] = True
    with pytest.raises(ValueError, match="coverage"):
        parse(cold, value)


@pytest.mark.parametrize("field", OWNER_FIELDS)
def test_every_owner_field_is_required_without_defaults(cold, field):
    value = work()
    value.pop(field)
    with pytest.raises(ValueError, match="exact scoring calendar owner fields"):
        parse(cold, value)


@pytest.mark.parametrize("field", RECEIPT_FIELDS)
def test_every_receipt_field_is_required_without_defaults(cold, field):
    value = work()
    value["receipt"].pop(field)
    with pytest.raises(ValueError, match="exact scoring calendar receipt fields"):
        parse(cold, value)


@pytest.mark.parametrize("change", [
    lambda p: p.update(extra=1), lambda p: p.update(schema="future"),
    lambda p: p.update(schema="quantbt.reactive.reducer_work.v1"),
    lambda p: p.update(request_fingerprint=F2), lambda p: p.update(request_fingerprint=F1.upper()),
    lambda p: p.update(role="BATCH_PARTICIPANT"), lambda p: p.update(role=[]),
    lambda p: p.update(status="CANCELLED"), lambda p: p.update(status=[]),
    lambda p: p.update(calendar_status="FINALIZED"), lambda p: p.update(calendar_status=[]),
    lambda p: p.update(candidate_index=0), lambda p: p.update(candidate_index=False),
    lambda p: p.update(shared_callback_owner=FB), lambda p: p.update(shared_callback_owner=[]),
    lambda p: p.update(unit="reactive_online_reducer_observations_v1"),
    lambda p: p.update(unit=""), lambda p: p.update(unit=[]), lambda p: p.update(unit=None),
    lambda p: p.update(receipt=None), lambda p: p.update(receipt=[]),
    lambda p: p.update(six_counter_complete=0), lambda p: p.update(six_counter_complete=True),
    lambda p: p.update(six_counter_complete=None), lambda p: p.update(caller_lineage_qualified=True),
    lambda p: p.update(scored_bars=5), lambda p: p.update(candidate_work=[]),
    lambda p: p["receipt"].update(extra=1), lambda p: p["receipt"].update(bar_samples=5),
    lambda p: p["receipt"].update(entered_marks=5), lambda p: p["receipt"].update(selected_samples=5),
])
def test_exact_schema_unit_identity_role_and_branch_corruption_is_rejected(cold, change):
    value = work()
    change(value)
    with pytest.raises(ValueError):
        parse(cold, value)


@pytest.mark.parametrize("calendar_status", [DISABLED, "NOT_BOUND", CALLBACK_ONLY])
def test_unavailable_or_callback_only_leaf_cannot_hide_bound_counts(cold, calendar_status):
    value = work(status="FAILED", calendar_status=calendar_status, receipt=receipt(coverage_complete=False))
    with pytest.raises(ValueError):
        parse(cold, value)


@pytest.mark.parametrize("calendar_status,unit", [(DISABLED, UNIT), ("NOT_BOUND", None),
                                                 ("PREFIX", None), ("COMPLETE", None)])
def test_applicability_requires_exact_unit_pairing(cold, calendar_status, unit):
    value = work(status="FAILED" if calendar_status == "NOT_BOUND" else "COMPLETE",
                 calendar_status=calendar_status, unit=unit)
    with pytest.raises(ValueError):
        parse(cold, value)


@pytest.mark.parametrize("field,bad", [("candidate_index", True), ("candidate_index", False),
                                      ("candidate_index", -1), ("candidate_index", 1),
                                      ("candidate_index", 64), ("candidate_index", 1 << 64),
                                      ("candidate_index", 0.0), ("candidate_index", None),
                                      ("candidate_index", "0"), ("shared_callback_owner", F1),
                                      ("shared_callback_owner", None)])
def test_candidate_position_and_shared_owner_are_exact_declared_bindings(cold, field, bad):
    value = batch_work()
    value["candidate_work"][0][field] = bad
    with pytest.raises(ValueError):
        parse(cold, value, batch=True)


@pytest.mark.parametrize("change", [
    lambda p: p["candidate_work"].reverse(), lambda p: p["candidate_work"].pop(),
    lambda p: p["candidate_work"].append(deepcopy(p["candidate_work"][0])),
    lambda p: p.update(candidate_work=tuple(p["candidate_work"])),
    lambda p: p.update(candidate_work={}), lambda p: p.pop("candidate_work"),
    lambda p: p["candidate_work"][0].update(candidate_work=[]),
    lambda p: p["candidate_work"][0].update(request_fingerprint=F2),
    lambda p: p["candidate_work"][0].update(role="SINGLE_RUN"),
    lambda p: p["candidate_work"][0].update(role="SHARED_BATCH_CALLBACK_OWNER"),
    lambda p: p["candidate_work"][0].update(schema="future"),
    lambda p: p.update(request_fingerprint=F1), lambda p: p.update(candidate_index=0),
    lambda p: p.update(shared_callback_owner=FB), lambda p: p.update(unit=UNIT),
    lambda p: p.update(receipt=receipt()), lambda p: p.update(calendar_status="COMPLETE"),
    lambda p: p.update(calendar_status=DISABLED), lambda p: p.update(calendar_status="NOT_BOUND"),
    lambda p: p.update(calendar_status="PREFIX"), lambda p: p.update(calendar_status="INVALID"),
    lambda p: p.update(owner_invalid_reason="WORK_LOCK_POISONED"),
])
def test_batch_root_and_ordered_participant_roster_cannot_alias_or_mix_branches(cold, change):
    value = batch_work()
    change(value)
    with pytest.raises(ValueError):
        parse(cold, value, batch=True)


def test_maximum_64_participants_is_bounded_independent_and_detached(cold):
    roster = tuple(f"{index:064x}" for index in range(64))
    declared = cold.physical.ReactiveWorkBindingV1(roster, FB)
    value = batch_work(roster)
    snapshot = cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(value, declared)
    assert len(snapshot.canonical_json.encode("ascii")) <= 128 * 1024
    result = snapshot.as_dict()
    result["candidate_work"][0]["receipt"]["scored_bars"] = 999
    assert result["candidate_work"][1]["receipt"]["scored_bars"] == 5
    assert snapshot.as_dict() == value
    with pytest.raises(ValueError):
        cold.physical.ReactiveWorkBindingV1((*roster, F1), FB)
    value["candidate_work"].append(deepcopy(value["candidate_work"][0]))
    with pytest.raises(ValueError):
        cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(value, declared)


def test_single_candidate_batch_is_not_a_single_run_binding(cold):
    declared = cold.physical.ReactiveWorkBindingV1((F1,), FB)
    value = batch_work((F1,))
    assert cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(value, declared).as_dict() == value
    with pytest.raises(ValueError):
        parse(cold, value)
    with pytest.raises(ValueError):
        cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(work(), declared)


def test_aliased_input_receipts_are_independent_detached_output_receipts(cold):
    value = batch_work()
    shared = value["candidate_work"][0]["receipt"]
    value["candidate_work"][1]["receipt"] = shared
    snapshot = parse(cold, value, batch=True)
    detached = snapshot.as_dict()
    detached["candidate_work"][0]["receipt"]["entered_scoring_bars"] = 999
    assert detached["candidate_work"][1]["receipt"]["entered_scoring_bars"] == 5
    assert shared["entered_scoring_bars"] == 5
    assert snapshot.as_dict() == value


def test_raw_container_scalar_and_key_subclasses_cannot_be_normalized(cold):
    class Text(str):
        pass

    class Mapping(dict):
        pass

    class Number(int):
        pass

    class Sequence(list):
        pass

    for payload in (Mapping(work()), work(receipt=Mapping(receipt())),
                    work(schema=Text(SCHEMA)), work(unit=Text(UNIT)),
                    work(request_fingerprint=Text(F1)), work(status=Text("COMPLETE")),
                    work(role=Text("SINGLE_RUN")), work(calendar_status=Text("COMPLETE")),
                    work(receipt=receipt(entered_scoring_bars=Number(5))),
                    work(receipt=receipt(window_start_bar=Number(7))),
                    work(receipt=receipt(last_completed_bar=Number(11))),
                    work(calendar_status="INVALID", owner_invalid_reason=Text("KNOWN_INVALID")),
                    work(calendar_status="INVALID", receipt=receipt(coverage_complete=False,
                         invalid_reason=Text("KNOWN_INVALID")))):
        with pytest.raises(ValueError):
            parse(cold, payload)
    for nested in (False, True):
        payload = work()
        target = payload["receipt"] if nested else payload
        name = "scored_bars" if nested else "schema"
        target[Text(name)] = target.pop(name)
        with pytest.raises(ValueError):
            parse(cold, payload)
    payload = batch_work()
    payload["candidate_work"] = Sequence(payload["candidate_work"])
    with pytest.raises(ValueError):
        parse(cold, payload, batch=True)
    payload = batch_work()
    payload["candidate_work"][0]["candidate_index"] = Number(0)
    with pytest.raises(ValueError):
        parse(cold, payload, batch=True)
    payload["candidate_work"][0]["candidate_index"] = 0
    payload["candidate_work"][0]["shared_callback_owner"] = Text(FB)
    with pytest.raises(ValueError):
        parse(cold, payload, batch=True)


@pytest.mark.parametrize("kind", ["payload", "tuple", "none", "subclass"])
def test_snapshot_requires_exact_existing_binding_type(cold, kind):
    class DerivedBinding(cold.physical.ReactiveWorkBindingV1):
        pass

    declared = {"payload": binding(cold).to_payload(), "tuple": (F1,), "none": None,
                "subclass": DerivedBinding((F1,))}[kind]
    with pytest.raises(ValueError, match="typed reactive work binding"):
        cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(work(), declared)


@pytest.mark.parametrize("fingerprints,batch", [((F1, F1), FB), ((F1, F2), F1),
                                               ((F1, F2), None), ((), None),
                                               ((F1.upper(),), None), (("a" * 63,), None)])
def test_existing_binding_rejects_duplicate_foreign_and_malformed_identity_rosters(cold, fingerprints, batch):
    with pytest.raises(ValueError):
        cold.physical.ReactiveWorkBindingV1(fingerprints, batch)


def test_direct_constructor_requires_canonical_lossless_json(cold):
    canonical = parse(cold, work()).canonical_json
    duplicate = canonical[:-1] + ',"schema":' + json.dumps(SCHEMA) + "}"
    for encoded in (json.dumps(work()), canonical + "\n", " " + canonical, duplicate,
                    canonical.replace('"schema"', '"\\u0073chema"')):
        with pytest.raises(ValueError, match="canonical lossless"):
            cold.calendar.ReactiveScoringCalendarSnapshotV1(binding(cold), encoded)


@pytest.mark.parametrize("encoded", ["", "{", "[]", "null", "true", "1", '"text"',
                                     "[" * 2048 + "]" * 2048])
def test_direct_constructor_invalid_json_root_and_depth_raise_value_error(cold, encoded):
    with pytest.raises(ValueError):
        cold.calendar.ReactiveScoringCalendarSnapshotV1(binding(cold), encoded)


@pytest.mark.parametrize("number", ["5.0", "NaN", "Infinity", "-Infinity"])
def test_direct_constructor_never_accepts_lossy_or_nonfinite_numeric_json(cold, number):
    canonical = parse(cold, work()).canonical_json.replace('"scored_bars":5', '"scored_bars":' + number)
    with pytest.raises(ValueError, match="exact uint64"):
        cold.calendar.ReactiveScoringCalendarSnapshotV1(binding(cold), canonical)


def test_constructor_canonical_string_is_exact_ascii_not_a_subclass_or_container(cold):
    class Text(str):
        pass

    canonical = parse(cold, work()).canonical_json
    for encoded in (Text(canonical), canonical.encode("ascii"), {}, None, canonical + "\u00e9"):
        with pytest.raises(ValueError, match="bounded canonical"):
            cold.calendar.ReactiveScoringCalendarSnapshotV1(binding(cold), encoded)


def test_128_kib_root_bound_is_inclusive_for_parse_and_direct_constructor(cold, monkeypatch):
    assert cold.calendar.MAX_SNAPSHOT_BYTES == 128 * 1024
    canonical = parse(cold, work()).canonical_json
    declared = binding(cold)
    with pytest.raises(ValueError, match="bounded canonical"):
        cold.calendar.ReactiveScoringCalendarSnapshotV1(declared, " " * (128 * 1024 + 1))
    monkeypatch.setattr(cold.calendar, "MAX_SNAPSHOT_BYTES", len(canonical.encode("ascii")))
    assert cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(work(), declared)
    assert cold.calendar.ReactiveScoringCalendarSnapshotV1(declared, canonical)
    monkeypatch.setattr(cold.calendar, "MAX_SNAPSHOT_BYTES", len(canonical) - 1)
    with pytest.raises(ValueError, match="128 KiB root bound"):
        cold.calendar.ReactiveScoringCalendarSnapshotV1.parse(work(), declared)
    with pytest.raises(ValueError, match="bounded canonical"):
        cold.calendar.ReactiveScoringCalendarSnapshotV1(declared, canonical)


def test_join_direct_score_sources_are_independently_validated_and_unmodified(cold):
    calendar, physical = work(), physical_work()
    original = deepcopy((calendar, physical))
    assert join(cold, calendar, physical, returned=True) is None
    assert (calendar, physical) == original
    assert calendar["six_counter_complete"] is physical["six_counter_complete"] is False
    assert "caller_lineage_qualified" not in calendar


def test_join_failed_actual_prefix_preserves_pending_and_independent_counts(cold):
    calendar = work(status="FAILED", calendar_status="PREFIX", receipt=receipt(
        start=37, end=42, entered=3, scored=2, coverage_complete=False))
    physical = physical_work(status="FAILED", entered=3, completed=2, last_entered=39, last_completed=38,
                             metric_observation_failed=True)
    original = deepcopy((calendar, physical))
    assert join(cold, calendar, physical) is None
    assert (calendar, physical) == original
    assert calendar["receipt"]["pending_bar"] == 39


def test_join_failed_full_counts_remain_prefix_without_success_claim(cold):
    calendar = work(status="FAILED", calendar_status="PREFIX", receipt=receipt(coverage_complete=False))
    physical = physical_work(status="FAILED")
    assert join(cold, calendar, physical) is None
    assert calendar["calendar_status"] == "PREFIX"
    assert calendar["receipt"]["coverage_complete"] is False


def test_join_returned_complete_batch_can_include_independently_failed_candidate(cold):
    calendar, physical = batch_work(), physical_batch_work()
    calendar["candidate_work"][1].update(status="FAILED", calendar_status="PREFIX",
                                        receipt=receipt(coverage_complete=False))
    physical["candidate_work"][1]["status"] = "FAILED"
    original = deepcopy((calendar, physical))
    assert join(cold, calendar, physical, batch=True, returned=True) is None
    assert (calendar, physical) == original


@pytest.mark.parametrize("batch", [False, True])
def test_join_terminated_rows_cannot_remain_active(cold, batch):
    calendar = (batch_work(status="ACTIVE") if batch else
                work(status="ACTIVE", calendar_status="PREFIX"))
    physical = physical_batch_work(status="ACTIVE") if batch else physical_work(status="ACTIVE")
    with pytest.raises(ValueError, match="cannot remain ACTIVE"):
        join(cold, calendar, physical, batch=batch)


def test_join_returned_complete_root_rejects_active_candidate(cold):
    calendar, physical = batch_work(), physical_batch_work()
    calendar["candidate_work"][0].update(status="ACTIVE", calendar_status="PREFIX",
                                        receipt=receipt(finalized=False, coverage_complete=False))
    physical["candidate_work"][0]["status"] = "ACTIVE"
    with pytest.raises(ValueError, match="cannot remain ACTIVE"):
        join(cold, calendar, physical, batch=True, returned=True)


@pytest.mark.parametrize("batch", [False, True])
def test_join_returned_root_requires_complete_execution_owner(cold, batch):
    calendar = (batch_work(status="FAILED") if batch else
                work(status="FAILED", calendar_status="PREFIX"))
    physical = physical_batch_work(status="FAILED") if batch else physical_work(status="FAILED")
    with pytest.raises(ValueError, match="returned root owner must be COMPLETE"):
        join(cold, calendar, physical, batch=batch, returned=True)


@pytest.mark.parametrize("calendar_status,physical_status", [("COMPLETE", "FAILED"), ("FAILED", "COMPLETE")])
def test_join_execution_statuses_must_match_even_for_terminal_prefixes(cold, calendar_status, physical_status):
    calendar = work(status=calendar_status,
                    calendar_status="COMPLETE" if calendar_status == "COMPLETE" else "PREFIX")
    physical = physical_work(status=physical_status)
    with pytest.raises(ValueError, match="owner binding mismatch: status"):
        join(cold, calendar, physical)


def test_join_foreign_single_owner_fails_after_both_snapshots_independently_validate(cold):
    calendar, physical = work(), physical_work(F2)
    parse(cold, calendar)
    cold.physical.ReactiveWorkSnapshotV1.parse(physical, cold.physical.ReactiveWorkBindingV1((F2,)))
    with pytest.raises(ValueError, match="owner binding mismatch: request_fingerprint"):
        cold.calendar.validate_calendar_physical_join(calendar, physical)


def test_join_foreign_batch_root_fails_after_both_snapshots_independently_validate(cold):
    other_batch = "d" * 64
    calendar, physical = batch_work(), physical_batch_work(batch=other_batch)
    parse(cold, calendar, batch=True)
    cold.physical.ReactiveWorkSnapshotV1.parse(
        physical, cold.physical.ReactiveWorkBindingV1((F1, F2), other_batch))
    with pytest.raises(ValueError, match="owner binding mismatch: request_fingerprint"):
        cold.calendar.validate_calendar_physical_join(calendar, physical)


def test_join_ordered_candidate_identities_must_match_independent_rosters(cold):
    calendar, physical = batch_work(), physical_batch_work((F2, F1))
    parse(cold, calendar, batch=True)
    cold.physical.ReactiveWorkSnapshotV1.parse(physical, cold.physical.ReactiveWorkBindingV1((F2, F1), FB))
    with pytest.raises(ValueError, match="owner binding mismatch: request_fingerprint"):
        cold.calendar.validate_calendar_physical_join(calendar, physical)


def test_join_rejects_different_independently_valid_candidate_roster_lengths(cold):
    calendar, physical = batch_work(), physical_batch_work((F1,))
    parse(cold, calendar, batch=True)
    cold.physical.ReactiveWorkSnapshotV1.parse(physical, cold.physical.ReactiveWorkBindingV1((F1,), FB))
    with pytest.raises(ValueError, match="participant roster mismatch"):
        cold.calendar.validate_calendar_physical_join(calendar, physical)


@pytest.mark.parametrize("field,bad", [("metric_observations_entered", 6),
                                      ("metric_observations_completed", 4),
                                      ("last_metric_entered_bar", 10),
                                      ("last_metric_completed_bar", 10)])
def test_join_cross_checks_each_known_source_counter_and_absolute_watermark(cold, field, bad):
    calendar, physical = work(), physical_work()
    physical[field] = bad
    with pytest.raises(ValueError, match="source observation mismatch"):
        join(cold, calendar, physical)


@pytest.mark.parametrize("which", ["entered", "completed", "both"])
def test_join_unknown_physical_counts_and_watermarks_are_not_coerced_or_filled(cold, which):
    calendar, physical = work(), physical_work()
    if which in {"entered", "both"}:
        physical.update(metric_observations_entered=None, last_metric_entered_bar=None)
    if which in {"completed", "both"}:
        physical.update(metric_observations_completed=None, last_metric_completed_bar=None)
    original = deepcopy((calendar, physical))
    assert join(cold, calendar, physical) is None
    assert (calendar, physical) == original
    assert calendar["receipt"]["scored_bars"] == 5


def test_join_known_watermark_is_still_checked_when_its_physical_counter_is_unknown(cold):
    calendar = work()
    physical = physical_work(entered=None, last_entered=10)
    with pytest.raises(ValueError, match="source observation mismatch: last_entered_bar"):
        join(cold, calendar, physical)


@pytest.mark.parametrize("entered,completed", [(0, 0), (None, None), (0, None), (None, 0)])
def test_join_not_bound_failed_preflight_allows_only_actual_zero_or_unknown_observations(cold, entered, completed):
    calendar = work(status="FAILED", calendar_status="NOT_BOUND")
    physical = physical_work(status="FAILED", entered=entered, completed=completed,
                             last_entered=None, last_completed=None)
    original = deepcopy((calendar, physical))
    assert join(cold, calendar, physical) is None
    assert (calendar, physical) == original
    assert calendar["receipt"] is None


@pytest.mark.parametrize("entered,completed", [(1, 0), (1, 1), (None, 1), (1, None)])
def test_join_not_bound_cannot_hide_positive_source_observations(cold, entered, completed):
    calendar = work(status="FAILED", calendar_status="NOT_BOUND")
    physical = physical_work(status="FAILED", entered=entered, completed=completed,
                             last_entered=7 if entered else None,
                             last_completed=7 if completed else None)
    with pytest.raises(ValueError, match="unbound calendar has actual physical metric observations"):
        join(cold, calendar, physical)


@pytest.mark.parametrize("batch", [False, True])
def test_join_disabled_and_shared_owners_have_null_calendar_unit_and_receipt(cold, batch):
    calendar = batch_work() if batch else work(calendar_status=DISABLED)
    physical = physical_batch_work() if batch else physical_work(metrics=False)
    assert join(cold, calendar, physical, batch=batch, returned=True) is None
    assert calendar["unit"] is None and calendar["receipt"] is None


def test_join_disabled_physical_owner_cannot_acquire_applicable_calendar(cold):
    with pytest.raises(ValueError, match="disabled/shared physical owner"):
        join(cold, work(), physical_work(metrics=False))


def test_join_applicable_physical_owner_cannot_be_labeled_scalar_disabled(cold):
    with pytest.raises(ValueError, match="applicable physical owner requires the calendar unit"):
        join(cold, work(calendar_status=DISABLED), physical_work())


@pytest.mark.parametrize("invalid_source", ["calendar", "physical", "both"])
@pytest.mark.parametrize("returned", [False, True])
def test_join_explicitly_invalid_prefixes_retain_disagreements_without_repair(cold, invalid_source, returned):
    calendar, physical = work(), physical_work(entered=6, completed=4, last_entered=13, last_completed=10)
    if invalid_source in {"calendar", "both"}:
        calendar.update(calendar_status="INVALID", owner_invalid_reason="CALENDAR_OWNER_INVALID")
        calendar["receipt"]["coverage_complete"] = False
    if invalid_source in {"physical", "both"}:
        physical["invalid_reason"] = "PHYSICAL_OWNER_INVALID"
    original = deepcopy((calendar, physical))
    assert join(cold, calendar, physical, returned=returned) is None
    assert (calendar, physical) == original
    assert calendar["calendar_status"] == "INVALID" or physical["invalid_reason"] == "PHYSICAL_OWNER_INVALID"


def test_join_invalid_calendar_null_counters_stay_null_despite_known_physical_counts(cold):
    calendar = work(calendar_status="INVALID", receipt=receipt(entered=None, scored=None,
                    coverage_complete=False, invalid_reason="COUNTER_OVERFLOW"))
    physical = physical_work()
    original = deepcopy((calendar, physical))
    assert join(cold, calendar, physical) is None
    assert (calendar, physical) == original
    assert calendar["receipt"]["entered_scoring_bars"] is None
    assert calendar["receipt"]["scored_bars"] is None


def test_join_invalidity_does_not_hide_foreign_owner_identity(cold):
    calendar = work(calendar_status="INVALID", owner_invalid_reason="KNOWN_INVALID")
    physical = physical_work(F2, invalid_reason="KNOWN_INVALID")
    parse(cold, calendar)
    cold.physical.ReactiveWorkSnapshotV1.parse(physical, cold.physical.ReactiveWorkBindingV1((F2,)))
    with pytest.raises(ValueError, match="owner binding mismatch"):
        cold.calendar.validate_calendar_physical_join(calendar, physical)


@pytest.mark.parametrize("physical_enabled", [False, True])
def test_join_invalidity_does_not_hide_unit_applicability_disagreement(cold, physical_enabled):
    calendar = work(calendar_status="INVALID", unit=None if physical_enabled else UNIT,
                    receipt=None, owner_invalid_reason="KNOWN_INVALID")
    physical = physical_work(metrics=physical_enabled, invalid_reason="KNOWN_INVALID")
    with pytest.raises(ValueError, match="physical owner"):
        join(cold, calendar, physical)


@pytest.mark.parametrize("returned", [None, 0, 1, 0.0, 1.0, "true", [], {}])
def test_join_returned_flag_is_an_exact_boolean(cold, returned):
    with pytest.raises(ValueError, match="exact returned-execution boolean"):
        join(cold, work(), physical_work(), returned=returned)
