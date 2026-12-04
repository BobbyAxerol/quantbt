"""Cold scalar goldens from execution_work_capture{,_tests}.rs; no native calls."""

from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict, fields, replace
from enum import IntEnum
import json
import pickle

import pytest

from quantbt.optimization.legacy_native_work import (
    ExpectedWorkRow,
    NativeWorkBatch,
    NativeWorkRow,
    ROUTE_UNITS,
)


@pytest.mark.parametrize("route", ["GENERIC_EXECUTION", "INTRABAR"])
def test_extended_native_owner_uses_its_own_metric_unit(route):
    payload, _ = native_work_fixture()
    expected = (ExpectedWorkRow(0, "31" * 32, route, 17, 4, 9, 2, 3),)
    payload["rows"][0].update(route=route, scoring_unit=ROUTE_UNITS[route])
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.rows[0].scoring_unit == ROUTE_UNITS[route]
    assert batch.rows[0].scored_bars == 2
    for wrong in set(ROUTE_UNITS.values()) - {ROUTE_UNITS[route]}:
        mutated = deepcopy(payload)
        mutated["rows"][0]["scoring_unit"] = wrong
        with pytest.raises(ValueError, match="unit disagrees"):
            NativeWorkBatch.parse(mutated, expected)


U64_MAX = (1 << 64) - 1
U32_MAX = (1 << 32) - 1
SCHEMA = "quantbt.execution.actual_work_capture.v1"
PROBE_SCHEMA = "quantbt.execution.actual_work.v1"
SCORING_UNIT = "target_metric_calendar_steps_including_opening_v1"
COUNTERS = (
    "account_starts", "entered_scoring_bars", "scored_bars",
    "opening_baseline_observations", "commands", "fills",
)
BARS = ("last_entered_bar", "last_completed_bar")
PROBE_FIELDS = (
    "native_status", "native_capture_complete", "progress_valid", "scoring_unit",
)
IDENTITY_FIELDS = (
    "input_ordinal", "request_fingerprint", "route", "runtime_id",
    "runtime_generation", "candidate_id", "fold_id", "scenario_id",
)
ROW_FIELDS = (
    "input_ordinal", "output_ordinal", "request_fingerprint", "route", "runtime_id",
    "runtime_generation", "candidate_id", "fold_id", "scenario_id", "received",
    "outcome", "native_status", "native_capture_complete", "progress_valid",
    "scoring_unit", "capture_status", "capture_complete", "unavailable_reason",
) + COUNTERS + BARS
BATCH_FIELDS = (
    "schema", "probe_schema", "call_id", "call_status", "capture_status",
    "capture_complete", "invalid_reason", "expected_rows", "received_rows", "rows",
)


def native_work_fixture(count=1, *, call_status="COMPLETE", route="DIRECT_TARGET",
                        prepared=True):
    """Rust identity()/complete_probe() golden; available to disjoint cold tests."""
    expected = tuple(ExpectedWorkRow(
        i, "31" * 32, route, 17 if prepared else None, 4 if prepared else None,
        9 if prepared else None, 2 if prepared else None, 3 if prepared else None,
    ) for i in range(count))
    rows = []
    for identity in expected:
        rows.append({
            **asdict(identity),
            "output_ordinal": identity.input_ordinal if call_status == "COMPLETE" else None,
            "received": True,
            "outcome": "NATIVE_SUCCESS",
            "native_status": "COMPLETE",
            "native_capture_complete": True,
            "progress_valid": True,
            "scoring_unit": SCORING_UNIT,
            "capture_status": "COMPLETE",
            "capture_complete": True,
            "unavailable_reason": None,
            "account_starts": 1,
            "entered_scoring_bars": 2,
            "scored_bars": 2,
            "opening_baseline_observations": 1,
            "commands": 5,
            "fills": 3,
            "last_entered_bar": 1,
            "last_completed_bar": 1,
        })
    return {
        "schema": SCHEMA,
        "probe_schema": PROBE_SCHEMA,
        "call_id": 71,
        "call_status": call_status,
        "capture_status": "COMPLETE",
        "capture_complete": True,
        "invalid_reason": None,
        "expected_rows": count,
        "received_rows": count,
        "rows": rows,
    }, expected


