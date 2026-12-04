"""Literal multi-TP transport checks; no account, endpoint or execution calls."""
from dataclasses import FrozenInstanceError
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.wfo_intrabar_plan import (
    MULTI_TP_WINDOW_SCHEMA,
    SCALAR_WINDOW_SCHEMA,
    slice_window_plan,
    stitch_window_plans,
    validate_window_plan,
)


def _index(bars=6):
    return pd.date_range("2026-01-01", periods=bars, freq="h", tz="UTC")


def _row(*levels):
    return tuple(MultiTpTargetV1(LevelSpecV1("distance_ticks", level),
        QuantitySpecV1("fixed_lots", target + 1), RoundingMode.EXACT)
        for target, level in enumerate(levels))


def _plan(*levels):
    return IntrabarMultiTpPlanV1(tuple(_row(*row) for row in levels))


def _part(index, plan):
    return SimpleNamespace(index=index, multi_tp=plan)


def _validate(plan, *, index=None, intent=None, route="intrabar", schema=MULTI_TP_WINDOW_SCHEMA):
    if index is None:
        index = _index(plan.bars if plan is not None else 3)
    if intent is None:
        intent = pd.DataFrame({"entry_signal": np.zeros(len(index))}, index=index)
    return validate_window_plan(route=route, index=index, intent=intent, plan=plan, schema=schema)


def test_schema_identifiers_are_literal_and_not_interchangeable():
    assert SCALAR_WINDOW_SCHEMA == "wfo-execution-window-v1"
    assert MULTI_TP_WINDOW_SCHEMA == "wfo-intrabar-multi-tp-window-v2"
    plan = _plan((11, 21), (12, 22), (13, 23))
    assert _validate(plan) is None
    with pytest.raises(ValueError, match="requires explicit window schema"):
        _validate(plan, schema=SCALAR_WINDOW_SCHEMA)
    with pytest.raises(ValueError, match="requires scalar window schema"):
        _validate(None, schema=MULTI_TP_WINDOW_SCHEMA)


@pytest.mark.parametrize("schema", [None, "", "unknown", "wfo-intrabar-multi-tp-window-v1"])
@pytest.mark.parametrize("has_plan", [False, True])
def test_unknown_schemas_reject(schema, has_plan):
    plan = _plan((10,), (20,), (30,)) if has_plan else None
    with pytest.raises(ValueError, match="schema"):
        _validate(plan, schema=schema)


@pytest.mark.parametrize("route", ["event_driven", "order_commands", "delivery_arbitrage", "unknown"])
def test_plan_requires_intrabar_route(route):
    with pytest.raises(ValueError, match="only on the intrabar route"):
        _validate(_plan((10,), (20,), (30,)), route=route)


@pytest.mark.parametrize("bars", [2, 4])
def test_plan_requires_exact_window_row_count(bars):
    with pytest.raises(ValueError, match="bars must match the exact window index length"):
        _validate(_plan((10,), (20,), (30,)), index=_index(bars))


def test_plan_requires_exact_intent_calendar_without_reindexing():
    index = _index(3)
    intent = pd.DataFrame({"entry_signal": [4.0, 0.0, -2.0]}, index=index[::-1])
    before = intent.copy(deep=True)
    with pytest.raises(ValueError, match="exact window index"):
        _validate(_plan((10,), (20,), (30,)), index=index, intent=intent)
    pd.testing.assert_frame_equal(intent, before)
    with pytest.raises(ValueError, match="intent DataFrame"):
        validate_window_plan(route="intrabar", index=index, intent=None,
            plan=_plan((10,), (20,), (30,)), schema=MULTI_TP_WINDOW_SCHEMA)


@pytest.mark.parametrize("tp_dtype", [None, np.float64, object])
def test_absent_or_all_nan_scalar_tp_is_admitted_without_mutating_intent(tp_dtype):
    index = _index(3)
    intent = pd.DataFrame({"entry_signal": [4.0, 0.0, -2.0],
        "entry_size": [4.0, 0.0, 2.0], "stop_value": [5.0, 6.0, 7.0]}, index=index)
    if tp_dtype is not None:
        intent["take_profit_value"] = pd.Series(np.nan, index=index, dtype=tp_dtype)
    before = intent.copy(deep=True)
    plan = _plan((10,), (20,), (30,))
    assert _validate(plan, index=index, intent=intent) is None
    pd.testing.assert_frame_equal(intent, before)
    assert tuple(row[0].level.numerator for row in plan.rows) == (10, 20, 30)


