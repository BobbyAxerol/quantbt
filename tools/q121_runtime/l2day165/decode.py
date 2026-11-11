"""Full source scan, lossless bounded slices, no matching or financial account."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import re
from decimal import Decimal

from ..observed_binance import decode, decimal_text
from ..source165.metadata import save
from .archives import DecodeBudget, MeteredReader, members, lines
from .book import BookScan, epoch_ms
from .control import DOC, LANE, RAW, PLAN

HEADER = ["instrument_name", "trade_id", "side", "price", "size", "created_time", "source"]
TRADE_DECIMAL = re.compile(r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,3})?\Z", re.ASCII)


def trade_decimal(text):
    if not isinstance(text, str) or len(text) > 128 or not TRADE_DECIMAL.fullmatch(text):
        raise ValueError("INVALID_NATIVE_TRADE_DECIMAL_TEXT")
    amount = Decimal(text)
    if not amount.is_finite() or amount <= 0 or abs(amount.as_tuple().exponent) > 128:
        raise ValueError("NONPOSITIVE_OR_UNBOUNDED_NATIVE_TRADE_AMOUNT")
    return amount


class RetentionBudget:
    def __init__(self, limit):
        self.limit, self.used = limit, 0


class Sink:
    def __init__(self, path, budget):
        self.stream, self.budget = path.open("xb"), budget
    def write(self, data):
        if self.budget.used + len(data) > self.budget.limit:
            raise ValueError("NORMALIZED_COMPRESSED_BUDGET_EXCEEDED")
        count = self.stream.write(data); self.budget.used += count
        return count
    def flush(self):
        self.stream.flush()
    def close(self):
        self.stream.flush(); os.fsync(self.stream.fileno()); self.stream.close()


class SliceWriter:
    def __init__(self, path, budget):
        self.path, self.count, self.hash = path, 0, hashlib.sha256()
        self.sink = Sink(path, budget)
        try:
            self.gzip = gzip.GzipFile(filename="", mode="wb", fileobj=self.sink, mtime=0)
        except BaseException:
            self.sink.close()
            raise
    def add(self, member, row, raw):
        self.gzip.write((json.dumps({"member": member, "row": row, "raw": raw.decode("utf-8")},
                                   separators=(",", ":"), ensure_ascii=True) + "\n").encode())
        self.count += 1; self.hash.update(raw)
    def close(self):
        try:
            self.gzip.close()
        finally:
            self.sink.close()
        self.path.chmod(0o400)
    def verify(self, budget):
        digest, count = hashlib.sha256(), 0
        with gzip.open(self.path, "rb") as stream:
            for line in lines(MeteredReader(stream, budget)):
                value = json.loads(line)
                digest.update(value["raw"].encode("utf-8")); count += 1
        if digest.hexdigest() != self.hash.hexdigest() or count != self.count:
            raise ValueError("NORMALIZED_LOSSLESS_READBACK_FAILED")
        return {"path": self.path.name, "rows": count, "raw_rows_sha256": digest.hexdigest(),
                "compressed_bytes": self.path.stat().st_size, "lossless_readback": "PASS"}


def trade_row(raw):
    values = next(csv.reader([raw.decode("utf-8")]))
    if (len(values) != 7 or values[0] != "ETH-USDT" or values[2] not in {"buy", "sell"}
            or not values[1].isascii() or not values[1].isdecimal()):
        raise ValueError("UNREGISTERED_TRADE_ROW_SCHEMA")
    trade_decimal(values[3]); trade_decimal(values[4])
    return int(values[1]), epoch_ms(values[5]), values[2]


def execute():
    plan = json.loads(PLAN.read_bytes())
    inspection = json.loads((LANE / "inspect/result.json").read_bytes())
    # A conservative allowance charges synthetic fixture decompression too.
    debit = inspection["decompressed_bytes_attempted"] + 1024**2
    budget = DecodeBudget(plan["maximum_decompressed_bytes"] - debit)
    output = LANE / "normalized"; output.mkdir()
    retained = RetentionBudget(24 * 1024**2)
    starts = plan["window_start_ms"]
    ends = [value + 180000 for value in starts]
    writers = {kind: [SliceWriter(output / f"{kind}-{i}.jsonl.gz", retained) for i in range(2)]
               for kind in ("book", "trades")}
    scanner, bootstrap, closing = BookScan(), [None, None], [None, None]
    archives, failure = [], None
    global_trade_id = None
    try:
        for item in plan["objects"]:
            member_summaries = []
            before = budget.used
            with members(RAW / (item["filename"] + ".payload"), item["kind"], budget) as streams:
                for name, declared, stream in streams:
                    row_count, first, last, regressions = 0, None, None, 0
                    duplicate_or_reversed_ids = 0
                    buy, sell = 0, 0
                    for ordinal, raw in enumerate(lines(stream), 1):
                        if item["kind"] == "book400":
                            # Probe timestamp without applying a future row to a cutoff state.
                            event = decode(raw)
                            timestamp = epoch_ms(event.get("ts"))
                            for i, start in enumerate(starts):
                                if bootstrap[i] is None and timestamp > start:
                                    bootstrap[i] = scanner.bootstrap(start)
                                if closing[i] is None and timestamp >= ends[i]:
                                    closing[i] = {"member": name, "row": ordinal, "ts_ms": timestamp}
                            scanner.apply(event, name, ordinal)
                            kind = "book"
                        else:
                            if ordinal == 1:
                                if next(csv.reader([raw.decode("utf-8-sig")])) != HEADER:
                                    raise ValueError("UNREGISTERED_TRADE_HEADER")
                                continue
                            identity, timestamp, side = trade_row(raw)
                            if global_trade_id is not None and identity <= global_trade_id:
                                duplicate_or_reversed_ids += 1
                            global_trade_id = identity
                            buy += int(side == "buy"); sell += int(side == "sell")
                            kind = "trades"
                        if last is not None and timestamp < last:
                            regressions += 1
                        first = timestamp if first is None else first
                        last = timestamp; row_count += 1
                        for i, start in enumerate(starts):
                            if start <= timestamp < ends[i]:
                                writers[kind][i].add(name, ordinal, raw)
                        if kind == "book" and row_count % 250000 == 0:
                            print(json.dumps({"book_rows": row_count, "last_ts_ms": timestamp,
                                             "decompressed_bytes": budget.used}), flush=True)
                    member_summaries.append({"name": name, "declared_bytes": declared,
                        "data_rows": row_count, "first_ts_ms": first, "last_ts_ms": last,
                        "timestamp_regressions": regressions,
                        "duplicate_or_reversed_trade_ids": duplicate_or_reversed_ids if item["kind"] == "trades" else None,
                        "buy_native_side_rows": buy if item["kind"] == "trades" else None,
                        "sell_native_side_rows": sell if item["kind"] == "trades" else None})
            archives.append({"id": item["id"], "filename": item["filename"], "container_integrity": "PASS",
                             "decompressed_bytes": budget.used - before, "members": member_summaries})
    except Exception as error:
        failure = {"type": type(error).__name__, "message": str(error)}
    finally:
        for group in writers.values():
            for writer in group:
                try:
                    writer.close()
                except Exception as error:
                    if failure is None:
                        failure = {"type": type(error).__name__, "message": str(error)}
    save(LANE / "decode/scan-before-readback.json", {"archives": archives, "book": scanner.summary(),
         "bootstrap": bootstrap, "closing": closing, "failure": failure,
         "decompressed_input_bytes": budget.used})
    readbacks = []
    if failure is None:
        try:
            for group in writers.values():
                for writer in group:
                    readbacks.append(writer.verify(budget))
        except Exception as error:
            failure = {"type": type(error).__name__, "message": str(error)}
    summary = scanner.summary()
    windows = []
    for i, start in enumerate(starts):
        value = bootstrap[i]
        if value is not None:
            save(output / f"bootstrap-{i}.json", value)
        blockers = []
        if value is None or value["missing_bootstrap"]:
            blockers.append("NO_SNAPSHOT_AT_OR_BEFORE_OPENING")
        if summary["missing_sequence_rows"]:
            blockers.append("SOURCE_SEQUENCE_NOT_PROVIDED")
        if summary["timestamp_regressions"] or summary["sequence_gaps_observable"]:
            blockers.append("SOURCE_ORDER_OR_SEQUENCE_GAP")
        if closing[i] is None:
            blockers.append("WINDOW_CLOSING_FRONTIER_NOT_OBSERVED")
        blockers += ["HISTORICAL_RULES_NOT_QUALIFIED", "CROSS_STREAM_TIE_ORDER_UNRESOLVED",
                     "HISTORICAL_RECEIVE_CLOCK_NOT_PROVIDED", "FRAMING_WITNESS_MISSING_IN_ORIGINAL_CAPTURE"]
        windows.append({"start_ms": start, "end_exclusive_ms": ends[i], "closing_witness": closing[i],
                        "book_rows": writers["book"][i].count, "trade_rows": writers["trades"][i].count,
                        "status": "PARSED_CONDITIONAL_NOT_REPLAY_ADMITTED", "blockers": blockers})
    result = {"schema": "quantbt.q121165.one_day_decode.v1", "status": "SOURCE_SCAN_COMPLETE_NOT_REPLAY_ADMITTED" if failure is None else "HELD_DECODE_FAILED",
              "archives": archives, "book": summary, "windows": windows, "lossless_readbacks": readbacks,
              "decompressed_input_bytes": budget.used, "prior_inspection_bytes": inspection["decompressed_bytes_attempted"],
              "synthetic_decode_allowance_bytes": 1024**2,
              "total_decompression_charged_bytes": budget.used + debit,
              "compressed_normalized_bytes": retained.used, "failure": failure,
              "native_calls": 0, "received_at_policy": "null, no inferred latency",
              "trade_aggressor_mapping": "UNVERIFIED_NATIVE_SIDE_PRESERVED"}
    save(LANE / "decode/result.json", result)
    print(json.dumps({"status": result["status"], "book_rows": summary["rows"], "failure": failure}), flush=True)
    return int(failure is not None)