def _unreceived(row):
    row.update({name: None for name in ("output_ordinal", "outcome") + PROBE_FIELDS + COUNTERS + BARS})
    row.update(received=False, capture_status="UNRECEIVED", capture_complete=False,
               unavailable_reason="NOT_RECEIVED")


def _queued(row):
    row.update({name: None for name in PROBE_FIELDS + BARS})
    row.update({name: 0 for name in COUNTERS})
    row.update(outcome="QUEUED_CANCELED", capture_status="COMPLETE",
               capture_complete=True, unavailable_reason=None)


def _unknown(row, *, outcome="UNAVAILABLE_OWNER", reason="UNQUALIFIED_OWNER"):
    row.update({name: None for name in PROBE_FIELDS + COUNTERS + BARS})
    row.update(outcome=outcome, capture_status="UNAVAILABLE", capture_complete=False,
               unavailable_reason=reason)


def _incomplete(payload):
    payload.update(capture_status="INCOMPLETE", capture_complete=False)


def _invalid(payload, reason, *, row=0):
    payload.update(capture_status="INVALID", capture_complete=False, invalid_reason=reason)
    if row is not None:
        payload["rows"][row].update(capture_status="INVALID", capture_complete=False,
                                    unavailable_reason=reason)


def _zero_probe(row, *, started=False, native_status="FAILED", native_complete=True):
    row.update({name: 0 for name in COUNTERS})
    row.update({name: None for name in BARS})
    row.update(account_starts=int(started), native_status=native_status,
               native_capture_complete=native_complete, outcome="NATIVE_ERROR")


def test_exact_rust_fields_and_frozen_expected_api():
    assert tuple(field.name for field in fields(ExpectedWorkRow)) == IDENTITY_FIELDS
    assert tuple(field.name for field in fields(NativeWorkRow)) == ROW_FIELDS
    assert tuple(field.name for field in fields(NativeWorkBatch)) == BATCH_FIELDS
    identity = ExpectedWorkRow(0, "ab" * 32, "DIRECT_TARGET")
    assert all(getattr(identity, name) is None for name in IDENTITY_FIELDS[3:])


@pytest.mark.parametrize("route", ["DIRECT_TARGET", "SHARED_PORTFOLIO_TARGET"])
@pytest.mark.parametrize("prepared", [False, True])
def test_rust_complete_probe_golden_roundtrip(route, prepared):
    payload, expected = native_work_fixture(route=route, prepared=prepared)
    original = deepcopy(payload)
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.metadata() == original == payload
    assert json.loads(json.dumps(batch.metadata(), allow_nan=False)) == original
    assert batch.rows[0].metadata() == original["rows"][0]
    assert batch.rows[0].scored_bars == 2
    assert batch.rows[0].commands == 5 and batch.rows[0].fills == 3


def test_rust_sorted_output_permutation_keeps_duplicate_physical_labels():
    payload, expected = native_work_fixture(3)
    for row, output in zip(payload["rows"], (1, 2, 0), strict=True):
        row["output_ordinal"] = output
    batch = NativeWorkBatch.parse(payload, tuple(reversed(expected)))
    assert tuple(row.output_ordinal for row in batch.rows) == (1, 2, 0)
    assert tuple(row.input_ordinal for row in batch.rows) == (0, 1, 2)
    assert tuple(row.candidate_id for row in batch.rows) == (9, 9, 9)


@pytest.mark.parametrize("started", [False, True])
def test_rust_failed_prefix_and_preflight_zero_are_complete_capture_not_success(started):
    payload, expected = native_work_fixture(call_status="FAILED")
    row = payload["rows"][0]
    _zero_probe(row, started=started)
    if started:
        row.update(entered_scoring_bars=2, scored_bars=1, opening_baseline_observations=1,
                   commands=8, fills=2, last_entered_bar=1, last_completed_bar=0)
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.call_status == "FAILED" and batch.capture_complete
    assert batch.rows[0].native_status == "FAILED"
    assert batch.rows[0].native_capture_complete is True
    assert batch.rows[0].account_starts == int(started)
    assert batch.rows[0].output_ordinal is None
    assert batch.metadata() == payload


