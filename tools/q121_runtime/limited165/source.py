"""One-pass bounded normalized-source reader; retains original row lineage."""
import hashlib
import json
import zlib
from dataclasses import dataclass

from ..campaign164_store import json_bytes, json_object, read_file
from .units import grid, ns


@dataclass(frozen=True, slots=True)
class Row:
    row: int
    at: int
    kind: str
    levels: tuple
    member: str = "synthetic"


def parse(value):
    raw = json_object(value["raw"].encode())
    if (set(raw) != {"instId", "action", "ts", "asks", "bids"}
            or raw["instId"] != "ETH-USDT" or raw["action"] not in {"snapshot", "update"}
            or type(raw["ts"]) is not str or len(raw["ts"]) != 13
            or not raw["ts"].isascii() or not raw["ts"].isdigit()):
        raise ValueError("SOURCE_SCHEMA_OR_INSTRUMENT")
    levels = []
    for key, side in (("bids", 1), ("asks", -1)):
        if type(raw[key]) is not list or len(raw[key]) > 400:
            raise ValueError("SOURCE_DEPTH_CAP")
        seen = set()
        for level in raw[key]:
            if type(level) is not list or len(level) != 3 or any(type(v) is not str for v in level):
                raise ValueError("SOURCE_LEVEL_SCHEMA")
            price = grid(level[0], "0.01", positive=True)
            if price in seen:
                raise ValueError("DUPLICATE_SOURCE_LEVEL")
            seen.add(price)
            levels.append((side, price, grid(level[1], "0.000001")))
    return Row(value["row"], ns(int(raw["ts"])),
               "snapshot" if raw["action"] == "snapshot" else "absolute", tuple(levels), value["member"])


def normalized_lines(encoded, allowance, meter):
    """Bound actual decoder output, including failure paths; no gzip read-ahead."""
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    compressed, pending, expanded = encoded, b"", 0
    while True:
        remaining = min(64 * 1024, allowance - expanded, 32 * 1024**2 - meter["expanded_bytes"])
        if remaining <= 0:
            raise ValueError("NORMALIZED_EXPANSION_CAP_BEFORE_EOF")
        try:
            part = decoder.decompress(compressed, remaining)
        except zlib.error as error:
            raise ValueError("NORMALIZED_GZIP_CRC_OR_DEFLATE") from error
        compressed = decoder.unconsumed_tail
        expanded += len(part); meter["expanded_bytes"] += len(part)
        pending += part
        if decoder.eof and (decoder.unused_data or compressed):
            raise ValueError("NORMALIZED_GZIP_TRAILING_MEMBER_OR_BYTES")
        while b"\n" in pending:
            line, pending = pending.split(b"\n", 1)
            if len(line) + 1 > 1_048_576: raise ValueError("NORMALIZED_LINE_CAP")
            yield line + b"\n"
        if len(pending) > 1_048_576: raise ValueError("NORMALIZED_LINE_CAP")
        if decoder.eof:
            if pending: yield pending
            return
        if not part and not compressed:
            raise ValueError("NORMALIZED_GZIP_TRUNCATED")


def read_window(root, window, meter, *, progress=None, identity=None):
    ref = window["book"]
    path = root / ref["path"]
    if progress is not None:
        if (type(identity) is not dict or hashlib.sha256(json_bytes(window)).hexdigest()
                != identity.get("window_sha256")):
            raise ValueError("PREPARATION_WINDOW_IDENTITY_MISMATCH")
        cached = progress.load_rows(window["window_id"], identity)
        if cached is not None:
            return cached
        allowance = progress.reserve_read(window["window_id"], identity)
    else:
        allowance = 32 * 1024**2 - meter["expanded_bytes"]
    rows = []
    before_expanded = meter["expanded_bytes"]
    try:
        encoded = read_file(path.parent, path.name, ref["bytes"])
        if len(encoded) != ref["bytes"] or hashlib.sha256(encoded).hexdigest() != ref["sha256"]:
            raise ValueError("NORMALIZED_INPUT_IDENTITY_OR_HASH")
        for line in normalized_lines(encoded, allowance, meter):
            value = json_object(line)
            if set(value) != {"member", "row", "raw"}:
                raise ValueError("NORMALIZED_WRAPPER_SCHEMA")
            row = parse(value)
            expected = window["first_in_window_source_row"] + len(rows)
            if (type(row.row) is not int or row.row != expected
                    or row.member != window["lineage_descriptor"]["member"]
                    or not ns(window["start_ms"]) <= row.at < ns(window["end_exclusive_ms"])
                    or (rows and row.at < rows[-1].at)):
                raise ValueError("SOURCE_CURSOR_CLOCK_OR_WINDOW")
            rows.append(row)
        if len(rows) != window["book_rows"]:
            raise ValueError("SOURCE_ROW_COUNT")
        result = tuple(rows)
        if progress is not None:
            progress.complete_read(window["window_id"], identity, result, meter["expanded_bytes"] - before_expanded)
        return result
    except BaseException as error:
        if progress is not None:
            progress.fail_read(window["window_id"], identity, error)
        raise


def bootstrap(root, window):
    ref = window["bootstrap_state"]
    path = root / ref["path"]
    raw = path.read_bytes()
    if path.is_symlink() or len(raw) != ref["bytes"] or hashlib.sha256(raw).hexdigest() != ref["sha256"]:
        raise ValueError("BOOTSTRAP_IDENTITY")
    value = json_object(raw)
    if (value["cutoff_ms"] != window["start_ms"]
            or value["rows_processed"] != window["lineage_descriptor"]["prefix_rows"]
            or value["last_source_ms"] != window["lineage_descriptor"]["tail_ms"]):
        raise ValueError("BOOTSTRAP_LINEAGE")
    return tuple((side, grid(level[0], "0.01", positive=True), grid(level[1], "0.000001"))
                 for key, side in (("bids", 1), ("asks", -1)) for level in value[key])
