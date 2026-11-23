"""Pure CAU-03 feature checks; no SDK, account, or native execution."""

import math

import numpy as np
import pandas as pd
import pytest

from examples.q121_closed_htf import ClosedHtfFeature


_START_NS = 1730592000000000000
_HOUR_NS = 3600000000000
_H04 = 1730606400000000000
_H08 = 1730620800000000000
_H12 = 1730635200000000000
_H16 = 1730649600000000000
_H20 = 1730664000000000000
_H24 = 1730678400000000000

# samples, complete, consecutive, missing, last, warmup, stale, ready, mean
_BASELINE = {
    1: (1, 0, 0, 0, None, True, False, False, None),
    2: (2, 0, 0, 0, None, True, False, False, None),
    3: (3, 0, 0, 0, None, True, False, False, None),
    4: (4, 1, 1, 0, _H04, True, False, False, None),
    5: (5, 1, 1, 0, _H04, True, False, False, None),
    6: (6, 1, 1, 0, _H04, True, False, False, None),
    7: (7, 1, 1, 0, _H04, True, True, False, None),
    8: (8, 2, 2, 0, _H08, False, False, True, 104.5),
    9: (9, 2, 2, 0, _H08, False, False, True, 104.5),
    10: (10, 2, 2, 0, _H08, False, False, True, 104.5),
    11: (11, 2, 2, 0, _H08, False, True, False, None),
    12: (12, 3, 3, 0, _H12, False, False, True, 108.5),
    13: (13, 3, 3, 0, _H12, False, False, True, 108.5),
    14: (14, 3, 3, 0, _H12, False, False, True, 108.5),
    15: (15, 3, 3, 0, _H12, False, True, False, None),
    16: (16, 4, 4, 0, _H16, False, False, True, 112.5),
    17: (17, 4, 4, 0, _H16, False, False, True, 112.5),
    18: (18, 4, 4, 0, _H16, False, False, True, 112.5),
    19: (19, 4, 4, 0, _H16, False, True, False, None),
    20: (20, 5, 5, 0, _H20, False, False, True, 116.5),
    21: (21, 5, 5, 0, _H20, False, False, True, 116.5),
    22: (22, 5, 5, 0, _H20, False, False, True, 116.5),
    23: (23, 5, 5, 0, _H20, False, True, False, None),
    24: (24, 6, 6, 0, _H24, False, False, True, 120.5),
}


def _timestamp(hour):
    return pd.Timestamp("2024-11-03T00:00:00Z") + pd.Timedelta(hours=hour)


def _assert_snapshot(snapshot, hour, expected):
    assert type(snapshot.at_ns) is int
    assert snapshot.at_ns == _START_NS + hour * _HOUR_NS
    assert snapshot.timezone == "UTC"
    assert snapshot.period_ns == 14400000000000
    assert snapshot.last_complete_ns is None or type(snapshot.last_complete_ns) is int
    for name in (
        "base_samples",
        "complete_windows",
        "consecutive_complete_windows",
        "missing_completed_windows",
    ):
        assert type(getattr(snapshot, name)) is int
    for name in ("warmup", "stale", "ready"):
        assert type(getattr(snapshot, name)) is bool
    assert snapshot.mean_close is None or type(snapshot.mean_close) is float
    assert (
        snapshot.base_samples,
        snapshot.complete_windows,
        snapshot.consecutive_complete_windows,
        snapshot.missing_completed_windows,
        snapshot.last_complete_ns,
        snapshot.warmup,
        snapshot.stale,
        snapshot.ready,
        snapshot.mean_close,
    ) == expected


def test_literal_hourly_prefix_warmup_age_and_rolling_mean():
    feature = ClosedHtfFeature()
    snapshots = {
        hour: feature.observe(_timestamp(hour), 100 + hour)
        for hour in range(1, 25)
    }
    # Inspect retained snapshots after later inputs have arrived as well.
    for hour, expected in _BASELINE.items():
        _assert_snapshot(snapshots[hour], hour, expected)


