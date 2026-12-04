"""Synthetic native V2 facts only; no native import, execution, or saved packets."""
from copy import deepcopy

import numpy as np
import pytest

from quantbt.backends.native_chronology_prepared_trace import validate_prepared_chronology_trace


ID = 2**60 + 7
OPEN = (0, -1, 0.0)
PATH = (1, 0, 0.5)
CLOSE = (2, 2, 1.0)
OPENING = np.array([-20, -10, -1], dtype=np.int64)
CLOSING = np.array([-10, -1, 10], dtype=np.int64)


def retention(limit, retained, dropped=0):
    return dict(row_limit=limit, retained_rows=retained, dropped_rows=dropped,
                truncated=dropped > 0)


def order(event, kind, *, point=OPEN, fill=0, status=0, filled=0.0):
    return (event, fill, *point, kind, status, ID, 0, 1, 2, 1.0, 0.0, 100.0,
            0, 1, -1, ID + 2, ID + 3, 0, 0, ID + 1, filled, 0)


def recount(raw, *, dropped=0):
    trace = raw["chronology"]
    count = sum(1 + sum(len(rows) for rows in bar[1:]) for bar in trace["bars"])
    trace.update(retention(count if dropped else max(trace["row_limit"], count), count, dropped))


def packet():
    raw = dict(audit_complete=True, detail_retention=retention(64, 3),
               fill_count=1, event_count=2, liquidated=True, liquidation_bar=2,
               liquidation_reason=2, final_equity=0.0, terminal_state_v1=None)
    for name, values in {
        "fill_bar": [1], "fill_order_id": [ID], "fill_symbol": [0], "fill_side": [1],
        "fill_order_type": [2], "fill_reason": [2], "fill_ambiguity": [0],
        "event_bar": [1, 1], "event_kind": [0, 4], "event_status": [0, 1],
        "event_order_id": [ID, ID], "event_target_id": [-1, -1],
        "event_symbol": [0, 0], "event_reject_code": [0, 0],
    }.items():
        raw[name] = np.array(values, dtype=np.int64)
    for name, values in {
        "fill_qty": [1.0], "fill_price": [105.0], "fill_fee": [0.125],
        "funding": [0.0, 1.25, 0.0], "equity": [100.0, 98.0, 0.0],
        "initial_margin": [0.0, 5.0, 0.0], "maintenance_margin": [0.0, 0.5, 0.0],
        "positions": [0.0, 0.0, 1.0, -2.0, 0.0, 0.0], "final_positions": [0.0, 0.0],
    }.items():
        raw[name] = np.array(values, dtype=np.float64)
    raw["chronology"] = dict(retention(128, 0), bars=(
        (0, (), (), ()),
        (1, (
            (0, *OPEN, -10, -1, 0, 1, 0, 0),
            (1, *PATH, -10, -1, 1, 0, ID),
            (0, *PATH, -10, -1, 1, 2, 0, 1),
            (2, *CLOSE, -10, -1, 2, 1, 1.25, (1.0, -2.0), (100.0, 50.0)),
            (0, *CLOSE, -10, -1, 2, 2, 1, 1),
        ), ((0, ID + 1, 0, ID, -1, True, 0, 0, 0, 1),), (
            order(0, 0), order(1, 4, point=PATH, status=1, filled=1.0),
        )),
        (2, (
            (3, *OPEN, -1, 10, 0, 0, -2.0, 0.5, 2, (1.0, -2.0), (90.0, 60.0)),
            (0, *OPEN, -1, 10, 0, 0, 0, 0),
        ), (), ()),
    ))
    recount(raw)
    return raw


def validate(raw, **options):
    kwargs = dict(payload=raw, opening_ns=OPENING, closing_ns=CLOSING, n_symbols=2)
    kwargs.update(options)
    return validate_prepared_chronology_trace(raw["chronology"], **kwargs)


def facts(raw, section, rows, *, bar=1):
    bars = list(raw["chronology"]["bars"])
    row = list(bars[bar])
    row[section] = rows
    bars[bar] = tuple(row)
    raw["chronology"]["bars"] = tuple(bars)
    recount(raw)


