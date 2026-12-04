"""Pure hand-authored native-shaped packets, never actual native execution proof."""
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime.limited165 import packets
from tools.q121_runtime.limited165.cold import ExpectedOrder, SpotUnits

UNITS = SpotUnits(0, 7, 1, 0, "1", "1", "1", "1", "0.01", 1000, 0, 30)
EXPECTED = (ExpectedOrder(2**63 + 9, 21, 31, 1, 3, 100),)


def output():
    """One two-lot fill and explicit one-lot IOC remainder; fee is two counts."""
    oid = EXPECTED[0].order_id
    layouts = {
        "command_ids": ("uint64", "command_id order_id task_id revision_id", [[31, oid, 21, 1]]),
        "command_times": ("int64", "requested_at expires_at", [[1, 0]]),
        "command_counts": ("int64", "demand_count price_ticks", [[3, 100]]),
        "command_codes": ("uint8", "command_kind demand_unit style tif", [[0, 0, 1, 1]]),
        "order_ids": ("uint64", "order_id task_id revision_id reservation_id pending_command_id terminal_economic_ordinal",
                      [[oid, 21, 1, 0, 0, 81]]),
        "order_keys": ("uint32", "account symbol", [[0, 7]]),
        "order_quantities": ("int64", "original_total accepted_total filled leaves working pending_submission terminal_remainder actual_fill_lots",
                             [[3, 3, 2, 1, 0, 0, 1, 2]]),
        "order_terms": ("int64", "demand_count price_ticks", [[3, 100]]),
        "order_times": ("int64", "expires_at terminal_economic_at terminal_available_at terminal_received_at", [[0, 2, 2, 3]]),
        "order_codes": ("uint8", "demand_unit style tif lifecycle pending_action terminal_reason", [[0, 1, 1, 4, 0, 2]]),
        "order_sides": ("int8", "side", [[1]]),
        "report_ids": ("uint64", "report_id order_id task_id command_id revision_id execution_detail_watermark",
                       [[41, oid, 21, 31, 1, 0], [42, oid, 21, 31, 1, 0], [43, oid, 21, 31, 1, 1], [44, oid, 21, 31, 1, 1]]),
        "report_keys": ("uint32", "symbol account", [[7, 0]] * 4),
        "report_times": ("int64", "economic_at available_at received_at", [[1, 1, 2], [2, 2, 3], [2, 2, 3], [2, 2, 3]]),
        "report_quantities": ("int64", "accepted_count filled_count working_count terminal_unfilled_count actual_fill_lots",
                              [[0, 0, 0, 0, 0], [3, 0, 3, 0, 0], [3, 2, 1, 0, 2], [3, 2, 0, 1, 2]]),
        "report_codes": ("uint8", "report_kind liquidity_role", [[0, 0], [1, 0], [3, 1], [7, 0]]),
        "report_sides": ("int8", "side", [[1]] * 4),
        "report_fill_delta_lots": ("int64", "fill_delta_lots", [[0], [0], [2], [0]]),
        "report_fill_price_ticks": ("int64", "fill_price_ticks", [[0], [0], [100], [0]]),
        "report_fee_report_ids": ("uint64", "report_id", [[43]]),
        "report_fee_currencies": ("uint32", "currency", [[0]]),
        "report_fee_counts": ("int64", "count", [[2]]),
        "reserve_ids": ("uint64", "order_id reservation_id", []),
        "reserve_currencies": ("uint32", "currency", []),
        "reserve_counts": ("int64", "count", []),
        "account_report_ids": ("uint64", "report_id source_event_id", [[51, 81]]),
        "account_report_times": ("int64", "economic_at available_at received_at", [[2, 2, 3]]),
        "account_operation_ptr": ("uint64", "offset", [[0], [1]]),
        "account_operation_ids": ("uint64", "operation_id", [[61]]),
        "account_report_delivered": ("bool", "delivered", [[True]]),
    }
    for name in ("command_ids", "command_counts", "command_codes", "order_ids", "order_quantities",
                 "order_terms", "order_codes", "report_ids", "report_keys", "report_quantities", "report_codes", "report_sides"):
        _, columns, rows = layouts[name]
        layouts[name + "_valid"] = ("bool", columns, [[True] * len(columns.split()) for row in rows])
    layouts["report_fill_price_valid"] = ("bool", "fill_price_ticks", [[False], [False], [True], [False]])
    order = NS(schema_version=1, reports_available=True, callback_failed=False,
               order_count=1, command_count=1, report_count=4, original_fill_count=1,
               correction_count=0, rejected_count=0, report_reasons=[None] * 4,
               account_report_count=1, delivered_account_report_count=1,
               enum_schema=[("report_kind", [(0, "Submitted"), (1, "Accepted"), (2, "Rejected"), (3, "Filled"), (7, "Canceled")]),
                            ("liquidity_role", [(1, "Taker")]), ("lifecycle", [(4, "Terminal")]),
                            ("tif", [(1, "Ioc")]), ("demand_unit", [(0, "Lots")]), ("style", [(1, "Limit")])],
               array_schema=[])
    for name, (dtype, columns, rows) in layouts.items():
        columns = columns.split()
        order.array_schema.append((name, dtype, len(columns), columns))
        setattr(order, name, np.array(rows, dtype=dtype).reshape(-1))
    native = NS(schema_version=1, status="COMPLETE", risk_discrepancies=[], nav=None,
                valuation_issues=["base FX unavailable"], order_execution=order,
                balance_keys=np.array([0, 0, 0, 1], dtype="uint32"),
                balance_counts=np.array([798, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0], dtype="int64"),
                posting_metadata=np.array([61, 61, 2, 2, 0, 0, 0, 61, 61, 2, 2, 0, 1, 0,
                                           61, 61, 2, 2, 0, 0, 0], dtype="int64"),
                posting_counts=np.array([1000, 800, 0, 2, 800, 798], dtype="int64"), posting_count=3, audit_posting_rows=3,
                position_keys=np.array([], dtype="uint32"), reservation_metadata_u64=np.array([], dtype="uint64"))
    for name in ("position_lots", "position_posting_keys", "capital_flows", "transfer_claims", "reservation_resources"):
        setattr(native, name, np.array([], dtype="int64"))
    return NS(native=native, metadata={"missing_receive": None, "source_id": 2**100}, observation_history=None)