@pytest.mark.parametrize("value", [0.0, -0.0, 1.0, -1.0, np.inf, -np.inf, "nan", None])
@pytest.mark.parametrize("position", [0, 1, 2])
def test_scalar_tp_collision_rejects_even_on_inactive_rows(value, position):
    index = _index(3)
    values = [np.nan, np.nan, np.nan]
    values[position] = value
    intent = pd.DataFrame({"entry_signal": [4.0, 0.0, 0.0]}, index=index)
    dtype = object if value is None or isinstance(value, str) else np.float64
    intent["take_profit_value"] = pd.Series(values, index=index, dtype=dtype)
    before = intent.copy(deep=True)
    with pytest.raises(ValueError, match="take_profit_value must be absent or all NaN"):
        _validate(_plan((10,), (20,), (30,)), index=index, intent=intent)
    pd.testing.assert_frame_equal(intent, before)


def test_duplicate_scalar_tp_columns_are_not_a_scalar_contract():
    index = _index(3)
    intent = pd.DataFrame([[0.0, np.nan, np.nan]] * 3, index=index,
        columns=["entry_signal", "take_profit_value", "take_profit_value"])
    with pytest.raises(ValueError, match="take_profit_value must be absent or all NaN"):
        _validate(_plan((10,), (20,), (30,)), index=index, intent=intent)


@pytest.mark.parametrize("invalid", [False, 1, "plan", (), {}, SimpleNamespace(bars=3)])
def test_wrong_plan_type_rejects_at_every_transport_boundary(invalid):
    index = _index(3)
    with pytest.raises(TypeError, match="exact IntrabarMultiTpPlanV1"):
        _validate(invalid, index=index)
    with pytest.raises(TypeError, match="exact IntrabarMultiTpPlanV1"):
        slice_window_plan(invalid, [0])
    with pytest.raises(TypeError, match="exact IntrabarMultiTpPlanV1"):
        stitch_window_plans((_part(index, invalid),), index)


def test_plan_subclasses_are_not_accepted_as_the_exact_contract():
    class DerivedPlan(IntrabarMultiTpPlanV1):
        pass

    plan = DerivedPlan((_row(10), _row(20), _row(30)))
    index = _index(3)
    with pytest.raises(TypeError, match="exact IntrabarMultiTpPlanV1"):
        _validate(plan, index=index)
    with pytest.raises(TypeError, match="exact IntrabarMultiTpPlanV1"):
        slice_window_plan(plan, [0])
    with pytest.raises(TypeError, match="exact IntrabarMultiTpPlanV1"):
        stitch_window_plans((_part(index, plan),), index)


@pytest.mark.parametrize("rows", [(3, 1), [3, 1], np.array([3, 1], dtype=np.int64)])
def test_slice_preserves_literal_rows_and_requested_order(rows):
    plan = _plan((11, 21), (12, 22), (13, 23), (14, 24))
    result = slice_window_plan(plan, rows)
    assert type(result) is IntrabarMultiTpPlanV1
    assert result.bars == 2 and result.target_count == 2
    assert result.rows == (_row(14, 24), _row(12, 22))
    assert result.rows[0] is plan.rows[3]
    assert result.rows[1] is plan.rows[1]
    assert plan.rows == (_row(11, 21), _row(12, 22), _row(13, 23), _row(14, 24))


def test_slice_accepts_integer_ranges_and_iterators_without_repair():
    plan = _plan((10,), (20,), (30,), (40,))
    assert slice_window_plan(plan, range(1, 4, 2)).rows == (_row(20), _row(40))
    assert slice_window_plan(plan, iter((np.int64(2), np.int32(0)))).rows == (_row(30), _row(10))


@pytest.mark.parametrize("rows", [[], (), range(0), np.array([], dtype=np.int64)])
def test_empty_slice_rejects(rows):
    with pytest.raises(ValueError, match="nonempty"):
        slice_window_plan(_plan((10,), (20,), (30,)), rows)


