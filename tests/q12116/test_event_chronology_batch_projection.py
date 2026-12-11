"""Synthetic detached batch DTO checks, never a native/account/JIT execution."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
import importlib.util
from pathlib import Path
import pickle
import sys
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from .test_event_chronology_rust_projection import (
    CLOSE, LARGE_ID, OPEN, cold, disposition, fact, journal_payload, step_payload, views_payload,
)


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def batch(cold, monkeypatch):
    name = cold.wire.__package__ + ".native_event_chronology_batch"
    spec = importlib.util.spec_from_file_location(
        name, ROOT / "src/quantbt/backends/native_event_chronology_batch.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return NS(cold=cold, module=module)


def expected_cells(rows):
    total = 6
    for row in rows:
        step, orders, journal = row["step"], row["orders"], row["journal"]
        wire = step["chronology"]
        total += 3 + 43 + len(step["base"]["positions"])
        total += 10 * len(wire["fills"]) + 7 * len(wire["events"])
        for record in wire["records"]:
            total += 1 + len(record)
            total += sum(len(value) for value in record if isinstance(value, (tuple, list)))
        total += 5 + 15 * len(orders["active_orders"]) + 11 * len(orders["command_dispositions"])
        total += 4 + 25 * len(journal["records"])
    return total


def fixture(batch, counts=(1, 1), *, first=1, semantic=5, path="OHLC"):
    cold = batch.cold
    size = max(1, first + len(counts) + 1)
    idx = pd.to_datetime([(bar + 1) * 10 for bar in range(size)], unit="ns", utc=True)
    profile = cold.contract.ChronologicalOHLCV1(tuple(bar * 10 for bar in range(size)), path)
    rows = []
    cursor = semantic
    event_cursor, fill_cursor = 80, 40
    for local, count in enumerate(counts):
        bar = first + local
        identifiers = tuple(LARGE_ID + bar * 100 + index for index in range(count))
        sources = tuple(LARGE_ID + 10000 + bar * 100 + index for index in range(count))
        events = tuple((0, 0, code, -1, 0, 0) for code in identifiers)
        events += tuple((4, 1, code, -1, 0, 0) for code in identifiers)
        fills = tuple((code, 0, 1, 1.0, 100.0, 0.04, 0, 0, 0) for code in identifiers)
        step = step_payload(cold, bar=bar, events=events, fills=fills, semantic=cursor,
                            event_begin=event_cursor, fill_begin=fill_cursor, fee=0.04 * count)
        step["chronology"]["path"] = path
        orders = views_payload(cold, tuple(
            disposition(index, source, 0, code)
            for index, (source, code) in enumerate(zip(sources, identifiers))
        ), bar=bar)
        records = tuple(fact(index, 0, code, source=source)
                        for index, (source, code) in enumerate(zip(sources, identifiers)))
        records += tuple(fact(count + index, 4, code, source=source, fill=index,
                              status=1, filled=1.0)
                         for index, (source, code) in enumerate(zip(sources, identifiers)))
        journal = journal_payload(cold, records, bar=bar)
        rows.append(dict(step=step, orders=orders, journal=journal))
        cursor += len(events)
        event_cursor += len(events)
        fill_cursor += len(fills)
    rows = tuple(rows)
    payload = dict(schema=batch.module.BATCH_SCHEMA,
                   bundle_fingerprint=cold.generated.CHRONOLOGY_BUNDLE_FINGERPRINT,
                   first_bar=first, next_bar=first + len(counts),
                   tuple_cells=expected_cells(rows), steps=rows)
    options = dict(first_bar=first, command_counts=tuple(counts), profile=profile, idx=idx,
                   n_symbols=1, semantic_event_begin=semantic)
    return NS(payload=payload, options=options)


def decode(batch, value, **options):
    return batch.module.decode_chronological_batch_v1(
        value.payload, **{**value.options, **options})


def active_rows(count):
    return tuple((LARGE_ID + 100000 + index, 0, 1, 1, 1.0, 50.0, 0.0,
                  0, 0, -1, -1, -1, 0, 0) for index in range(count))


def test_full_batch_contains_existing_frozen_dtos_and_exact_native_cells(cold, batch):
    value = fixture(batch)
    original = deepcopy(value.payload)
    result = decode(batch, value)
    assert isinstance(result, batch.module.ChronologyBatchV1)
    assert (result.first_bar, result.next_bar, result.tuple_cells) == (1, 3, 310)
    assert isinstance(result.steps, tuple) and len(result.steps) == 2
    for index, row in enumerate(result.steps):
        assert isinstance(row, batch.module.ChronologyBatchRowV1)
        assert isinstance(row.step, cold.wire.ChronologyStepSnapshotV1)
        assert isinstance(row.orders, cold.views.ChronologyOrderViewsV1)
        assert isinstance(row.journal, cold.journal.ChronologyOrderJournalV1)
        assert row.step.bar_index == row.orders.bar_index == row.journal.bar_index == index + 1
        assert row.step.semantic_event_begin == 5 + 2 * index
        assert row.step.semantic_event_end == 7 + 2 * index
        assert row.step.fills[0][0] == LARGE_ID + (index + 1) * 100
        assert type(row.step.fills[0][0]) is int
        assert row.orders.command_dispositions[0][1] == LARGE_ID + 10100 + 100 * index
        assert row.journal.records[-1][21] == row.orders.command_dispositions[0][1]
        assert row.step.base_values()["equity"] == 731.125
        assert row.step.base_values()["fee"] == row.step.fills[0][5] == 0.04
    assert value.payload == original
    assert pickle.loads(pickle.dumps(result)) == deepcopy(result) == result
    with pytest.raises(FrozenInstanceError):
        result.next_bar = 4
    with pytest.raises(FrozenInstanceError):
        result.steps[0].step = None
    with pytest.raises(FrozenInstanceError):
        result.steps[0].journal.records = ()


def test_per_bar_counts_include_requested_empty_views_and_journal(batch):
    value = fixture(batch, counts=(1, 0, 2))
    result = decode(batch, value)
    assert result.tuple_cells == 462
    assert tuple(len(row.orders.command_dispositions) for row in result.steps) == (1, 0, 2)
    empty = result.steps[1]
    assert empty.step.fills == empty.step.events == ()
    assert empty.orders.active_orders == empty.orders.command_dispositions == empty.journal.records == ()
    assert empty.step.base_values()["positions"] == (1.0,)
    assert empty.step.semantic_event_begin == empty.step.semantic_event_end == 7
    assert result.steps[2].step.semantic_event_begin == 7


@pytest.mark.parametrize("count", (1, 16))
def test_nonempty_chunk_of_empty_steps_accepts_first_and_maximum_sizes(batch, count):
    value = fixture(batch, counts=(0,) * count, first=0, semantic=0)
    result = decode(batch, value)
    assert (result.first_bar, result.next_bar) == (0, count)
    assert result.tuple_cells == 6 + 67 * count
    assert all(row.step.fills == row.step.events == row.journal.records == () for row in result.steps)


@pytest.mark.parametrize("counts", ((), (0,) * 17, [0], (True,), (-1,), (1.0,), (np.int64(1),)))
def test_invalid_command_roster_is_not_coerced_or_silently_shortened(batch, counts):
    value = fixture(batch, counts=(0,))
    with pytest.raises(ValueError):
        decode(batch, value, command_counts=counts)


@pytest.mark.parametrize("counts", ((4096,), (2048, 2048)))
def test_exact_command_row_cap_accepts_prior_liquidation_unprocessed_rosters(batch, counts):
    value = fixture(batch, counts=(0,) * len(counts), first=2)
    for local, row in enumerate(value.payload["steps"]):
        liquidated(row, bar=2 + local, phase=OPEN, previous=True)
        row["step"]["base"]["liquidation_bar"] = 1
    value.options["command_counts"] = counts
    result = decode(batch, value)
    assert result.next_bar == 2 + len(counts)
    assert all(row.orders.command_dispositions == () for row in result.steps)


@pytest.mark.parametrize("counts", ((4097,), (2048, 2049), (4096, 1)))
def test_aggregate_command_row_cap_rejects_before_any_child_decode(batch, monkeypatch, counts):
    value = fixture(batch, counts=(0,) * len(counts))
    before = deepcopy(value.payload)

    def forbidden(*args, **kwargs):
        pytest.fail("over-cap command roster reached a child decoder")

    monkeypatch.setattr(batch.module, "decode_chronological_step_v1", forbidden)
    with pytest.raises(ValueError, match="command rows exceed 4096"):
        decode(batch, value, command_counts=counts)
    assert value.payload == before


@pytest.mark.parametrize("name,content", (
    ("schema", "other"), ("bundle_fingerprint", "0" * 64),
    ("first_bar", True), ("first_bar", 0), ("next_bar", 2), ("next_bar", 4),
    ("next_bar", 3.0), ("tuple_cells", True), ("tuple_cells", 310.0),
    ("tuple_cells", 309), ("tuple_cells", 311), ("tuple_cells", 5),
    ("tuple_cells", 100001), ("steps", []), ("steps", None),
))
def test_root_schema_frontier_types_and_claimed_cells_fail_closed(batch, name, content):
    value = fixture(batch)
    value.payload[name] = content
    before = deepcopy(value.payload)
    with pytest.raises(ValueError):
        decode(batch, value)
    assert value.payload == before


@pytest.mark.parametrize("where", ("root", "row"))
@pytest.mark.parametrize("operation", ("extra", "missing", "not_mapping"))
def test_root_and_wrapper_have_exact_fields(batch, where, operation):
    value = fixture(batch)
    target = value.payload if where == "root" else value.payload["steps"][0]
    if operation == "extra":
        target["extra"] = None
    elif operation == "missing":
        target.pop("schema" if where == "root" else "orders")
    elif where == "root":
        value.payload = ()
    else:
        value.payload["steps"] = ((), value.payload["steps"][1])
    with pytest.raises(ValueError, match="fields"):
        decode(batch, value)


@pytest.mark.parametrize("length", (0, 1, 3))
def test_committed_prefix_or_extra_rows_are_never_returned_as_success(batch, length):
    value = fixture(batch)
    rows = value.payload["steps"]
    value.payload["steps"] = rows[:length] if length < 3 else (*rows, rows[-1])
    with pytest.raises(ValueError, match="complete batch"):
        decode(batch, value)


@pytest.mark.parametrize("position", (0, 1))
@pytest.mark.parametrize("defect", ("cursor", "bar", "path", "clock", "view_bar", "journal_bar"))
def test_each_row_must_match_its_clock_and_sequential_semantic_cursor(batch, position, defect):
    value = fixture(batch)
    row = value.payload["steps"][position]
    wire = row["step"]["chronology"]
    if defect == "cursor":
        wire["semantic_event_begin"] += 1
        wire["semantic_event_end"] += 1
    elif defect == "bar":
        wire["bar_index"] += 1
    elif defect == "path":
        wire["path"] = "OLHC"
    elif defect == "clock":
        record = list(wire["records"][0])
        record[4] += 1
        wire["records"] = (tuple(record),)
    else:
        row["orders" if defect == "view_bar" else "journal"]["bar_index"] += 1
    with pytest.raises(ValueError):
        decode(batch, value)


def test_unsigned_semantic_cursor_is_exact_across_all_rows(batch):
    maximum = batch.cold.wire.U64_MAX
    value = fixture(batch, semantic=maximum - 4)
    result = decode(batch, value)
    assert result.steps[0].step.semantic_event_begin == maximum - 4
    assert result.steps[-1].step.semantic_event_end == maximum
    value.payload["steps"][-1]["step"]["chronology"]["semantic_event_end"] = maximum + 1
    with pytest.raises(ValueError):
        decode(batch, value)


@pytest.mark.parametrize("name,content", (
    ("first_bar", True), ("first_bar", -1), ("first_bar", 4),
    ("n_symbols", 0), ("n_symbols", True),
    ("semantic_event_begin", None), ("semantic_event_begin", True),
    ("semantic_event_begin", -1), ("semantic_event_begin", 2**64),
    ("profile", None), ("idx", (10, 20, 30, 40)),
))
def test_request_units_profile_and_calendar_cannot_be_inferred(batch, name, content):
    value = fixture(batch)
    with pytest.raises(ValueError):
        decode(batch, value, **{name: content})


@pytest.mark.parametrize("defect", ("naive", "length", "nat", "overlap", "opening", "closing"))
def test_window_profile_calendar_identity_and_interval_geometry_are_required(batch, defect):
    value = fixture(batch)
    idx, profile = value.options["idx"], value.options["profile"]
    if defect == "naive":
        value.options["idx"] = idx.tz_localize(None)
    elif defect == "length":
        value.options["idx"] = idx[:-1]
    elif defect == "nat":
        dates = list(idx)
        dates[1] = pd.NaT
        value.options["idx"] = pd.DatetimeIndex(dates)
    elif defect in {"overlap", "opening"}:
        opening = list(profile.opening_ns)
        opening[1] = 9 if defect == "overlap" else 11
        value.options["profile"] = batch.cold.contract.ChronologicalOHLCV1(tuple(opening), "OHLC")
    else:
        dates = list(idx)
        dates[1] = pd.Timestamp(21, unit="ns", tz="UTC")
        value.options["idx"] = pd.DatetimeIndex(dates)
    with pytest.raises(ValueError):
        decode(batch, value)


@pytest.mark.parametrize("prior", (pd.NaT, pd.Timestamp(11, unit="ns", tz="UTC")))
def test_window_checks_the_immediately_prior_closing_boundary(batch, prior):
    value = fixture(batch)
    dates = list(value.options["idx"])
    dates[value.options["first_bar"] - 1] = prior
    value.options["idx"] = pd.DatetimeIndex(dates)
    with pytest.raises(ValueError):
        decode(batch, value)


def test_huge_calendar_suffix_is_not_iterated_or_converted_per_chunk(batch, monkeypatch):
    first, size = 40000, 100000
    value = fixture(batch, first=first)
    expected = decode(batch, value)
    frontier = first + len(value.options["command_counts"])

    class GuardedOpenings(tuple):
        def __iter__(self):
            assert not getattr(self, "armed", False), "full opening calendar was rescanned"
            return super().__iter__()

        def __getitem__(self, key):
            if getattr(self, "armed", False):
                assert type(key) is int and first <= key < frontier, "opening outside requested chunk"
                self.reads.append(key)
            return super().__getitem__(key)

    profile = batch.cold.contract.ChronologicalOHLCV1(tuple(range(0, size * 10, 10)), "OHLC")
    # Construction normalizes to a plain tuple. Instrument the stored
    # observations to measure each chunk's access after admission.
    openings = GuardedOpenings(profile.opening_ns)
    openings.reads = []
    object.__setattr__(profile, "opening_ns", openings)
    openings.armed = True
    idx = pd.to_datetime(np.arange(1, size + 1, dtype=np.int64) * 10, unit="ns", utc=True)
    value.options.update(profile=profile, idx=idx)
    index_reads, conversions = [], []
    original_getitem = pd.DatetimeIndex.__getitem__
    original_as_unit = pd.DatetimeIndex.as_unit

    def bounded_getitem(self, key):
        if self is idx:
            if isinstance(key, slice):
                assert (key.start, key.stop, key.step) == (first, frontier, None)
                index_reads.append((key.start, key.stop, key.step))
            else:
                assert key == first - 1, "closing boundary outside requested chunk"
                index_reads.append(key)
        return original_getitem(self, key)

    def bounded_as_unit(self, unit, *args, **kwargs):
        assert self is not idx, "whole closing calendar was converted"
        conversions.append((len(self), unit))
        return original_as_unit(self, unit, *args, **kwargs)

    monkeypatch.setattr(pd.DatetimeIndex, "__getitem__", bounded_getitem)
    monkeypatch.setattr(pd.DatetimeIndex, "as_unit", bounded_as_unit)
    assert decode(batch, value) == expected
    assert index_reads == [(first, frontier, None), first - 1]
    assert conversions == [(frontier - first, "ns")]
    assert set(openings.reads) == set(range(first, frontier))
    assert len(openings.reads) == 2 * (frontier - first)


def test_exact_alternate_path_and_calendar_units_are_normalized_without_aliases(batch):
    value = fixture(batch, path="OLHC")
    value.options["idx"] = value.options["idx"].tz_convert("Asia/Tokyo")
    result = decode(batch, value)
    assert all(row.step.path == "OLHC" for row in result.steps)
    assert result.steps[0].step.records[0][4:6] == (10, 20)


@pytest.mark.parametrize("field", ("positions", "fills", "events", "active_orders", "command_dispositions", "journal"))
def test_batch_requires_all_detailed_captures_even_when_the_row_is_empty(batch, field):
    value = fixture(batch, counts=(0,))
    row = value.payload["steps"][0]
    if field == "positions":
        row["step"]["base"][field] = None
    elif field in {"fills", "events"}:
        row["step"]["chronology"][field] = None
    elif field == "journal":
        row["journal"]["records"] = None
    else:
        row["orders"][field] = None
    with pytest.raises(ValueError):
        decode(batch, value)


@pytest.mark.parametrize("child", ("step", "orders", "journal"))
def test_each_existing_decoder_still_enforces_its_own_schema(batch, child):
    value = fixture(batch)
    row = value.payload["steps"][1]
    target = row[child]["chronology"] if child == "step" else row[child]
    target["schema"] = "unqualified-v2"
    with pytest.raises(ValueError):
        decode(batch, value)


def test_command_counts_and_missing_actual_fill_facts_fail_without_partial_results(batch):
    value = fixture(batch)
    value.payload["steps"][1]["orders"]["command_dispositions"] = ()
    with pytest.raises(ValueError, match="complete command"):
        decode(batch, value)
    value = fixture(batch)
    row = value.payload["steps"][1]
    row["journal"]["records"] = row["journal"]["records"][:-1]
    before = deepcopy(value.payload)
    with pytest.raises(ValueError, match="fill facts"):
        decode(batch, value)
    assert value.payload == before


def liquidated(row, *, bar, phase, previous=False):
    base, wire = row["step"]["base"], row["step"]["chronology"]
    base.update(equity=0.0, positions=[0.0], initial_margin=0.0, maintenance_margin=0.0,
                liquidated=True, liquidation_bar=bar - 1 if previous else bar, liquidation_reason=2)
    if previous:
        return
    witness = (3, *phase, bar * 10, (bar + 1) * 10, 0, 0,
               -2.0, 0.5, 2, [1.0], [100.0])
    span = (0, *phase, bar * 10, (bar + 1) * 10, 0, 0, 0, 0)
    wire.update(records=(witness, span), semantic_extra_count=1, semantic_event_count=1,
                semantic_event_end=wire["semantic_event_begin"] + 1)


def test_opening_and_prior_liquidation_allow_exact_unprocessed_command_rosters(batch):
    value = fixture(batch, counts=(0, 0))
    first, second = value.payload["steps"]
    liquidated(first, bar=1, phase=OPEN)
    liquidated(second, bar=2, phase=OPEN, previous=True)
    second["step"]["chronology"].update(semantic_event_begin=6, semantic_event_end=6)
    value.options["command_counts"] = (4, 3)
    value.payload["tuple_cells"] = expected_cells(value.payload["steps"])
    result = decode(batch, value)
    assert tuple(row.orders.command_dispositions for row in result.steps) == ((), ())
    assert result.steps[0].step.records[0][8] == -2.0
    assert result.steps[0].step.semantic_event_end == result.steps[1].step.semantic_event_begin == 6
    assert result.steps[1].step.base_values()["liquidation_bar"] == 1


def test_close_liquidation_does_not_excuse_lost_command_dispositions(batch):
    value = fixture(batch, counts=(0,))
    liquidated(value.payload["steps"][0], bar=1, phase=CLOSE)
    value.options["command_counts"] = (1,)
    value.payload["tuple_cells"] = expected_cells(value.payload["steps"])
    with pytest.raises(ValueError, match="complete command"):
        decode(batch, value)


def test_normalized_nested_vectors_active_rows_and_all_wrappers_have_exact_cells(batch):
    value = fixture(batch, counts=(1,))
    row = value.payload["steps"][0]
    row["step"]["base"].update(positions=[1.0, -2.0], funding=3.0, total_funding=3.0)
    wire = row["step"]["chronology"]
    wire.update(records=(
        (0, *OPEN, 10, 20, 0, 2, 0, 1),
        (2, *CLOSE, 10, 20, 2, 1, 3.0, [1.0, -2.0], [100.0, 50.0]),
        (0, *CLOSE, 10, 20, 2, 2, 1, 1),
    ), semantic_extra_count=1, semantic_event_count=3, semantic_event_end=8)
    row["orders"]["active_orders"] = active_rows(1)
    value.options["n_symbols"] = 2
    value.payload["tuple_cells"] = expected_cells(value.payload["steps"])
    result = decode(batch, value)
    assert result.tuple_cells == 201
    assert result.steps[0].step.records[1][9:] == ((1.0, -2.0), (100.0, 50.0))
    assert result.steps[0].orders.active_orders == active_rows(1)
    frozen = deepcopy(result)
    wire["records"][1][9][0] = 999.0
    wire["records"][1][10][1] = 999.0
    row["step"]["base"]["positions"][0] = 999.0
    row["orders"].clear()
    row["journal"].clear()
    row["step"]["base"].clear()
    value.payload.clear()
    assert result == frozen
    assert pickle.loads(pickle.dumps(result)) == result
    copy = result.steps[0].step.base_values()
    copy["positions"] = (42.0,)
    assert result.steps[0].step.base_values()["positions"] == (1.0, -2.0)


def test_combined_exact_budget_boundary_accepts_without_truncating_each_child(batch):
    value = fixture(batch)
    for row in value.payload["steps"]:
        row["orders"]["active_orders"] = active_rows(3323)
    value.payload["tuple_cells"] = expected_cells(value.payload["steps"])
    assert value.payload["tuple_cells"] == 100000
    result = decode(batch, value)
    assert result.tuple_cells == 100000
    assert tuple(len(row.orders.active_orders) for row in result.steps) == (3323, 3323)


def test_combined_overflow_rejects_even_when_every_existing_child_is_bounded(batch):
    value = fixture(batch)
    for index, row in enumerate(value.payload["steps"]):
        row["orders"]["active_orders"] = active_rows(3323 + index)
    assert expected_cells(value.payload["steps"]) == 100015
    value.payload["tuple_cells"] = 100000
    before = deepcopy(value.payload)
    with pytest.raises(ValueError, match="combined batch tuple-cell budget"):
        decode(batch, value)
    assert value.payload == before
    assert len(value.payload["steps"][1]["orders"]["active_orders"]) == 3324


def test_batch_decodes_each_child_once_with_explicit_full_retention(batch, monkeypatch):
    value = fixture(batch)
    calls = []
    for name in ("decode_chronological_step_v1", "decode_chronological_order_views_v1",
                 "decode_chronological_order_journal_v1"):
        original = getattr(batch.module, name)

        def record(payload, _name=name, _original=original, **options):
            calls.append((_name, options.copy()))
            return _original(payload, **options)

        monkeypatch.setattr(batch.module, name, record)
    result = decode(batch, value)
    assert len(calls) == 6 and len(result.steps) == 2
    steps = [options for name, options in calls if name == "decode_chronological_step_v1"]
    assert [options["semantic_event_begin"] for options in steps] == [5, 7]
    assert all(options["require_details"] is True for options in steps)
    orders = [options for name, options in calls if name == "decode_chronological_order_views_v1"]
    assert all(options["capture_commands"] is True and options["retain_active"] is True
               and options["command_count"] == 1 for options in orders)
    journals = [options for name, options in calls if name == "decode_chronological_order_journal_v1"]
    assert all(options["retained"] is True for options in journals)