def test_failed_three_entered_two_scored_prefix_is_not_rejected_as_incomplete():
    payload, expected = native_work_fixture(call_status="FAILED")
    payload["rows"][0].update(native_status="FAILED", outcome="NATIVE_ERROR",
                               entered_scoring_bars=3, scored_bars=2,
                               last_entered_bar=2, last_completed_bar=1)
    assert NativeWorkBatch.parse(payload, expected).capture_complete


@pytest.mark.parametrize("call_status", ["FAILED", "UNWOUND", "ABANDONED"])
def test_rust_failed_parent_retains_successful_native_probe_but_masks_mapping(call_status):
    payload, expected = native_work_fixture(call_status=call_status)
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.call_status == call_status
    assert batch.capture_status == "COMPLETE" and batch.capture_complete
    assert batch.rows[0].native_status == "COMPLETE"
    assert batch.rows[0].output_ordinal is None


@pytest.mark.parametrize("received_ordinal", [0, 1, 2])
def test_rust_receive_frontier_is_per_physical_row_not_publication_or_ordinal(received_ordinal):
    payload, expected = native_work_fixture(3, call_status="FAILED")
    for ordinal, row in enumerate(payload["rows"]):
        if ordinal != received_ordinal:
            _unreceived(row)
    payload["received_rows"] = 1
    _incomplete(payload)
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.received_rows == 1
    assert batch.rows[received_ordinal].scored_bars == 2
    for ordinal, row in enumerate(batch.rows):
        if ordinal != received_ordinal:
            assert row.outcome is row.native_status is row.scored_bars is None
    assert batch.metadata() == payload


def test_rust_queued_cancellation_and_unsupported_owner_have_different_knowledge():
    payload, expected = native_work_fixture(2, call_status="FAILED")
    _queued(payload["rows"][0])
    expected = (expected[0], replace(expected[1], route=None))
    payload["rows"][1]["route"] = None
    _unknown(payload["rows"][1])
    _incomplete(payload)
    batch = NativeWorkBatch.parse(payload, expected)
    canceled, unknown = batch.rows
    assert canceled.capture_complete and canceled.account_starts == canceled.fills == 0
    assert canceled.native_status is canceled.native_capture_complete is None
    assert canceled.outcome == "QUEUED_CANCELED"
    assert unknown.route is unknown.account_starts is unknown.fills is None
    assert unknown.unavailable_reason == "UNQUALIFIED_OWNER"
    assert not unknown.capture_complete and batch.capture_status == "INCOMPLETE"


@pytest.mark.parametrize("route", [None, "DIRECT_TARGET"])
def test_received_queued_nonexecution_can_complete_capture_even_without_qualified_owner(route):
    payload, expected = native_work_fixture(call_status="FAILED")
    expected = (replace(expected[0], route=route),)
    payload["rows"][0]["route"] = route
    _queued(payload["rows"][0])
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.capture_complete and batch.rows[0].scored_bars == 0


def test_rust_qualified_owner_missing_probe_is_unknown_not_zero():
    payload, expected = native_work_fixture(call_status="FAILED")
    _unknown(payload["rows"][0], outcome="NATIVE_ERROR", reason="NATIVE_PROBE_UNAVAILABLE")
    _incomplete(payload)
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.rows[0].fills is None and batch.rows[0].account_starts is None


@pytest.mark.parametrize("queued", [False, True])
def test_rust_success_without_mapping_is_incomplete_without_erasing_native_facts(queued):
    payload, expected = native_work_fixture()
    row = payload["rows"][0]
    if queued:
        _queued(row)
    row.update(output_ordinal=None, capture_status="INCOMPLETE", capture_complete=False,
               unavailable_reason="MISSING_OUTPUT_MAPPING")
    _incomplete(payload)
    batch = NativeWorkBatch.parse(payload, expected)
    assert not batch.capture_complete
    assert batch.rows[0].native_capture_complete is (None if queued else True)
    assert batch.rows[0].scored_bars == (0 if queued else 2)