@pytest.mark.parametrize("rows", [[True], [False], [np.bool_(True)], [0, False], [1.0],
    [np.float64(1)], ["1"], [None], [[1]], np.array([[1]]), "1", 1, slice(0, 2), None])
def test_non_integer_or_boolean_slice_positions_reject(rows):
    with pytest.raises(ValueError, match="integer positions"):
        slice_window_plan(_plan((10,), (20,), (30,)), rows)


@pytest.mark.parametrize("rows", [[-1], [3], [0, 4], [np.int64(-3)], [2**80]])
def test_out_of_range_slice_positions_do_not_wrap_or_clip(rows):
    with pytest.raises(ValueError, match="outside the plan bounds"):
        slice_window_plan(_plan((10,), (20,), (30,)), rows)


@pytest.mark.parametrize("rows", [[1, 1], [0, np.int64(0)], [2, 0, 2]])
def test_duplicate_slice_positions_do_not_deduplicate(rows):
    with pytest.raises(ValueError, match="duplicate positions"):
        slice_window_plan(_plan((10,), (20,), (30,)), rows)


def test_stitch_maps_original_rows_and_pads_gaps_with_first_part_prototype():
    index = _index(8)
    first = _plan((11, 21), (12, 22))
    second = _plan((31, 41), (32, 42))
    parts = (_part(index[[1, 3]], first), _part(index[[5, 6]], second))
    result = stitch_window_plans(iter(parts), index)
    assert type(result) is IntrabarMultiTpPlanV1
    assert result.bars == 8 and result.target_count == 2
    assert result.rows == (_row(11, 21), _row(11, 21), _row(11, 21), _row(12, 22),
        _row(11, 21), _row(31, 41), _row(32, 42), _row(11, 21))
    for position in (0, 1, 2, 4, 7):
        assert result.rows[position] is first.rows[0]
    assert result.rows[3] is first.rows[1]
    assert result.rows[5] is second.rows[0]
    assert result.rows[6] is second.rows[1]
    assert first.rows == (_row(11, 21), _row(12, 22))
    assert second.rows == (_row(31, 41), _row(32, 42))


def test_stitch_does_not_read_or_create_signal_payloads():
    class PlanPart:
        def __init__(self, index, plan):
            self.index = index
            self.multi_tp = plan

        @property
        def intent(self):
            raise AssertionError("plan transport must not read or amend signals")

    index = _index(5)
    plan = _plan((10,), (20,))
    result = stitch_window_plans((PlanPart(index[[1, 3]], plan),), index)
    assert result.rows == (_row(10), _row(10), _row(10), _row(20), _row(10))


def test_contiguous_stitch_is_literal_concatenation_with_no_reallocation():
    index = _index(4)
    first, second = _plan((10,), (20,)), _plan((30,), (40,))
    result = stitch_window_plans((_part(index[:2], first), _part(index[2:], second)), index)
    assert result.rows == (_row(10), _row(20), _row(30), _row(40))
    assert tuple(row[0].quantity.numerator for row in result.rows) == (1, 1, 1, 1)


@pytest.mark.parametrize("reverse", [False, True])
def test_mixed_scalar_and_plan_parts_reject(reverse):
    index = _index(4)
    parts = (_part(index[:2], _plan((10,), (20,))), _part(index[2:], None))
    with pytest.raises(ValueError, match="cannot mix scalar and plan windows"):
        stitch_window_plans(parts[::-1] if reverse else parts, index)


def test_target_width_cannot_change_between_parts():
    index = _index(4)
    first, second = _plan((10,), (20,)), _plan((30, 40), (50, 60))
    with pytest.raises(ValueError, match="target count must remain fixed"):
        stitch_window_plans((_part(index[:2], first), _part(index[2:], second)), index)


@pytest.mark.parametrize("positions", [[0], [0, 1, 2]])
def test_part_plan_row_count_must_match_its_calendar(positions):
    index = _index(4)
    with pytest.raises(ValueError, match="bars must match each part's exact index length"):
        stitch_window_plans((_part(index[positions], _plan((10,), (20,))),), index)