def seal(tmp_path, result=None, **kwargs):
    result = output() if result is None else result
    root = tmp_path / "packet"
    manifest = packets.write_packet(root, result, binding={"request_sha256": "a" * 64},
                                    provenance={"kind": "synthetic_test"}, **kwargs)
    return root, manifest, packets.read_packet(root, manifest_sha256=manifest["manifest_sha256"])


def audit(packet):
    return packets.validate_spot(packet, units=UNITS, expected_orders=EXPECTED)


def test_lossless_bigint_null_arbitrary_arrays_and_schema(tmp_path):
    result = output()
    result.native.future_buffer = np.asfortranarray(np.array([[2**64 - 1, 0], [1, 9]], dtype=">u8"))
    result.native.future_schema = [("future_buffer", "uint64", 2, ["huge", "unknown"])]
    result.native.future_counter = 2**120
    result.native.quality = np.array([0.0, np.nan, np.inf], dtype="float64")
    _, _, packet = seal(tmp_path, result)
    restored = packet.result
    assert restored.metadata == result.metadata and restored.native.nav is None
    assert restored.native.future_counter == 2**120
    assert restored.native.order_execution.order_ids[0] == 2**63 + 9
    assert restored.native.future_schema == [["future_buffer", "uint64", 2, ["huge", "unknown"]]]
    np.testing.assert_array_equal(restored.native.future_buffer, result.native.future_buffer)
    assert restored.native.future_buffer.dtype == result.native.future_buffer.dtype
    assert restored.native.future_buffer.flags.f_contiguous
    assert np.isnan(restored.native.quality[1]) and np.isinf(restored.native.quality[2])
    with pytest.raises(ValueError):
        restored.native.future_buffer.setflags(write=True)


def test_independent_cold_cash_base_fees_and_synthetic_label(tmp_path):
    _, _, packet = seal(tmp_path)
    receipt = audit(packet)
    assert receipt["principal_counts"] == 200 and receipt["fee_counts"] == 2
    assert receipt["acquired_base_counts"] == 2 and receipt["filled_lots"] == {EXPECTED[0].order_id: 2}
    assert receipt["proof"] == "SYNTHETIC_TEST_ONLY" and receipt["nav_status"] == "UNAVAILABLE"