@pytest.mark.parametrize("native_status", ["UNWOUND", "ABANDONED"])
def test_rust_dropped_probe_retains_prefix_without_complete_capture(native_status):
    payload, expected = native_work_fixture(call_status="FAILED")
    payload["rows"][0].update(native_status=native_status, native_capture_complete=False,
                               capture_status="INCOMPLETE", capture_complete=False,
                               unavailable_reason="NATIVE_CAPTURE_INCOMPLETE")
    _incomplete(payload)
    assert NativeWorkBatch.parse(payload, expected).metadata() == payload


@pytest.mark.parametrize("started", [False, True])
def test_rust_success_without_scoring_is_valid_incomplete_even_with_known_counters(started):
    payload, expected = native_work_fixture()
    row = payload["rows"][0]
    _zero_probe(row, started=started, native_status="COMPLETE", native_complete=False)
    row.update(outcome="NATIVE_SUCCESS", capture_status="INCOMPLETE", capture_complete=False,
               unavailable_reason="NATIVE_CAPTURE_INCOMPLETE")
    _incomplete(payload)
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.rows[0].scored_bars == 0 and not batch.capture_complete


def test_rust_overflow_nulls_only_affected_counter_and_preserves_other_facts():
    payload, expected = native_work_fixture(call_status="FAILED")
    row = payload["rows"][0]
    _zero_probe(row, started=True, native_complete=False)
    row.update(commands=None, fills=11, capture_status="INCOMPLETE", capture_complete=False,
               unavailable_reason="NATIVE_CAPTURE_INCOMPLETE")
    _incomplete(payload)
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.rows[0].commands is None and batch.rows[0].fills == 11
    assert batch.rows[0].account_starts == 1 and batch.rows[0].scored_bars == 0
    assert batch.rows[0].progress_valid and batch.capture_status == "INCOMPLETE"


def test_rust_u64_max_commands_and_fills_are_exact_not_overflow():
    payload, expected = native_work_fixture()
    payload["rows"][0].update(commands=U64_MAX, fills=U64_MAX)
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.rows[0].commands == batch.rows[0].fills == U64_MAX
    assert batch.capture_complete


def test_valid_progress_can_record_commands_and_fills_before_any_account_start():
    payload, expected = native_work_fixture(call_status="FAILED")
    _zero_probe(payload["rows"][0])
    payload["rows"][0].update(commands=7, fills=19)
    assert NativeWorkBatch.parse(payload, expected).capture_complete


@pytest.mark.parametrize("reason", ["DUPLICATE_PUBLICATION", "DUPLICATE_RECEIPT"])
def test_rust_invalid_transport_keeps_first_complete_native_prefix(reason):
    payload, expected = native_work_fixture(call_status="FAILED")
    _invalid(payload, reason)
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.rows[0].native_capture_complete is True
    assert batch.rows[0].scored_bars == 2 and batch.rows[0].fills == 3
    assert not batch.rows[0].capture_complete and batch.capture_status == "INVALID"


@pytest.mark.parametrize("irregular", [False, True])
def test_rust_invalid_progress_retains_even_irregular_counts_and_frontiers(irregular):
    payload, expected = native_work_fixture(call_status="FAILED")
    row = payload["rows"][0]
    row.update(progress_valid=False, native_capture_complete=False, outcome="NATIVE_ERROR")
    if irregular:
        row.update(account_starts=2, entered_scoring_bars=1, scored_bars=3,
                   opening_baseline_observations=2, commands=None,
                   last_entered_bar=8, last_completed_bar=9)
    _invalid(payload, "NATIVE_PROGRESS_INVALID")
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.metadata() == payload
    assert batch.rows[0].progress_valid is False