def test_missing_endpoint_resets_support_without_discarding_complete_total():
    feature = ClosedHtfFeature()
    snapshots = {
        hour: feature.observe(_timestamp(hour), 100 + hour)
        for hour in range(1, 25)
        if hour != 12
    }
    for hour in range(1, 12):
        _assert_snapshot(snapshots[hour], hour, _BASELINE[hour])
    expected = {
        13: (12, 2, 0, 1, _H08, True, True, False, None),
        14: (13, 2, 0, 1, _H08, True, True, False, None),
        15: (14, 2, 0, 1, _H08, True, True, False, None),
        16: (15, 3, 1, 1, _H16, True, False, False, None),
        17: (16, 3, 1, 1, _H16, True, False, False, None),
        18: (17, 3, 1, 1, _H16, True, False, False, None),
        19: (18, 3, 1, 1, _H16, True, True, False, None),
        20: (19, 4, 2, 1, _H20, False, False, True, 116.5),
        21: (20, 4, 2, 1, _H20, False, False, True, 116.5),
        22: (21, 4, 2, 1, _H20, False, False, True, 116.5),
        23: (22, 4, 2, 1, _H20, False, True, False, None),
        24: (23, 5, 3, 1, _H24, False, False, True, 120.5),
    }
    for hour, row in expected.items():
        _assert_snapshot(snapshots[hour], hour, row)


def test_missing_interior_hour_invalidates_a_bin_even_with_endpoint_present():
    feature = ClosedHtfFeature()
    snapshots = {
        hour: feature.observe(_timestamp(hour), 100 + hour)
        for hour in range(1, 21)
        if hour != 10
    }
    _assert_snapshot(snapshots[11], 11, (10, 2, 2, 0, _H08, False, True, False, None))
    _assert_snapshot(snapshots[12], 12, (11, 2, 0, 1, _H08, True, True, False, None))
    _assert_snapshot(snapshots[16], 16, (15, 3, 1, 1, _H16, True, False, False, None))
    _assert_snapshot(snapshots[20], 20, (19, 4, 2, 1, _H20, False, False, True, 116.5))


def test_multiple_unobserved_completed_bins_are_counted_without_filling():
    feature = ClosedHtfFeature()
    for hour in range(1, 9):
        feature.observe(_timestamp(hour), 100 + hour)
    snapshot = feature.observe(_timestamp(21), 121)
    _assert_snapshot(snapshot, 21, (9, 2, 0, 3, _H08, True, True, False, None))
    for hour in range(22, 25):
        snapshot = feature.observe(_timestamp(hour), 100 + hour)
    _assert_snapshot(snapshot, 24, (12, 3, 1, 3, _H24, True, False, False, None))


def test_leading_partial_bin_cannot_supply_warmup_or_a_value():
    feature = ClosedHtfFeature()
    snapshots = {
        hour: feature.observe(_timestamp(hour), 100 + hour)
        for hour in range(3, 13)
    }
    _assert_snapshot(snapshots[3], 3, (1, 0, 0, 0, None, True, False, False, None))
    _assert_snapshot(snapshots[4], 4, (2, 0, 0, 1, None, True, False, False, None))
    _assert_snapshot(snapshots[7], 7, (5, 0, 0, 1, None, True, False, False, None))
    _assert_snapshot(snapshots[8], 8, (6, 1, 1, 1, _H08, True, False, False, None))
    _assert_snapshot(snapshots[12], 12, (10, 2, 2, 1, _H12, False, False, True, 108.5))


def test_epoch_boundary_close_belongs_to_previous_right_closed_bin():
    feature = ClosedHtfFeature()
    at_midnight = feature.observe(_timestamp(0), 10000)
    assert at_midnight.complete_windows == 0
    assert at_midnight.last_complete_ns is None
    assert at_midnight.mean_close is None
    for hour in range(1, 9):
        snapshot = feature.observe(_timestamp(hour), 100 + hour)
    assert snapshot.at_ns == _H08
    assert snapshot.base_samples == 9
    assert snapshot.complete_windows == 2
    assert snapshot.consecutive_complete_windows == 2
    assert snapshot.last_complete_ns == _H08
    assert snapshot.ready is True
    assert snapshot.mean_close == 104.5


def test_suffix_mutation_preserves_every_snapshot_through_hour_ten():
    baseline = ClosedHtfFeature()
    mutated = ClosedHtfFeature()
    normal_snapshots = {}
    changed_snapshots = {}
    for hour in range(1, 25):
        normal_snapshots[hour] = baseline.observe(_timestamp(hour), 100 + hour)
        changed_snapshots[hour] = mutated.observe(
            _timestamp(hour), 100 + hour + (1000 if hour > 10 else 0)
        )
    for hour in range(1, 11):
        _assert_snapshot(normal_snapshots[hour], hour, _BASELINE[hour])
        _assert_snapshot(changed_snapshots[hour], hour, _BASELINE[hour])
        assert normal_snapshots[hour] == changed_snapshots[hour]
    _assert_snapshot(changed_snapshots[11], 11, _BASELINE[11])
    _assert_snapshot(
        changed_snapshots[12], 12, (12, 3, 3, 0, _H12, False, False, True, 358.5)
    )
    _assert_snapshot(
        changed_snapshots[16], 16, (16, 4, 4, 0, _H16, False, False, True, 862.5)
    )
    _assert_snapshot(
        changed_snapshots[20], 20, (20, 5, 5, 0, _H20, False, False, True, 1116.5)
    )
    assert normal_snapshots[12].mean_close == 108.5
    assert normal_snapshots[16].mean_close == 112.5
    assert normal_snapshots[20].mean_close == 116.5