def test_exact_zero_fee_controls_preserve_empty_fee_rows_without_fabrication(tmp_path):
    result = output()
    for name in ("report_fee_report_ids", "report_fee_currencies", "report_fee_counts"):
        setattr(result.native.order_execution, name, getattr(result.native.order_execution, name)[:0])
    result.native.posting_metadata = result.native.posting_metadata[:14]
    result.native.posting_counts = result.native.posting_counts[:4]
    result.native.posting_count = result.native.audit_posting_rows = 2
    result.native.balance_counts[0] = 800
    _, _, packet = seal(tmp_path, result)
    receipt = packets.validate_spot(packet, units=replace(UNITS, taker_fee="0"), expected_orders=EXPECTED)
    assert receipt["fee_counts"] == 0 and receipt["actual_fee_rows"] == 0
    assert receipt["absent_zero_fee_reports"] == [43]
    assert packet.result.native.order_execution.report_fee_counts.size == 0


@pytest.mark.parametrize("rejected", [False, True])
def test_no_fill_or_rejected_packet_has_explicit_empty_ledger_and_unchanged_cash(tmp_path, rejected):
    result = output()
    order = result.native.order_execution
    keep = [0, 3] if rejected else [0, 1, 3]
    for name, dtype, width, _ in order.array_schema:
        if name.startswith("report_") and not name.startswith("report_fee_"):
            setattr(order, name, getattr(order, name).reshape(-1, width)[keep].reshape(-1))
    order.report_codes[-2] = 2 if rejected else 7
    order.report_quantities[-5:] = [0, 0, 0, 3, 0] if rejected else [3, 0, 0, 3, 0]
    order.order_quantities[:] = [3, 0, 0, 0, 0, 0, 3, 0] if rejected else [3, 3, 0, 3, 0, 0, 3, 0]
    order.order_codes[-1] = 1 if rejected else 2
    order.report_count, order.original_fill_count, order.rejected_count = len(keep), 0, int(rejected)
    order.report_reasons = [None] * len(keep)
    order.account_report_count = order.delivered_account_report_count = 0
    for name in ("report_fee_report_ids", "report_fee_currencies", "report_fee_counts", "account_report_ids",
                 "account_report_times", "account_operation_ids", "account_report_delivered"):
        setattr(order, name, getattr(order, name)[:0])
    order.account_operation_ptr = order.account_operation_ptr[:1]
    result.native.posting_metadata = result.native.posting_metadata[:0]
    result.native.posting_counts = result.native.posting_counts[:0]
    result.native.posting_count = result.native.audit_posting_rows = 0
    result.native.balance_counts[:] = [1000] + [0] * 13
    _, _, packet = seal(tmp_path, result)
    receipt = audit(packet)
    assert receipt["principal_counts"] == receipt["fee_counts"] == receipt["acquired_base_counts"] == 0
    assert receipt["actual_fee_rows"] == 0 and packet.result.native.posting_metadata.size == 0


@pytest.mark.parametrize("field,value", [("report_count", 3), ("order_count", 2), ("command_count", 0),
                                         ("original_fill_count", 2), ("correction_count", 1), ("rejected_count", 1),
                                         ("delivered_account_report_count", 0)])
def test_counters_are_preserved_before_independent_rejection(tmp_path, field, value):
    result = output()
    setattr(result.native.order_execution, field, value)
    root, manifest, packet = seal(tmp_path, result)
    assert getattr(packet.result.native.order_execution, field) == value
    with pytest.raises(ValueError, match="counter|correction|fill"):
        audit(packet)
    assert store.digest((root / packets.MANIFEST).read_bytes()) == manifest["manifest_sha256"]


@pytest.mark.parametrize("name,index,value", [("report_ids", 2 * 6 + 1, 999), ("report_ids_valid", 2 * 6, False),
                                             ("report_fee_report_ids", 0, 999), ("report_fee_currencies", 0, 1),
                                             ("report_fee_counts", 0, 3), ("report_sides", 2, -1),
                                             ("report_fill_price_ticks", 2, 101), ("report_fill_price_valid", 2, False),
                                             ("report_quantities", 2 * 5 + 1, 1), ("order_quantities", 3, 0),
                                             ("account_operation_ids", 0, 999)])
def test_join_mask_fee_status_and_quantity_mismatches_fail_cold(tmp_path, name, index, value):
    result = output()
    getattr(result.native.order_execution, name)[index] = value
    _, _, packet = seal(tmp_path, result)
    with pytest.raises(ValueError):
        audit(packet)


@pytest.mark.parametrize("name", ["posting_metadata", "posting_counts", "balance_counts"])
@pytest.mark.parametrize("mode", ["null", "absent", "truncated"])
def test_no_absent_or_truncated_ledger_is_silently_accepted(tmp_path, name, mode):
    result = output()
    if mode == "absent":
        delattr(result.native, name)
    else:
        setattr(result.native, name, None if mode == "null" else getattr(result.native, name)[:-1])
    _, _, packet = seal(tmp_path, result)
    with pytest.raises(ValueError):
        audit(packet)


