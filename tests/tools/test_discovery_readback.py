"""Source observation validation, not financial simulation or network tests."""
from copy import deepcopy

import pytest

from tools.q121_runtime.discovery_readback import chart_summary


def chart():
    return dict(status="ok", ticks=[0, 3600000, 7200000], open=[1, 1, 1],
        high=[2, 2, 2], low=[0, 0, 0], close=[1, 1, 1], volume=[2, 0, 0], cost=[2, 0, 0])


def summarize(value):
    return chart_summary(value, expiry_ms=3600000, start_ms=1, end_ms=7200000, step_ms=3600000)


def test_postexpiry_and_zero_volume_never_become_tradable_bars():
    value = chart(); prior = deepcopy(value)
    result = summarize(value)
    assert result["strictly_preexpiry_rows"] == 1
    assert result["at_expiry_rows"] == result["after_expiry_rows"] == 1
    assert result["positive_volume_preexpiry_rows"] == result["outside_requested_range"] == 1
    assert result["fillability"] == "NOT_INFERRED_FROM_OHLC_OR_ZERO_VOLUME_BARS"
    assert value == prior


@pytest.mark.parametrize("field,value", [("status", "no_data"), ("ticks", []),
    ("ticks", [0, 0, 7200000]), ("ticks", [0, True, 7200000]), ("close", [1]),
    ("low", [3, 0, 0]), ("high", [0, 2, 2]), ("volume", [-1, 0, 0]),
    ("cost", [float("nan"), 0, 0]), ("close", [float("inf"), 1, 1])])
def test_invalid_source_observations_reject(field, value):
    result = chart(); result[field] = value
    with pytest.raises(ValueError):
        summarize(result)


def test_zero_option_price_and_calendar_gaps_are_observations_not_filled():
    value = chart(); value["ticks"][-1] = 10800000
    for name in ("open", "high", "low", "close"):
        value[name] = [0, 0, 0]
    result = summarize(value)
    assert result["zero_close_preexpiry_rows"] == result["nonuniform_steps"] == 1