def test_part_cannot_cover_timestamps_outside_final_calendar():
    index = _index(3)
    outside = pd.DatetimeIndex([index[0], index[-1] + pd.Timedelta(hours=1)])
    with pytest.raises(ValueError, match="outside the final calendar"):
        stitch_window_plans((_part(outside, _plan((10,), (20,))),), index)


def test_overlapping_parts_reject_instead_of_overwriting_a_row():
    index = _index(4)
    parts = (_part(index[:2], _plan((10,), (20,))), _part(index[1:3], _plan((30,), (40,))))
    with pytest.raises(ValueError, match="must not overlap"):
        stitch_window_plans(parts, index)


def test_disjoint_parts_must_not_be_silently_sorted():
    index = _index(4)
    parts = (_part(index[2:], _plan((30,), (40,))), _part(index[:2], _plan((10,), (20,))))
    with pytest.raises(ValueError, match="chronological and disjoint"):
        stitch_window_plans(parts, index)


def test_interleaved_parts_are_not_chronological_fold_windows():
    index = _index(4)
    parts = (_part(index[[0, 2]], _plan((10,), (30,))),
        _part(index[[1, 3]], _plan((20,), (40,))))
    with pytest.raises(ValueError, match="chronological and disjoint"):
        stitch_window_plans(parts, index)


@pytest.mark.parametrize("kind", ["naive", "duplicate", "reversed", "nat", "empty", "not-datetime"])
@pytest.mark.parametrize("location", ["part", "final"])
def test_stitch_rejects_bad_calendars_without_repair(kind, location):
    index = _index(3)
    invalid = {"naive": index.tz_localize(None), "duplicate": index[[0, 0, 2]],
        "reversed": index[::-1], "nat": pd.DatetimeIndex([index[0], pd.NaT, index[2]]),
        "empty": index[:0], "not-datetime": pd.RangeIndex(3)}[kind]
    part_index = invalid if location == "part" else index
    final_index = invalid if location == "final" else index
    with pytest.raises(ValueError, match=f"{location} calendar requires"):
        stitch_window_plans((_part(part_index, _plan((10,), (20,), (30,))),), final_index)


def test_stitch_requires_nonempty_parts():
    with pytest.raises(ValueError, match="at least one window part"):
        stitch_window_plans((), _index())


def test_slice_and_stitch_keep_the_existing_immutable_plan_contract():
    index = _index(3)
    original = _plan((11, 21), (12, 22), (13, 23))
    sliced = slice_window_plan(original, [0, 2])
    stitched = stitch_window_plans((_part(index[[0, 2]], sliced),), index)
    for plan in (original, sliced, stitched):
        assert type(plan.rows) is tuple
        assert all(type(row) is tuple for row in plan.rows)
        with pytest.raises(FrozenInstanceError):
            plan.rows = ()
        with pytest.raises(TypeError):
            plan.rows[0][0] = plan.rows[0][1]
        with pytest.raises(FrozenInstanceError):
            plan.rows[0][0].level = LevelSpecV1("distance_ticks", 999)
        with pytest.raises(FrozenInstanceError):
            plan.rows[0][0].quantity.numerator = 999
        native = plan.as_native()
        with pytest.raises(ValueError):
            native.setflags(write=True)
        with pytest.raises(ValueError):
            native[0, 0, 1] = 999
    assert stitched.rows == (_row(11, 21), _row(11, 21), _row(13, 23))


@pytest.mark.parametrize("route", ["intrabar", "event_driven", "order_commands", "delivery_arbitrage"])
def test_legacy_none_keeps_v1_and_scalar_tp_unchanged(route):
    index = _index(3)
    intent = pd.DataFrame({"entry_signal": [4.0, 0.0, -2.0],
        "take_profit_value": [0.0, 20.0, np.nan]}, index=index)
    before = intent.copy(deep=True)
    assert _validate(None, route=route, index=index, intent=intent, schema=SCALAR_WINDOW_SCHEMA) is None
    assert slice_window_plan(None, [0, 2]) is None
    assert stitch_window_plans((_part(index[:1], None), _part(index[1:], None)), index) is None
    pd.testing.assert_frame_equal(intent, before)