@pytest.mark.parametrize("reason", ["LOCK_POISONED", "RECEIPT_ORDINAL_OUT_OF_RANGE",
                                   "OUTPUT_MAPPING_ORDINAL_OUT_OF_RANGE"])
def test_rust_global_invalidity_does_not_rewrite_complete_row_facts(reason):
    payload, expected = native_work_fixture(call_status="FAILED")
    _invalid(payload, reason, row=None)
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.rows[0].capture_complete and not batch.capture_complete


@pytest.mark.parametrize("malformed", [False, True])
def test_rust_missing_or_malformed_publication_is_invalid_without_a_probe(malformed):
    payload, expected = native_work_fixture(call_status="FAILED")
    _unknown(payload["rows"][0])
    payload["rows"][0]["outcome"] = "INVALID_PUBLICATION" if malformed else None
    _invalid(payload, "MALFORMED_PUBLICATION" if malformed else "RECEIPT_WITHOUT_PUBLICATION")
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.rows[0].scored_bars is batch.rows[0].native_status is None


def test_rust_invalid_output_mapping_can_keep_a_partial_unique_mapping():
    payload, expected = native_work_fixture(2)
    _invalid(payload, "DUPLICATE_OUTPUT_ROW_MAPPING")
    payload["rows"][1].update(output_ordinal=None, capture_status="INCOMPLETE",
                               capture_complete=False, unavailable_reason="MISSING_OUTPUT_MAPPING")
    batch = NativeWorkBatch.parse(payload, expected)
    assert tuple(row.output_ordinal for row in batch.rows) == (0, None)
    assert batch.rows[0].native_capture_complete and batch.capture_status == "INVALID"


def test_rust_queued_cancellation_with_duplicate_receipt_keeps_measured_zero():
    payload, expected = native_work_fixture(call_status="FAILED")
    _queued(payload["rows"][0])
    _invalid(payload, "DUPLICATE_RECEIPT")
    batch = NativeWorkBatch.parse(payload, expected)
    assert batch.rows[0].fills == 0 and batch.rows[0].native_status is None


@pytest.mark.parametrize("field,value", [
    ("schema", "quantbt.execution.actual_work_capture.v2"),
    ("probe_schema", SCHEMA), ("schema", None), ("call_id", 0), ("call_id", -1),
    ("call_id", True), ("call_id", 1.0), ("call_id", U64_MAX + 1),
    ("call_status", "ACTIVE"), ("call_status", "READY"), ("call_status", "CANCELLED"),
    ("capture_status", "UNAVAILABLE"), ("capture_complete", 1),
    ("invalid_reason", "PRIVATE_UNKNOWN_REASON"), ("expected_rows", 0),
    ("expected_rows", 65_537), ("expected_rows", True), ("expected_rows", 2),
    ("received_rows", True), ("received_rows", -1), ("received_rows", 2),
    ("received_rows", 0), ("rows", ()), ("rows", None),
])
def test_reject_malformed_batch_scalars_and_shapes(field, value):
    payload, expected = native_work_fixture()
    payload[field] = value
    with pytest.raises(ValueError):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("field,value", [
    ("input_ordinal", True), ("input_ordinal", -1), ("input_ordinal", 1.0),
    ("input_ordinal", 65_536), ("output_ordinal", False), ("output_ordinal", -1),
    ("output_ordinal", 1), ("output_ordinal", U64_MAX),
    ("request_fingerprint", "AB" * 32), ("request_fingerprint", "a" * 63),
    ("request_fingerprint", "z" * 64), ("request_fingerprint", b"a" * 64),
    ("route", "TARGET"), ("received", 1), ("outcome", ""), ("outcome", "HAS SPACE"),
    ("outcome", "a" * 65), ("outcome", "\n"), ("outcome", "\x7f"),
    ("outcome", "\u00e9"), ("native_status", "READY"), ("native_status", "ACTIVE"),
    ("native_capture_complete", 1), ("progress_valid", 1), ("scoring_unit", "bars"),
    ("capture_status", "OVERFLOW"), ("capture_complete", 0),
    ("unavailable_reason", "UNKNOWN"),
])
def test_reject_malformed_row_scalars(field, value):
    payload, expected = native_work_fixture()
    payload["rows"][0][field] = value
    with pytest.raises(ValueError):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("field", COUNTERS + BARS)
