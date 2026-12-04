"""Synthetic transport witnesses; these tests never execute a financial owner."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
import hashlib
import json
from pathlib import Path
import pickle

import pytest

from quantbt.backends.native_event_chronology_wire import (
    BASE_FIELDS, DESCRIPTOR_SCHEMA, SCHEMA, U64_MAX, decode_chronological_step_v1,
    validate_chronology_descriptor,
)
from quantbt.core.event_chronology_contract import (
    CHRONOLOGY_BUNDLE_FINGERPRINT, EVENT_LIFECYCLE_V4_CHRONOLOGICAL,
    ChronologicalOHLCV1, chronology_clock_spec,
)

LARGE_ID = 2**60 + 7


def packet():
    base = dict.fromkeys(BASE_FIELDS)
    base.update(dict.fromkeys(BASE_FIELDS[:9], 0.0))
    base.update(equity=999.96, fee=0.04, total_fee=0.04, turnover=100.0,
        total_turnover=100.0, initial_margin=50.0, maintenance_margin=0.5,
        total_rejected=0, total_canceled=0, fill_count=1, event_count=2,
        rejected_count=0, canceled_count=0, liquidated=False,
        liquidation_bar=-1, liquidation_reason=0, positions=[1.0],
        fill_begin=40, fill_end=41, event_begin=80, event_end=82,
        order_delta_begin=80, order_delta_end=82, position_delta_begin=0, position_delta_end=1)
    wire = dict(schema=SCHEMA, bundle_fingerprint=CHRONOLOGY_BUNDLE_FINGERPRINT,
        contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL, bar_index=1, path="OHLC",
        legacy_event_count=2, semantic_extra_count=2, semantic_event_count=4,
        semantic_event_begin=5, semantic_event_end=9,
        fills=((LARGE_ID, 0, 1, 1.0, 100.0, 0.04, 0, 0, 2),),
        events=((0, 0, LARGE_ID, -1, 0, 0), (4, 1, LARGE_ID, -1, 0, 0)),
        records=(
            (0, 0, -1, 0.0, 10, 20, 0, 1, 0, 0),
            (1, 1, 0, 0.5, 10, 20, 1, 0, LARGE_ID),
            (0, 1, 0, 0.5, 10, 20, 1, 2, 0, 1),
            (2, 2, 2, 1.0, 10, 20, 2, 1, 0.0, [1.0], [100.0]),
            (0, 2, 2, 1.0, 10, 20, 2, 2, 1, 1),
        ))
    return dict(base=base, chronology=wire)


def decode(value, **options):
    return decode_chronological_step_v1(value, bar_index=1, path="OHLC", opening_ns=10,
        closing_ns=20, n_symbols=1, semantic_event_begin=5, **options)


def descriptor():
    return dict(schema=DESCRIPTOR_SCHEMA, contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL,
        contract_code=4, bundle_fingerprint=CHRONOLOGY_BUNDLE_FINGERPRINT,
        routes=("full_session_typed_step",), snapshot_schema=SCHEMA, legacy_registry_unchanged=True)


def replace_record(value, index, field, content):
    rows = list(value["chronology"]["records"])
    row = list(rows[index]); row[field] = content; rows[index] = tuple(row)
    value["chronology"]["records"] = tuple(rows)


def test_frozen_clock_hash_and_generated_spec_are_exact_and_detached():
    assert CHRONOLOGY_BUNDLE_FINGERPRINT == "3ce1a8cff2188f13a8f83576d5ea437e561fbae977b565057537032d4aa7d952"
    root = Path(__file__).resolve().parents[2]
    canonical = json.loads((root / "contracts/native_event_chronology_v1.json").read_text())
    spec = chronology_clock_spec()
    assert hashlib.sha256(json.dumps(spec, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest() == CHRONOLOGY_BUNDLE_FINGERPRINT
    assert json.loads(json.dumps(spec)) == canonical
    spec["fill_policy"]["market"] = "tampered"
    assert chronology_clock_spec()["fill_policy"]["market"] == "current_point_slippage_v1"
    profile = ChronologicalOHLCV1((0, 10), "OHLC")
    assert pickle.loads(pickle.dumps(profile)) == deepcopy(profile) == profile


def test_exact_integer_ids_tuple_snapshot_and_copy_pickle():
    raw = packet(); original = deepcopy(raw)
    result = decode(raw, require_details=True)
    assert result.fills[0][0] == LARGE_ID and type(result.fills[0][0]) is int
    assert result.events[1][2] == LARGE_ID
    assert pickle.loads(pickle.dumps(result)) == deepcopy(result) == result
    assert raw == original
    raw["base"]["positions"][0] = 9.0
    raw["chronology"]["records"][3][9][0] = 9.0
    assert result.base_values()["positions"] == (1.0,)
    assert result.records[3][9] == (1.0,)
    with pytest.raises(FrozenInstanceError): result.path = "OLHC"


def test_full_unsigned_cursor_is_not_coerced_through_float_or_i64():
    raw = packet(); wire = raw["chronology"]; base = raw["base"]
    wire.update(semantic_event_begin=U64_MAX - 4, semantic_event_end=U64_MAX)
    base.update(fill_begin=U64_MAX - 1, fill_end=U64_MAX, event_begin=U64_MAX - 2, event_end=U64_MAX)
    result = decode_chronological_step_v1(raw, bar_index=1, path="OHLC", opening_ns=10,
        closing_ns=20, n_symbols=1, semantic_event_begin=U64_MAX - 4)
    assert result.semantic_event_end == U64_MAX


def test_score_omission_preserves_counts_without_fabricating_empty_ledgers():
    raw = packet(); raw["chronology"].update(fills=None, events=None)
    result = decode(raw)
    assert result.fills is None and result.events is None
    assert result.base_values()["fill_count"] == 1
    with pytest.raises(ValueError, match="details unavailable"): decode(raw, require_details=True)


def test_negative_pre_zero_liquidation_is_preserved_not_repaired():
    raw = packet(); base = raw["base"]; wire = raw["chronology"]
    base.update(liquidated=True, liquidation_bar=1, liquidation_reason=2, equity=0.0,
                positions=[0.0], initial_margin=0.0, maintenance_margin=0.0)
    wire["records"] = (*wire["records"][:-1],
        (3, 2, 2, 1.0, 10, 20, 2, 1, -2.0, 0.5, 2, [1.0], [100.0]), wire["records"][-1])
    wire.update(semantic_extra_count=3, semantic_event_count=5, semantic_event_end=10)
    result = decode(raw)
    assert result.records[-2][8] == -2.0 and result.records[-2][11] == (1.0,)


@pytest.mark.parametrize("key,value", [("funding", 1.0), ("initial_margin", -1.0),
    ("liquidation_bar", 1), ("liquidation_reason", 1), ("order_delta_end", 83),
    ("position_delta_end", -1)])
def test_account_witnesses_must_match_committed_status(key, value):
    raw = packet(); raw["base"][key] = value
    with pytest.raises(ValueError): decode(raw)


def test_liquidation_without_current_witness_is_not_certified():
    raw = packet(); raw["base"].update(liquidated=True, liquidation_bar=1,
        liquidation_reason=2, equity=0.0, positions=[0.0], initial_margin=0.0, maintenance_margin=0.0)
    with pytest.raises(ValueError, match="liquidation witness"): decode(raw)


def test_extra_event_cannot_be_moved_outside_its_committed_phase():
    raw = packet(); replace_record(raw, 1, 3, 0.25)
    with pytest.raises(ValueError, match="phase span"): decode(raw)


@pytest.mark.parametrize("where,key,value", [
    ("chronology", "schema", "other"), ("chronology", "contract_id", "event_lifecycle_v3_next_open"),
    ("chronology", "bundle_fingerprint", "0" * 64), ("chronology", "bar_index", True),
    ("chronology", "path", "OLHC"), ("chronology", "legacy_event_count", 1),
    ("chronology", "semantic_extra_count", 1), ("chronology", "semantic_event_count", 3),
    ("chronology", "semantic_event_begin", 4), ("chronology", "semantic_event_end", U64_MAX + 1),
    ("base", "equity", float("nan")), ("base", "fee", float("inf")),
    ("base", "fill_count", 1.0), ("base", "event_count", True),
    ("base", "fill_end", 42), ("base", "event_end", 83),
    ("base", "fills", []), ("base", "events", []), ("base", "active_orders", []),
    ("base", "liquidated", 1), ("base", "positions", [1.0, 2.0]),
])
def test_schema_dtype_cursor_or_retention_defects_fail_closed(where, key, value):
    raw = packet(); raw[where][key] = value
    with pytest.raises(ValueError): decode(raw)


@pytest.mark.parametrize("where", ["envelope", "base", "chronology"])
def test_unknown_fields_do_not_silently_enter_a_different_schema(where):
    raw = packet(); (raw if where == "envelope" else raw[where])["new"] = 1
    with pytest.raises(ValueError, match="fields"): decode(raw)


@pytest.mark.parametrize("index,field,value", [
    (0, 0, 9), (0, 1, True), (0, 2, 0), (0, 3, 1.0),
    (0, 4, 9), (0, 5, 21), (0, 6, -1), (0, 7, 3),
    (1, 6, 3), (1, 7, 1), (1, 8, float(LARGE_ID)),
    (2, 6, 0), (2, 9, 2), (3, 8, float("nan")),
    (3, 9, []), (3, 10, [0.0]), (3, 10, [float("nan")]),
])
def test_record_clocks_offsets_phase_vectors_and_ids_are_not_guessed(index, field, value):
    raw = packet(); replace_record(raw, index, field, value)
    with pytest.raises(ValueError): decode(raw)


def test_missing_or_overlapping_phase_coverage_rejected():
    raw = packet(); rows = raw["chronology"]["records"]
    raw["chronology"]["records"] = rows[1:]
    with pytest.raises(ValueError, match="phase"): decode(raw)
    raw = packet(); rows = raw["chronology"]["records"]
    raw["chronology"]["records"] = (rows[0], rows[0], *rows[1:])
    with pytest.raises(ValueError, match="phase"): decode(raw)


def test_phase_order_and_extra_counter_insertion_are_independent_checks():
    raw = packet()
    replace_record(raw, 0, 1, 1); replace_record(raw, 0, 2, 0); replace_record(raw, 0, 3, 0.75)
    with pytest.raises(ValueError, match="point ordering"): decode(raw)
    raw = packet(); replace_record(raw, 3, 7, 0)
    with pytest.raises(ValueError): decode(raw)


@pytest.mark.parametrize("field,value", [(0, float(LARGE_ID)), (1, 1), (2, 0),
    (3, 0.0), (4, float("nan")), (5, -0.1), (8, 7)])
def test_fill_dtype_units_and_actual_identity_are_not_cast(field, value):
    raw = packet(); row = list(raw["chronology"]["fills"][0]); row[field] = value
    raw["chronology"]["fills"] = (tuple(row),)
    with pytest.raises(ValueError): decode(raw)


def test_crossed_fill_event_identity_rejected():
    raw = packet(); rows = list(raw["chronology"]["events"])
    rows[1] = (4, 1, LARGE_ID + 1, -1, 0, 0); raw["chronology"]["events"] = tuple(rows)
    with pytest.raises(ValueError, match="lineage"): decode(raw)


def test_descriptor_does_not_claim_static_wfo_or_legacy_promotion():
    raw = descriptor(); assert validate_chronology_descriptor(raw)
    for key, value in [("bundle_fingerprint", "1" * 64), ("routes", ("all",)),
                       ("contract_code", True), ("legacy_registry_unchanged", False)]:
        broken = dict(raw); broken[key] = value
        with pytest.raises(ValueError): validate_chronology_descriptor(broken)


@pytest.mark.parametrize("method", ["run_ir_score", "run_ir_compact", "run_ir_audit"])
def test_unqualified_ir_routes_reject_chronology_before_preparation(method):
    root = Path(__file__).resolve().parents[2]
    source = (root / "rust/native_event/src/lib.rs").read_text()
    body = source.split("    fn " + method + "(", 1)[1].split("    fn ", 1)[0]
    assert body.index("session_chronology::require_legacy_route(&self.inner)?;") < body.index("signal.as_slice()")
