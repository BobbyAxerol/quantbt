"""Author-only tiny synthetic parser contracts. No mocked or actual networking.

These are parser/file-custody oracles, never observed-data qualification.
Main owns execution and all acquisition, build, test and cleanup receipts.
"""
from __future__ import annotations

from decimal import Decimal, localcontext
import hashlib
import json
from urllib.error import HTTPError, URLError

import pytest

from tools.q121_runtime.observed_binance import (
    ATTEMPT_BYTES, Book, CAPTURE_BYTES, DEPTH_STREAM, MAX_ATTEMPTS, MAX_RAW_BYTES,
    Rules, SliceError, decode, integer, normalize_messages, units,
)
from tools.q121_runtime.observed_slice import (
    Journal, RAW_RELATIVE, RETAINED_RELATIVE, _directory, _json_bytes, _load_records,
    _read, _reserve_attempt, _safe_error, _write_new, normalize,
)


def encoded(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False).encode("ascii")


def metadata(**changes):
    symbol = {"symbol": "ETHUSDT", "baseAsset": "ETH", "quoteAsset": "USDT",
              "status": "TRADING", "isSpotTradingAllowed": True,
              "filters": [{"filterType": "PRICE_FILTER", "tickSize": "0.01"},
                          {"filterType": "LOT_SIZE", "stepSize": "0.001"}]}
    symbol.update(changes)
    return {"serverTime": 1700000000000, "symbols": [symbol]}


def snapshot(**changes):
    value = {"lastUpdateId": 100,
             "bids": [["100.00", "0.005"], ["99.00", "0.004"], ["98.00", "0.003"]],
             "asks": [["101.00", "0.006"], ["102.00", "0.007"], ["103.00", "0.008"]]}
    value.update(changes)
    return value


def depth(first=101, last=101, **changes):
    value = {"e": "depthUpdate", "s": "ETHUSDT", "E": 1700000000001,
             "U": first, "u": last, "b": [["100.00", "0.009"]], "a": []}
    value.update(changes)
    return {"stream": DEPTH_STREAM, "data": value}


def trade(trade_id=9007199254740993, **changes):
    value = {"e": "trade", "s": "ETHUSDT", "E": 1700000000002,
             "T": 1700000000001, "t": trade_id, "p": "101.00", "q": "0.002", "m": False}
    value.update(changes)
    return {"stream": "ethusdt@trade", "data": value}


def record(value, counter, *, mono=None, utc=None):
    return {"payload": encoded(value), "raw_record_index": counter,
            "transport_counter": counter, "recv_mono_offset_ns": counter * 10 if mono is None else mono,
            "recv_ts_ns": 1000 + counter * 10 if utc is None else utc}


def snapshot_record(**changes):
    value = {"raw_record_index": 50, "transport_counter": 1, "recv_ts_ns": 1100,
             "recv_mono_offset_ns": 100, "request_started_mono_offset_ns": 15}
    value.update(changes)
    return value


def proof(messages=None, *, snap=None, info=None, timing=None, levels=2):
    return normalize_messages(encoded(metadata() if info is None else info),
                              encoded(snapshot() if snap is None else snap),
                              snapshot_record() if timing is None else timing,
                              [record(depth(), 1)] if messages is None else messages,
                              requested_levels=levels)


def test_exact_absolute_update_and_buffer_availability_oracle():
    result = proof()
    start = result["starting_snapshot"]
    update = result["absolute_updates"][0]
    assert start["bids"][0] == [10000, 5]
    assert update["bids"] == [[10000, 9]]  # Absolute 9, not 5 + 9.
    assert update["source_first_update_id"] == update["source_last_update_id"] == 101
    assert update["event_ts_ns"] == 1700000000001000000
    assert start["event_ts_ns"] is None
    assert update["recv_ts_ns"] == 1010
    assert update["available_ts_ns"] == 1100
    assert update["available_mono_offset_ns"] == 100
    assert update["buffered_before_snapshot_receipt"] is True
    assert result["counts"]["snapshot_rows"] == 6
    assert result["counts"]["absolute_update_rows"] == 1
    assert result["classification"].startswith("UNQUALIFIED_PARSER_OUTPUT")
    assert result["rules"]["convention"] == "CURRENT_EXCHANGE_INFO_AT_RETRIEVAL_NOT_HISTORICAL_RULES"
    assert result["claims"]["live_passive_queue_calibration"] is False


