"""Pure in-memory collection fixtures, never network or financial evidence."""
import csv
import hashlib
import io
import zipfile

import pytest

from tools.q121_runtime import collection164_archives as archives
from tools.q121_runtime import wfo163_data
from tools.q121_runtime.collection164_http import validate_object


MONTH = "2022-01"
START = 1640995200000
STOP = 1643673600000
HOUR = 3_600_000
BASENAME = "BTCUSDT-1h-2022-01.zip"
CSV_NAME = BASENAME.removesuffix(".zip") + ".csv"
HEADER = ["open_time", "open", "high", "low", "close", "volume", "close_time",
    "quote_volume", "count", "taker_buy_volume", "taker_buy_quote_volume", "ignore"]
RAW_STATUS = "RAW_CHECKSUM_FIELDS_VERIFIED_NOT_FINANCIAL_ADMITTED"


def candle(at=START):
    return [str(at), "100.123456789012345678901", "102", "99", "101", "0",
        str(at + HOUR - 1), "0", "0", "0", "0", "0"]


def fixture_zip(rows, *, members=(CSV_NAME,), header=False, bom=False):
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    if header:
        writer.writerow(HEADER)
    writer.writerows(rows)
    contents = text.getvalue().encode("utf-8")
    if bom:
        contents = b"\xef\xbb\xbf" + contents
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for member in members:
            archive.writestr(member, contents)
    body = stream.getvalue()
    checksum = f"{hashlib.sha256(body).hexdigest()}  {BASENAME}\n".encode("ascii")
    return body, checksum, contents


def test_registry_is_exactly_144_unique_objects_in_72_registered_pairs():
    specs = archives.archive_objects()
    assert len(specs) == 144
    assert len({row["id"] for row in specs}) == 144
    assert len({row["url"] for row in specs}) == 144
    pairs = [(symbol, f"{year}-{month:02d}")
        for symbol in ("BTCUSDT", "ETHBTC", "SOLUSDT")
        for year in (2022, 2023) for month in range(1, 13)]
    assert len(pairs) == 72
    for index, (symbol, month) in enumerate(pairs):
        checksum, zipped = specs[2 * index:2 * index + 2]
        prefix = f"{symbol.lower()}-{month}"
        url = (f"https://data.binance.vision/data/spot/monthly/klines/{symbol}/1h/"
            f"{symbol}-1h-{month}.zip")
        assert checksum["id"] == prefix + "-checksum"
        assert zipped["id"] == prefix + "-zip"
        assert checksum["url"] == url + ".CHECKSUM"
        assert zipped["url"] == url
        assert checksum["maximum_bytes"] == 512
        assert zipped["maximum_bytes"] == 131072
        for spec in (checksum, zipped):
            assert spec["purpose"] == "TWO_YEAR_PAIR_BASKET_TRIANGLE_SOURCE_NOT_EXECUTION"
            validate_object(spec)


@pytest.mark.parametrize("header,bom", [(False, False), (True, True)])
def test_verified_hashes_and_missing_hours_do_not_repair_source_rows(header, bom):
    body, checksum, contents = fixture_zip(
        [candle(), candle(START + 2 * HOUR)], header=header, bom=bom)
    result = archives.inspect_archive(body, checksum, BASENAME, MONTH)
    assert result["archive_sha256"] == hashlib.sha256(body).hexdigest()
    assert result["csv_sha256"] == hashlib.sha256(contents).hexdigest()
    assert result["csv_bytes"] == len(contents)
    assert result["source_rows"] == 2
    assert result["expected_rows"] == 744
    assert result["missing_open_hours"] == 742
    assert result["malformed_close_rows"] == []
    assert result["status"] == RAW_STATUS
    assert result["original_decimals"] == "RETAINED_IN_IMMUTABLE_ARCHIVE"
    assert result["candle_available_at"] == "NOT_BEFORE_CLOSE_PLUS_ONE_MS_MODELED_NOT_OBSERVED"
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        assert archive.read(CSV_NAME) == contents


@pytest.mark.parametrize("mutation", ["body", "digest", "basename"])
def test_checksum_or_archive_mutation_cannot_verify(mutation):
    body, checksum, _ = fixture_zip([candle()])
    if mutation == "body":
        body += b"altered archive"
    elif mutation == "digest":
        first = b"0" if checksum[:1] != b"0" else b"1"
        checksum = first + checksum[1:]
    else:
        checksum = checksum.replace(BASENAME.encode("ascii"), b"wrong.zip")
    with pytest.raises(ValueError, match="checksum or filename mismatch"):
        archives.inspect_archive(body, checksum, BASENAME, MONTH)


@pytest.mark.parametrize("members", [
    (CSV_NAME, "extra.csv"), ("../" + CSV_NAME,), ("nested/" + CSV_NAME,),
    ("/" + CSV_NAME,), ("wrong.csv",), (),
])
def test_multiple_traversal_or_unexpected_zip_members_reject(members):
    body, checksum, _ = fixture_zip([candle()], members=members)
    with pytest.raises(ValueError, match="one bounded unencrypted named CSV"):
        archives.inspect_archive(body, checksum, BASENAME, MONTH)


@pytest.mark.parametrize("times", [
    (START, START), (START + HOUR, START), (START + 1,), (START - HOUR,), (STOP,),
])
def test_duplicate_unsorted_unaligned_or_wrong_month_open_clocks_reject(times):
    body, checksum, _ = fixture_zip([candle(at) for at in times])
    with pytest.raises(ValueError, match="unique in-month hours"):
        archives.inspect_archive(body, checksum, BASENAME, MONTH)


