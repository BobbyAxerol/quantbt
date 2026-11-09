"""Registered two-year spot archives and independent source-field checks."""
from __future__ import annotations

import csv
from decimal import Decimal
import hashlib
import io
from pathlib import Path

from .wfo163_data import verify_archive
from .wfo163_market import HOUR_MS, integer, month_bounds

SYMBOLS = ("BTCUSDT", "ETHBTC", "SOLUSDT")
MONTHS = tuple(f"{year}-{month:02}" for year in (2022, 2023) for month in range(1, 13))


def archive_objects():
    result = []
    for symbol in SYMBOLS:
        for month in MONTHS:
            name = f"{symbol}-1h-{month}.zip"
            url = f"https://data.binance.vision/data/spot/monthly/klines/{symbol}/1h/{name}"
            prefix = f"{symbol.lower()}-{month}"
            for suffix, maximum, ending in (("checksum", 512, ".CHECKSUM"), ("zip", 131072, "")):
                result.append(dict(id=prefix+"-"+suffix, url=url+ending, maximum_bytes=maximum,
                    purpose="TWO_YEAR_PAIR_BASKET_TRIANGLE_SOURCE_NOT_EXECUTION"))
    return result


def inspect_archive(body, checksum, basename, month):
    digest, contents = verify_archive(body, checksum, basename)
    rows = list(csv.reader(io.StringIO(contents.decode("utf-8-sig"))))
    if rows and rows[0] and rows[0][0] == "open_time":
        rows = rows[1:]
    start, stop = month_bounds(month)
    prior, bad_clocks = None, []
    for i, row in enumerate(rows):
        if len(row) != 12:
            raise ValueError("source candle needs twelve original fields")
        at, close = integer(row[0]), integer(row[6])
        if not start <= at < stop or at % HOUR_MS or prior is not None and at <= prior:
            raise ValueError("source open timestamps are not unique in-month hours")
        prior = at
        opening, high, low, closing = [Decimal(v) for v in row[1:5]]
        if (any(not v.is_finite() or v <= 0 for v in (opening, high, low, closing))
                or not low <= min(opening, closing) <= max(opening, closing) <= high):
            raise ValueError("invalid OHLC cannot become a modeled gap")
        for field in (5, 7, 9, 10):
            value = Decimal(row[field])
            if not value.is_finite() or value < 0:
                raise ValueError("invalid source volume")
        integer(row[8])
        if close != at+HOUR_MS-1:
            bad_clocks.append(dict(source_row=i, open_ms=at, source_close_ms=close))
    if not rows:
        raise ValueError("empty archive does not certify a month")
    return dict(archive_sha256=digest, csv_sha256=hashlib.sha256(contents).hexdigest(),
        csv_bytes=len(contents), source_rows=len(rows), expected_rows=(stop-start)//HOUR_MS,
        missing_open_hours=(stop-start)//HOUR_MS-len(rows), malformed_close_rows=bad_clocks,
        status="RAW_CHECKSUM_FIELDS_VERIFIED_NOT_FINANCIAL_ADMITTED",
        candle_available_at="NOT_BEFORE_CLOSE_PLUS_ONE_MS_MODELED_NOT_OBSERVED",
        original_decimals="RETAINED_IN_IMMUTABLE_ARCHIVE")


def collect_archives(session, summaries):
    specs = archive_objects()
    for i in range(0, len(specs), 2):
        check, zipped = specs[i:i+2]
        rc, checksum = session.fetch(check)
        rz, body = session.fetch(zipped)
        if rc["status"] != "COMPLETE" or rz["status"] != "COMPLETE":
            summaries.append(dict(id=zipped["id"], status="SOURCE_OBJECT_UNAVAILABLE_RETAINED"))
            continue
        basename = Path(zipped["url"]).name
        month = basename[-11:-4]
        summaries.append(dict(id=zipped["id"], symbol=basename.split("-", 1)[0], month=month,
            zip_object=zipped["id"], checksum_object=check["id"],
            **inspect_archive(body, checksum, basename, month)))
    return summaries