def test_stale_duplicate_bridge_and_partial_overlap_are_not_gaps():
    bridge = depth(100, 102)
    messages = [record(depth(99, 100), 1), record(bridge, 2), record(bridge, 3),
                record(depth(101, 104, b=[["100.00", "0.010"]]), 4)]
    result = proof(messages)
    assert [row["source_last_update_id"] for row in result["absolute_updates"]] == [102, 104]
    assert result["counts"]["duplicate_depth_messages"] == 1
    assert result["counts"]["stale_depth_messages"] == 1
    assert result["sequence_admission"]["final_last_update_id"] == 104
    assert result["counts"]["raw_depth_messages"] == 4


def test_conflicting_duplicate_is_not_fresh_size():
    with pytest.raises(SliceError, match="conflicting_depth_identity"):
        proof([record(depth(), 1), record(depth(b=[["100.00", "0.010"]]), 2)])


@pytest.mark.parametrize("messages,code", [
    ([record(depth(102, 103), 1)], "missing_initial_bridge"),
    ([record(depth(), 1), record(depth(103, 104), 2)], "depth_sequence_gap"),
    ([record(depth(102, 101), 1)], "inverted_depth_range"),
    ([record(depth(99, 100), 1)], "missing_admitted_depth_updates"),
    ([], "diff_buffer_not_started_before_snapshot"),
])
def test_missing_chain_or_updates_never_admit(messages, code):
    with pytest.raises(SliceError, match=code):
        proof(messages)


def test_gap_invalidates_book_until_new_explicit_epoch():
    rules = Rules.from_exchange_info(encoded(metadata()))
    book = Book(encoded(snapshot()), rules, 2)
    with pytest.raises(SliceError, match="missing_initial_bridge") as raised:
        book.apply(depth(103, 104)["data"], b"gap")
    assert raised.value.facts == {"previous_last_update_id": 100,
                                  "received_first_update_id": 103, "received_last_update_id": 104}
    with pytest.raises(SliceError, match="book_invalid_requires_new_epoch"):
        book.apply(depth()["data"], b"later")


def test_zero_delete_and_readdition_preserve_absolute_quantity():
    result = proof([record(depth(b=[["100.00", "0.000"]]), 1),
                    record(depth(102, 102, b=[["100.00", "0.002"]]), 2)])
    assert [row["bids"] for row in result["absolute_updates"]] == [[[10000, 0]], [[10000, 2]]]


@pytest.mark.parametrize("quantity", ["-0.001", "-0", "0.0001", 0.001, Decimal("0.001"), True])
def test_negative_offgrid_or_nonstring_quantities_reject(quantity):
    if isinstance(quantity, Decimal):
        with pytest.raises(SliceError):
            Rules.from_exchange_info(encoded(metadata())).levels([["100.00", quantity]])
    else:
        with pytest.raises(SliceError):
            proof([record(depth(b=[["100.00", quantity]]), 1)])


@pytest.mark.parametrize("text", ["NaN", "Infinity", "1e-3", "+1.00", " 1.00", "01.00", "1.", ".1"])
def test_non_native_decimal_strings_reject(text):
    with pytest.raises(SliceError):
        units(text, "0.01", "price")


def test_decimal_conversion_never_rounds_even_with_low_context_precision():
    with localcontext() as context:
        context.prec = 2
        assert units("9007199254740993.12", "0.01", "price") == 900719925474099312
        assert units("0.0075", "0.0025", "quantity") == 3
        with pytest.raises(SliceError, match="off_grid"):
            units("0.0076", "0.0025", "quantity")


@pytest.mark.parametrize("bad", [True, False, "101", 101.0, Decimal("101"), -1, None])
def test_integer_identity_is_never_coerced(bad):
    with pytest.raises(SliceError, match="invalid_integer"):
        integer(bad, "native_id")


@pytest.mark.parametrize("field", ["U", "u", "E"])
def test_depth_json_float_or_string_ids_reject(field):
    for value in (101.0, "101", True):
        with pytest.raises(SliceError):
            proof([record(depth(**{field: value}), 1)])


