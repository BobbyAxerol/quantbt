"""Pure weekly input-coverage fixtures; no network, native or financial execution."""
from copy import deepcopy

import pytest

from tools.q121_runtime.family164_preflight import weekly_support


HOUR = 3_600_000
DAY = 24 * HOUR
WEEK = 7 * DAY
NS_PER_MS = 1_000_000
JAN_1 = 1_640_995_200_000
JAN_3 = 1_641_168_000_000  # Monday 2022-01-03 00:00 UTC.
JAN_10 = 1_641_772_800_000  # Monday 2022-01-10 00:00 UTC.


@pytest.fixture
def inputs():
    opens = [
        monday + offset * HOUR
        for monday in (JAN_3, JAN_10)
        for offset in (-2, -1, 0, 1, 2)
    ]
    return dict(
        start_ms=JAN_1,
        stop_ms=JAN_10 + DAY,
        spot_open_ms=opens.copy(),
        perpetual_open_ms=opens.copy(),
        funding_time_ms=[
            JAN_3 - 24 * HOUR,
            JAN_3 - 16 * HOUR,
            JAN_3 - 8 * HOUR,
            JAN_3,
            JAN_3 + 8 * HOUR,
            JAN_10 - 16 * HOUR,
            JAN_10 - 8 * HOUR,
            JAN_10,
        ],
    )


def test_january_3_and_10_have_exact_clocks_and_coverage_rows(inputs):
    original = deepcopy(inputs)

    rows = weekly_support(**inputs)

    assert inputs == original
    assert rows == [
        dict(
            decision_at_ns=1_641_168_000_000_000_001,
            first_permitted_action_ns=1_641_171_600_000_000_000,
            prior_candle_open_ms=1_641_164_400_000,
            prior_funding_times_ms=[JAN_3 - 16 * HOUR, JAN_3 - 8 * HOUR, JAN_3],
            missing_inputs=[],
            input_coverage_ready=True,
            scheduled_exit_ns=1_641_776_400_000_000_000,
            exit_inside_horizon=True,
        ),
        dict(
            decision_at_ns=1_641_772_800_000_000_001,
            first_permitted_action_ns=1_641_776_400_000_000_000,
            prior_candle_open_ms=1_641_769_200_000,
            prior_funding_times_ms=[JAN_10 - 16 * HOUR, JAN_10 - 8 * HOUR, JAN_10],
            missing_inputs=[],
            input_coverage_ready=True,
            scheduled_exit_ns=1_642_381_200_000_000_000,
            exit_inside_horizon=False,
        ),
    ]
    for row in rows:
        for field in (
            "decision_at_ns", "first_permitted_action_ns", "prior_candle_open_ms",
            "scheduled_exit_ns",
        ):
            assert type(row[field]) is int
        assert all(type(time) is int for time in row["prior_funding_times_ms"])


def test_scope_selects_monday_midnight_and_requires_action_strictly_before_stop(inputs):
    cases = [
        (JAN_1, JAN_3, []),
        (JAN_3, JAN_3 + HOUR, []),
        (JAN_3, JAN_3 + 2 * HOUR, [JAN_3]),
        (JAN_3 + HOUR, JAN_10, []),
        (JAN_3 + HOUR, JAN_10 + HOUR, []),
        (JAN_3 + HOUR, JAN_10 + 2 * HOUR, [JAN_10]),
    ]
    for start, stop, mondays in cases:
        rows = weekly_support(**dict(inputs, start_ms=start, stop_ms=stop))

        assert [row["decision_at_ns"] for row in rows] == [
            monday * NS_PER_MS + 1 for monday in mondays
        ]
        assert all(row["first_permitted_action_ns"] < stop * NS_PER_MS for row in rows)


def test_prior_close_uses_previous_closed_bar_not_current_or_future_bar(inputs):
    for source, reason in (
        ("spot_open_ms", "MISSING_PRIOR_SPOT_CLOSE"),
        ("perpetual_open_ms", "MISSING_PRIOR_PERPETUAL_CLOSE"),
    ):
        changed = deepcopy(inputs)
        changed[source].remove(JAN_3 - HOUR)

        row = weekly_support(**changed)[0]

        assert row["prior_candle_open_ms"] == JAN_3 - HOUR
        assert row["missing_inputs"] == [reason]
        assert row["input_coverage_ready"] is False

    changed = deepcopy(inputs)
    for source in ("spot_open_ms", "perpetual_open_ms"):
        changed[source].remove(JAN_3)
    row = weekly_support(**changed)[0]
    assert row["missing_inputs"] == []
    assert row["input_coverage_ready"] is True


def test_raw_action_price_gap_is_not_filled_from_neighboring_opens(inputs):
    for source, reason in (
        ("spot_open_ms", "MISSING_ACTION_SPOT_OPEN"),
        ("perpetual_open_ms", "MISSING_ACTION_PERPETUAL_OPEN"),
    ):
        changed = deepcopy(inputs)
        changed[source].remove(JAN_3 + HOUR)

        row = weekly_support(**changed)[0]

        assert row["first_permitted_action_ns"] == (JAN_3 + HOUR) * NS_PER_MS
        assert row["missing_inputs"] == [reason]
        assert row["input_coverage_ready"] is False


def test_empty_series_retain_both_scheduled_rows_and_all_missing_reasons(inputs):
    rows = weekly_support(**dict(
        inputs, spot_open_ms=[], perpetual_open_ms=[], funding_time_ms=[],
    ))

    assert len(rows) == 2
    expected = {
        "MISSING_PRIOR_SPOT_CLOSE",
        "MISSING_PRIOR_PERPETUAL_CLOSE",
        "MISSING_ACTION_SPOT_OPEN",
        "MISSING_ACTION_PERPETUAL_OPEN",
        "INSUFFICIENT_FUNDING_HISTORY",
    }
    for row in rows:
        assert isinstance(row["missing_inputs"], list)
        assert len(row["missing_inputs"]) == len(expected)
        assert set(row["missing_inputs"]) == expected
        assert row["prior_funding_times_ms"] == []
        assert row["input_coverage_ready"] is False