@pytest.mark.parametrize("value", [False, -1, 1.0, "1", U64_MAX + 1, [], {}])
def test_every_native_counter_and_bar_uses_strict_optional_uint64(field, value):
    payload, expected = native_work_fixture()
    payload["rows"][0][field] = value
    with pytest.raises(ValueError):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("field", ["runtime_id", "runtime_generation", "candidate_id",
                                   "fold_id", "scenario_id"])
@pytest.mark.parametrize("value", [False, -1, 1.0, "1", U64_MAX + 1])
def test_expected_and_received_ids_are_strict_and_bounded(field, value):
    payload, expected = native_work_fixture()
    with pytest.raises(ValueError):
        replace(expected[0], **{field: value})
    payload["rows"][0][field] = value
    with pytest.raises(ValueError):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("field", ["fold_id", "scenario_id"])
def test_fold_and_scenario_ids_are_uint32_not_uint64(field):
    payload, expected = native_work_fixture()
    with pytest.raises(ValueError):
        replace(expected[0], **{field: U32_MAX + 1})
    payload["rows"][0][field] = U32_MAX + 1
    with pytest.raises(ValueError):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("zero", [False, True])
def test_identity_boundaries_are_exact_and_zero_ids_are_not_missing(zero):
    payload, expected = native_work_fixture()
    ids = {"runtime_id": 0 if zero else U64_MAX,
           "runtime_generation": 0 if zero else U64_MAX,
           "candidate_id": 0 if zero else U64_MAX,
           "fold_id": 0 if zero else U32_MAX, "scenario_id": 0 if zero else U32_MAX}
    expected = (replace(expected[0], **ids),)
    payload["rows"][0].update(ids)
    assert NativeWorkBatch.parse(payload, expected).metadata() == payload


@pytest.mark.parametrize("field,value", [
    ("input_ordinal", 1), ("request_fingerprint", "32" * 32),
    ("route", "SHARED_PORTFOLIO_TARGET"), ("runtime_id", 18),
    ("runtime_generation", 5), ("candidate_id", 10), ("fold_id", 3), ("scenario_id", 4),
    ("runtime_id", None), ("runtime_generation", None), ("candidate_id", None),
    ("fold_id", None), ("scenario_id", None),
])
def test_every_expected_identity_field_is_cross_checked(field, value):
    payload, expected = native_work_fixture()
    payload["rows"][0][field] = value
    with pytest.raises(ValueError, match="identity"):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("scope", ["batch", "row"])
@pytest.mark.parametrize("mode", ["missing", "extra", "non-string"])
def test_exact_field_names_are_required(scope, mode):
    payload, expected = native_work_fixture()
    target = payload if scope == "batch" else payload["rows"][0]
    if mode == "missing":
        target.pop("schema" if scope == "batch" else "fills")
    else:
        target["private_buffer" if mode == "extra" else 42] = [1, 2, 3]
    with pytest.raises(ValueError, match="exact Rust"):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("mode", ["empty", "list", "untyped", "duplicate", "gap", "oversize"])
def test_expected_roster_requires_exact_frozen_typed_contiguous_identities(mode):
    payload, expected = native_work_fixture(2)
    expected = {
        "empty": (), "list": list(expected), "untyped": (asdict(expected[0]), expected[1]),
        "duplicate": (expected[0], expected[0]),
        "gap": (expected[0], replace(expected[1], input_ordinal=2)),
        "oversize": (expected[0],) * 65_537,
    }[mode]
    with pytest.raises(ValueError):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("mode", ["short", "extra", "reordered", "duplicate", "not-dict"])
