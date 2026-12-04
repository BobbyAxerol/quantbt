"""The evidence timer is outside execution; temporal identity remains exact."""

import numpy as np
import pandas as pd
import pytest

from tools.q121_runtime.public15_worker import financial_field, financial_vector


@pytest.mark.parametrize("unit", ("ns", "us", "ms"))
def test_temporal_hash_retains_unit_timezone_missing_and_single_tick_mutations(unit):
    clock = pd.date_range("2025-01-01", periods=4, freq="h", tz="UTC").as_unit(unit)
    clock = clock.insert(2, pd.NaT)
    first = financial_vector(clock)
    assert first == financial_vector(clock.copy())
    assert first["schema"]["partition"] == "numeric"
    assert first["schema"]["dtype"] == str(clock.dtype)
    assert first["missing_values"] == 1
    assert first["bytes"] == len(clock) + 8*(len(clock)-1)
    changed = clock.asi8.copy()
    changed[0] += 1
    altered = pd.DatetimeIndex(changed.astype(f"datetime64[{unit}]"), tz="UTC")
    assert first["sha256"] != financial_vector(altered)["sha256"]
    assert first["sha256"] != financial_vector(clock.tz_convert("Asia/Singapore"))["sha256"]


def test_clock_unit_is_not_erased_and_categorical_order_is_not_dropped():
    clock = pd.date_range("2025-01-01", periods=3, freq="h", tz="UTC")
    assert financial_vector(clock)["sha256"] != financial_vector(clock.as_unit("us"))["sha256"]
    a = pd.Series(pd.Categorical(["A", "B", "A"], categories=["B", "A"], ordered=True), index=clock)
    b = a.copy()
    b.iloc[0] = "B"
    assert financial_field("positions", a)["sha256"] != financial_field("positions", b)["sha256"]


def test_timedelta_and_integer_hashes_keep_their_declared_types():
    clock = pd.to_timedelta([0, 1, None], unit="h")
    assert financial_vector(clock)["missing_values"] == 1
    assert financial_vector(clock)["sha256"] != financial_vector(clock.asi8)["sha256"]
    large = np.asarray([2**60, 2**60+1], dtype=np.int64)
    assert financial_vector(large)["sha256"] != financial_vector(large[::-1])["sha256"]


def test_same_bar_round_trip_is_not_rejected_as_inactive():
    from tests.q12115.test_domain_views import completed
    from tools.q121_runtime.public15_cases import Case
    from tools.q121_runtime.public15_worker import result_evidence

    result = completed((100., 100.))
    result.positions.iloc[:, :] = 0.
    result.metadata["observed_total_fill_count"] = 2
    case = Case(None, {"report_level": "audit"}, commands=2)
    assert result_evidence(result, case)["fills"] == 2
    result.metadata["observed_total_fill_count"] = 0
    with pytest.raises(ValueError, match="no actual fill"):
        result_evidence(result, case)