def cell(raw, section, index, column, value, *, bar=1):
    rows = list(raw["chronology"]["bars"][bar][section])
    row = list(rows[index])
    row[column] = value
    rows[index] = tuple(row)
    facts(raw, section, tuple(rows), bar=bar)


def truncate_detail(raw, *, empty=False):
    for name in tuple(raw):
        if name.startswith("event_") and name != "event_count":
            raw[name] = raw[name][:0].copy()
        elif empty and name.startswith("fill_") and name != "fill_count":
            raw[name] = raw[name][:0].copy()
    kept = 0 if empty else 1
    raw["detail_retention"] = retention(kept, kept, 3 - kept)
    raw["audit_complete"] = False


def truncate_trace(raw):
    trace = raw["chronology"]
    bar = trace["bars"][1]
    trace["bars"] = (trace["bars"][0], (1, bar[1][:2], (), ()))
    recount(raw, dropped=9)
    raw["audit_complete"] = False


def test_all_record_kinds_exact_large_ids_negative_clocks_and_no_mutation():
    raw = packet()
    original = deepcopy(raw)
    assert validate(raw) is None
    assert raw["terminal_state_v1"] is None
    assert {row[0] for bar in raw["chronology"]["bars"] for row in bar[1]} == {0, 1, 2, 3}
    assert raw["chronology"] == original["chronology"]
    assert raw["chronology"]["bars"][2][1][0][8] == -2.0
    assert raw["chronology"]["bars"][1][2][0][1] == ID + 1
    for name, value in raw.items():
        if isinstance(value, np.ndarray):
            np.testing.assert_array_equal(value, original[name])


@pytest.mark.parametrize("detail_truncated", [False, True])
@pytest.mark.parametrize("trace_truncated", [False, True])
def test_both_retention_sinks_independently_preserve_available_facts(detail_truncated, trace_truncated):
    raw = packet()
    if detail_truncated:
        truncate_detail(raw)
    if trace_truncated:
        truncate_trace(raw)
    assert validate(raw) is None
    if detail_truncated or trace_truncated:
        raw["audit_complete"] = True
        with pytest.raises(ValueError, match="incomplete sinks"):
            validate(raw)


def test_whole_trace_with_no_retained_canonical_rows_does_not_invent_zero_counts():
    raw = packet()
    truncate_detail(raw, empty=True)
    assert validate(raw) is None
    assert len(raw["chronology"]["bars"]) == 3
    assert raw["chronology"]["bars"][1][1][2][7] == 2


@pytest.mark.parametrize("claim", [False, None])
def test_absent_trace_is_not_a_complete_audit(claim):
    raw = packet()
    raw.update(chronology=None, audit_complete=claim)
    assert validate(raw) is None
    raw["audit_complete"] = True
    with pytest.raises(ValueError, match="requires chronology"):
        validate(raw)


def test_absent_canonical_detail_cannot_support_a_complete_claim():
    raw = packet()
    raw["detail_retention"] = None
    with pytest.raises(ValueError, match="incomplete sinks"):
        validate(raw)
    raw["audit_complete"] = False
    assert validate(raw) is None


def test_zero_budget_and_missing_later_bars_witnesses_are_not_fabricated():
    raw = packet()
    truncate_detail(raw, empty=True)
    raw["chronology"] = dict(retention(0, 0, 13), bars=())
    assert validate(raw) is None
    raw["audit_complete"] = True
    with pytest.raises(ValueError):
        validate(raw)


def test_missing_bar_headers_cannot_hide_in_one_dropped_row():
    raw = packet()
    raw.update(audit_complete=False)
    raw["chronology"] = dict(retention(0, 0, 1), bars=())
    with pytest.raises(ValueError, match="missing bar rows"):
        validate(raw)


def test_truncated_trace_does_not_require_missing_phase_or_order_facts():
    raw = packet()
    truncate_trace(raw)
    assert validate(raw) is None
    cell(raw, 1, 1, 6, 3)
    recount(raw, dropped=9)
    with pytest.raises(ValueError, match="offsets"):
        validate(raw)


