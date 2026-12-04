import pytest

from tools.q121_runtime.wfo163_market import HOUR_MS, month_bounds, parse_month, price_clock_inventory


def candle(timestamp, **changes):
    row = [str(timestamp), "100", "102", "99", "101", "2", str(timestamp+HOUR_MS-1), "202", "1", "1", "101", "0"]
    for column, value in changes.items():
        row[int(column.removeprefix("c"))] = value
    return ",".join(row)


def test_hourly_gap_reported_not_filled():
    start, _ = month_bounds("2024-04")
    content = (candle(start) + "\n" + candle(start+2*HOUR_MS) + "\n").encode()
    report = parse_month(content, kind="spot", month="2024-04")
    assert report["rows"] == 2 and report["missing_hours"] == 718
    assert report["missing_ranges_ms"][0] == [start+HOUR_MS, start+2*HOUR_MS]


@pytest.mark.parametrize("changes", [{"c1":"0"}, {"c4":"nan"}, {"c4":"inf"},
    {"c2":"100"}, {"c3":"101"}, {"c5":"-1"}, {"c6":"1711933200000"}, {"c8":"1.5"}])
def test_invalid_market_facts(changes):
    start, _ = month_bounds("2024-04")
    with pytest.raises(ValueError):
        parse_month(candle(start, **changes).encode(), kind="spot", month="2024-04")


def test_duplicate_timestamp_and_wrong_header():
    start, _ = month_bounds("2024-04")
    with pytest.raises(ValueError, match="duplicate"):
        parse_month((candle(start)+"\n"+candle(start)).encode(), kind="perpetual", month="2024-04")
    with pytest.raises(ValueError, match="header"):
        parse_month(b"timestamp,price\n0,100", kind="perpetual", month="2024-04")


def test_funding_values_not_invented_publication_or_marks():
    start, _ = month_bounds("2024-04")
    result = parse_month(f"calc_time,funding_interval_hours,last_funding_rate\n{start},8,-0.0001\n".encode(),
        kind="funding", month="2024-04")
    assert result["rows"] == 1 and result["interval_hours"] == [8]
    assert result["publication_clock"] == result["mark_price"] == "NOT_SUPPLIED"


def test_timestamp_microseconds_not_accepted_as_milliseconds():
    start, _ = month_bounds("2024-04")
    with pytest.raises(ValueError, match="out of month"):
        parse_month(candle(start*1000).encode(), kind="spot", month="2024-04")


def test_bad_close_inventory_preserves_source_and_missing_hours():
    start, _ = month_bounds("2024-04")
    content = candle(start, c6=str(start-1)).encode()
    result = price_clock_inventory(content, "2024-04")
    assert result["raw_source_rows"] == 1 and result["missing_hourly_opens"] == 719
    assert result["nonstandard_close_rows"] == [dict(row_ordinal=0, open_ms=start,
        source_close_ms=start-1, nominal_end_exclusive_ms=start+HOUR_MS, source_close_before_open=True)]
    with pytest.raises(ValueError, match="invalid hourly clock"):
        parse_month(content, kind="spot", month="2024-04")