def test_trade_id_above_binary64_precision_and_aggressor_facts_are_exact():
    tick = trade()
    result = proof([record(depth(), 1), record(tick, 2), record(tick, 3),
                    record(trade(9007199254740995, m=True), 4)])
    facts = result["trade_facts"]
    assert [row["trade_id"] for row in facts] == [9007199254740993, 9007199254740995]
    assert [row["aggressor_side"] for row in facts] == ["BUY", "SELL"]
    assert facts[0]["price_ticks"] == 10100
    assert facts[0]["quantity_lots"] == 2
    assert result["counts"]["raw_trade_messages"] == 3
    assert result["counts"]["unique_trades"] == 2
    assert result["counts"]["duplicate_trade_messages"] == 1
    assert result["counts"]["trade_id_discontinuities"] == 1
    assert result["coverage"]["trade_book_cross_stream_order"] == "NOT_GUARANTEED_NO_CAUSAL_JOIN"


def test_trade_identity_conflict_rejects_and_trade_quantity_zero_is_not_a_delete():
    with pytest.raises(SliceError, match="conflicting_trade_identity"):
        proof([record(depth(), 1), record(trade(), 2), record(trade(q="0.003"), 3)])
    with pytest.raises(SliceError, match="off_grid_or_nonpositive"):
        proof([record(depth(), 1), record(trade(q="0.000"), 2)])


def test_zero_actual_trades_is_reported_not_invented():
    result = proof()
    assert result["counts"]["raw_trade_messages"] == result["counts"]["unique_trades"] == 0
    assert result["trade_facts"] == []


@pytest.mark.parametrize("changes", [
    {"symbol": "BTCUSDT"}, {"baseAsset": "BTC"}, {"quoteAsset": "USD"},
    {"status": "BREAK"}, {"isSpotTradingAllowed": False}, {"filters": []},
    {"filters": [{"filterType": "PRICE_FILTER", "tickSize": "0"},
                 {"filterType": "LOT_SIZE", "stepSize": "0.001"}]},
    {"filters": [{"filterType": "PRICE_FILTER", "tickSize": "0.01"},
                 {"filterType": "LOT_SIZE", "stepSize": "0"}]},
    {"filters": [{"filterType": "PRICE_FILTER", "tickSize": "0.01"},
                 {"filterType": "PRICE_FILTER", "tickSize": "0.02"},
                 {"filterType": "LOT_SIZE", "stepSize": "0.001"}]},
])
def test_metadata_identity_filters_and_quanta_are_required(changes):
    with pytest.raises(SliceError):
        proof(info=metadata(**changes))


@pytest.mark.parametrize("info", [{}, {"symbols": []}, {"symbols": [metadata()["symbols"][0]]},
                                   {"serverTime": 1, "symbols": metadata()["symbols"] * 2}])
def test_missing_or_ambiguous_metadata_reject(info):
    with pytest.raises(SliceError):
        proof(info=info)


def test_truncated_band_does_not_expand_to_new_worse_levels():
    # After two deletions, the requested second bid is 97, below the initial
    # worst bid 98. Unknown unchanged levels there cannot be reconstructed.
    with pytest.raises(SliceError, match="outside_initial_known_band"):
        proof([record(depth(b=[["100.00", "0"], ["99.00", "0"], ["97.00", "0.009"]]), 1)])
    with pytest.raises(SliceError, match="outside_initial_known_band"):
        proof([record(depth(a=[["101.00", "0"], ["102.00", "0"], ["104.00", "0.009"]]), 1)])


def test_worse_levels_can_be_recorded_without_claiming_them_as_requested_depth():
    result = proof([record(depth(b=[["97.00", "0.002"]], a=[["104.00", "0.003"]]), 1)])
    assert result["coverage"]["initial_worst_bid_ticks"] == 9800
    assert result["coverage"]["initial_worst_ask_ticks"] == 10300
    assert result["coverage"]["outside_initial_band"] == "UNKNOWN_NOT_ZERO_NOT_INFINITE"
    assert result["absolute_updates"][0]["bids"] == [[9700, 2]]


@pytest.mark.parametrize("changes", [
    {"lastUpdateId": 100.0}, {"lastUpdateId": "100"}, {"bids": []},
    {"bids": [["100.00", "0"]]},
    {"bids": [["99.00", "0.003"], ["100.00", "0.004"]]},
    {"bids": [["100.00", "0.003"], ["100.0", "0.004"]]},
    {"asks": [["99.00", "0.003"], ["102.00", "0.004"]]},
])
def test_snapshot_shape_ids_order_duplicates_and_crossed_book_reject(changes):
    with pytest.raises(SliceError):
        proof(snap=snapshot(**changes))