def test_partial_order_journal_does_not_claim_all_actual_fills_were_retained():
    raw = packet()
    first, bar, _ = raw["chronology"]["bars"]
    raw["chronology"]["bars"] = (first, (*bar[:3], bar[3][:1]))
    recount(raw, dropped=4)
    raw["audit_complete"] = False
    assert validate(raw) is None
    cell(raw, 3, 0, 2, 1)
    cell(raw, 3, 0, 3, 0)
    cell(raw, 3, 0, 4, 0.5)
    recount(raw, dropped=4)
    with pytest.raises(ValueError, match="retained order journal phase"):
        validate(raw)


@pytest.mark.parametrize("limit", [2**63, 2**64 - 1])
def test_native_usize_row_limits_use_the_full_unsigned_range(limit):
    raw = packet()
    raw["chronology"]["row_limit"] = limit
    raw["detail_retention"]["row_limit"] = limit
    assert validate(raw) is None


def test_native_usize_dropped_rows_are_not_narrowed_to_i64():
    raw = packet()
    recount(raw, dropped=2**64 - 1)
    raw["audit_complete"] = False
    assert validate(raw) is None


def test_incomplete_detail_uses_global_bounds_not_retained_lengths_for_exact_offsets():
    raw = packet()
    truncate_detail(raw, empty=True)
    raw.update(event_count=ID + 4, fill_count=ID + 2)
    raw["detail_retention"] = retention(0, 0, 2 * ID + 6)
    raw["chronology"]["bars"] = ((1, ((1, *PATH, -10, -1, ID, ID, ID),), (), ()),)
    recount(raw, dropped=10)
    assert validate(raw) is None
    row = raw["chronology"]["bars"][0][1][0]
    assert type(row[6]) is int and row[6] == ID


@pytest.mark.parametrize("name,value", [
    ("row_limit", -1), ("row_limit", True), ("row_limit", 2**64), ("row_limit", 1),
    ("retained_rows", 12), ("retained_rows", 13.0), ("retained_rows", False),
    ("dropped_rows", -1), ("dropped_rows", True), ("dropped_rows", 1),
    ("truncated", 1), ("truncated", True),
])
def test_trace_retention_exact_types_serialized_rows_and_consistency(name, value):
    raw = packet()
    raw["chronology"][name] = value
    with pytest.raises(ValueError):
        validate(raw)


def test_drops_require_budget_exhaustion_even_without_a_complete_claim():
    raw = packet()
    raw["audit_complete"] = False
    raw["chronology"].update(dropped_rows=1, truncated=True)
    with pytest.raises(ValueError, match="exhausted"):
        validate(raw)


@pytest.mark.parametrize("sink", ["chronology", "detail_retention"])
@pytest.mark.parametrize("defect", ["unknown", "missing", "rows"])
def test_exact_retention_fields_and_both_serialized_row_totals(sink, defect):
    raw = packet()
    if defect == "unknown":
        raw[sink]["extra"] = 0
    elif defect == "missing":
        del raw[sink]["dropped_rows"]
    else:
        raw[sink]["retained_rows"] += 1
    with pytest.raises(ValueError):
        validate(raw)


@pytest.mark.parametrize("section", [1, 2, 3])
@pytest.mark.parametrize("replacement", [None, [], ""])
def test_bar_sinks_are_exact_tuples_not_omission_sentinels(section, replacement):
    raw = packet()
    bars = list(raw["chronology"]["bars"])
    row = list(bars[1])
    row[section] = replacement
    bars[1] = tuple(row)
    raw["chronology"]["bars"] = tuple(bars)
    with pytest.raises(ValueError, match="fact tuples"):
        validate(raw)


