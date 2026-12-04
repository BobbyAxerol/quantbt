"""Bounded detached batches over the existing native chronology DTO contracts."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd

from ..core.event_chronology_contract import ChronologicalOHLCV1
from ..core.generated_chronology_contracts import CHRONOLOGY_BUNDLE_FINGERPRINT
from .native_event_chronology_journal import (
    ChronologyOrderJournalV1, decode_chronological_order_journal_v1,
)
from .native_event_chronology_orders import (
    ChronologyOrderViewsV1, decode_chronological_order_views_v1,
)
from .native_event_chronology_wire import (
    I64_MIN, U64_MAX, ChronologyStepSnapshotV1, _integer, _need,
    decode_chronological_step_v1,
)


BATCH_SCHEMA = "quantbt.native_event.chronology_batch.v1"
MAX_BATCH_STEPS = 16
MAX_BATCH_COMMANDS = 4096
MAX_TUPLE_CELLS = 100_000
BATCH_FIELDS = frozenset(("schema", "bundle_fingerprint", "first_bar", "next_bar",
                          "tuple_cells", "steps"))
BATCH_ROW_FIELDS = frozenset(("step", "orders", "journal"))


@dataclass(frozen=True, slots=True)
class ChronologyBatchRowV1:
    step: ChronologyStepSnapshotV1
    orders: ChronologyOrderViewsV1
    journal: ChronologyOrderJournalV1


@dataclass(frozen=True, slots=True)
class ChronologyBatchV1:
    first_bar: int
    next_bar: int
    tuple_cells: int
    steps: tuple[ChronologyBatchRowV1, ...]


def _row_tuple_cells(step, orders, journal):
    step_cells = 43 + len(step.base_values()["positions"])
    step_cells += 10 * len(step.fills) + 7 * len(step.events)
    step_cells += sum(
        1 + len(record) + sum(len(value) for value in record if isinstance(value, (tuple, list)))
        for record in step.records
    )
    view_cells = 5 + 15 * len(orders.active_orders) + 11 * len(orders.command_dispositions)
    journal_cells = 4 + 25 * len(journal.records)
    return 3 + step_cells + view_cells + journal_cells


def decode_chronological_batch_v1(payload, *, first_bar, command_counts, profile, idx,
                                  n_symbols, semantic_event_begin):
    """Validate a complete requested chunk; never return a committed prefix."""
    _integer(first_bar)
    _integer(n_symbols, 1)
    cursor = _integer(semantic_event_begin, maximum=U64_MAX)
    _need(isinstance(command_counts, tuple) and 1 <= len(command_counts) <= MAX_BATCH_STEPS,
          "batch requires 1..16 command counts")
    for count in command_counts:
        _integer(count)
    _need(sum(command_counts) <= MAX_BATCH_COMMANDS, "batch command rows exceed 4096")
    _need(isinstance(profile, ChronologicalOHLCV1), "batch requires its exact chronology profile")
    _need(isinstance(idx, pd.DatetimeIndex) and idx.tz is not None,
          "batch requires a timezone-aware closing DatetimeIndex")
    _need(len(idx) == len(profile.opening_ns), "batch profile/calendar alignment")
    frontier = first_bar + len(command_counts)
    _need(first_bar < len(idx) and frontier <= len(idx), "batch frontier outside profile/calendar")
    # Full immutable market validation belongs to admission, not each chunk.
    closing_ns = idx[first_bar:frontier].as_unit("ns").asi8
    previous_close = None
    if first_bar:
        prior = idx[first_bar - 1]
        _need(not pd.isna(prior), "batch prior closing boundary is missing")
        previous_close = _integer(int(prior.as_unit("ns").value), I64_MIN + 1)
    for local, closing in enumerate(closing_ns):
        opening = _integer(int(profile.opening_ns[first_bar + local]), I64_MIN + 1)
        closing = _integer(int(closing), I64_MIN + 1)
        _need(opening < closing and (previous_close is None or opening >= previous_close),
              "batch opening/closing intervals overlap or are invalid")
        previous_close = closing
    _need(isinstance(payload, Mapping) and set(payload) == BATCH_FIELDS, "exact batch fields")
    _need(payload["schema"] == BATCH_SCHEMA, "batch schema")
    _need(payload["bundle_fingerprint"] == CHRONOLOGY_BUNDLE_FINGERPRINT, "batch bundle")
    _need(_integer(payload["first_bar"]) == first_bar, "batch first-bar identity")
    _need(_integer(payload["next_bar"]) == frontier, "complete batch frontier")
    claimed_cells = _integer(payload["tuple_cells"], 6, MAX_TUPLE_CELLS)
    rows = payload["steps"]
    _need(isinstance(rows, tuple) and len(rows) == len(command_counts), "complete batch step tuple")
    decoded = []
    cells = 6
    for local, row in enumerate(rows):
        _need(isinstance(row, Mapping) and set(row) == BATCH_ROW_FIELDS, "exact batch row fields")
        bar = first_bar + local
        step = decode_chronological_step_v1(
            row["step"], bar_index=bar, path=profile.path,
            opening_ns=int(profile.opening_ns[bar]), closing_ns=int(closing_ns[local]),
            n_symbols=n_symbols, semantic_event_begin=cursor, require_details=True,
        )
        base = step.base_values()
        _need(base["positions"] is not None, "batch requires detailed positions")
        unprocessed = base["liquidated"] and (
            base["liquidation_bar"] < bar
            or any(record[0] == 3 and record[1] == 0 for record in step.records)
        )
        orders = decode_chronological_order_views_v1(
            row["orders"], bar_index=bar, n_symbols=n_symbols,
            legacy_event_count=base["event_count"], retain_active=True, capture_commands=True,
            command_count=command_counts[local], unprocessed_due_liquidation=unprocessed,
        )
        journal = decode_chronological_order_journal_v1(
            row["journal"], step=step, n_symbols=n_symbols, retained=True,
        )
        cells += _row_tuple_cells(step, orders, journal)
        _need(cells <= MAX_TUPLE_CELLS, "combined batch tuple-cell budget")
        decoded.append(ChronologyBatchRowV1(step, orders, journal))
        cursor = step.semantic_event_end
    _need(claimed_cells == cells, "exact batch tuple-cell count")
    return ChronologyBatchV1(first_bar, frontier, cells, tuple(decoded))