def test_initial_hundred_levels_and_requested_depth_bounds():
    too_many = [[f"{1000 - value}.00", "0.001"] for value in range(101)]
    with pytest.raises(SliceError, match="over_limit"):
        proof(snap=snapshot(bids=too_many))
    for count in (0, 11, True):
        with pytest.raises(SliceError):
            proof(levels=count)
    with pytest.raises(SliceError, match="outside_initial_known_band"):
        proof(levels=10)


def test_snapshot_request_really_follows_buffer_start():
    with pytest.raises(SliceError, match="not_started_before_snapshot"):
        proof(timing=snapshot_record(request_started_mono_offset_ns=9))
    with pytest.raises(SliceError, match="receipt_before_request"):
        proof(timing=snapshot_record(request_started_mono_offset_ns=101))


def test_transport_counters_are_local_not_native_ids():
    result = proof([record(depth(100, 105), 1), record(depth(104, 108), 2)])
    rows = result["absolute_updates"]
    assert [row["transport_counter"] for row in rows] == [1, 2]
    assert [row["source_last_update_id"] for row in rows] == [105, 108]
    with pytest.raises(SliceError, match="transport_counter_or_receipt_order"):
        proof([record(depth(), 1), record(depth(102, 102), 3)])
    with pytest.raises(SliceError, match="transport_counter_or_receipt_order"):
        proof([record(depth(), 1), record(depth(102, 102), 2, mono=9)])


def test_wall_clock_regression_is_reported_and_not_silently_reordered():
    result = proof([record(depth(), 1, utc=2000),
                    record(depth(102, 102, E=1700000000000), 2, utc=1900)])
    assert result["cadence"]["observed_depth_receive_utc"]["nonpositive_intervals"] == 1
    assert result["cadence"]["observed_depth_event"]["nonpositive_intervals"] == 1
    assert [row["source_last_update_id"] for row in result["absolute_updates"]] == [101, 102]
    assert [row["available_ts_ns"] for row in result["absolute_updates"]] == [1100, 1100]


@pytest.mark.parametrize("payload", [b'{"a":1,"a":2}', b'{"id":NaN}', b'[]', b'\xff', b'{'])
def test_malformed_json_never_becomes_evidence(payload):
    with pytest.raises(SliceError):
        decode(payload)


def test_parser_payload_budget_and_aggregate_reservations_are_bounded():
    assert ATTEMPT_BYTES * MAX_ATTEMPTS <= MAX_RAW_BYTES == 8 * 1024 * 1024
    assert 2 * CAPTURE_BYTES <= ATTEMPT_BYTES
    with pytest.raises(SliceError, match="payload_size"):
        decode(b" " * (CAPTURE_BYTES + 1))


def test_journal_enforces_payload_plus_receipt_budget_without_network(tmp_path):
    journal = Journal(tmp_path, origin=0)
    try:
        journal.append("websocket", encoded(depth()), {"recv_ts_ns": 1, "recv_mono_offset_ns": 1})
        assert journal.ws_count == journal.count == 1
        original = (tmp_path / "payloads.bin").read_bytes()
        with pytest.raises(SliceError, match="capture_byte_budget_exhausted"):
            journal.append("websocket", b"x" * CAPTURE_BYTES, {"recv_ts_ns": 2, "recv_mono_offset_ns": 2})
        assert (tmp_path / "payloads.bin").read_bytes() == original
        assert journal.ws_count == journal.count == 1
    finally:
        journal.close()


def test_attempt_cap_is_durable_and_never_reuses_crash_reservations(tmp_path):
    for number in range(1, 4):
        name, raw, retained = _reserve_attempt(tmp_path)
        assert name == f"attempt-{number:03d}"
        assert raw == tmp_path / RAW_RELATIVE / name
        assert retained == tmp_path / RETAINED_RELATIVE / name
        reservation = decode(_read(retained / "reservation.json"))
        assert reservation["automatic_retries"] == 0
        assert reservation["reserved_raw_and_proof_bytes"] == ATTEMPT_BYTES
    with pytest.raises(SliceError, match="three_attempt_lifetime_cap"):
        _reserve_attempt(tmp_path)


def test_exclusive_raw_and_receipt_outputs_preserve_first_bytes(tmp_path):
    raw = _directory(tmp_path, RAW_RELATIVE / "attempt-001", exclusive=True)
    _write_new(raw / "bytes", b"first immutable bytes")
    with pytest.raises(FileExistsError):
        _write_new(raw / "bytes", b"replacement forbidden")
    with pytest.raises(SliceError, match="immutable_output_already_exists"):
        _directory(tmp_path, RAW_RELATIVE / "attempt-001", exclusive=True)
    assert _read(raw / "bytes") == b"first immutable bytes"