@pytest.mark.parametrize("defect", ["list", "bar_width", "extra_bar", "missing_bar", "reverse", "duplicate"])
def test_whole_trace_bar_shape_sequence_and_omissions(defect):
    raw = packet()
    bars = raw["chronology"]["bars"]
    if defect == "list":
        raw["chronology"]["bars"] = list(bars)
    elif defect == "bar_width":
        raw["chronology"]["bars"] = (bars[0] + ((),), *bars[1:])
    else:
        raw["chronology"]["bars"] = {
            "extra_bar": (*bars, (3, (), (), ())), "missing_bar": bars[1:],
            "reverse": bars[::-1], "duplicate": (bars[0], bars[1], bars[1]),
        }[defect]
        recount(raw)
    with pytest.raises(ValueError):
        validate(raw)


@pytest.mark.parametrize("value", [True, -1, 3, 1.0])
def test_bar_indices_are_strict_in_range_integers(value):
    raw = packet()
    bars = raw["chronology"]["bars"]
    raw["chronology"]["bars"] = (bars[0], (value, *bars[1][1:]), bars[2])
    with pytest.raises(ValueError):
        validate(raw)


@pytest.mark.parametrize("section,index", [(1, 0), (1, 1), (1, 3), (2, 0), (3, 0)])
@pytest.mark.parametrize("extra", [False, True])
def test_versioned_rows_reject_missing_and_extra_cells(section, index, extra):
    raw = packet()
    rows = list(raw["chronology"]["bars"][1][section])
    rows[index] = (*rows[index], 0) if extra else rows[index][:-1]
    facts(raw, section, tuple(rows))
    with pytest.raises(ValueError, match="row fields"):
        validate(raw)


@pytest.mark.parametrize("index,column,value", [
    (0, 0, True), (0, 0, 4), (0, 1, True), (0, 2, 0), (0, 3, 0), (0, 3, 1.0),
    (0, 4, -11), (0, 4, -(2**63)), (0, 5, 0), (0, 5, float(-1)),
    (0, 6, -1), (0, 7, 3), (0, 8, True), (0, 9, 1),
    (1, 1, 3), (1, 2, -1), (1, 3, -0.1), (1, 3, 1.1), (1, 3, float("nan")),
    (1, 6, 0), (1, 6, 3), (1, 7, 1), (1, 8, float(ID)), (1, 8, -1),
    (1, 8, np.int64(ID)), (1, 3, np.float64(0.5)),
    (2, 6, 0), (2, 7, 1), (2, 8, 1), (2, 9, 2),
    (3, 8, 1), (3, 8, float("inf")), (3, 9, (1.0,)),
    (3, 9, (1.0, float("nan"))), (3, 10, (100.0, 0.0)), (3, 10, (100.0, 50)),
])
def test_record_geometry_clocks_offsets_vectors_and_units(index, column, value):
    raw = packet()
    cell(raw, 1, index, column, value)
    with pytest.raises(ValueError):
        validate(raw)


@pytest.mark.parametrize("name,value", [
    ("opening_ns", (-20, -10, -(2**63))), ("closing_ns", (-10, -1, -(2**63))),
    ("opening_ns", (-20, -11, -1)), ("opening_ns", (-20, -10)),
    ("closing_ns", (-10, -1, -1)), ("opening_ns", (-20, -10, -1.0)),
    ("opening_ns", (-20, True, -1)),
])
def test_caller_clock_shape_bounds_and_nat_are_validated(name, value):
    with pytest.raises(ValueError):
        validate(packet(), **{name: value})


def test_complete_spans_extras_and_journal_phases_cannot_be_omitted():
    for removed in (0, 2, 4):
        raw = packet()
        rows = raw["chronology"]["bars"][1][1]
        facts(raw, 1, rows[:removed] + rows[removed + 1:])
        with pytest.raises(ValueError):
            validate(raw)
    raw = packet()
    cell(raw, 3, 1, 4, 0.75)
    with pytest.raises(ValueError, match="phase coverage"):
        validate(raw)


def test_order_at_exclusive_span_end_cannot_use_the_earlier_phase():
    raw = packet()
    cell(raw, 3, 1, 2, OPEN[0])
    cell(raw, 3, 1, 3, OPEN[1])
    cell(raw, 3, 1, 4, OPEN[2])
    with pytest.raises(ValueError, match="phase coverage"):
        validate(raw)


