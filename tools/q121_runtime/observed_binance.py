"""Pure, exact Binance spot parsing; no networking or financial simulation.

Synthetic parser inputs are never certified as observed by this module.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import hashlib
import json
import re
from typing import Iterable


SYMBOL = "ETHUSDT"
DEPTH_STREAM = "ethusdt@depth@100ms"
TRADE_STREAM = "ethusdt@trade"
SNAPSHOT_LIMIT = 100
MAX_RAW_BYTES = 8 * 1024 * 1024
MAX_ATTEMPTS = 3
ATTEMPT_BYTES = MAX_RAW_BYTES // MAX_ATTEMPTS
# Reserve half of each durable byte reservation for the compact proof.
CAPTURE_BYTES = ATTEMPT_BYTES // 2
DECIMAL_TEXT = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?\Z", re.ASCII)


class SliceError(ValueError):
    """A public, non-secret admission error with a stable machine-readable code."""

    def __init__(self, code: str, *, facts: dict[str, int | None] | None = None):
        super().__init__(code)
        self.code = code
        self.facts = facts or {}


def integer(value: object, field: str, *, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise SliceError(f"invalid_integer:{field}")
    return value


def decimal_text(value: object, field: str, *, positive: bool = False) -> Decimal:
    if (not isinstance(value, str) or len(value) > 128
            or DECIMAL_TEXT.fullmatch(value) is None):
        raise SliceError(f"invalid_decimal_string:{field}")
    result = Decimal(value)
    if positive and result <= 0:
        raise SliceError(f"nonpositive_quantum:{field}")
    return result


def units(value: object, quantum: str, field: str, *, positive: bool = False) -> int:
    """Use exact integer ratios, independent of the caller's Decimal context."""
    amount = decimal_text(value, field)
    step = decimal_text(quantum, f"{field}_quantum", positive=True)
    numerator, denominator = amount.as_integer_ratio()
    step_numerator, step_denominator = step.as_integer_ratio()
    count, remainder = divmod(numerator * step_denominator, denominator * step_numerator)
    if remainder or (positive and count == 0):
        raise SliceError(f"off_grid_or_nonpositive:{field}")
    return count


