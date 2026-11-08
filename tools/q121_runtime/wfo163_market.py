"""Read checksummed public market facts; never infer funding publication or fills."""
from __future__ import annotations

import argparse
import calendar
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path

from tools.q121_runtime.wfo163_data import KINDS, archive_path, verify_archive

HOUR_MS = 3_600_000


def month_bounds(month):
    year, number = map(int, month.split("-"))
    start = int(datetime(year, number, 1, tzinfo=timezone.utc).timestamp()) * 1000
    return start, start + calendar.monthrange(year, number)[1] * 24 * HOUR_MS


def integer(value):
    if not value.isascii() or not value.isdigit():
        raise ValueError("exact nonnegative timestamp/count required")
    return int(value)


def number(value, *, positive=False, nonnegative=False):
    result = float(value)
    if not math.isfinite(result) or positive and result <= 0 or nonnegative and result < 0:
        raise ValueError("invalid finite market value")
    return result


def parse_month(contents, *, kind, month):
    archive_path(kind, month)
    rows = list(csv.reader(io.StringIO(contents.decode("utf-8-sig"))))
    header = rows[0] if rows else []
    funding = kind == "funding"
    expected = (["calc_time", "funding_interval_hours", "last_funding_rate"] if funding else
        ["open_time", "open", "high", "low", "close", "volume", "close_time",
         "quote_volume", "count", "taker_buy_volume", "taker_buy_quote_volume", "ignore"])
    if header == expected:
        rows = rows[1:]
    elif funding or header and not header[0].isdigit():
        raise ValueError("unexpected archive header")
    if not rows or len(rows) > 100_000:
        raise ValueError("nonempty bounded market rows required")
    start, stop = month_bounds(month)
    timestamps, intervals = [], set()
    for row in rows:
        if len(row) != (3 if funding else 12):
            raise ValueError("market row width mismatch")
        time = integer(row[0])
        if not start <= time < stop or timestamps and time <= timestamps[-1]:
            raise ValueError("market timestamps out of month, duplicate or unordered")
        timestamps.append(time)
        if funding:
            interval = integer(row[1])
            if not interval:
                raise ValueError("positive declared funding interval required")
            intervals.add(interval)
            number(row[2])
        else:
            if (time % HOUR_MS or integer(row[6]) != time + HOUR_MS - 1):
                raise ValueError(f"invalid hourly clock: open_ms={time}, close_ms={row[6]}, expected_close_ms={time + HOUR_MS - 1}")
            opening, high, low, close = (number(v, positive=True) for v in row[1:5])
            if high < max(opening, low, close) or low > min(opening, high, close):
                raise ValueError("invalid OHLC envelope")
            for column in (5, 7, 9, 10):
                number(row[column], nonnegative=True)
            integer(row[8])
            number(row[11])
    result = dict(kind=kind, month=month, rows=len(rows), first_source_time_ms=timestamps[0],
        last_source_time_ms=timestamps[-1], timestamp_unit="milliseconds")
    if funding:
        result.update(interval_hours=sorted(intervals), publication_clock="NOT_SUPPLIED",
            mark_price="NOT_SUPPLIED", quantity_entitlement="RUNTIME_STATE_REQUIRED")
    else:
        expected_count = (stop - start) // HOUR_MS
        result.update(expected_hourly_rows=expected_count, missing_hours=expected_count-len(rows),
            missing_ranges_ms=_missing_ranges(timestamps, start, stop),
            candle_availability="NOT_BEFORE_SOURCE_CLOSE_PLUS_ONE_MILLISECOND")
    return result


def _missing_ranges(timestamps, start, stop):
    result, cursor = [], start
    for stamp in timestamps:
        if stamp > cursor:
            result.append([cursor, stamp])
        cursor = stamp + HOUR_MS
    if cursor < stop:
        result.append([cursor, stop])
    return result


def price_clock_inventory(contents, month):
    rows = list(csv.reader(io.StringIO(contents.decode("utf-8-sig"))))
    if rows and not rows[0][0].isdigit():
        rows = rows[1:]
    start, stop = month_bounds(month)
    times, anomalies = [], []
    for ordinal, row in enumerate(rows):
        if len(row) != 12:
            raise ValueError("price clock inventory requires twelve source columns")
        time, close = integer(row[0]), integer(row[6])
        if not start <= time < stop or time % HOUR_MS or times and time <= times[-1]:
            raise ValueError("price clock inventory needs distinct ordered hourly opens")
        times.append(time)
        if close != time + HOUR_MS - 1:
            anomalies.append(dict(row_ordinal=ordinal, open_ms=time, source_close_ms=close,
                nominal_end_exclusive_ms=time+HOUR_MS, source_close_before_open=close < time))
    return dict(raw_source_rows=len(rows), missing_hourly_opens=(stop-start)//HOUR_MS-len(times),
        missing_open_ranges_ms=_missing_ranges(times, start, stop), nonstandard_close_rows=anomalies)