@pytest.mark.parametrize("defect", ["missing_funding", "missing_liquidation", "amount", "duplicate", "phase"])
def test_funding_and_liquidation_support_is_required_for_a_whole_trace(defect):
    raw = packet()
    rows = raw["chronology"]["bars"][1][1]
    if defect == "missing_funding":
        facts(raw, 1, rows[:3] + rows[4:])
    elif defect == "missing_liquidation":
        facts(raw, 1, raw["chronology"]["bars"][2][1][1:], bar=2)
    elif defect == "amount":
        cell(raw, 1, 3, 8, 1.5)
    elif defect == "duplicate":
        facts(raw, 1, (*rows[:4], rows[3], rows[4]))
    else:
        cell(raw, 1, 3, 1, 1)
    with pytest.raises(ValueError):
        validate(raw)


def test_zero_funding_does_not_require_a_synthetic_posting():
    raw = packet()
    raw["funding"][1] = 0.0
    rows = raw["chronology"]["bars"][1][1]
    facts(raw, 1, rows[:3] + rows[4:])
    assert validate(raw) is None


@pytest.mark.parametrize("column,value", [
    (8, float("nan")), (9, -0.1), (10, 0), (10, 1), (11, (1.0,)),
    (12, (90.0, float("inf"))), (12, (0.0, 60.0)),
])
def test_liquidation_witness_values_and_reason_must_match(column, value):
    raw = packet()
    cell(raw, 1, 0, column, value, bar=2)
    with pytest.raises(ValueError):
        validate(raw)


@pytest.mark.parametrize("name,index", [("equity", 2), ("initial_margin", 2),
                                       ("maintenance_margin", 2), ("positions", 4)])
def test_liquidation_projection_is_a_declared_zero_fact_not_recomputed(name, index):
    raw = packet()
    raw[name][index] = 1.0
    with pytest.raises(ValueError, match="liquidation projection"):
        validate(raw)


@pytest.mark.parametrize("column,value", [
    (0, True), (0, 1), (1, -2), (1, float(ID)), (2, 5), (3, float(ID)),
    (4, -2), (5, 1), (6, 1), (7, -1), (8, -1), (9, 0), (9, 3),
])
def test_command_dispositions_keep_exact_identity_status_and_spans(column, value):
    raw = packet()
    cell(raw, 2, 0, column, value)
    with pytest.raises(ValueError):
        validate(raw)


def test_unsupported_command_action_is_preserved_only_with_explicit_native_rejection():
    raw = packet()
    raw["event_kind"][0] = 7
    raw["event_status"][0] = 3
    raw["event_order_id"][0] = ID + 2
    raw["event_reject_code"][0] = 6
    facts(raw, 3, raw["chronology"]["bars"][1][3][1:])
    facts(raw, 2, ((0, ID + 1, -9, ID + 2, -1, False, 6, 0, 0, 1),))
    assert validate(raw) is None
    cell(raw, 2, 0, 6, 3)
    with pytest.raises(ValueError, match="unsupported action"):
        validate(raw)


@pytest.mark.parametrize("canonical_retained", [True, False])
def test_rejected_command_cannot_contradict_accepted_submit(canonical_retained):
    raw = packet()
    if not canonical_retained:
        truncate_detail(raw, empty=True)
    facts(raw, 2, ((0, ID + 1, 0, ID, -1, False, 6, 0, 0, 1),))
    with pytest.raises(ValueError, match="rejected command/accepted order"):
        validate(raw)


@pytest.mark.parametrize("column,value", [(7, ID + 10), (5, 3), (8, 1)])
def test_non_fill_order_journal_reconciles_canonical_event(column, value):
    raw = packet()
    cell(raw, 3, 0, column, value)
    with pytest.raises(ValueError, match="journal.*identity"):
        validate(raw)