@pytest.mark.parametrize("field,value", [
    (1, "0"), (2, "-1"), (3, "NaN"), (4, "Infinity"),
    (2, "100"), (3, "101"), (4, "103"),
])
def test_nonpositive_nonfinite_or_inconsistent_ohlc_is_not_a_gap(field, value):
    row = candle()
    row[field] = value
    body, checksum, _ = fixture_zip([row])
    with pytest.raises(ValueError, match="invalid OHLC cannot become a modeled gap"):
        archives.inspect_archive(body, checksum, BASENAME, MONTH)


@pytest.mark.parametrize("field,value", [
    (5, "-0.001"), (7, "-1"), (9, "-1"), (10, "-1"), (5, "NaN"), (7, "Infinity"),
])
def test_negative_or_nonfinite_source_volumes_reject(field, value):
    row = candle()
    row[field] = value
    body, checksum, _ = fixture_zip([row])
    with pytest.raises(ValueError, match="invalid source volume"):
        archives.inspect_archive(body, checksum, BASENAME, MONTH)


@pytest.mark.parametrize("rows,header,message", [
    ([], False, "empty archive"), ([], True, "empty archive"),
    ([candle()[:-1]], False, "twelve original fields"),
    ([candle() + ["extra"]], False, "twelve original fields"),
])
def test_empty_or_non_twelve_column_csv_does_not_certify_a_month(rows, header, message):
    body, checksum, _ = fixture_zip(rows, header=header)
    with pytest.raises(ValueError, match=message):
        archives.inspect_archive(body, checksum, BASENAME, MONTH)


def test_malformed_close_clock_is_retained_as_a_flag_not_financial_pass():
    row = candle(START + HOUR)
    malformed_close = START + 2 * HOUR
    row[6] = str(malformed_close)
    body, checksum, contents = fixture_zip([candle(), row], header=True)
    result = archives.inspect_archive(body, checksum, BASENAME, MONTH)
    assert result["malformed_close_rows"] == [dict(
        source_row=1, open_ms=START + HOUR, source_close_ms=malformed_close)]
    assert result["source_rows"] == 2
    assert result["missing_open_hours"] == 742
    assert result["csv_sha256"] == hashlib.sha256(contents).hexdigest()
    assert result["status"] == RAW_STATUS
    assert "PASS" not in result["status"]


@pytest.mark.parametrize("limit", ["checksum", "zip", "csv"])
def test_inspection_reuses_bounded_checksum_zip_and_csv_limits(monkeypatch, limit):
    body, checksum, contents = fixture_zip([candle()])
    if limit == "checksum":
        checksum += b" " * (513 - len(checksum))
    elif limit == "zip":
        monkeypatch.setattr(wfo163_data, "ZIP_LIMIT", len(body) - 1)
    else:
        monkeypatch.setattr(wfo163_data, "CSV_LIMIT", len(contents) - 1)
    with pytest.raises(ValueError, match="ceiling|one bounded"):
        archives.inspect_archive(body, checksum, BASENAME, MONTH)


@pytest.mark.parametrize("failure", [None, "fetch", "inspection"])
def test_collection_appends_in_place_and_retains_earlier_catalog_on_failure(monkeypatch, failure):
    specs = archives.archive_objects()[:6]
    monkeypatch.setattr(archives, "archive_objects", lambda: specs)
    body, checksum, _ = fixture_zip([candle()])
    calls = []

    class Session:
        def fetch(self, spec):
            calls.append(spec["id"])
            index = len(calls) - 1
            if failure == "fetch" and index == 4:
                raise OSError("fixture later fetch failure")
            if index in (2, 3) or failure is None and index >= 4:
                return dict(status="HTTP_FAILURE"), b""
            if failure == "inspection" and index >= 4:
                return dict(status="COMPLETE"), b"invalid published checksum"
            return dict(status="COMPLETE"), checksum if index == 0 else body

    previous = dict(id="retained-before-collection", status="RETAINED")
    summaries = [previous]
    if failure is None:
        assert archives.collect_archives(Session(), summaries) is summaries
        assert len(summaries) == 4
        assert summaries[3] == dict(id=specs[5]["id"],
            status="SOURCE_OBJECT_UNAVAILABLE_RETAINED")
    else:
        error, message = ((OSError, "later fetch failure") if failure == "fetch"
            else (ValueError, "checksum or filename mismatch"))
        with pytest.raises(error, match=message):
            archives.collect_archives(Session(), summaries)
        assert len(summaries) == 3
    assert summaries[0] is previous
    assert previous == dict(id="retained-before-collection", status="RETAINED")
    assert summaries[1]["id"] == specs[1]["id"]
    assert summaries[1]["symbol"] == "BTCUSDT"
    assert summaries[1]["month"] == MONTH
    assert summaries[1]["zip_object"] == specs[1]["id"]
    assert summaries[1]["checksum_object"] == specs[0]["id"]
    assert summaries[1]["status"] == RAW_STATUS
    assert summaries[2] == dict(id=specs[3]["id"],
        status="SOURCE_OBJECT_UNAVAILABLE_RETAINED")
    assert calls == [spec["id"] for spec in specs[:5 if failure == "fetch" else 6]]
