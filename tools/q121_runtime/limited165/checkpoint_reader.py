"""Bounded bytes-only checkpoint decoding. No filesystem, authority or retry."""
from dataclasses import dataclass
import hashlib
import re
import zlib

from ..campaign164_store import json_object, require
from .checkpoint_inventory import CheckpointPlan, EXPANSION_RESERVATION, digest, preflight
from .progress import FORMAT, _validate_rows
from .source import Row
from .units import grid, ns


@dataclass(frozen=True, slots=True)
class CheckpointRows:
    plan: CheckpointPlan
    rows: tuple


@dataclass(frozen=True, slots=True)
class CheckpointBootstrap:
    plan_sha256: str
    levels: tuple
    missing: bool


def decimal_text(value):
    """Reject enormous decimal exponents before Decimal/Fraction allocation."""
    require(type(value) is str and len(value) <= 96, "CHECKPOINT_DECIMAL_BOUND")
    match = re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE]([+-]?[0-9]{1,2}))?", value)
    require(match is not None and sum(c.isdigit() for c in value.split("e")[0].split("E")[0]) <= 40
            and abs(int(match.group(1) or 0)) <= 18, "CHECKPOINT_DECIMAL_BOUND")
    return value


def _exact(raw, size, sha, label):
    require(type(raw) is bytes and len(raw) == size
            and hashlib.sha256(raw).hexdigest() == sha, "CHECKPOINT_" + label + "_SIZE_OR_HASH")


def _expand(encoded, expected):
    # One rejection-probe byte is included in the reservation, never uncharged.
    require(type(expected) is int and 0 < expected < EXPANSION_RESERVATION,
            "CHECKPOINT_EXPANSION_BOUND")
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    raw, pending = bytearray(), encoded
    while True:
        try:
            part = decoder.decompress(pending, min(64 * 1024, expected - len(raw) + 1))
        except zlib.error as error:
            raise ValueError("CHECKPOINT_GZIP_CRC_OR_DEFLATE") from error
        raw.extend(part)
        require(len(raw) <= expected, "CHECKPOINT_EXPANSION_BOUND")
        pending = decoder.unconsumed_tail
        if decoder.eof:
            require(not decoder.unused_data and not pending, "CHECKPOINT_GZIP_TRAILING_MEMBER_OR_BYTES")
            require(len(raw) == expected, "CHECKPOINT_EXPANDED_SIZE")
            return bytes(raw)
        require(part or pending, "CHECKPOINT_GZIP_TRUNCATED")


def decode_checkpoint(encoded, plan):
    """Caller must separately authorize, reserve/debit and safely open inputs."""
    require(type(plan) is CheckpointPlan, "CHECKPOINT_PLAN_REQUIRED")
    record = plan.record()
    ref, window = record["checkpoint_ref"], record["identity"]["window"]
    _exact(encoded, ref["encoded_bytes"], ref["encoded_sha256"], "ENCODED")
    raw = _expand(encoded, ref["raw_bytes"])
    _exact(raw, ref["raw_bytes"], ref["raw_sha256"], "RAW")
    value = json_object(raw)
    require(set(value) == {"format", "identity_sha256", "lineage", "rows"}
            and value["format"] == FORMAT and value["identity_sha256"] == record["identity_sha256"]
            and digest(value["lineage"]) == digest(window["lineage_descriptor"])
            and type(value["rows"]) is list and len(value["rows"]) == window["book_rows"],
            "CHECKPOINT_IDENTITY_OR_SCHEMA")
    rows = []
    for row in value["rows"]:
        require(type(row) is list and len(row) == 5 and type(row[3]) is list and len(row[3]) <= 800
                and all(type(level) is list and len(level) == 3 for level in row[3]), "CHECKPOINT_ROW_SCHEMA")
        rows.append(Row(row[0], row[1], row[2], tuple(tuple(level) for level in row[3]), row[4]))
    return CheckpointRows(plan, _validate_rows(tuple(rows), window))


def decode_bootstrap(raw, plan):
    require(type(plan) is CheckpointPlan, "CHECKPOINT_PLAN_REQUIRED")
    record = plan.record()
    window, ref = record["identity"]["window"], record["bootstrap_ref"]
    _exact(raw, ref["bytes"], ref["sha256"], "BOOTSTRAP")
    value = json_object(raw)
    lineage = window["lineage_descriptor"]
    require(set(value) == {"kind", "cutoff_ms", "last_source_ms", "source_snapshot", "rows_processed",
            "source_sequence_certified", "missing_bootstrap", "asks", "bids"}
            and value["kind"] == "DERIVED_ARCHIVE_ROW_ORDER_ABSOLUTE_V1"
            and value["source_sequence_certified"] is False and type(value["missing_bootstrap"]) is bool
            and type(value["cutoff_ms"]) is int and value["cutoff_ms"] == window["start_ms"]
            and type(value["rows_processed"]) is int and value["rows_processed"] == lineage["prefix_rows"]
            and value["last_source_ms"] == lineage.get("tail_ms"), "CHECKPOINT_BOOTSTRAP_LINEAGE")
    snapshot, tail, missing = value["source_snapshot"], value["last_source_ms"], value["missing_bootstrap"]
    if missing:
        require(snapshot is None and (type(tail) is int and 0 <= tail <= value["cutoff_ms"]
                if value["rows_processed"] > 0 else tail is None and value["asks"] == value["bids"] == []),
                "CHECKPOINT_BOOTSTRAP_MISSING")
    else:
        require(type(tail) is int and 0 <= tail <= value["cutoff_ms"]
                and type(snapshot) is dict and set(snapshot) == {"member", "row", "ts_ms"}
                and snapshot["member"] == lineage["member"] and type(snapshot["row"]) is int
                and 0 < snapshot["row"] <= value["rows_processed"] and type(snapshot["ts_ms"]) is int
                and 0 <= snapshot["ts_ms"] <= tail, "CHECKPOINT_BOOTSTRAP_PREFIX")
    levels = []
    for name, side in (("bids", 1), ("asks", -1)):
        require(type(value[name]) is list and len(value[name]) <= 20_000, "CHECKPOINT_BOOTSTRAP_DEPTH")
        seen = set()
        for level in value[name]:
            require(type(level) is list and len(level) == 3 and all(type(v) is str for v in level),
                    "CHECKPOINT_BOOTSTRAP_LEVEL")
            price = grid(decimal_text(level[0]), "0.01", positive=True)
            lots = grid(decimal_text(level[1]), "0.000001")
            require(lots > 0, "CHECKPOINT_BOOTSTRAP_ZERO_RETAINED")
            require(price not in seen, "CHECKPOINT_BOOTSTRAP_DUPLICATE")
            seen.add(price)
            levels.append((side, price, lots))
    ns(window["start_ms"])
    # Individual historical price ages remain unknown, even with a prefix tail.
    return CheckpointBootstrap(digest(record), tuple(levels), missing)


def decode_pair(encoded, bootstraps, plans):
    """Preflight aggregate bytes including two rejection probes before decoding."""
    admission = preflight(plans)
    require(type(encoded) is tuple and type(bootstraps) is tuple and len(encoded) == len(bootstraps) == 2,
            "CHECKPOINT_PAIR_INPUTS")
    require(admission["future_read"]["exact_checkpoint_expanded_bytes"] + 2 <= EXPANSION_RESERVATION,
            "CHECKPOINT_PAIR_PROBE_RESERVATION")
    return tuple((decode_checkpoint(e, p), decode_bootstrap(b, p))
                 for e, b, p in zip(encoded, bootstraps, plans, strict=True))