def test_new_york_repeated_hour_normalizes_to_identical_utc_snapshots():
    utc_feature = ClosedHtfFeature()
    local_feature = ClosedHtfFeature()
    local_times = [_timestamp(hour).tz_convert("America/New_York") for hour in range(1, 25)]
    assert local_times[4].hour == local_times[5].hour == 1
    assert local_times[4].utcoffset().total_seconds() == -14400
    assert local_times[5].utcoffset().total_seconds() == -18000
    for hour, local_time in enumerate(local_times, start=1):
        utc_snapshot = utc_feature.observe(_timestamp(hour), 100 + hour)
        local_snapshot = local_feature.observe(local_time, 100 + hour)
        _assert_snapshot(utc_snapshot, hour, _BASELINE[hour])
        _assert_snapshot(local_snapshot, hour, _BASELINE[hour])
        assert local_snapshot == utc_snapshot


@pytest.mark.parametrize(
    "bad_close",
    [math.nan, math.inf, -math.inf, 0, -1, True, False, np.bool_(True), np.bool_(False)],
    ids=["nan", "inf", "negative-inf", "zero", "negative", "true", "false", "numpy-true", "numpy-false"],
)
def test_invalid_close_rejects_before_mutating_an_almost_complete_prefix(bad_close):
    feature = ClosedHtfFeature()
    retained = [feature.observe(_timestamp(hour), 100 + hour) for hour in range(1, 8)]
    with pytest.raises(ValueError):
        feature.observe(_timestamp(8), bad_close)
    for hour, snapshot in enumerate(retained, start=1):
        _assert_snapshot(snapshot, hour, _BASELINE[hour])
    for hour in range(8, 13):
        _assert_snapshot(feature.observe(_timestamp(hour), 100 + hour), hour, _BASELINE[hour])


@pytest.mark.parametrize(
    "bad_timestamp",
    [
        pd.Timestamp("2024-11-03T08:00:00"),
        pd.Timestamp("2024-11-03T07:00:00Z"),
        pd.Timestamp("2024-11-03T06:00:00Z"),
        pd.Timestamp("2024-11-03T08:01:00Z"),
        pd.Timestamp("2024-11-03T08:00:00.000000001Z"),
        pd.Timestamp("2024-11-03T02:00:00-05:00"),
        pd.Timestamp("2024-11-03T01:00:00-05:00"),
    ],
    ids=["naive", "duplicate", "regressive", "minute", "nanosecond", "duplicate-offset", "regressive-offset"],
)
def test_invalid_clock_rejects_before_mutating_an_almost_complete_prefix(bad_timestamp):
    feature = ClosedHtfFeature()
    for hour in range(1, 8):
        feature.observe(_timestamp(hour), 100 + hour)
    with pytest.raises(ValueError):
        feature.observe(bad_timestamp, 9999)
    for hour in range(8, 13):
        _assert_snapshot(feature.observe(_timestamp(hour), 100 + hour), hour, _BASELINE[hour])


def test_first_rejected_input_does_not_establish_a_prefix():
    feature = ClosedHtfFeature()
    with pytest.raises(ValueError):
        feature.observe(pd.Timestamp("2024-11-03T01:00:00"), 101)
    with pytest.raises(ValueError):
        feature.observe(_timestamp(1), 0)
    for hour in range(1, 9):
        _assert_snapshot(feature.observe(_timestamp(hour), 100 + hour), hour, _BASELINE[hour])


def test_snapshots_are_frozen_slotted_and_remain_unchanged_after_observation():
    feature = ClosedHtfFeature()
    first = feature.observe(_timestamp(1), 101)
    assert not hasattr(first, "__dict__")
    for name in (
        "at_ns", "last_complete_ns", "base_samples", "complete_windows",
        "consecutive_complete_windows", "missing_completed_windows", "warmup",
        "stale", "ready", "mean_close", "timezone", "period_ns",
    ):
        with pytest.raises(AttributeError):
            setattr(first, name, getattr(first, name))
    for hour in range(2, 13):
        feature.observe(_timestamp(hour), 100 + hour)
    _assert_snapshot(first, 1, _BASELINE[1])
