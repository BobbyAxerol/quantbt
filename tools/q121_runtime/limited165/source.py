"""One-pass bounded normalized-source reader; retains original row lineage."""
import gzip
import hashlib
import json
from dataclasses import dataclass

from ..campaign164_store import json_object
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


def read_window(root, window, meter):
    ref = window["book"]
    path = root / ref["path"]
    if path.is_symlink() or path.stat().st_size != ref["bytes"]:
        raise ValueError("NORMALIZED_INPUT_IDENTITY")
    if hashlib.sha256(path.read_bytes()).hexdigest() != ref["sha256"]:
        raise ValueError("NORMALIZED_INPUT_HASH")
    rows = []
    with gzip.open(path, "rb") as stream:
        while line := stream.readline(1_048_577):
            meter["expanded_bytes"] += len(line)
            if len(line) > 1_048_576 or meter["expanded_bytes"] > 32 * 1024**2:
                raise ValueError("NORMALIZED_EXPANSION_CAP")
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
    return tuple(rows)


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
