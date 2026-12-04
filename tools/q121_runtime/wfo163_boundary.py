"""One May 1 funding calculation fact; no signal rights or financial admission."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from tools.q121_runtime.wfo163_data import CSV_LIMIT, HOST, ZIP_LIMIT, fetch, verify_archive
from tools.q121_runtime.wfo163_hybrid import _hash_parts, _read, _rows, _sha
from tools.q121_runtime.wfo163_market import integer, month_bounds, number

SCHEMA = "quantbt.q121163.boundary_funding.v1"
MONTH = "2024-05"
CLOSING_TIME_MS, MONTH_STOP_MS = month_bounds(MONTH)
RELATIVE_PATH = "futures/um/monthly/fundingRate/ETHUSDT/ETHUSDT-fundingRate-2024-05.zip"
URL = f"https://{HOST}/data/{RELATIVE_PATH}"
BASENAME = Path(RELATIVE_PATH).name
CHECKSUM_LIMIT = 512
BODY_LIMIT = ZIP_LIMIT + CHECKSUM_LIMIT
MANIFEST_LIMIT = 64 * 1024
PURPOSE = "CLOSING_CALCULATION_ONLY"
STATUS = "EXACT_CLOSING_CALCULATION_FACT_ONLY"


def _rights(closing_time_ms, purpose):
    if type(closing_time_ms) is not int or closing_time_ms != CLOSING_TIME_MS or purpose != PURPOSE:
        raise ValueError("only the exact registered closing calculation is permitted; signals forbidden")


@dataclass(frozen=True, slots=True)
class BoundaryArchiveSourceV1:
    archive_sha256: str
    csv_sha256: str
    checksum_sha256: str
    kind: str = field(default="funding", init=False)
    month: str = field(default=MONTH, init=False)
    relative_path: str = field(default=RELATIVE_PATH, init=False)

    def __post_init__(self):
        for value in (self.archive_sha256, self.csv_sha256, self.checksum_sha256):
            _sha(value)

    @property
    def custody_identity(self):
        return _hash_parts([SCHEMA, URL, self.archive_sha256, self.csv_sha256, self.checksum_sha256])


@dataclass(frozen=True, slots=True)
class ClosingFundingFactV1:
    source: BoundaryArchiveSourceV1
    source_row_ordinal: int
    source_row: tuple[str, str, str]
    purpose: str = field(default=PURPOSE, init=False)

    def __post_init__(self):
        if (type(self.source) is not BoundaryArchiveSourceV1
                or type(self.source_row_ordinal) is not int or self.source_row_ordinal != 0
                or type(self.source_row) is not tuple or len(self.source_row) != 3
                or any(type(value) is not str for value in self.source_row)):
            raise ValueError("immutable exact first-of-month source row required")
        _rights(self.calc_time_ms, self.purpose)
        if self.interval_hours <= 0:
            raise ValueError("positive source funding interval required")
        number(self.source_row[2])

    @property
    def calc_time_ms(self):
        return integer(self.source_row[0])

    @property
    def interval_hours(self):
        return integer(self.source_row[1])

    @property
    def rate(self):
        return number(self.source_row[2])

    @property
    def identity(self):
        # Full-month hashes are custody, never exact-row/causal identity.
        return _hash_parts([SCHEMA, URL, self.purpose, self.source_row])

    @property
    def custody_identity(self):
        return self.source.custody_identity


def _registration():
    return dict(schema="quantbt.q121163.boundary_source_registration.v1",
        source=dict(kind="funding", month=MONTH, url=URL, checksum_url=URL + ".CHECKSUM"),
        limits=dict(zip_bytes=ZIP_LIMIT, checksum_bytes=CHECKSUM_LIMIT, csv_bytes=CSV_LIMIT,
            total_body_bytes=BODY_LIMIT, requests=2, workers=1, timeout_seconds=30, retries=0),
        closing_time_ms=CLOSING_TIME_MS, purpose=PURPOSE, suffix_use="CUSTODY_ONLY_SIGNALS_FORBIDDEN")


def _closing_fact(contents, source):
    selected = None
    # Validate the entire bounded CSV, but retain only the exact closing row.
    for ordinal, stamp, row in _rows(contents, source, CLOSING_TIME_MS, MONTH_STOP_MS):
        if integer(row[1]) <= 0:
            raise ValueError("positive source funding interval required")
        number(row[2])
        if stamp == CLOSING_TIME_MS:
            selected = ClosingFundingFactV1(source, ordinal, tuple(row))
    if selected is None:
        raise ValueError("exact closing funding calculation is missing; do not infer zero")
    return selected


def _fact_record(fact):
    return dict(source_row_ordinal=fact.source_row_ordinal, source_row=list(fact.source_row),
        calc_time_ms=fact.calc_time_ms, interval_hours=fact.interval_hours, rate=fact.rate,
        identity=fact.identity)


def _encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def _write(path, payload):
    with path.open("xb") as stream:
        stream.write(payload)


def _now():
    return datetime.now(timezone.utc).isoformat()


def acquire(output, *, downloader=fetch):
    """Acquire only the two registered objects, retaining bounded failure evidence."""
    output = Path(output).absolute()
    if output.exists() or any(path.is_symlink() for path in (output, *output.parents)):
        raise ValueError("fresh exclusive nonsymlink supplement output required")
    output.mkdir(parents=True, exist_ok=False)
    registration = _encoded(dict(_registration(), registered_utc=_now()))
    _write(output / "source-registration.json", registration)
    report = dict(schema=SCHEMA, status="FAIL_RETAINED", purpose=PURPOSE,
        source_registration_sha256=hashlib.sha256(registration).hexdigest(), body_bytes=0,
        retrieved_utc={}, publication_clock="NOT_SUPPLIED", payment_clock="CALLER_CONTRACT_REQUIRED",
        mark_price="NOT_SUPPLIED", quantity_entitlement="RUNTIME_STATE_REQUIRED",
        financial_study_admission="NOT_CERTIFIED", suffix_use="CUSTODY_ONLY_SIGNALS_FORBIDDEN")
    try:
        folder = output / "funding"
        folder.mkdir()
        bodies = []
        for url, name, maximum in ((URL + ".CHECKSUM", BASENAME + ".CHECKSUM", CHECKSUM_LIMIT),
                                   (URL, BASENAME, ZIP_LIMIT)):
            body = downloader(url, maximum)
            if not isinstance(body, bytes):
                raise ValueError("bounded byte response required")
            report["body_bytes"] += len(body)
            if len(body) > maximum or report["body_bytes"] > BODY_LIMIT:
                raise ValueError("supplement response exceeds registered ceiling")
            report["retrieved_utc"][name] = _now()
            _write(folder / name, body)
            bodies.append(body)
        checksum, payload = bodies
        digest, contents = verify_archive(payload, checksum, BASENAME)
        source = BoundaryArchiveSourceV1(digest, hashlib.sha256(contents).hexdigest(),
                                         hashlib.sha256(checksum).hexdigest())
        fact = _closing_fact(contents, source)
        report.update(status=STATUS, source=asdict(source), closing_fact=_fact_record(fact),
            csv_bytes=len(contents), archive_custody_identity=fact.custody_identity)
    except Exception as error:
        report.update(error_type=type(error).__name__, error=str(error))
        _write(output / "boundary.json", _encoded(report))
        raise
    _write(output / "boundary.json", _encoded(report))
    return report


def load_closing_funding(supplement, *, closing_time_ms: int, purpose: str) -> ClosingFundingFactV1:
    """Read-only revalidation of one closing fact; no suffix or signal API."""
    _rights(closing_time_ms, purpose)
    supplement = Path(supplement)
    report = json.loads(_read(supplement / "boundary.json", MANIFEST_LIMIT))
    registration_bytes = _read(supplement / "source-registration.json", MANIFEST_LIMIT)
    registration = json.loads(registration_bytes)
    if type(report) is not dict or type(registration) is not dict:
        raise ValueError("registered supplement objects required")
    if (registration != dict(_registration(), registered_utc=registration.get("registered_utc"))
            or not isinstance(registration.get("registered_utc"), str)
            or report.get("source_registration_sha256") != hashlib.sha256(registration_bytes).hexdigest()):
        raise ValueError("supplement source/ceilings differ from prior registration")
    expected = dict(schema=SCHEMA, status=STATUS, purpose=PURPOSE,
        publication_clock="NOT_SUPPLIED", payment_clock="CALLER_CONTRACT_REQUIRED",
        mark_price="NOT_SUPPLIED", quantity_entitlement="RUNTIME_STATE_REQUIRED",
        financial_study_admission="NOT_CERTIFIED", suffix_use="CUSTODY_ONLY_SIGNALS_FORBIDDEN")
    if any(report.get(key) != value for key, value in expected.items()):
        raise ValueError("failed or unrecognized closing-only supplement")
    path = supplement / "funding" / BASENAME
    payload = _read(path, ZIP_LIMIT)
    checksum = _read(path.with_suffix(".zip.CHECKSUM"), CHECKSUM_LIMIT)
    digest, contents = verify_archive(payload, checksum, BASENAME)
    source = BoundaryArchiveSourceV1(digest, hashlib.sha256(contents).hexdigest(),
                                     hashlib.sha256(checksum).hexdigest())
    fact = _closing_fact(contents, source)
    if (report.get("source") != asdict(source) or report.get("closing_fact") != _fact_record(fact)
            or report.get("archive_custody_identity") != fact.custody_identity
            or report.get("csv_bytes") != len(contents)
            or report.get("body_bytes") != len(payload) + len(checksum)):
        raise ValueError("closing fact or archive custody differs from retained supplement")
    try:
        clocks = [registration["registered_utc"], report["retrieved_utc"][BASENAME + ".CHECKSUM"],
                  report["retrieved_utc"][BASENAME]]
        parsed = [datetime.fromisoformat(value) for value in clocks]
        if any(value.utcoffset() != timezone.utc.utcoffset(None) for value in parsed) or parsed != sorted(parsed):
            raise ValueError("registration must precede UTC retrieval clocks")
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("ordered registration/retrieval custody clocks required, not publication") from error
    return fact


def _registered_path(path):
    root = Path(__file__).resolve().parents[2] / ".maturin/q121-16-3/attempt-001/market-pack"
    path = path.absolute()
    resolved, resolved_root = path.resolve(), root.resolve()
    if (resolved == resolved_root or not path.is_relative_to(root) or not resolved.is_relative_to(resolved_root)
            or any(part.is_symlink() for part in (path, *path.parents))):
        raise ValueError("supplement must be a nonsymlink child of the registered market-pack")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("acquire").add_argument("--output", type=Path, required=True)
    commands.add_parser("inspect").add_argument("--supplement", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "acquire":
        result = acquire(_registered_path(args.output))
        print(json.dumps({key: result[key] for key in ("status", "body_bytes", "closing_fact")}, sort_keys=True))
    else:
        fact = load_closing_funding(_registered_path(args.supplement),
            closing_time_ms=CLOSING_TIME_MS, purpose=PURPOSE)
        print(json.dumps(dict(_fact_record(fact), archive_custody_identity=fact.custody_identity), sort_keys=True))


if __name__ == "__main__":
    main()