def test_funding_preserves_offgrid_milliseconds_and_only_counts_available_prefix(inputs):
    available = [JAN_3 - 16 * HOUR + 9, JAN_3 - 8 * HOUR + 3, JAN_3 - 1, JAN_3]
    future = [JAN_3 + 1, JAN_3 + 8 * HOUR + 7, inputs["stop_ms"] + 1]

    row = weekly_support(**dict(inputs, funding_time_ms=available + future))[0]

    assert row["prior_funding_times_ms"] == available[-3:]
    assert row["missing_inputs"] == []
    assert row["input_coverage_ready"] is True
    assert (JAN_3 + 1) * NS_PER_MS > row["decision_at_ns"]

    for count in (0, 1, 2):
        prefix = available[:count]
        row = weekly_support(**dict(inputs, funding_time_ms=prefix + future))[0]
        assert row["prior_funding_times_ms"] == prefix
        assert row["missing_inputs"] == ["INSUFFICIENT_FUNDING_HISTORY"]
        assert row["input_coverage_ready"] is False


def test_support_ready_is_not_a_fill_or_executable_terminal_exit(inputs):
    opens = [JAN_3 - HOUR, JAN_3 + HOUR]
    cases = [
        (JAN_3 + 2 * HOUR, False),
        (JAN_10, False),
        (JAN_10 + HOUR, False),
        (JAN_10 + 2 * HOUR, True),
    ]
    for stop, exit_inside in cases:
        row = weekly_support(**dict(
            inputs, start_ms=JAN_3, stop_ms=stop,
            spot_open_ms=opens.copy(), perpetual_open_ms=opens.copy(),
        ))[0]

        assert row["input_coverage_ready"] is True
        assert row["missing_inputs"] == []
        assert row["scheduled_exit_ns"] == (JAN_3 + HOUR + WEEK) * NS_PER_MS
        assert row["exit_inside_horizon"] is exit_inside
        assert set(row) == {
            "decision_at_ns", "first_permitted_action_ns", "prior_candle_open_ms",
            "prior_funding_times_ms", "missing_inputs", "input_coverage_ready",
            "scheduled_exit_ns", "exit_inside_horizon",
        }


def test_invalid_scope_types_alignment_and_order_raise_value_error(inputs):
    invalid = [
        dict(start_ms=False),
        dict(stop_ms=True),
        dict(start_ms=float(JAN_1)),
        dict(stop_ms=float(inputs["stop_ms"])),
        dict(start_ms=str(JAN_1)),
        dict(stop_ms=None),
        dict(start_ms=JAN_1 + 1),
        dict(stop_ms=inputs["stop_ms"] + 1),
        dict(start_ms=inputs["stop_ms"]),
        dict(stop_ms=JAN_1 - HOUR),
    ]
    for change in invalid:
        with pytest.raises(ValueError):
            weekly_support(**dict(inputs, **change))


def test_invalid_series_types_duplicates_order_and_nonhourly_price_opens_reject(inputs):
    invalid = [
        [False],
        [True],
        [float(JAN_3)],
        [str(JAN_3)],
        [None],
        [JAN_3, JAN_3],
        [JAN_3 + HOUR, JAN_3],
        [JAN_1 - 2 * HOUR, JAN_1 - 2 * HOUR],
        [inputs["stop_ms"] + 2 * HOUR, inputs["stop_ms"] + HOUR],
    ]
    for source in ("spot_open_ms", "perpetual_open_ms", "funding_time_ms"):
        for times in invalid:
            with pytest.raises(ValueError):
                weekly_support(**dict(inputs, **{source: times}))

    for source in ("spot_open_ms", "perpetual_open_ms"):
        for time in (JAN_1 - 1, JAN_3 + 1, inputs["stop_ms"] + 1):
            with pytest.raises(ValueError):
                weekly_support(**dict(inputs, **{source: [time]}))


def test_suffix_mutations_preserve_prior_row_with_later_row_positive_controls(inputs):
    original = deepcopy(inputs)
    baseline = weekly_support(**inputs)

    for source, time, reason in (
        ("spot_open_ms", JAN_10 - HOUR, "MISSING_PRIOR_SPOT_CLOSE"),
        ("perpetual_open_ms", JAN_10 + HOUR, "MISSING_ACTION_PERPETUAL_OPEN"),
    ):
        changed = deepcopy(inputs)
        changed[source].remove(time)
        rows = weekly_support(**changed)

        assert rows[0] == baseline[0]
        assert rows[1] != baseline[1]
        assert rows[1]["missing_inputs"] == [reason]
        assert rows[1]["input_coverage_ready"] is False

    changed = deepcopy(inputs)
    changed["funding_time_ms"] = [
        time if time <= JAN_3 + HOUR else time + 37
        for time in inputs["funding_time_ms"]
    ]
    rows = weekly_support(**changed)

    assert rows[0] == baseline[0]
    assert rows[1] != baseline[1]
    assert rows[1]["prior_funding_times_ms"] == [
        JAN_3 + 8 * HOUR + 37, JAN_10 - 16 * HOUR + 37, JAN_10 - 8 * HOUR + 37,
    ]
    assert rows[1]["missing_inputs"] == []
    assert rows[1]["input_coverage_ready"] is True
    assert inputs == original
