"""Literal source-unit/clock controls; no HTTP/native execution or finance."""
from copy import deepcopy
import pytest

from tools.q121_runtime.family164_deribit import chart, funding, fixings, HOUR_MS


def source():
    spec = dict(url="https://www.deribit.com/api/v2/public/get_tradingview_chart_data?instrument_name=X&start_timestamp=0&end_timestamp=10800000&resolution=60")
    meta = dict(instrument_name="X", creation_timestamp=1, expiration_timestamp=3*HOUR_MS)
    data = dict(status="ok", ticks=[i*HOUR_MS for i in range(4)],
        open=[2]*4, high=[3]*4, low=[1]*4, close=[2]*4, volume=[1, 0, 1, 1], cost=[2]*4)
    return spec, data, meta


def test_listing_zero_volume_and_expiry_do_not_manufacture_fills():
    spec, data, meta = source();result = chart(spec, data, meta)
    assert result["eligible_source_rows"] == [2]
    assert [r["source_row"] for r in result["excluded_source_rows"]] == [0, 1, 3]
    assert result["actual_fills"] is None
    assert result["strictly_preexpiry_rows"] == 3


def test_no_data_is_missing_not_a_zero_price_or_a_supported_campaign():
    spec, data, meta = source()
    assert chart(spec, {"status":"no_data"}, meta)["status"] == "SOURCE_NO_DATA"
    with pytest.raises(ValueError, match="conflicting"):
        chart(spec, dict(status="no_data", ticks=[0]), meta)


@pytest.mark.parametrize("change", ["range", "instrument", "resolution", "negative", "nan", "duplicate"])
def test_invalid_source_fields_and_clocks_fail_closed(change):
    spec, data, meta = source()
    if change == "range":data["ticks"][-1] += HOUR_MS
    elif change == "instrument":meta["instrument_name"] = "OTHER"
    elif change == "resolution":spec["url"] = spec["url"].replace("resolution=60", "resolution=1")
    elif change == "negative":data["volume"][1] = -1
    elif change == "nan":data["close"][1] = float("nan")
    elif change == "duplicate":data["ticks"][1] = 0
    with pytest.raises(ValueError):chart(spec, data, meta)


def test_nonpositive_source_price_remains_an_explicit_exclusion():
    spec, data, meta = source()
    for key in ("open", "high", "low", "close"):data[key][2] = 0
    result = chart(spec, data, meta)
    assert result["eligible_observation_rows"] == 0
    assert "NONPOSITIVE_SOURCE_PRICE" in result["excluded_source_rows"][2]["reasons"]


def test_suffix_mutation_does_not_change_prior_source_disposition():
    spec, data, meta = source();before = chart(spec, data, meta)
    changed = deepcopy(data);changed["volume"][-1] = 0;changed["close"][-1] = 3
    after = chart(spec, changed, meta)
    assert before["eligible_source_rows"] == after["eligible_source_rows"]
    assert before["excluded_source_rows"][:-1] == after["excluded_source_rows"][:-1]
    assert before["excluded_source_rows"][-1] != after["excluded_source_rows"][-1]


def funding_source():
    spec = dict(url="https://www.deribit.com/api/v2/public/get_funding_rate_history?start_timestamp=0&end_timestamp=10800000")
    rows = [dict(timestamp=t*HOUR_MS, index_price="100", prev_index_price="99",
        interest_1h="-0.0001", interest_8h="0.0002") for t in (1, 3)]
    return spec, rows


def test_signed_rate_and_gap_not_zero_fill_or_eight_hour_cashflow():
    spec, rows = funding_source();result = funding(spec, rows)
    assert result["rows"] == 2 and result["missing_hours"] == 1
    assert result["nonuniform_steps"] == 1
    assert result["actual_funding_payments"] is None


@pytest.mark.parametrize("change", ["duplicate", "future", "bool", "nan", "negative_index"])
def test_invalid_funding_values_reject(change):
    spec, rows = funding_source()
    if change == "duplicate":rows[-1]["timestamp"] = rows[0]["timestamp"]
    elif change == "future":rows[-1]["timestamp"] += HOUR_MS
    elif change == "bool":rows[-1]["timestamp"] = True
    elif change == "nan":rows[-1]["interest_1h"] = "NaN"
    else:rows[-1]["index_price"] = "-1"
    with pytest.raises(ValueError):funding(spec, rows)


def test_fixing_uses_correct_index_original_decimal_date_and_unique_key():
    spec = dict(url="https://www.deribit.com/api/v2/public/get_delivery_prices?index_name=eth_usdc")
    rows = dict(data=[dict(date="2026-03-27", delivery_price="2066.8900")])
    assert fixings(spec, rows) == {"2026-03-27":"2066.8900"}
    with pytest.raises(ValueError, match="substitute"):
        fixings(dict(url=spec["url"].replace("eth_usdc", "eth_usd")), rows)
    with pytest.raises(ValueError, match="duplicate"):
        fixings(spec, dict(data=rows["data"]*2))