def test_native_roster_cannot_drop_add_reorder_or_duplicate_inputs(mode):
    payload, expected = native_work_fixture(2)
    if mode == "short":
        payload["rows"].pop()
    elif mode == "extra":
        payload["rows"].append(deepcopy(payload["rows"][0]))
    elif mode == "reordered":
        payload["rows"].reverse()
    elif mode == "duplicate":
        payload["rows"][1] = deepcopy(payload["rows"][0])
    else:
        payload["rows"][0] = tuple(payload["rows"][0].items())
    with pytest.raises(ValueError):
        NativeWorkBatch.parse(payload, expected)


def test_duplicate_output_mapping_is_rejected_even_if_header_claims_complete():
    payload, expected = native_work_fixture(2)
    payload["rows"][1]["output_ordinal"] = 0
    with pytest.raises(ValueError, match="output ordinals"):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("call_status", ["FAILED", "UNWOUND", "ABANDONED"])
def test_failed_parent_must_not_disclose_even_a_known_output_mapping(call_status):
    payload, expected = native_work_fixture(call_status=call_status)
    payload["rows"][0]["output_ordinal"] = 0
    with pytest.raises(ValueError, match="hide output"):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("field", ("output_ordinal", "outcome") + PROBE_FIELDS + COUNTERS + BARS)
def test_unreceived_rows_must_not_disclose_any_worker_publication_fact(field):
    payload, expected = native_work_fixture(call_status="FAILED")
    original = payload["rows"][0].copy()
    _unreceived(payload["rows"][0])
    payload["received_rows"] = 0
    _incomplete(payload)
    payload["rows"][0][field] = 0 if field == "output_ordinal" else original[field]
    with pytest.raises(ValueError, match="private"):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("changes", [
    {"capture_status": "INVALID"}, {"capture_complete": True},
    {"unavailable_reason": "DUPLICATE_PUBLICATION"},
])
def test_unreceived_status_cannot_leak_private_worker_invalidity(changes):
    payload, expected = native_work_fixture(call_status="FAILED")
    _unreceived(payload["rows"][0])
    payload["rows"][0].update(changes)
    payload["received_rows"] = 0
    _incomplete(payload)
    with pytest.raises(ValueError):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("field", COUNTERS + BARS)
def test_unknown_owners_must_not_invent_zero_counters_or_bar_positions(field):
    payload, expected = native_work_fixture(call_status="FAILED")
    _unknown(payload["rows"][0], reason="NATIVE_PROBE_UNAVAILABLE")
    payload["rows"][0][field] = 0
    _incomplete(payload)
    with pytest.raises(ValueError, match="invent work"):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("field,value", [(name, None) for name in COUNTERS] +
                         [("fills", 1), ("last_entered_bar", 0), ("native_status", "FAILED")])
def test_queued_cancellation_requires_exact_zero_and_no_native_probe(field, value):
    payload, expected = native_work_fixture(call_status="FAILED")
    _queued(payload["rows"][0])
    payload["rows"][0][field] = value
    with pytest.raises(ValueError):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("changes", [
    {"account_starts": 0}, {"account_starts": 2}, {"account_starts": None},
    {"entered_scoring_bars": 3}, {"scored_bars": 1},
    {"opening_baseline_observations": 0}, {"opening_baseline_observations": 2},
    {"last_entered_bar": None}, {"last_completed_bar": None}, {"last_completed_bar": 2},
    {"commands": None}, {"fills": None}, {"progress_valid": False},
    {"native_status": "UNWOUND"}, {"native_status": "ABANDONED"},
    {"outcome": "QUEUED_CANCELED"}, {"scoring_unit": None},
    {"native_capture_complete": None}, {"progress_valid": None},
])
def test_complete_native_probe_requires_consistent_known_progress(changes):
    payload, expected = native_work_fixture()
    payload["rows"][0].update(changes)
    with pytest.raises(ValueError):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("changes", [
    {"capture_complete": False}, {"capture_status": "INCOMPLETE"},
    {"capture_status": "INVALID"}, {"invalid_reason": "LOCK_POISONED"},
])
def test_batch_capture_facts_are_validated_not_silently_recomputed(changes):
    payload, expected = native_work_fixture()
    payload.update(changes)
    with pytest.raises(ValueError, match="capture facts"):
        NativeWorkBatch.parse(payload, expected)


