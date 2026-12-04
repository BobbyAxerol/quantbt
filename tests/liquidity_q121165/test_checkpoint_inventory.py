"""Synthetic metadata admission only; no payload reads or native execution."""

from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import gzip
import hashlib
import json

import pytest

from tools.q121_runtime.campaign164_store import json_bytes
from tools.q121_runtime.limited165.checkpoint_inventory import (
    CheckpointPlan, digest, preflight,
)


BOOT_ROOT = ".maturin/q121-16-5/attempt-001/one-day-source-01/normalized"
BLOB_ROOT = (
    ".maturin/q121-16-5/attempt-001/preparation-successor-05/normalize/progress/blobs"
)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _reference(raw):
    encoded = gzip.compress(raw, mtime=0)
    return dict(encoding="gzip", encoded_bytes=len(encoded),
                encoded_sha256=_sha(encoded), raw_bytes=len(raw), raw_sha256=_sha(raw))


def _identity(window):
    return dict(window=deepcopy(window), window_sha256=_sha(json_bytes(window)),
                source_sha256=window["book"]["sha256"], builder_sha256="b" * 64)


def _seal(event):
    event["sha256"] = digest({key: value for key, value in event.items() if key != "sha256"})
    return event


def _set(value, path, replacement):
    for key in path[:-1]:
        value = value[key]
    value[path[-1]] = replacement


@pytest.fixture
def synthetic_events():
    result = []
    cumulative = 1_798_934_685
    for index in range(2):
        window_id = "W" + str(index)
        start = 1000 + index * 1000
        bootstrap = json_bytes(dict(synthetic_bootstrap=window_id))
        book = gzip.compress((window_id + " synthetic book\n").encode(), mtime=0)
        window = dict(
            window_id=window_id, start_ms=start, end_exclusive_ms=start + 1000,
            book_rows=3 + index, first_in_window_source_row=2 + index,
            book=dict(path="synthetic-" + window_id + ".jsonl.gz",
                      bytes=len(book), sha256=_sha(book)),
            bootstrap_state=dict(path=BOOT_ROOT + "/bootstrap-" + str(index) + ".json",
                                 bytes=len(bootstrap), sha256=_sha(bootstrap)),
            lineage_descriptor=dict(member="synthetic-book.data", prefix_rows=1 + index,
                                    cutoff_ms=start, saved_state_sha256=_sha(bootstrap)),
        )
        expanded = 1024 * (index + 1)
        cumulative += expanded
        event = _seal(dict(
            sequence=2 * index + 1, previous_sha256=_sha((window_id + " prior event").encode()),
            identity=_identity(window), phase="normalized-read", state="SEALED",
            time_ns=1_000_000 + index, elapsed_ns=100 + index,
            data=dict(rows_ref=_reference(("checkpoint " + window_id + "\n").encode()),
                      expanded_bytes=expanded, row_count=window["book_rows"],
                      crc_validated=True, count_validated=True,
                      cumulative_decompression_upper_debit=cumulative),
        ))
        result.append((window, event))
    return tuple(result)


@pytest.fixture
def plans(synthetic_events):
    return tuple(CheckpointPlan.from_event(window, event) for window, event in synthetic_events)


def _declared_raw_bytes(plan, size):
    # Admission sees declarations only; boundary tests allocate no large payloads.
    ref = json.loads(plan.reference_json)
    ref["raw_bytes"] = size
    return replace(plan, reference_json=json_bytes(ref).decode())