@pytest.mark.parametrize("field,index,value", [("posting_counts", 0, 999), ("posting_counts", 1, 797),
                                             ("posting_metadata", 0, -1), ("posting_metadata", 6, 3),
                                             ("balance_counts", 0, 799)])
def test_actual_ledger_continuity_and_terminal_conservation(tmp_path, field, index, value):
    result = output()
    getattr(result.native, field)[index] = value
    _, _, packet = seal(tmp_path, result)
    with pytest.raises(ValueError):
        audit(packet)


def test_schema_change_is_saved_before_accounting_rejects(tmp_path):
    result = output()
    order = result.native.order_execution
    index = next(i for i, row in enumerate(order.array_schema) if row[0] == "report_quantities")
    name, dtype, width, columns = order.array_schema[index]
    order.array_schema[index] = (name, dtype, width, list(reversed(columns)))
    _, _, packet = seal(tmp_path, result)
    with pytest.raises(ValueError, match="schema"):
        audit(packet)


@pytest.mark.parametrize("role", ["header", "arrays"])
@pytest.mark.parametrize("mode", ["corrupt", "truncate"])
def test_content_hashes_reject_corruption_and_truncation(tmp_path, role, mode):
    root, manifest, _ = seal(tmp_path)
    path = root / "blobs" / (manifest["payloads"][role]["encoded_sha256"] + ".blob")
    raw = path.read_bytes()
    path.chmod(0o600)
    path.write_bytes(raw[:-1] if mode == "truncate" else bytes([raw[0] ^ 1]) + raw[1:])
    with pytest.raises(ValueError, match="hash/length"):
        packets.read_packet(root, manifest_sha256=manifest["manifest_sha256"])


def test_manifest_requires_external_hash_pin(tmp_path):
    root, manifest, _ = seal(tmp_path)
    path = root / packets.MANIFEST
    data = store.json_object(path.read_bytes())
    data["arrays"][next(iter(data["arrays"]))]["shape"] = [999]
    path.chmod(0o600)
    path.write_bytes(store.json_bytes(data))
    with pytest.raises(ValueError, match="manifest hash"):
        packets.read_packet(root, manifest_sha256=manifest["manifest_sha256"])
    with pytest.raises(ValueError):
        packets.read_packet(root, manifest_sha256=store.digest(path.read_bytes()))


def test_failure_packet_survives_audit_assertion_and_retains_exception_metadata(tmp_path):
    result = output()
    error = RuntimeError("adapter stopped after output")
    error.details = {"counter": 2**110, "unknown": None, "array": np.array([2**64 - 1], dtype="uint64")}
    root, manifest, packet = seal(tmp_path, result, exception=error)
    assert packet.result.exception["type"] == "RuntimeError"
    details = packet.result.exception["attributes"]["details"]
    assert details["counter"] == 2**110 and details["unknown"] is None
    assert details["array"].tolist() == [2**64 - 1]
    with pytest.raises(ValueError, match="failed/incomplete"):
        audit(packet)
    assert packets.read_packet(root, manifest_sha256=manifest["manifest_sha256"]).result.native.balance_counts[0] == 798


def test_no_result_exception_packet_is_readable_but_not_accounting_proof(tmp_path):
    root = tmp_path / "failed"
    manifest = packets.write_packet(root, None, binding={"intent": 1}, provenance={"kind": "synthetic_test"},
                                    exception={"type": "NativeCallError", "state": None, "counter": 2**100})
    packet = packets.read_packet(root, manifest_sha256=manifest["manifest_sha256"])
    assert packet.result.native is None and packet.result.exception["counter"] == 2**100
    assert not packet.manifest["complete_output"]
    with pytest.raises(ValueError, match="failed/incomplete"):
        audit(packet)


def test_exclusive_publication_never_replaces_prior_failure_or_packet(tmp_path):
    root, manifest, _ = seal(tmp_path)
    before = {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}
    with pytest.raises(FileExistsError):
        packets.write_packet(root, output(), binding={}, provenance={"kind": "synthetic_test"})
    assert before == {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}
    assert packets.read_packet(root, manifest_sha256=manifest["manifest_sha256"])


