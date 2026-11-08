"""Read-only hybrid facts, not a venue or financial-study admission.

All source ranges are half-open [start_open_ms, end_open_exclusive_ms), including
funding calculation times. Candle facts require their entire hour to be closed.
Funding calculation time is neither a publication nor a payment clock. Callers
must supply modeled availability, execution rules, fees, credit and valuation.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field, fields
import hashlib
import io
from itertools import chain
import json
from pathlib import Path
from typing import Mapping

import numpy as np

from quantbt.metrics.reporting.snapshots import SnapshotValue, immutable_storage
from tools.q121_runtime.wfo163_data import CSV_LIMIT, HOST, KINDS, ZIP_LIMIT, archive_path, verify_archive
from tools.q121_runtime.wfo163_market import HOUR_MS, integer, month_bounds, number

SCHEMA = "quantbt.q121163.hybrid_market.v1"
MAX_ROWS = 40_000
PRICE_HEADER = ("open_time", "open", "high", "low", "close", "volume", "close_time",
                "quote_volume", "count", "taker_buy_volume", "taker_buy_quote_volume", "ignore")
FUNDING_HEADER = ("calc_time", "funding_interval_hours", "last_funding_rate")


def _read(path, maximum):
    path = Path(path)
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("source custody cannot traverse symlinks")
    with path.open("rb") as stream:
        result = stream.read(maximum + 1)
    if len(result) > maximum:
        raise ValueError("source file exceeds bounded read")
    return result


def _sha(value):
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("exact lowercase SHA256 required")
    return value


def _bounds(start, stop):
    first, _ = month_bounds("2020-01")
    _, last = month_bounds("2024-04")
    if (type(start) is not int or type(stop) is not int or not first <= start < stop <= last
            or start % HOUR_MS or stop % HOUR_MS):
        raise ValueError("explicit hourly half-open range inside registered pack required")


def _freeze_columns(value, integer_columns):
    count = None
    for item in fields(value):
        if not item.init:
            continue
        dtype = np.dtype("<i8" if item.name in integer_columns else "<f8")
        array = np.asarray(getattr(value, item.name))
        if array.dtype != dtype or array.ndim != 1 or (count is not None and len(array) != count):
            raise ValueError("equal-length typed one-dimensional fact columns required")
        count = len(array)
        if count > MAX_ROWS or not np.isfinite(array).all():
            raise ValueError("bounded finite fact columns required")
        object.__setattr__(value, item.name, immutable_storage(array))
    value._seal_arrays()


@dataclass(frozen=True)
class PriceFactsV1(SnapshotValue):
    open_ms: np.ndarray
    source_close_ms: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    source_index: np.ndarray
    source_row: np.ndarray

    def __post_init__(self):
        _freeze_columns(self, {"open_ms", "source_close_ms", "source_index", "source_row"})
        if (np.any(np.diff(self.open_ms) <= 0) or np.any(self.open_ms % HOUR_MS)
                or np.any(self.source_close_ms != self.open_ms + HOUR_MS - 1)
                or any(np.any(getattr(self, name) <= 0) for name in ("open", "high", "low", "close"))
                or np.any(self.high < np.maximum.reduce((self.open, self.low, self.close)))
                or np.any(self.low > np.minimum.reduce((self.open, self.high, self.close)))
                or np.any(self.volume < 0) or np.any(self.source_index < 0) or np.any(self.source_row < 0)):
            raise ValueError("invalid normalized candle fact")


@dataclass(frozen=True)
class FundingFactsV1(SnapshotValue):
    calc_time_ms: np.ndarray
    interval_hours: np.ndarray
    rate: np.ndarray
    source_index: np.ndarray
    source_row: np.ndarray

    def __post_init__(self):
        _freeze_columns(self, {"calc_time_ms", "interval_hours", "source_index", "source_row"})
        if (np.any(np.diff(self.calc_time_ms) <= 0) or np.any(self.interval_hours <= 0)
                or np.any(self.source_index < 0) or np.any(self.source_row < 0)):
            raise ValueError("invalid funding calculation fact")


@dataclass(frozen=True, slots=True)
class ArchiveSourceV1:
    kind: str
    month: str
    relative_path: str
    archive_sha256: str
    csv_sha256: str

    def __post_init__(self):
        if self.relative_path != archive_path(self.kind, self.month):
            raise ValueError("source path differs from registered archive identity")
        _sha(self.archive_sha256)
        _sha(self.csv_sha256)

    @property
    def url(self):
        return f"https://{HOST}/data/{self.relative_path}"


@dataclass(frozen=True, slots=True)
class SpotGapV1:
    start_open_ms: int
    end_open_exclusive_ms: int
    reason: str


@dataclass(frozen=True, slots=True)
class ExcludedSpotRowV1:
    open_ms: int
    source_close_ms: int
    source_index: int
    source_row: int
    reason: str = field(default="REVIEWED_MALFORMED_SOURCE_CLOSE", init=False)


@dataclass(frozen=True, slots=True)
class HybridAssumptionsV1:
    profile: str = field(default="REAL_PRICE_RATE_MODELED_EXECUTION", init=False)
    funding_publication_clock: str = field(default="NOT_SUPPLIED", init=False)
    funding_payment_clock: str = field(default="CALLER_CONTRACT_REQUIRED", init=False)
    funding_range: str = field(default="HALF_OPEN_CALC_TIME_RANGE_NOT_PAYMENT_COVERAGE", init=False)
    funding_mark_prices: str = field(default="NOT_SUPPLIED", init=False)
    candle_availability: str = field(default="NOT_BEFORE_SOURCE_CLOSE_PLUS_ONE_MS_NOT_OBSERVED_RECEIPT", init=False)
    modeled_inputs_required: tuple[str, ...] = field(default=(
        "candle_available_at", "funding_available_at", "execution_rules", "fees", "credit", "valuation"), init=False)
    financial_study_admission: str = field(default="NOT_CERTIFIED_BY_MARKET_FACTS", init=False)


def _hash_parts(parts):
    digest = hashlib.sha256()
    for part in parts:
        payload = part if isinstance(part, bytes) else json.dumps(part, sort_keys=True, separators=(",", ":")).encode()
        digest.update(len(payload).to_bytes(8, "little"))
        digest.update(payload)
    return digest.hexdigest()


@dataclass(frozen=True)
class HybridMarketV1(SnapshotValue):
    start_open_ms: int
    end_open_exclusive_ms: int
    sources: tuple[ArchiveSourceV1, ...]
    spot: PriceFactsV1
    perpetual: PriceFactsV1
    funding: FundingFactsV1
    excluded_spot: tuple[ExcludedSpotRowV1, ...]
    spot_gaps: tuple[SpotGapV1, ...]
    grid_open_ms: np.ndarray
    assumptions: HybridAssumptionsV1 = field(default_factory=HybridAssumptionsV1, init=False)
    _identity: str = field(init=False, repr=False)
    _custody_identity: str = field(init=False, repr=False)

    def __post_init__(self):
        _bounds(self.start_open_ms, self.end_open_exclusive_ms)
        if (type(self.sources) is not tuple or not self.sources or
                any(type(source) is not ArchiveSourceV1 for source in self.sources)
                or len({(s.kind, s.month) for s in self.sources}) != len(self.sources)):
            raise TypeError("immutable source mapping required")
        if (type(self.spot) is not PriceFactsV1 or type(self.perpetual) is not PriceFactsV1
                or type(self.funding) is not FundingFactsV1 or type(self.excluded_spot) is not tuple
                or type(self.spot_gaps) is not tuple
                or any(type(e) is not ExcludedSpotRowV1 for e in self.excluded_spot)
                or any(type(g) is not SpotGapV1 for g in self.spot_gaps)):
            raise TypeError("typed immutable facts, exclusions and gap map required")
        grid = np.asarray(self.grid_open_ms)
        if grid.dtype != np.dtype("<i8") or not np.array_equal(grid, np.arange(
                self.start_open_ms, self.end_open_exclusive_ms, HOUR_MS, dtype="<i8")):
            raise ValueError("complete authoritative hourly grid required")
        object.__setattr__(self, "grid_open_ms", immutable_storage(grid))
        if not np.array_equal(self.perpetual.open_ms, grid):
            raise ValueError("perpetual must cover every authoritative hour without repair")
        for facts, kind, time_name in ((self.spot, "spot", "open_ms"),
                (self.perpetual, "perpetual", "open_ms"), (self.funding, "funding", "calc_time_ms")):
            facts.validate_snapshot()
            times = getattr(facts, time_name)
            if np.any(times < self.start_open_ms) or np.any(times >= self.end_open_exclusive_ms):
                raise ValueError("fact exceeds requested half-open prefix")
            if any(index >= len(self.sources) or self.sources[index].kind != kind for index in facts.source_index):
                raise ValueError("fact source mapping differs from its declared market kind")
        if any(e.source_index < 0 or e.source_index >= len(self.sources)
               or self.sources[e.source_index].kind != "spot" or e.source_row < 0
               or e.source_close_ms == e.open_ms + HOUR_MS - 1 for e in self.excluded_spot):
            raise ValueError("excluded rows must retain malformed spot source provenance")
        if self.spot_gaps != _gap_map(self.start_open_ms, self.end_open_exclusive_ms, self.spot, self.excluded_spot):
            raise ValueError("spot gap map differs from the actual sparse source facts")
        # Archive hashes are custody, not causal feature/RNG identity: a monthly
        # ZIP also contains rows after an earlier requested prefix.
        parts = [SCHEMA, [self.start_open_ms, self.end_open_exclusive_ms],
                 [(source.kind, source.month) for source in self.sources]]
        for facts in (self.spot, self.perpetual, self.funding):
            parts.extend(getattr(facts, item.name).tobytes() for item in fields(facts) if item.init)
        parts.extend([[item.open_ms, item.source_close_ms, item.source_index, item.source_row]
                      for item in self.excluded_spot])
        object.__setattr__(self, "_identity", _hash_parts(parts))
        object.__setattr__(self, "_custody_identity", _hash_parts([
            SCHEMA, [(s.kind, s.month, s.archive_sha256, s.csv_sha256) for s in self.sources]]))
        self._seal_arrays()

    @property
    def identity(self):
        self.validate_snapshot()
        return self._identity

    @property
    def custody_identity(self):
        self.validate_snapshot()
        return self._custody_identity

    def prefix(self, end_open_exclusive_ms):
        """Slice already-owned immutable facts; no file reads or future values."""
        self.validate_snapshot()
        _bounds(self.start_open_ms, end_open_exclusive_ms)
        if end_open_exclusive_ms > self.end_open_exclusive_ms:
            raise ValueError("cannot extend beyond admitted facts")
        sources = tuple(s for s in self.sources if month_bounds(s.month)[0] < end_open_exclusive_ms)
        remap = {old: sources.index(source) for old, source in enumerate(self.sources) if source in sources}

        def subset(facts, time_name):
            mask = getattr(facts, time_name) < end_open_exclusive_ms
            columns = {item.name: getattr(facts, item.name)[mask] for item in fields(facts) if item.init}
            columns["source_index"] = np.array([remap[int(i)] for i in columns["source_index"]], dtype="<i8")
            return type(facts)(**columns)

        exclusions = tuple(ExcludedSpotRowV1(e.open_ms, e.source_close_ms, remap[e.source_index], e.source_row)
                           for e in self.excluded_spot if e.open_ms < end_open_exclusive_ms)
        return _market(self.start_open_ms, end_open_exclusive_ms, sources,
                       subset(self.spot, "open_ms"), subset(self.perpetual, "open_ms"),
                       subset(self.funding, "calc_time_ms"), exclusions)


def _gap_map(start, stop, spot, exclusions):
    grid = np.arange(start, stop, HOUR_MS, dtype="<i8")
    if np.any(spot.open_ms < start) or np.any(spot.open_ms >= stop):
        raise ValueError("spot facts exceed declared grid")
    disposition = np.ones(len(grid), dtype=np.int8)
    disposition[np.searchsorted(grid, spot.open_ms)] = 0
    for item in exclusions:
        if not start <= item.open_ms < stop or item.open_ms % HOUR_MS:
            raise ValueError("excluded spot clock exceeds declared grid")
        position = (item.open_ms-start)//HOUR_MS
        if disposition[position] != 1:
            raise ValueError("excluded spot rows must be distinct from admitted facts and each other")
        disposition[position] = 2
    changes = np.r_[0, np.flatnonzero(np.diff(disposition)) + 1, len(grid)]
    reasons = {1: "MISSING_SOURCE_OPEN", 2: "EXCLUDED_MALFORMED_SOURCE_CLOSE"}
    return tuple(SpotGapV1(start+int(left)*HOUR_MS, start+int(right)*HOUR_MS, reasons[int(disposition[left])])
                 for left, right in zip(changes[:-1], changes[1:]) if disposition[left])


def _market(start, stop, sources, spot, perpetual, funding, exclusions):
    return HybridMarketV1(start, stop, sources, spot, perpetual, funding, exclusions,
                         _gap_map(start, stop, spot, exclusions), np.arange(start, stop, HOUR_MS, dtype="<i8"))


def _months(start, stop):
    result = []
    for year in range(2020, 2025):
        for month in range(1, 13):
            label = f"{year:04}-{month:02}"
            beginning, ending = month_bounds(label)
            if beginning < stop and ending > start:
                result.append(label)
    return result


def _manifest(pack, wanted):
    manifests = sorted(Path(pack).glob("*/collection.json"))
    if (Path(pack) / "collection.json").is_file():
        manifests.append(Path(pack) / "collection.json")
    if not manifests or len(manifests) > 156:
        raise ValueError("bounded checksummed collection manifests required")
    result, seen = {}, set()
    for path in manifests:
        report = json.loads(_read(path, 1024**2))
        if (report.get("schema") != "quantbt.q121163.archive_collection.v1"
                or report.get("status") != "CHECKSUM_VERIFIED_NOT_DATA_ADMITTED"
                or not isinstance(report.get("objects"), list)):
            raise ValueError("failed or unrecognized source collection")
        for item in report["objects"]:
            key = item["kind"], item["month"]
            relative = archive_path(*key)
            if key in seen or len(seen) >= 156:
                raise ValueError("duplicate or unbounded collection identity")
            seen.add(key)
            if item.get("url") != f"https://{HOST}/data/{relative}":
                raise ValueError("collection source URL differs from registered source")
            if key in wanted:
                result[key] = path.parent, ArchiveSourceV1(*key, relative,
                    _sha(item["archive_sha256"]), _sha(item["csv_sha256"]))
    if set(result) != wanted:
        raise ValueError("required source archive is missing; do not infer zero facts")
    return result


def _review(fact_review, sources):
    review = (json.loads(_read(fact_review, CSV_LIMIT)) if isinstance(fact_review, (str, Path)) else fact_review)
    if (not isinstance(review, Mapping) or review.get("schema") != "quantbt.q121163.market_facts_review.v1"
            or review.get("status") not in {"SOURCE_REVIEW_BLOCKED", "FACTS_REVIEWED_NOT_FINANCIAL_ADMITTED"}):
        raise ValueError("original fact review required; a blocked review is not rewritten")
    rows = {}
    for row in review.get("per_object", ()):
        key = row["kind"], row["month"]
        if key in rows:
            raise ValueError("duplicate fact-review source identity")
        rows[key] = row
    for source in sources:
        row = rows.get((source.kind, source.month))
        if row is None or (row.get("archive_sha256"), row.get("csv_sha256")) != (
                source.archive_sha256, source.csv_sha256):
            raise ValueError("source archive differs from retained fact review")
    return rows


def _rows(contents, source, start, stop):
    reader = csv.reader(io.StringIO(contents.decode("utf-8-sig")))
    first = next(reader, None)
    header = FUNDING_HEADER if source.kind == "funding" else PRICE_HEADER
    if not first or tuple(first) != header and (source.kind == "funding" or not first[0].isdigit()):
        raise ValueError("unexpected or empty source header")
    rows = reader if tuple(first) == header else chain((first,), reader)
    lower, upper = month_bounds(source.month)
    previous = -1
    for ordinal, row in enumerate(rows):
        if ordinal >= 100_000 or len(row) != len(header):
            raise ValueError("source row width/count exceeds contract")
        stamp = integer(row[0])
        if not lower <= stamp < upper or stamp <= previous:
            raise ValueError("source timestamp outside month, duplicated or unordered")
        previous = stamp
        if stamp >= stop:
            break
        if stamp >= start:
            yield ordinal, stamp, row


def load_hybrid_market(pack, *, start_open_ms, end_open_exclusive_ms, fact_review):
    """Verify requested archives once and return immutable prefix-only facts.

    ``identity`` binds normalized prefix rows, while ``custody_identity`` binds
    full monthly archive hashes. Only the former is suitable for causal cache,
    feature or RNG identity. Neither identity certifies modeled execution inputs.
    """
    _bounds(start_open_ms, end_open_exclusive_ms)
    wanted = {(kind, month) for month in _months(start_open_ms, end_open_exclusive_ms) for kind in KINDS}
    manifest = _manifest(pack, wanted)
    sources = tuple(manifest[key][1] for key in sorted(wanted))
    review = _review(fact_review, sources)
    columns = {kind: [[] for _ in range(5 if kind == "funding" else 9)] for kind in KINDS}
    exclusions = []
    for source_index, source in enumerate(sources):
        folder = manifest[source.kind, source.month][0]
        name = Path(source.relative_path).name
        path = folder / source.kind / name
        digest, contents = verify_archive(_read(path, ZIP_LIMIT), _read(path.with_suffix(".zip.CHECKSUM"), 512), name)
        if digest != source.archive_sha256 or hashlib.sha256(contents).hexdigest() != source.csv_sha256:
            raise ValueError("archive or CSV differs from collection custody")
        reviewed_anomalies = review[source.kind, source.month].get("nonstandard_close_rows", ())
        for ordinal, stamp, row in _rows(contents, source, start_open_ms, end_open_exclusive_ms):
            if source.kind == "funding":
                interval, rate = integer(row[1]), number(row[2])
                if interval <= 0:
                    raise ValueError("positive source funding interval required")
                values = (stamp, interval, rate, source_index, ordinal)
            else:
                closing = integer(row[6])
                o, h, l, c = (number(value, positive=True) for value in row[1:5])
                volume = number(row[5], nonnegative=True)
                if stamp % HOUR_MS or h < max(o, l, c) or l > min(o, h, c):
                    raise ValueError("invalid hourly OHLC facts cannot be excluded as a clock anomaly")
                for index in (7, 9, 10):
                    number(row[index], nonnegative=True)
                integer(row[8])
                number(row[11])
                if closing != stamp + HOUR_MS - 1:
                    known = any((a["row_ordinal"], a["open_ms"], a["source_close_ms"]) ==
                                (ordinal, stamp, closing) for a in reviewed_anomalies)
                    if source.kind != "spot" or not known:
                        raise ValueError("unreviewed or non-spot malformed clock must fail closed")
                    exclusions.append(ExcludedSpotRowV1(stamp, closing, source_index, ordinal))
                    continue
                values = (stamp, closing, o, h, l, c, volume, source_index, ordinal)
            target = columns[source.kind]
            if len(target[0]) >= MAX_ROWS:
                raise ValueError("normalized fact row ceiling exceeded")
            for column, value in zip(target, values):
                column.append(value)
    facts = {}
    for kind, values in columns.items():
        cls = FundingFactsV1 if kind == "funding" else PriceFactsV1
        integers = {"calc_time_ms", "interval_hours", "open_ms", "source_close_ms", "source_index", "source_row"}
        facts[kind] = cls(**{item.name: np.array(value, dtype="<i8" if item.name in integers else "<f8")
                           for item, value in zip(fields(cls), values)})
    return _market(start_open_ms, end_open_exclusive_ms, sources, facts["spot"], facts["perpetual"],
                   facts["funding"], tuple(exclusions))