def test_golden_exact_snapshots_debits_permissions_and_unknown_inventory(synthetic_events, plans):
    records = []
    for (window, event), plan in zip(synthetic_events, plans):
        raw = ("checkpoint " + window["window_id"] + "\n").encode()
        encoded = gzip.compress(raw, mtime=0)
        ref = dict(encoding="gzip", encoded_bytes=len(encoded), encoded_sha256=_sha(encoded),
                   raw_bytes=14, raw_sha256=_sha(raw))
        expected_ref_bytes = (
            '{\n'
            f'  "encoded_bytes": {len(encoded)},\n'
            f'  "encoded_sha256": "{_sha(encoded)}",\n'
            '  "encoding": "gzip",\n'
            '  "raw_bytes": 14,\n'
            f'  "raw_sha256": "{_sha(raw)}"\n'
            '}\n'
        ).encode()
        assert plan.reference_json.encode() == expected_ref_bytes
        expected_identity_bytes = (
            json.dumps(event["identity"], indent=2, sort_keys=True, allow_nan=False) + "\n"
        ).encode()
        assert plan.identity_json.encode() == expected_identity_bytes
        body = {key: value for key, value in event.items() if key != "sha256"}
        assert plan.event_sha256 == event["sha256"] == _sha(json_bytes(body))
        records.append(dict(
            window_id=window["window_id"], identity=deepcopy(event["identity"]),
            identity_sha256=_sha(expected_identity_bytes), checkpoint_ref=ref,
            checkpoint_path=BLOB_ROOT + "/" + _sha(encoded) + ".blob",
            source_event_sha256=event["sha256"], bootstrap_ref=deepcopy(window["bootstrap_state"]),
            payload_fresh_integrity="NOT_CHECKED_NO_OPEN",
        ))

    actual = preflight(plans)
    assert actual == dict(
        schema="quantbt.q121165.checkpoint_inventory_admission.v1",
        status="SEALED_METADATA_PREPARATION_ONLY", windows=records,
        decode_authorized=False, native_authorized=False, read_intents_now=0, reserved_bytes_now=0,
        future_read=dict(
            max_checkpoint_intents=2, expanded_reservation_bytes=16_777_216,
            exact_checkpoint_expanded_bytes=28, command_total_seconds=120, rss_bytes=536_870_912,
            prior_read_seconds=556.9901464398718, prior_expanded_debit=1_806_944_841,
            reserved_cumulative_expanded_debit=1_823_722_057,
            complete_exact_cumulative_expanded_debit=1_806_944_869,
            no_retry=True, crc_eof_and_raw_hash_required=True,
        ),
        inventory_required=dict(
            retained_keys_including_tombstones=None, timestamp_groups=None,
            invalidation_causes_and_dependencies=None, arrival_depth_and_price_eligibility=None,
            shifted_scheduler_fanout=None, actual_getter_counts_and_encoded_bytes=None,
        ),
        actual_source_certified=False, six_source_cases="HELD_NO_DECODE_NO_NATIVE",
    )
    assert actual["decode_authorized"] is False
    assert actual["native_authorized"] is False
    assert actual["actual_source_certified"] is False
    assert all(value is None for value in actual["inventory_required"].values())


def test_plan_is_frozen_and_snapshots_detach_from_inputs(synthetic_events, plans):
    window, event = synthetic_events[0]
    plan = plans[0]
    before = (plan.identity_json, plan.reference_json, plan.event_sha256, plan.record())
    for field in ("identity_json", "reference_json", "event_sha256"):
        with pytest.raises(FrozenInstanceError):
            setattr(plan, field, "changed")
    assert not hasattr(plan, "__dict__")
    assert CheckpointPlan(plan.identity_json, plan.reference_json, plan.event_sha256) == plan

    window["bootstrap_state"]["path"] = "changed-window.json"
    event["identity"]["window"]["lineage_descriptor"]["prefix_rows"] = 999
    event["data"]["rows_ref"]["raw_bytes"] = 999
    event["sha256"] = "0" * 64
    assert (plan.identity_json, plan.reference_json, plan.event_sha256, plan.record()) == before


def test_record_and_preflight_mutations_are_detached(plans):
    expected = deepcopy(plans[0].record())
    record = plans[0].record()
    record["identity"]["window"]["book"]["sha256"] = "0" * 64
    record["bootstrap_ref"]["bytes"] = 0
    record["checkpoint_ref"]["raw_bytes"] = 0
    record["checkpoint_path"] = "changed.blob"
    assert plans[0].record() == expected

    expected_inventory = deepcopy(preflight(plans))
    inventory = preflight(plans)
    inventory["windows"][1]["identity"]["window"]["lineage_descriptor"]["prefix_rows"] = 999
    inventory["future_read"]["exact_checkpoint_expanded_bytes"] = 0
    inventory["inventory_required"]["timestamp_groups"] = 123
    assert preflight(plans) == expected_inventory