def inspect_pack(pack):
    pack = Path(pack)
    reports = sorted(pack.glob("*/collection.json"))
    if not reports:
        raise ValueError("checksummed collection manifest required")
    reviewed, seen, body_bytes = [], set(), 0
    for path in reports:
        report = json.loads(path.read_text())
        if report["status"] != "CHECKSUM_VERIFIED_NOT_DATA_ADMITTED":
            raise ValueError("incomplete/failed collection cannot be silently admitted")
        body_bytes += report["body_bytes"]
        for item in report["objects"]:
            kind, month = item["kind"], item["month"]
            if (kind, month) in seen:
                raise ValueError("duplicate collection identity")
            seen.add((kind, month))
            name = Path(archive_path(kind, month)).name
            source = path.parent / kind / name
            digest, contents = verify_archive(source.read_bytes(), source.with_suffix(".zip.CHECKSUM").read_bytes(), name)
            if digest != item["archive_sha256"] or hashlib.sha256(contents).hexdigest() != item["csv_sha256"]:
                raise ValueError("collection custody mismatch")
            try:
                row = {**parse_month(contents, kind=kind, month=month), "source_status": "VALID_FACTS"}
            except ValueError as error:
                row = dict(kind=kind, month=month, source_status="INVALID_FACTS_RETAINED", reason=str(error))
            clock_facts = {} if kind == "funding" else price_clock_inventory(contents, month)
            reviewed.append({**row, **clock_facts, "archive_sha256": digest, "csv_sha256": item["csv_sha256"]})
    months = [f"{year:04}-{month:02}" for year in range(2020, 2025) for month in range(1, 13)
        if f"{year:04}-{month:02}" <= "2024-04"]
    missing = sorted(set((kind, month) for kind in KINDS for month in months) - seen)
    gaps = sum(row.get("missing_hours", 0) for row in reviewed)
    invalid = [dict(kind=row["kind"], month=row["month"], reason=row["reason"])
        for row in reviewed if row["source_status"] != "VALID_FACTS"]
    return dict(schema="quantbt.q121163.market_facts_review.v1", status="SOURCE_REVIEW_BLOCKED" if invalid or missing else "FACTS_REVIEWED_NOT_FINANCIAL_ADMITTED",
        objects=len(reviewed), downloaded_body_bytes=body_bytes, missing_objects=missing,
        invalid_source_objects=invalid, missing_price_hours_in_valid_objects=gaps,
        valid_object_rows={kind:sum(row.get("rows", 0) for row in reviewed if row["kind"] == kind) for kind in KINDS},
        price_clock_inventory={kind:dict(raw_source_rows=sum(row.get("raw_source_rows", 0) for row in reviewed if row["kind"] == kind),
            missing_hourly_opens=sum(row.get("missing_hourly_opens", 0) for row in reviewed if row["kind"] == kind),
            nonstandard_close_rows=sum(len(row.get("nonstandard_close_rows", [])) for row in reviewed if row["kind"] == kind))
            for kind in ("spot", "perpetual")},
        source_start_utc="2020-01-01T00:00:00Z", source_end_exclusive_utc="2024-05-01T00:00:00Z",
        publication_clock="NOT_SUPPLIED", historical_rules_credit_fees="NOT_SUPPLIED",
        funding_mark_prices="NOT_SUPPLIED", financial_study_admission="PENDING_EXPLICIT_SOURCE_AND_MODEL_CONTRACT",
        per_object=reviewed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2] / ".maturin/q121-16-3/attempt-001"
    if (not args.pack.resolve().is_relative_to(root / "market-pack")
            or not args.output.resolve().is_relative_to(root)):
        raise ValueError("registered pack/output required")
    result = inspect_pack(args.pack)
    with args.output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
    print(json.dumps({key:value for key,value in result.items() if key != "per_object"}, sort_keys=True))


if __name__ == "__main__":
    main()
