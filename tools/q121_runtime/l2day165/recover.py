"""Cold byte-level book reuse and full trade recovery, never replays an account."""
from __future__ import annotations

import csv
import gzip
import json

from .archives import DecodeBudget, MeteredReader, members, lines
from .control import LANE, RAW, PLAN
from .decode import HEADER, RetentionBudget, SliceWriter, trade_row
from ..source165.metadata import save


def verify_book_prefix(path, expected, budget):
    if not expected:
        raise ValueError("NO_SAVED_BOOK_ROWS_TO_VERIFY")
    remaining = dict(expected)
    matched = 0
    with members(path, "book400", budget, prefix_only=True) as streams:
        for member, _, stream in streams:
            for ordinal, raw in enumerate(lines(stream), 1):
                key = (member, ordinal)
                if key in remaining:
                    if raw != remaining.pop(key):
                        raise ValueError("SAVED_BOOK_ROW_DIFFERS_FROM_SOURCE")
                    matched += 1
                if not remaining:
                    return matched
    raise ValueError("SAVED_BOOK_SOURCE_ROW_NOT_FOUND")


def execute():
    plan = json.loads(PLAN.read_bytes())
    old = json.loads((LANE / "decode/result.json").read_bytes())
    scan = json.loads((LANE / "decode/scan-before-readback.json").read_bytes())
    diagnosis = json.loads((LANE / "trade-diagnosis/result.json").read_bytes())
    debit = old["total_decompression_charged_bytes"] + diagnosis["decompressed_bytes_attempted"] + 1024**2
    budget = DecodeBudget(plan["maximum_decompressed_bytes"] - debit)
    targets = {}
    for index, window in enumerate(old["windows"]):
        count = 0
        with gzip.open(LANE / f"normalized/book-{index}.jsonl.gz", "rb") as stream:
            for raw in lines(MeteredReader(stream, budget)):
                value = json.loads(raw); key = (value["member"], value["row"])
                if key in targets:
                    raise ValueError("OVERLAPPING_BOOK_SLICES")
                targets[key] = value["raw"].encode("utf-8"); count += 1
                if count > window["book_rows"]:
                    raise ValueError("UNEXPECTED_SAVED_BOOK_ROW_COUNT")
        if count != window["book_rows"]:
            raise ValueError("SAVED_BOOK_ROWS_MISSING")
    before_prefix = budget.used
    matched = verify_book_prefix(RAW / (plan["objects"][0]["filename"] + ".payload"), targets, budget)
    prefix_bytes = budget.used - before_prefix
    save(LANE / "recover/book-prefix-proof.json", {"status": "PASS", "matched_rows": matched,
         "decompressed_prefix_bytes": prefix_bytes, "whole_book_domain_replay": False,
         "whole_book_crc_reused_from": "decode/result.json", "partial_input_crc_claimed": False})
    output = LANE / "normalized-recovery"; output.mkdir()
    retained = RetentionBudget(24 * 1024**2 - old["compressed_normalized_bytes"])
    writers = [SliceWriter(output / f"trades-{index}.jsonl.gz", retained) for index in range(2)]
    starts = plan["window_start_ms"]
    trade_archives, last_id, failure = [], None, None
    try:
        for item in plan["objects"][1:]:
            start_bytes = budget.used; summaries = []
            with members(RAW / (item["filename"] + ".payload"), "trades", budget) as streams:
                for name, declared, stream in streams:
                    count = buy = sell = scientific = id_order = time_order = 0
                    first = last = None
                    for ordinal, raw in enumerate(lines(stream), 1):
                        values = next(csv.reader([raw.decode("utf-8-sig" if ordinal == 1 else "utf-8")]))
                        if ordinal == 1:
                            if values != HEADER:
                                raise ValueError("UNREGISTERED_TRADE_HEADER")
                            continue
                        identity, timestamp, side = trade_row(raw)
                        id_order += int(last_id is not None and identity <= last_id)
                        time_order += int(last is not None and timestamp < last)
                        last_id = identity
                        first = timestamp if first is None else first; last = timestamp
                        count += 1; buy += int(side == "buy"); sell += int(side == "sell")
                        scientific += int("e" in values[3].lower() or "e" in values[4].lower())
                        for index, start in enumerate(starts):
                            if start <= timestamp < start + 180000:
                                writers[index].add(name, ordinal, raw)
                    summaries.append({"member": name, "declared_bytes": declared, "rows": count,
                        "first_ts_ms": first, "last_ts_ms": last, "scientific_notation_rows": scientific,
                        "trade_id_nonincreasing": id_order, "timestamp_regressions": time_order,
                        "buy_native_side_rows": buy, "sell_native_side_rows": sell})
            trade_archives.append({"id": item["id"], "container_integrity": "PASS", "members": summaries,
                                   "decompressed_bytes": budget.used - start_bytes})
    except Exception as error:
        failure = {"type": type(error).__name__, "message": str(error)}
    finally:
        for writer in writers:
            try:
                writer.close()
            except Exception as error:
                if failure is None:
                    failure = {"type": type(error).__name__, "message": str(error)}
    save(LANE / "recover/trades-before-readback.json", {"trade_archives": trade_archives,
         "rows": [writer.count for writer in writers], "failure": failure})
    readback = []
    if failure is None:
        try:
            readback = [writer.verify(budget) for writer in writers]
        except Exception as error:
            failure = {"type": type(error).__name__, "message": str(error)}
    windows = []
    for index, window in enumerate(old["windows"]):
        quality = []
        if any(member["timestamp_regressions"] for archive in trade_archives for member in archive["members"]):
            quality.append("TRADE_TIMESTAMP_ORDER_NOT_MONOTONE")
        if any(member["trade_id_nonincreasing"] for archive in trade_archives for member in archive["members"]):
            quality.append("TRADE_ID_ORDER_NOT_MONOTONE")
        windows.append({**window, "trade_rows": writers[index].count, "blockers": window["blockers"] + quality,
                        "book_lossless_source_comparison": "PASS", "native_replay": "NOT_RUN"})
    result = {"schema": "quantbt.q121165.one_day_recovery.v1",
         "status": "SOURCE_SCAN_RECOVERED_WITH_REPLAY_BLOCKERS" if failure is None else "HELD_RECOVERY_FAILED",
         "original_failure_retained": "decode/result.json", "book": scan["book"],
         "archives": old["archives"] + trade_archives, "windows": windows,
         "matched_book_rows": matched, "prefix_verification_bytes": prefix_bytes,
         "new_decompressed_bytes": budget.used, "prior_charged_bytes": debit,
         "total_decompression_charged_bytes": debit + budget.used,
         "new_normalized_compressed_bytes": retained.used, "lossless_trade_readbacks": readback,
         "failure": failure, "http_requests_added": 0, "native_calls": 0,
         "framing": "WITNESS_MISSING_IN_ORIGINAL_CAPTURE", "sequence": "NOT_PROVIDED_IN_BOOK_SOURCE"}
    save(LANE / "recover/result.json", result)
    print(json.dumps({"status": result["status"], "failure": failure,
                      "charged_decompressed_bytes": result["total_decompression_charged_bytes"]}), flush=True)
    return int(failure is not None)