@pytest.mark.parametrize("path,bad,error", [
    (("sha256",), "0" * 64, "SEALED_EVENT"),
    (("state",), "FAILED", "SEALED_EVENT"),
    (("phase",), "other-phase", "SEALED_EVENT"),
    (("data", "crc_validated"), 1, "SEALED_DATA"),
    (("data", "count_validated"), False, "SEALED_DATA"),
    (("identity", "window", "book_rows"), 99, "WINDOW_IDENTITY"),
    (("previous_sha256",), "a" * 63, "EVENT_CLOCK"),
], ids=["hash", "state", "phase", "crc-not-bool", "count-false", "window", "previous-hash"])
def test_rejects_wrong_event_fields(synthetic_events, path, bad, error):
    window, event = synthetic_events[0]
    _set(event, path, bad)
    if path != ("sha256",):
        _seal(event)
    with pytest.raises(ValueError, match="CHECKPOINT_ADMISSION_" + error):
        CheckpointPlan.from_event(window, event)


@pytest.mark.parametrize("root,path,bad", [
    ("event", ("sequence",), True),
    ("event", ("sequence",), 128),
    ("event", ("time_ns",), True),
    ("event", ("time_ns",), 0),
    ("event", ("elapsed_ns",), False),
    ("event", ("elapsed_ns",), -1),
    ("event", ("data", "row_count"), True),
    ("event", ("data", "expanded_bytes"), True),
    ("window", ("bootstrap_state", "bytes"), True),
    ("event", ("data", "rows_ref", "raw_bytes"), True),
    ("event", ("data", "rows_ref", "encoded_bytes"), True),
    ("window", ("lineage_descriptor", "prefix_rows"), True),
], ids=["sequence-bool", "sequence-bound", "clock-bool", "clock-zero", "elapsed-bool",
        "elapsed-negative", "count-bool", "expanded-bool", "bootstrap-bool", "raw-bool",
        "encoded-bool", "prefix-bool"])
def test_rejects_boolean_integers_and_invalid_clocks(synthetic_events, root, path, bad):
    window, event = synthetic_events[0]
    if path == ("data", "row_count"):
        window["book_rows"] = 1
    _set(window if root == "window" else event, path, bad)
    event["identity"] = _identity(window)
    _seal(event)
    with pytest.raises(ValueError):
        CheckpointPlan.from_event(window, event)


@pytest.mark.parametrize("path,bad,error", [
    (("window_id",), "W2", "CHECKPOINT_ADMISSION_WINDOW$"),
    (("lineage_descriptor", "saved_state_sha256"), "0" * 64, "BOOTSTRAP_LINEAGE"),
    (("lineage_descriptor", "cutoff_ms"), 1001, "BOOTSTRAP_LINEAGE"),
], ids=["unadmitted-window", "bootstrap-hash", "bootstrap-cutoff"])
def test_rejects_rehashed_wrong_window_or_lineage(synthetic_events, path, bad, error):
    window, event = synthetic_events[0]
    _set(window, path, bad)
    event["identity"] = _identity(window)
    _seal(event)
    with pytest.raises(ValueError, match=error):
        CheckpointPlan.from_event(window, event)


@pytest.mark.parametrize("path", [
    BOOT_ROOT + "/../bootstrap-0.json",
    "/tmp/bootstrap-0.json",
    BOOT_ROOT + "\\bootstrap-0.json",
], ids=["traversal", "absolute", "backslash"])
def test_rejects_bootstrap_path_spellings(synthetic_events, path):
    window, event = synthetic_events[0]
    window["bootstrap_state"]["path"] = path
    event["identity"] = _identity(window)
    _seal(event)
    with pytest.raises(ValueError, match="CHECKPOINT_ADMISSION_PATH"):
        CheckpointPlan.from_event(window, event)