@pytest.mark.parametrize("column,value", [
    (0, -1), (0, 2), (1, 1), (2, True), (3, 0), (4, float("nan")),
    (5, 8), (6, 4), (7, -1), (7, float(ID)), (8, 2), (9, True), (9, 0),
    (10, 4), (11, 0.0), (11, float("inf")), (12, -1.0), (13, 0.0),
    (14, 4), (15, 2), (16, -2), (17, float(ID)), (18, True), (19, 3),
    (20, 2), (21, -2), (22, -1.0), (22, 1.1), (23, 9),
])
def test_order_journal_exact_geometry_enums_ids_and_quantities(column, value):
    raw = packet()
    cell(raw, 3, 0, column, value)
    with pytest.raises(ValueError):
        validate(raw)


@pytest.mark.parametrize("kind,status", [(0, 1), (1, 0), (2, 1), (3, 2),
                                        (4, 3), (5, 0), (6, 2), (7, 0)])
def test_order_transition_status_pairs_cannot_be_invented(kind, status):
    raw = packet()
    cell(raw, 3, 0, 5, kind)
    cell(raw, 3, 0, 6, status)
    with pytest.raises(ValueError, match="transition/status"):
        validate(raw)


@pytest.mark.parametrize("name,index,value", [
    ("event_order_id", 1, ID + 1), ("event_symbol", 1, 1), ("event_kind", 1, 3),
    ("fill_order_id", 0, ID + 1), ("fill_side", 0, -1), ("fill_symbol", 0, 1),
    ("fill_qty", 0, 0.5), ("fill_order_type", 0, 3), ("event_status", 1, 0),
])
def test_native_fills_events_and_order_fill_facts_reconcile(name, index, value):
    raw = packet()
    raw[name][index] = value
    with pytest.raises(ValueError):
        validate(raw)


@pytest.mark.parametrize("defect", ["missing", "duplicate", "quantity", "event", "order"])
def test_order_fill_facts_are_unique_complete_and_exact(defect):
    raw = packet()
    rows = raw["chronology"]["bars"][1][3]
    if defect == "missing":
        facts(raw, 3, rows[:1])
    elif defect == "duplicate":
        facts(raw, 3, (*rows, rows[1]))
    else:
        column, value = {"quantity": (22, 0.5), "event": (0, 0), "order": (7, ID + 1)}[defect]
        cell(raw, 3, 1, column, value)
    with pytest.raises(ValueError):
        validate(raw)


def test_overlapping_facts_still_reconcile_when_either_sink_is_incomplete():
    raw = packet()
    truncate_detail(raw)
    cell(raw, 3, 1, 22, 0.5)
    with pytest.raises(ValueError, match="actual fill identity"):
        validate(raw)
    raw = packet()
    raw["audit_complete"] = False
    cell(raw, 1, 3, 8, 2.0)
    recount(raw, dropped=1)
    with pytest.raises(ValueError, match="funding posting"):
        validate(raw)


def test_available_full_sidecar_totals_cannot_hide_unknown_detail_rows():
    raw = packet()
    truncate_detail(raw, empty=True)
    raw["event_count"] = 3
    raw["detail_retention"] = retention(0, 0, 4)
    with pytest.raises(ValueError, match="canonical totals"):
        validate(raw)


def test_whole_output_row_limit_replaces_old_tuple_and_cell_caps():
    raw = packet()
    for name, value in tuple(raw.items()):
        if isinstance(value, np.ndarray):
            if name.startswith(("fill_", "event_")):
                raw[name] = value[:0].copy()
            elif name != "final_positions":
                raw[name] = value[:2 if name == "positions" else 1].copy()
    raw.update(fill_count=0, event_count=0, liquidated=False, liquidation_bar=-1,
               liquidation_reason=0, detail_retention=retention(0, 0), final_equity=100.0)
    rows = ((0, *OPEN, -20, -10, 0, 0, 0, 0),) * 100_001
    raw["chronology"] = dict(retention(100_002, 100_002), bars=((0, rows, (), ()),))
    assert validate(raw, opening_ns=(-20,), closing_ns=(-10,)) is None