@pytest.mark.parametrize("changes", [
    {"capture_complete": False}, {"capture_status": "INCOMPLETE"},
    {"unavailable_reason": "NATIVE_CAPTURE_INCOMPLETE"},
    {"native_status": None},
])
def test_row_capture_facts_are_validated_not_silently_recomputed(changes):
    payload, expected = native_work_fixture()
    payload["rows"][0].update(changes)
    with pytest.raises(ValueError):
        NativeWorkBatch.parse(payload, expected)


class IntegerLookalike(IntEnum):
    ONE = 1


class StringLookalike(str):
    pass


@pytest.mark.parametrize("changes", [
    {"account_starts": IntegerLookalike.ONE}, {"request_fingerprint": StringLookalike("31" * 32)},
    {"route": StringLookalike("DIRECT_TARGET")}, {"outcome": StringLookalike("NATIVE_SUCCESS")},
])
def test_scalar_subclasses_are_not_canonical_builtin_values(changes):
    payload, expected = native_work_fixture()
    payload["rows"][0].update(changes)
    with pytest.raises(ValueError):
        NativeWorkBatch.parse(payload, expected)


def test_direct_construction_validates_scalars_rows_and_batch_invariants():
    payload, expected = native_work_fixture()
    batch = NativeWorkBatch.parse(payload, expected)
    assert NativeWorkBatch(**{**payload, "rows": (NativeWorkRow(**payload["rows"][0]),)}) == batch
    with pytest.raises(ValueError):
        ExpectedWorkRow(True, "31" * 32, "DIRECT_TARGET")
    with pytest.raises(ValueError):
        replace(batch.rows[0], fills=True)
    with pytest.raises(ValueError):
        replace(batch.rows[0], received=False)
    with pytest.raises(ValueError):
        replace(batch, call_id=True)
    with pytest.raises(ValueError):
        replace(batch, rows=list(batch.rows))
    with pytest.raises(ValueError):
        replace(batch, capture_complete=False)
    with pytest.raises(ValueError):
        replace(batch, rows=(replace(batch.rows[0], entered_scoring_bars=3),))
    with pytest.raises(ValueError):
        replace(batch, rows=(replace(batch.rows[0], input_ordinal=1),))


def test_frozen_slotted_scalar_records_support_deepcopy_pickle_hash_and_detached_metadata():
    payload, expected = native_work_fixture(2)
    batch = NativeWorkBatch.parse(payload, expected)
    original = deepcopy(payload)
    for record in (expected[0], batch.rows[0], batch):
        assert deepcopy(record) == record
        assert pickle.loads(pickle.dumps(record)) == record
        assert hash(pickle.loads(pickle.dumps(record))) == hash(record)
        with pytest.raises(FrozenInstanceError):
            setattr(record, "input_ordinal" if record is not batch else "call_id", 99)
        with pytest.raises(TypeError):
            vars(record)
    first, second = batch.metadata(), batch.metadata()
    assert first == second == original
    assert first is not second and first["rows"] is not second["rows"]
    assert first["rows"][0] is not second["rows"][0]
    first["rows"][0]["fills"] = 999
    first["rows"].clear()
    row_metadata = batch.rows[0].metadata()
    row_metadata["commands"] = 999
    payload["rows"][0]["request_fingerprint"] = "ff" * 32
    payload["rows"].clear()
    collector_copy = asdict(batch)
    collector_copy["rows"][0]["fills"] = 999
    assert batch.metadata() == second == original
    assert batch.rows[0].fills == 3 and batch.rows[0].commands == 5


def test_parser_errors_do_not_echo_private_payload_values():
    payload, expected = native_work_fixture()
    payload["rows"][0]["outcome"] = "private execution detail with spaces"
    with pytest.raises(ValueError) as raised:
        NativeWorkBatch.parse(payload, expected)
    assert "private execution detail" not in str(raised.value)
