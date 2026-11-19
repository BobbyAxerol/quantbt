"""Pure multi-TP window transport, without signal or account ownership."""
from __future__ import annotations

from numbers import Integral

import numpy as np
import pandas as pd

from ..contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1


SCALAR_WINDOW_SCHEMA = "wfo-execution-window-v1"
MULTI_TP_WINDOW_SCHEMA = "wfo-intrabar-multi-tp-window-v2"


def _require_plan(plan):
    if type(plan) is not IntrabarMultiTpPlanV1:
        raise TypeError("multi_tp must be an exact IntrabarMultiTpPlanV1 or None")


def validate_window_plan(*, route, index, intent, plan, schema) -> None:
    """Admit only explicitly versioned, row-aligned multi-TP payloads."""
    if plan is None:
        if schema != SCALAR_WINDOW_SCHEMA:
            raise ValueError(f"multi_tp=None requires scalar window schema {SCALAR_WINDOW_SCHEMA!r}")
        return

    _require_plan(plan)
    if route != "intrabar":
        raise ValueError("multi_tp is supported only on the intrabar route")
    if schema != MULTI_TP_WINDOW_SCHEMA:
        raise ValueError(f"multi_tp requires explicit window schema {MULTI_TP_WINDOW_SCHEMA!r}")
    if plan.bars != len(index):
        raise ValueError("multi_tp bars must match the exact window index length")
    if not isinstance(intent, pd.DataFrame) or not intent.index.equals(index):
        raise ValueError("multi_tp requires an intent DataFrame on the exact window index")
    if "take_profit_value" in intent:
        values = intent["take_profit_value"].to_numpy()
        try:
            all_nan = values.ndim == 1 and bool(np.isnan(values).all())
        except TypeError:
            all_nan = values.ndim == 1 and all(
                isinstance(value, (float, np.floating)) and bool(np.isnan(value)) for value in values)
        if not all_nan:
            raise ValueError("take_profit_value must be absent or all NaN when multi_tp is provided")


def slice_window_plan(plan, rows) -> IntrabarMultiTpPlanV1 | None:
    """Select exact integer row positions, preserving the requested order."""
    if plan is None:
        return None
    _require_plan(plan)
    try:
        positions = tuple(rows)
    except TypeError as exc:
        raise ValueError("multi_tp slice rows must be an iterable of integer positions") from exc
    if not positions:
        raise ValueError("multi_tp slice rows must be nonempty")
    if any(isinstance(row, (bool, np.bool_)) or not isinstance(row, Integral) for row in positions):
        raise ValueError("multi_tp slice rows must be non-boolean integer positions")
    if any(row < 0 or row >= plan.bars for row in positions):
        raise ValueError("multi_tp slice row position is outside the plan bounds")
    if len(set(positions)) != len(positions):
        raise ValueError("multi_tp slice rows must not contain duplicate positions")
    return IntrabarMultiTpPlanV1(tuple(plan.rows[int(row)] for row in positions))


def _validate_calendar(index, label):
    if (not isinstance(index, pd.DatetimeIndex) or not len(index) or index.tz is None
            or index.hasnans or not index.is_unique or not index.is_monotonic_increasing):
        raise ValueError(f"multi_tp {label} requires a nonempty, unique, aware chronological DatetimeIndex")


def stitch_window_plans(parts, index) -> IntrabarMultiTpPlanV1 | None:
    """Map disjoint part rows to a full calendar without reading intent."""
    parts = tuple(parts)
    if not parts:
        raise ValueError("multi_tp stitching requires at least one window part")
    plans = tuple(part.multi_tp for part in parts)
    if all(plan is None for plan in plans):
        return None
    if any(plan is None for plan in plans):
        raise ValueError("multi_tp cannot mix scalar and plan windows across parts")
    for plan in plans:
        _require_plan(plan)
    width = plans[0].target_count
    if any(plan.target_count != width for plan in plans):
        raise ValueError("multi_tp target count must remain fixed across all window parts")

    _validate_calendar(index, "final calendar")
    # Gap rows are inert transport padding, never an amendment to a held campaign.
    rows = [plans[0].rows[0]] * len(index)
    covered = np.zeros(len(index), dtype=bool)
    previous_end = None
    for part, plan in zip(parts, plans):
        _validate_calendar(part.index, "part calendar")
        if plan.bars != len(part.index):
            raise ValueError("multi_tp bars must match each part's exact index length")
        positions = index.get_indexer(part.index)
        if (positions < 0).any():
            raise ValueError("multi_tp window part lies outside the final calendar")
        if covered[positions].any():
            raise ValueError("multi_tp window parts must not overlap")
        if previous_end is not None and positions[0] <= previous_end:
            raise ValueError("multi_tp window parts must be chronological and disjoint")
        covered[positions] = True
        previous_end = positions[-1]
        for position, row in zip(positions, plan.rows):
            rows[int(position)] = row
    return IntrabarMultiTpPlanV1(tuple(rows))
