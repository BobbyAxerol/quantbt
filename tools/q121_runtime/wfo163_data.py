"""Bounded Binance-owned archive acquisition; no strategy or financial execution."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import HTTPSHandler, HTTPRedirectHandler, Request, build_opener
import zipfile

HOST = "data.binance.vision"
ZIP_LIMIT, CSV_LIMIT, TOTAL_LIMIT = 2 * 1024**2, 4 * 1024**2, 32 * 1024**2
KINDS = ("spot", "perpetual", "funding")


def archive_path(kind, month):
    if kind not in KINDS or not re.fullmatch(r"20\d\d-(?:0[1-9]|1[0-2])", month):
        raise ValueError("registered archive kind/month required")
    if not "2020-01" <= month <= "2024-04":
        raise ValueError("month outside registered collection")
    if kind == "funding":
        return f"futures/um/monthly/fundingRate/ETHUSDT/ETHUSDT-fundingRate-{month}.zip"
    market = "spot" if kind == "spot" else "futures/um"
    return f"{market}/monthly/klines/ETHUSDT/1h/ETHUSDT-1h-{month}.zip"


class SameHostRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def validate_url(url):
    parsed = urlparse(url)
    if (parsed.scheme != "https" or parsed.hostname != HOST or parsed.port not in (None, 443)
            or parsed.username or parsed.password or parsed.query or parsed.fragment
            or not parsed.path.startswith("/data/")):
        raise ValueError("only registered public HTTPS archive host allowed")


def fetch(url, maximum):
    validate_url(url)
    opener = build_opener(HTTPSHandler(), SameHostRedirect())
    request = Request(url, headers={"User-Agent": "QuantBT-Q121163-public-data-admission"})
    with opener.open(request, timeout=30) as response:
        validate_url(response.geturl())
        payload = response.read(maximum + 1)
    if len(payload) > maximum:
        raise ValueError("download body exceeds registered ceiling")
    return payload


def verify_archive(payload, checksum, basename):
    if len(payload) > ZIP_LIMIT or len(checksum) > 512:
        raise ValueError("archive/checksum size exceeds registered ceiling")
    fields = checksum.decode("ascii").strip().split()
    actual = hashlib.sha256(payload).hexdigest()
    if len(fields) != 2 or fields != [actual, basename]:
        raise ValueError("published checksum or filename mismatch")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members = archive.infolist()
        expected = basename.removesuffix(".zip") + ".csv"
        if (len(members) != 1 or members[0].filename != expected
                or members[0].is_dir() or members[0].file_size > CSV_LIMIT
                or members[0].flag_bits & 1):
            raise ValueError("expected one bounded unencrypted named CSV member")
        contents = archive.read(members[0])
    if len(contents) > CSV_LIMIT:
        raise ValueError("CSV exceeds registered ceiling")
    return actual, contents


def acquire(output, *, months, downloader=fetch):
    from datetime import datetime, timezone

    if not months or len(set(months)) != len(months):
        raise ValueError("nonempty unique registered months required")
    paths = [(kind, month, archive_path(kind, month)) for month in months for kind in KINDS]
    output = Path(output)
    if output.is_symlink() or output.exists():
        raise ValueError("fresh exclusive collection output required")
    output.mkdir(parents=True, exist_ok=False)
    rows, total = [], 0
    try:
        for kind, month, path in paths:
            url, basename = f"https://{HOST}/data/{path}", Path(path).name
            checksum = downloader(url + ".CHECKSUM", 512)
            payload = downloader(url, ZIP_LIMIT)
            total += len(payload) + len(checksum)
            if total > TOTAL_LIMIT:
                raise ValueError("registered total download ceiling exceeded")
            sha, csv = verify_archive(payload, checksum, basename)
            folder = output / kind
            folder.mkdir(exist_ok=True)
            for name, content in ((basename, payload), (basename + ".CHECKSUM", checksum)):
                with (folder / name).open("xb") as stream:
                    stream.write(content)
            row = dict(kind=kind, month=month, url=url, archive_sha256=sha,
                csv_sha256=hashlib.sha256(csv).hexdigest(), csv_bytes=len(csv),
                first_row=csv.splitlines()[0].decode("utf-8-sig"),
                retrieved_utc=datetime.now(timezone.utc).isoformat())
            with (folder / (basename + ".receipt.json")).open("x") as stream:
                json.dump(row, stream, sort_keys=True, indent=2, allow_nan=False)
            rows.append(row)
        report = dict(schema="quantbt.q121163.archive_collection.v1",
            status="CHECKSUM_VERIFIED_NOT_DATA_ADMITTED", objects=rows, body_bytes=total)
    except Exception as error:
        report = dict(schema="quantbt.q121163.archive_collection.v1", status="FAIL_RETAINED",
            objects=rows, body_bytes=total, error_type=type(error).__name__, error=str(error))
        with (output / "collection.json").open("x") as stream:
            json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
        raise
    with (output / "collection.json").open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--months", nargs="+", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2] / ".maturin/q121-16-3/attempt-001/market-pack"
    output = args.output.absolute()
    if not output.is_relative_to(root) or output == root or any(p.is_symlink() for p in (output, *output.parents)):
        raise ValueError("collection output must be a fresh child of the registered market-pack")
    if not output.resolve().is_relative_to(root.resolve()):
        raise ValueError("collection output cannot escape the registered market-pack")
    summary = acquire(output, months=args.months)
    print(json.dumps({"status": summary["status"], "objects": len(summary["objects"]),
        "body_bytes": summary["body_bytes"]}, sort_keys=True))


if __name__ == "__main__":
    main()