@pytest.mark.parametrize("field,bad,error", [
    ("encoding", "gzip+npz", "unknown encoding"),
    ("raw_bytes", 0, "payload size budget exceeded"),
    ("encoded_bytes", 0, "payload size budget exceeded"),
    ("raw_bytes", 16_777_217, "CHECKPOINT_ADMISSION_BLOB_BOUND"),
    ("encoded_bytes", 2_097_153, "CHECKPOINT_ADMISSION_BLOB_BOUND"),
], ids=["encoding", "raw-zero", "encoded-zero", "raw-cap", "encoded-cap"])
def test_rejects_reference_encoding_and_size_bounds(synthetic_events, field, bad, error):
    window, event = synthetic_events[0]
    event["data"]["rows_ref"][field] = bad
    _seal(event)
    with pytest.raises(ValueError, match=error):
        CheckpointPlan.from_event(window, event)


@pytest.mark.parametrize("field,limit,over_limit", [
    ("identity_json", 8192, True),
    ("reference_json", 1024, True),
    ("identity_json", 8192, False),
    ("reference_json", 1024, False),
], ids=["identity-cap", "reference-cap", "identity-canonical", "reference-canonical"])
def test_snapshot_metadata_bounds_and_exact_json(plans, field, limit, over_limit):
    value = getattr(plans[0], field)
    if over_limit:
        value += " " * (limit + 1 - len(value.encode()))
        error = "CHECKPOINT_ADMISSION_METADATA_BOUND"
    else:
        value = value.rstrip("\n")
        error = "CHECKPOINT_ADMISSION_CANONICAL"
    with pytest.raises(ValueError, match=error):
        replace(plans[0], **{field: value})


def test_snapshot_json_requires_objects(plans):
    for field in ("identity_json", "reference_json"):
        for document in ([], None):
            with pytest.raises(ValueError, match="CHECKPOINT_ADMISSION_OBJECT_SCHEMA"):
                replace(plans[0], **{field: json_bytes(document).decode()})


def test_from_event_validates_window_before_indexing(synthetic_events):
    _, event = synthetic_events[0]
    for window in (None, {}, {"book_rows": True}):
        with pytest.raises(ValueError, match="CHECKPOINT_ADMISSION_WINDOW_SCHEMA"):
            CheckpointPlan.from_event(window, event)


@pytest.mark.parametrize("case,error", [
    ("order", "EXACT_PAIR"),
    ("duplicate-window", "EXACT_PAIR"),
    ("duplicate-blob", "DUPLICATE_BLOB"),
    ("overlap", "WINDOW_OVERLAP"),
    ("aggregate", "AGGREGATE_EXPANSION"),
    ("list", "EXACT_PAIR"),
])
def test_preflight_rejects_wrong_pair_or_aggregate(synthetic_events, plans, case, error):
    if case == "order":
        candidate = plans[::-1]
    elif case == "duplicate-window":
        candidate = (plans[0], plans[0])
    elif case == "duplicate-blob":
        candidate = (plans[0], replace(plans[1], reference_json=plans[0].reference_json))
    elif case == "overlap":
        window, event = synthetic_events[1]
        window["start_ms"] = 1999
        window["lineage_descriptor"]["cutoff_ms"] = 1999
        event["identity"] = _identity(window)
        _seal(event)
        candidate = (plans[0], CheckpointPlan.from_event(window, event))
    elif case == "aggregate":
        candidate = (_declared_raw_bytes(plans[0], 8_388_608),
                     _declared_raw_bytes(plans[1], 8_388_609))
    else:
        candidate = list(plans)
    with pytest.raises(ValueError, match="CHECKPOINT_ADMISSION_" + error):
        preflight(candidate)


def test_preflight_accepts_touching_windows_and_exact_aggregate_cap(plans):
    candidate = tuple(_declared_raw_bytes(plan, 8_388_608) for plan in plans)
    result = preflight(candidate)
    assert result["windows"][0]["identity"]["window"]["end_exclusive_ms"] == 2000
    assert result["windows"][1]["identity"]["window"]["start_ms"] == 2000
    assert result["future_read"]["exact_checkpoint_expanded_bytes"] == 16_777_216
    assert result["future_read"]["complete_exact_cumulative_expanded_debit"] == 1_823_722_057
    assert result["future_read"]["reserved_cumulative_expanded_debit"] == 1_823_722_057