def _pairs(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise SliceError("duplicate_json_key")
        result[key] = value
    return result


def _nonfinite(value: str) -> None:
    raise SliceError("nonfinite_json_number")


def decode(payload: bytes) -> dict:
    if not isinstance(payload, bytes) or len(payload) > CAPTURE_BYTES:
        raise SliceError("payload_size_or_type")
    try:
        result = json.loads(payload, parse_float=Decimal, parse_constant=_nonfinite,
                            object_pairs_hook=_pairs)
    except (UnicodeError, ValueError, RecursionError) as error:
        if isinstance(error, SliceError):
            raise
        raise SliceError("invalid_json") from None
    if not isinstance(result, dict):
        raise SliceError("json_object_required")
    return result


@dataclass(frozen=True)
class Rules:
    tick_size: str
    lot_size: str
    server_time_ms: int

    @classmethod
    def from_exchange_info(cls, payload: bytes) -> Rules:
        info = decode(payload)
        symbols = info.get("symbols")
        if not isinstance(symbols, list) or len(symbols) != 1:
            raise SliceError("metadata_exactly_one_symbol_required")
        symbol = symbols[0]
        if (not isinstance(symbol, dict) or symbol.get("symbol") != SYMBOL
                or symbol.get("baseAsset") != "ETH" or symbol.get("quoteAsset") != "USDT"
                or symbol.get("status") != "TRADING"
                or symbol.get("isSpotTradingAllowed") is not True):
            raise SliceError("metadata_instrument_or_status")
        filters = symbol.get("filters")
        if not isinstance(filters, list):
            raise SliceError("metadata_filters_required")
        by_kind = {}
        for item in filters:
            if not isinstance(item, dict) or not isinstance(item.get("filterType"), str):
                raise SliceError("metadata_filter_shape")
            kind = item["filterType"]
            if kind in by_kind:
                raise SliceError("metadata_duplicate_filter")
            by_kind[kind] = item
        tick = by_kind.get("PRICE_FILTER", {}).get("tickSize")
        lot = by_kind.get("LOT_SIZE", {}).get("stepSize")
        decimal_text(tick, "tickSize", positive=True)
        decimal_text(lot, "stepSize", positive=True)
        return cls(tick, lot, integer(info.get("serverTime"), "serverTime", minimum=1))

    def levels(self, rows: object, *, snapshot: bool = False) -> list[list[int]]:
        if not isinstance(rows, list) or len(rows) > 10000:
            raise SliceError("invalid_depth_rows")
        result = []
        seen = set()
        for row in rows:
            if not isinstance(row, list) or len(row) != 2:
                raise SliceError("invalid_depth_pair")
            price = units(row[0], self.tick_size, "price", positive=True)
            lots = units(row[1], self.lot_size, "quantity", positive=snapshot)
            if price in seen:
                raise SliceError("duplicate_price_level")
            seen.add(price)
            result.append([price, lots])
        return result


def receipt(record: dict) -> dict:
    return {name: integer(record.get(name), name, minimum=minimum)
            for name, minimum in (("raw_record_index", 1), ("transport_counter", 1),
                                  ("recv_ts_ns", 1), ("recv_mono_offset_ns", 0))}


class Book:
    """An absolute-size book with one snapshot epoch and no automatic resync."""

    def __init__(self, payload: bytes, rules: Rules, requested_levels: int = 10):
        self.rules = rules
        self.requested_levels = integer(requested_levels, "requested_levels", minimum=1)
        if requested_levels > 10:
            raise SliceError("requested_levels_above_ten")
        snapshot = decode(payload)
        self.snapshot_id = integer(snapshot.get("lastUpdateId"), "lastUpdateId")
        self.last_id = self.snapshot_id
        bids = rules.levels(snapshot.get("bids"), snapshot=True)
        asks = rules.levels(snapshot.get("asks"), snapshot=True)
        if not bids or not asks or max(len(bids), len(asks)) > SNAPSHOT_LIMIT:
            raise SliceError("snapshot_empty_or_over_limit")
        if bids != sorted(bids, reverse=True) or asks != sorted(asks):
            raise SliceError("snapshot_not_price_ordered")
        self.bids = dict(bids)
        self.asks = dict(asks)
        self.initial_bids = bids
        self.initial_asks = asks
        self.bid_floor = min(self.bids)
        self.ask_ceiling = max(self.asks)
        self.seen: dict[tuple[int, int], bytes] = {}
        self.applied = 0
        self.duplicates = 0
        self.stale = 0
        self.valid = True
        self.require_coverage()

    def require_coverage(self) -> None:
        bids = sorted(self.bids, reverse=True)[:self.requested_levels]
        asks = sorted(self.asks)[:self.requested_levels]
        if (len(bids) < self.requested_levels or len(asks) < self.requested_levels
                or bids[-1] < self.bid_floor or asks[-1] > self.ask_ceiling):
            self.valid = False
            raise SliceError("requested_depth_outside_initial_known_band", facts={
                "requested_levels_per_side": self.requested_levels,
                "available_bid_levels": len(bids), "available_ask_levels": len(asks),
                "initial_worst_bid_ticks": self.bid_floor, "initial_worst_ask_ticks": self.ask_ceiling,
                "requested_worst_bid_ticks": bids[-1] if bids else None,
                "requested_worst_ask_ticks": asks[-1] if asks else None,
            })
        if bids[0] >= asks[0]:
            self.valid = False
            raise SliceError("crossed_or_locked_book")

    def apply(self, data: dict, identity: bytes) -> dict | None:
        if not self.valid:
            raise SliceError("book_invalid_requires_new_epoch")
        try:
            return self._apply(data, identity)
        except SliceError:
            self.valid = False
            raise

    def _apply(self, data: dict, identity: bytes) -> dict | None:
        if data.get("e") != "depthUpdate" or data.get("s") != SYMBOL:
            raise SliceError("depth_event_or_symbol")
        first = integer(data.get("U"), "U")
        last = integer(data.get("u"), "u")
        event = integer(data.get("E"), "E", minimum=1)
        if first > last:
            raise SliceError("inverted_depth_range")
        bids = self.rules.levels(data.get("b"))
        asks = self.rules.levels(data.get("a"))
        key = (first, last)
        if key in self.seen:
            if self.seen[key] != identity:
                raise SliceError("conflicting_depth_identity")
            self.duplicates += 1
            return None
        self.seen[key] = identity
        if last <= self.last_id:
            self.stale += 1
            return None
        if first > self.last_id + 1:
            raise SliceError("missing_initial_bridge" if self.applied == 0 else "depth_sequence_gap",
                             facts={"previous_last_update_id": self.last_id,
                                    "received_first_update_id": first, "received_last_update_id": last})
        previous = self.last_id
        for book, changes in ((self.bids, bids), (self.asks, asks)):
            for price, lots in changes:
                if lots == 0:
                    book.pop(price, None)
                else:
                    book[price] = lots
        self.require_coverage()
        self.last_id = last
        self.applied += 1
        return {"source_first_update_id": first, "source_last_update_id": last,
                "previous_admitted_last_update_id": previous, "event_ts_ns": event * 1_000_000,
                "bids": bids, "asks": asks, "quantity_semantics": "ABSOLUTE_ZERO_DELETE",
                "requested_depth_valid": True}


def _cadence(values: list[int]) -> dict:
    intervals = [right - left for left, right in zip(values, values[1:])]
    return {"interval_count": len(intervals), "minimum_ns": min(intervals, default=None),
            "maximum_ns": max(intervals, default=None),
            "nonpositive_intervals": sum(value <= 0 for value in intervals)}


def normalize_messages(exchange_info: bytes, snapshot: bytes, snapshot_record: dict,
                       messages: Iterable[dict], *, requested_levels: int = 10) -> dict:
    """Parse tiny supplied messages or captured bytes; provenance is a caller gate."""
    rules = Rules.from_exchange_info(exchange_info)
    book = Book(snapshot, rules, requested_levels)
    snapshot_receipt = receipt(snapshot_record)
    snapshot_request = integer(snapshot_record.get("request_started_mono_offset_ns"),
                               "snapshot_request_started_mono_offset_ns")
    updates = []
    trades = []
    trade_seen = {}
    raw_depth = raw_depth_rows = raw_trades = trade_duplicates = 0
    previous_transport = previous_raw = 0
    previous_mono = -1
    first_depth_mono = None
    first_depth_fact = None
    raw_depth_event = []
    raw_depth_mono = []
    raw_depth_utc = []
    trade_gap_count = 0
    greatest_trade_id = None
    for record in messages:
        timing = receipt(record)
        if (timing["transport_counter"] != previous_transport + 1
                or timing["raw_record_index"] <= previous_raw
                or timing["recv_mono_offset_ns"] < previous_mono):
            raise SliceError("transport_counter_or_receipt_order")
        previous_transport = timing["transport_counter"]
        previous_raw = timing["raw_record_index"]
        previous_mono = timing["recv_mono_offset_ns"]
        payload = record.get("payload")
        envelope = decode(payload)
        data = envelope.get("data")
        if not isinstance(data, dict):
            raise SliceError("combined_stream_envelope_required")
        # Hash the native fact, not its transport counter or local timestamps.
        try:
            identity = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"),
                                               allow_nan=False).encode("utf-8")).digest()
        except (TypeError, ValueError):
            raise SliceError("unexpected_noninteger_json_number") from None
        raw_hash = hashlib.sha256(payload).hexdigest()
        if envelope.get("stream") == DEPTH_STREAM:
            raw_depth += 1
            if first_depth_mono is None:
                first_depth_mono = timing["recv_mono_offset_ns"]
                first_depth_fact = {**timing, "source_first_update_id": integer(data.get("U"), "U"),
                                    "source_last_update_id": integer(data.get("u"), "u"),
                                    "raw_sha256": raw_hash}
            update = book.apply(data, identity)
            raw_depth_rows += len(data["b"]) + len(data["a"])
            raw_depth_event.append(integer(data.get("E"), "E", minimum=1) * 1_000_000)
            raw_depth_mono.append(timing["recv_mono_offset_ns"])
            raw_depth_utc.append(timing["recv_ts_ns"])
            if update is not None:
                buffered = timing["recv_mono_offset_ns"] < snapshot_receipt["recv_mono_offset_ns"]
                updates.append({**update, **timing, "raw_sha256": raw_hash,
                                "transport_scope": "COMBINED_WEBSOCKET_CONNECTION",
                                "available_ts_ns": snapshot_receipt["recv_ts_ns"] if buffered else timing["recv_ts_ns"],
                                "available_mono_offset_ns": max(timing["recv_mono_offset_ns"],
                                                                snapshot_receipt["recv_mono_offset_ns"]),
                                "buffered_before_snapshot_receipt": buffered})
        elif envelope.get("stream") == TRADE_STREAM:
            raw_trades += 1
            if data.get("e") != "trade" or data.get("s") != SYMBOL or type(data.get("m")) is not bool:
                raise SliceError("trade_event_symbol_or_maker_flag")
            trade_id = integer(data.get("t"), "trade_id")
            fact = {"trade_id": trade_id, "price_ticks": units(data.get("p"), rules.tick_size, "price", positive=True),
                    "quantity_lots": units(data.get("q"), rules.lot_size, "quantity", positive=True),
                    "event_ts_ns": integer(data.get("T"), "T", minimum=1) * 1_000_000,
                    "publication_ts_ns": integer(data.get("E"), "E", minimum=1) * 1_000_000,
                    "buyer_is_maker": data["m"], "aggressor_side": "SELL" if data["m"] else "BUY"}
            if trade_id in trade_seen:
                if trade_seen[trade_id] != identity:
                    raise SliceError("conflicting_trade_identity")
                trade_duplicates += 1
                continue
            trade_seen[trade_id] = identity
            if greatest_trade_id is not None and trade_id != greatest_trade_id + 1:
                trade_gap_count += 1
            greatest_trade_id = max(trade_id, greatest_trade_id if greatest_trade_id is not None else trade_id)
            trades.append({**fact, **timing, "raw_sha256": raw_hash,
                           "transport_scope": "COMBINED_WEBSOCKET_CONNECTION",
                           "available_mono_offset_ns": timing["recv_mono_offset_ns"],
                           "available_ts_ns": timing["recv_ts_ns"]})
        else:
            raise SliceError("unexpected_stream")
    if first_depth_mono is None or first_depth_mono > snapshot_request:
        raise SliceError("diff_buffer_not_started_before_snapshot")
    if snapshot_request > snapshot_receipt["recv_mono_offset_ns"]:
        raise SliceError("snapshot_receipt_before_request")
    if not updates:
        raise SliceError("missing_admitted_depth_updates")
    return {
        "schema": "quantbt.q12109.normalized_book_proof.v1",
        "classification": "UNQUALIFIED_PARSER_OUTPUT_REQUIRES_CAPTURE_PROVENANCE",
        "symbol": SYMBOL,
        "units": {"price_tick": rules.tick_size, "quantity_lot": rules.lot_size,
                  "quantity_unit": "ETH_BASE_ASSET", "price_unit": "USDT_PER_ETH",
                  "conversion": "DECIMAL_EXACT_INTEGER_RATIO_NO_ROUNDING"},
        "rules": {"convention": "CURRENT_EXCHANGE_INFO_AT_RETRIEVAL_NOT_HISTORICAL_RULES",
                  "exchange_info_server_time_ms": rules.server_time_ms,
                  "price_filter": "PRICE_FILTER.tickSize", "lot_filter": "LOT_SIZE.stepSize",
                  "exchange_info_sha256": hashlib.sha256(exchange_info).hexdigest()},
        "starting_snapshot": {"last_update_id": book.snapshot_id, "bids": book.initial_bids,
                              "asks": book.initial_asks, "event_ts_ns": None,
                              "available_ts_ns": snapshot_receipt["recv_ts_ns"],
                              "available_mono_offset_ns": snapshot_receipt["recv_mono_offset_ns"],
                              "transport_scope": "SINGLE_PUBLIC_REST_DEPTH_RESPONSE",
                              **snapshot_receipt, "request_started_mono_offset_ns": snapshot_request,
                              "raw_sha256": hashlib.sha256(snapshot).hexdigest()},
        "absolute_updates": updates, "trade_facts": trades,
        "counts": {"raw_websocket_messages": previous_transport, "raw_depth_messages": raw_depth,
                   "raw_depth_level_rows_including_duplicates_and_stale": raw_depth_rows,
                   "raw_trade_messages": raw_trades, "snapshot_rows": len(book.initial_bids) + len(book.initial_asks),
                   "admitted_depth_updates": len(updates), "absolute_update_rows": sum(len(u["bids"]) + len(u["asks"]) for u in updates),
                   "unique_trades": len(trades), "duplicate_depth_messages": book.duplicates,
                   "normalized_event_records_including_snapshot": 1 + len(updates) + len(trades),
                   "stale_depth_messages": book.stale, "duplicate_trade_messages": trade_duplicates,
                   "trade_id_discontinuities": trade_gap_count},
        "sequence_admission": {"snapshot_admitted": True, "initial_bridge_admitted": True,
                               "contiguous_depth_chain": True, "snapshot_last_update_id": book.snapshot_id,
                               "final_last_update_id": book.last_id, "epoch_count": 1, "resyncs": 0,
                               "first_buffered_depth_receipt": first_depth_fact,
                               "rule": "DISCARD_u_LE_last; REQUIRE_U_LE_last_PLUS_1_LE_u; ABSOLUTE_SIZES",
                               "native_scope": "BINANCE_SPOT_ETHUSDT_DEPTH_U_u",
                               "transport_counter": "LOCAL_WEBSOCKET_PAYLOAD_ORDINAL_NOT_VENUE_SEQUENCE",
                               "raw_record_index": "LOCAL_STORAGE_ORDINAL_INCLUDES_REST_NOT_VENUE_SEQUENCE",
                               "trade_ids": "NATIVE_PER_SYMBOL_INDEPENDENT_OF_DEPTH_SEQUENCE"},
        "coverage": {"snapshot_limit_per_side": SNAPSHOT_LIMIT, "requested_levels_per_side": requested_levels,
                     "initial_levels_per_side": [len(book.initial_bids), len(book.initial_asks)],
                     "initial_worst_bid_ticks": book.bid_floor, "initial_worst_ask_ticks": book.ask_ceiling,
                     "requested_depth_valid_for_all_admitted_states": True,
                     "first_admitted_available_ts_ns": updates[0]["available_ts_ns"],
                     "last_admitted_available_ts_ns": updates[-1]["available_ts_ns"],
                     "first_admitted_available_mono_offset_ns": updates[0]["available_mono_offset_ns"],
                     "last_admitted_available_mono_offset_ns": updates[-1]["available_mono_offset_ns"],
                     "outside_initial_band": "UNKNOWN_NOT_ZERO_NOT_INFINITE",
                     "invalidation": "FAIL_IF_REQUESTED_LEVELS_LEAVE_INITIAL_BAND_OR_BECOME_INSUFFICIENT",
                     "trade_book_cross_stream_order": "NOT_GUARANTEED_NO_CAUSAL_JOIN",
                     "accessibility": "PUBLIC_DISPLAYED_SPOT_BOOK_ONLY; ACCOUNT_ACCESS_AND_ORDER_FILTER_ELIGIBILITY_NOT_CERTIFIED",
                     "staleness": "NO_FORWARD_FILL_AFTER_FINAL_RECEIPT; CONSUMER_MUST_DECLARE_MAXIMUM_AGE"},
        "cadence": {"advertised_depth_interval_ms": 100,
                    "observed_depth_event": _cadence(raw_depth_event),
                    "observed_depth_receive_monotonic": _cadence(raw_depth_mono),
                    "observed_depth_receive_utc": _cadence(raw_depth_utc)},
        "clocks": {"event": "EXCHANGE_UNIX_MILLISECONDS_MULTIPLIED_EXACTLY_TO_NS",
                   "recv": "LOCAL_UTC_TIME_NS_AT_COMPLETE_APPLICATION_PAYLOAD",
                   "monotonic": "LOCAL_MONOTONIC_NS_OFFSET_FROM_CAPTURE_ORIGIN",
                   "snapshot_event_time": "NOT_SUPPLIED_BY_REST; NULL_NOT_INVENTED",
                   "availability": "LOCAL_RECEIPT; EXCHANGE_LOCAL_CLOCK_SYNCHRONIZATION_UNMEASURED",
                   "local_order": "MONOTONIC_OFFSETS_ARE_AUTHORITATIVE_FOR_LOCAL_CAUSAL_ORDER; UTC_MAY_STEP",
                   "buffer_replay": "SNAPSHOT_BECOMES_AVAILABLE_AT_REST_RECEIPT; BUFFERED_UPDATES_NOT_BEFORE_THEN",
                   "bootstrap_decisions": "APPLY_THE_WHOLE_ALREADY_RECEIVED_BUFFER_BEFORE_ALLOWING_ACTOR_DECISIONS"},
        "claims": {"observed_taker_book_integration_input_only": True,
                   "financial_replay_pass": False, "live_passive_queue_calibration": False,
                   "live_impact_calibration": False, "trade_linked_passive_fills_supported": False},
    }