def test_symlinked_output_component_or_raw_file_is_rejected(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (tmp_path / ".maturin").symlink_to(outside, target_is_directory=True)
    with pytest.raises(SliceError, match="symlink_or_nondirectory"):
        _reserve_attempt(tmp_path)
    target = outside / "target"
    target.write_bytes(b"preserved")
    link = outside / "link"
    link.symlink_to(target)
    with pytest.raises(OSError):
        _read(link)


def test_failed_existing_capture_gets_immutable_nonpass_normalization_receipt(tmp_path):
    name, raw, retained = _reserve_attempt(tmp_path)
    _write_new(retained / "capture.json", _json_bytes({"status": "FAILED"}))
    result, code = normalize(name, root=tmp_path)
    assert code == 1
    assert result["status"] == "FAILED"
    assert result["error"]["code"] == "actual_successful_capture_provenance_required"
    assert not (raw / "normalized-proof.json").exists()
    original = _read(retained / "normalization.json")
    with pytest.raises(SliceError, match="immutable_normalization_already_exists"):
        normalize(name, root=tmp_path)
    assert _read(retained / "normalization.json") == original


def test_safe_network_error_facts_do_not_serialize_sensitive_exception_text():
    secret = "https://username:password@proxy.invalid/private?token=secret"
    assert _safe_error(URLError(OSError(111, secret))) == {
        "type": "URLError", "reason": {"type": "ConnectionRefusedError", "errno": 111}}
    result = _safe_error(HTTPError(secret, 451, secret, {"Authorization": secret}, None))
    assert result == {"type": "HTTPError", "http_status": 451}
    assert "password" not in json.dumps(result)


@pytest.mark.parametrize("mutation,code", [
    (None, None), ("offset_boolean", "invalid_integer:offset"),
    ("wrong_length", "journal_payload_hash_or_length"),
    ("wrong_record", "journal_offset_or_record_index"),
    ("rest_status", "journal_non_success_rest"),
    ("unknown_kind", "journal_rest_or_kind_invalid"),
    ("missing_rules", "missing_rest_snapshot_or_rules"),
])
def test_supplied_journal_hash_and_bounds_checks_are_offline(tmp_path, mutation, code):
    # This manifest has no actual-capture status. Only the custody parser is
    # exercised, and none of these supplied bytes are called observed.
    raw = tmp_path / "raw"
    raw.mkdir()
    bodies = [encoded(depth()), encoded(snapshot()), encoded(metadata())]
    offset = 0
    rows = []
    for index, (kind, body) in enumerate(zip(("websocket", "depth", "exchange_info"), bodies), 1):
        rows.append({"kind": kind, "raw_record_index": index, "transport_counter": 1,
                     "offset": offset, "length": len(body), "sha256": hashlib.sha256(body).hexdigest(),
                     "recv_ts_ns": 1000 + index, "recv_mono_offset_ns": index * 10,
                     "http_status": 200, "request_started_mono_offset_ns": 15})
        offset += len(body)
    if mutation == "offset_boolean":
        rows[0]["offset"] = False
    elif mutation == "wrong_length":
        rows[0]["length"] += 1
    elif mutation == "wrong_record":
        rows[0]["raw_record_index"] = 2
    elif mutation == "rest_status":
        rows[1]["http_status"] = 451
    elif mutation == "unknown_kind":
        rows[1]["kind"] = "unregistered"
    elif mutation == "missing_rules":
        rows.pop()
        bodies.pop()
    payloads = b"".join(bodies)
    journal = b"".join(_json_bytes(row) for row in rows)
    _write_new(raw / "payloads.bin", payloads)
    _write_new(raw / "receipts.jsonl", journal)
    manifest = {"files": [{"name": name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
                          for name, body in (("payloads.bin", payloads), ("receipts.jsonl", journal))]}
    if code is not None:
        with pytest.raises(SliceError, match=code):
            _load_records(raw, manifest)
        return
    info, snap, messages = _load_records(raw, manifest)
    assert info["payload"] == bodies[2]
    assert snap["payload"] == bodies[1]
    assert messages[0]["payload"] == bodies[0]
    manifest["files"][0]["sha256"] = "0" * 64
    with pytest.raises(SliceError, match="hash_or_length_mismatch"):
        _load_records(raw, manifest)