def test_publication_failure_does_not_publish_complete_manifest(tmp_path, monkeypatch):
    original = packets._publish

    def fail_manifest(root, name, raw):
        if name == packets.MANIFEST:
            raise OSError("injected publication failure")
        original(root, name, raw)

    monkeypatch.setattr(packets, "_publish", fail_manifest)
    with pytest.raises(OSError, match="publication failure"):
        seal(tmp_path)
    root = tmp_path / "packet"
    assert not (root / packets.MANIFEST).exists()
    assert list((root / "blobs").glob("*.blob")) and not list(root.glob(".pending-*"))
    assert (root / packets.INTENT).exists() and (root / packets.FAILURE).exists()


def test_synthetic_object_cannot_be_labeled_actual_native(tmp_path):
    with pytest.raises(ValueError, match="actual native"):
        packets.write_packet(tmp_path / "packet", output(), binding={}, provenance={"kind": "actual_native"})


def test_money_grid_and_fee_inputs_cannot_be_rounded_to_pass(tmp_path):
    _, _, packet = seal(tmp_path)
    with pytest.raises(ValueError, match="off-grid"):
        packets.validate_spot(packet, units=replace(UNITS, taker_fee="0.0001"), expected_orders=EXPECTED)
    with pytest.raises(ValueError, match="exact decimal"):
        packets.validate_spot(packet, units=replace(UNITS, price_tick=1.0), expected_orders=EXPECTED)


@pytest.mark.parametrize("mode", ["array_bytes", "array_count", "header_bytes", "unsupported"])
def test_capture_cap_failure_retains_intent_and_small_failure_not_complete_output(tmp_path, mode):
    result = output()
    if mode == "array_bytes":
        result.native.too_large = np.zeros(packets.MAX_BYTES + 1, dtype="uint8")
    elif mode == "array_count":
        result.native.too_many = [np.array([], dtype="int64") for _ in range(packets.MAX_ARRAYS + 1)]
    elif mode == "header_bytes":
        result.metadata["too_large"] = "x" * (packets.MAX_HEADER + 1)
    else:
        result.native.unsupported = object()
    original = result.native.balance_counts.copy()
    root = tmp_path / "packet"
    with pytest.raises((ValueError, TypeError)):
        packets.write_packet(root, result, binding={}, provenance={"kind": "synthetic_test"})
    intent = store.json_object((root / packets.INTENT).read_bytes())
    failure = store.json_object((root / packets.FAILURE).read_bytes())
    assert intent["status"] == "CAPTURE_INTENT" and not intent["complete_output"]
    assert failure["intent_sha256"] == store.digest((root / packets.INTENT).read_bytes())
    assert failure["status"] == "FAIL_WRITER_CAPTURE" and not failure["complete_output"]
    assert failure["future_admission"] == "HOLD_OUTPUT_BOUND" and not (root / packets.MANIFEST).exists()
    np.testing.assert_array_equal(result.native.balance_counts, original)


def test_pre_admission_unknown_or_excessive_output_stays_held():
    assert packets.admit_output_bound()["status"] == "HOLD_OUTPUT_BOUND"
    bounds = dict(array_bytes=1024, array_count=40, archive_bytes=4096, expanded_archive_bytes=8192, encoded_bytes=8192,
                  header_bytes=8192, complete_schema=True, reserved_bytes=packets.RESERVE_BYTES)
    declared = packets.admit_output_bound(**bounds)
    assert declared["status"] == "HOLD_OUTPUT_BOUND"
    assert declared["declared_integer_limits_fit"] and not declared["complete_output_bound"]
    for change in ({"complete_schema": False}, {"array_bytes": None}, {"array_bytes": packets.MAX_BYTES + 1},
                   {"array_count": 257}, {"expanded_archive_bytes": packets.MAX_BYTES + 1},
                   {"encoded_bytes": packets.MAX_BYTES + 1},
                   {"archive_bytes": packets.MAX_BYTES}, {"reserved_bytes": packets.RESERVE_BYTES - 1}):
        assert packets.admit_output_bound(**(bounds | change))["status"] == "HOLD_OUTPUT_BOUND"


def test_getter_failure_preserves_other_fields_and_is_not_complete_accounting(tmp_path):
    class MissingGetter:
        __module__ = "_quantbt_native.synthetic_fixture"

        @property
        def unavailable(self):
            raise ValueError("legacy signed alias unavailable")

    result = output()
    result.native.extra = MissingGetter()
    _, _, packet = seal(tmp_path, result)
    assert packet.result.native.balance_counts[0] == 798
    assert not packet.manifest["complete_output"]
    assert packet.result.capture_errors[0]["path"] == "native.extra.unavailable"
    assert packet.result.native.extra.unavailable == {"$capture_error": 0}
    with pytest.raises(ValueError, match="failed/incomplete"):
        audit(packet)
