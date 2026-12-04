"""Synthetic cold ledger witnesses only; no native or source execution."""
from dataclasses import replace

import numpy as np
import pytest

from test_limited_packets import output, seal
from tools.q121_runtime.limited165.cold import ExpectedOrder, SpotUnits, validate_spot


UNITS = SpotUnits(0, 7, 1, 0, "1", "1", "1", "0.01", "0.0004", 100000, 0, 30)
ORDER = ExpectedOrder(2**63 + 9, 21, 31, 1, 1, 100)
GOLDEN = [(61, 0, 0, 100000, 90000), (61, 1, 0, 0, 1), (61, 0, 0, 90000, 89996)]
TWO_FILLS = GOLDEN + [(62, 0, 0, 89996, 69996), (62, 1, 0, 1, 2), (62, 0, 0, 69996, 69988)]


def _set(obj, name, rows):
    setattr(obj, name, np.array(rows, dtype=getattr(obj, name).dtype).reshape(-1))


def _postings(result, rows, *, quote=89996, base=1):
    native = result.native
    _set(native, "posting_metadata", [[op, op, 2, 2, 0, currency, bucket]
                                      for op, currency, bucket, _, _ in rows])
    _set(native, "posting_counts", [[before, after] for _, _, _, before, after in rows])
    native.posting_count = native.audit_posting_rows = len(rows)
    _set(native, "balance_counts", [[quote, 0, 0, 0, 0, 0, 0], [base, 0, 0, 0, 0, 0, 0]])


def _golden():
    result = output()
    order = result.native.order_execution
    for name, _, width, _ in order.array_schema:
        if name.startswith("report_") and not name.startswith("report_fee_"):
            _set(order, name, getattr(order, name).reshape(-1, width)[:3])
    _set(order, "command_counts", [[1, 100]])
    _set(order, "order_terms", [[1, 100]])
    _set(order, "order_quantities", [[1, 1, 1, 0, 0, 0, 0, 1]])
    order.order_codes[-1] = 0
    _set(order, "report_quantities", [[0, 0, 0, 0, 0], [1, 0, 1, 0, 0], [1, 1, 0, 0, 1]])
    _set(order, "report_fill_delta_lots", [[0], [0], [1]])
    _set(order, "report_fee_counts", [[4]])
    order.report_count, order.report_reasons = 3, [None] * 3
    _postings(result, GOLDEN)
    return result


def _two_fills():
    result = _golden()
    order = result.native.order_execution
    for name, _, width, _ in order.array_schema:
        if name.startswith("report_") and not name.startswith("report_fee_"):
            rows = getattr(order, name).reshape(-1, width)
            _set(order, name, np.concatenate([rows, rows[-1:]]))
    _set(order, "command_counts", [[2, 200]])
    _set(order, "order_terms", [[2, 200]])
    _set(order, "order_quantities", [[2, 2, 2, 0, 0, 0, 0, 2]])
    _set(order, "report_quantities", [[0, 0, 0, 0, 0], [2, 0, 2, 0, 0],
                                       [2, 1, 1, 0, 1], [2, 2, 0, 0, 2]])
    order.report_ids.reshape(-1, 6)[3] = [44, ORDER.order_id, 21, 31, 1, 2]
    order.report_fill_price_ticks[3] = 200
    _set(order, "report_fee_report_ids", [[43], [44]])
    _set(order, "report_fee_currencies", [[0], [0]])
    _set(order, "report_fee_counts", [[4], [8]])
    _set(order, "account_operation_ptr", [[0], [2]])
    _set(order, "account_operation_ids", [[61], [62]])
    order.report_count, order.original_fill_count, order.report_reasons = 4, 2, [None] * 4
    _postings(result, TWO_FILLS, quote=69988, base=2)
    return result


def _audit(tmp_path, result, *, units=UNITS, order=ORDER):
    _, _, packet = seal(tmp_path, result)
    return packet, validate_spot(packet, units=units, expected_orders=(order,))


def test_golden_separate_principal_and_fee_preserve_all_posting_ordinals(tmp_path):
    result = _golden()
    metadata, counts = result.native.posting_metadata.copy(), result.native.posting_counts.copy()
    packet, receipt = _audit(tmp_path, result)
    assert receipt["status"] == "PASS" and receipt["proof"] == "SYNTHETIC_TEST_ONLY"
    assert (receipt["principal_counts"], receipt["fee_counts"], receipt["acquired_base_counts"]) == (10000, 4, 1)
    assert receipt["actual_fee_rows"] == 1 and receipt["absent_zero_fee_reports"] == []
    assert receipt["source_and_liquidity_validation"] == "NOT_PERFORMED"
    assert receipt["nav_status"] == "UNAVAILABLE"
    native = packet.result.native
    assert native.posting_count == native.audit_posting_rows == 3
    assert native.balance_counts.tolist() == [89996, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0]
    np.testing.assert_array_equal(native.posting_metadata, metadata)
    np.testing.assert_array_equal(native.posting_counts, counts)
    np.testing.assert_array_equal(result.native.posting_counts, counts)


def test_equal_principal_and_fee_debits_are_not_deduplicated(tmp_path):
    result = _golden()
    result.native.order_execution.report_fee_counts[0] = 10000
    _postings(result, GOLDEN[:2] + [(61, 0, 0, 90000, 80000)], quote=80000)
    packet, receipt = _audit(tmp_path, result, units=replace(UNITS, taker_fee="1"))
    assert receipt["principal_counts"] == receipt["fee_counts"] == 10000
    assert packet.result.native.posting_count == 3


@pytest.mark.parametrize("explicit_zero", [False, True])
def test_zero_fee_requires_no_fee_posting_and_preserves_fee_row_presence(tmp_path, explicit_zero):
    result = _golden()
    order = result.native.order_execution
    order.report_fee_counts[0] = 0
    if not explicit_zero:
        for name in ("report_fee_report_ids", "report_fee_currencies", "report_fee_counts"):
            _set(order, name, [])
    _postings(result, GOLDEN[:2], quote=90000)
    packet, receipt = _audit(tmp_path, result, units=replace(UNITS, taker_fee="0"))
    assert receipt["fee_counts"] == 0 and receipt["actual_fee_rows"] == int(explicit_zero)
    assert receipt["absent_zero_fee_reports"] == ([] if explicit_zero else [43])
    assert packet.result.native.posting_count == 2


def test_no_fill_preserves_explicit_empty_ledger(tmp_path):
    result = _golden()
    order = result.native.order_execution
    order.report_codes[-2] = 7
    order.report_fill_delta_lots[-1] = order.report_fill_price_ticks[-1] = 0
    order.report_fill_price_valid[-1] = False
    order.report_quantities[-5:] = [1, 0, 0, 1, 0]
    order.order_quantities[:] = [1, 1, 0, 1, 0, 0, 1, 0]
    order.order_codes[-1] = 2
    order.original_fill_count = order.account_report_count = order.delivered_account_report_count = 0
    for name in ("report_fee_report_ids", "report_fee_currencies", "report_fee_counts", "account_report_ids",
                 "account_report_times", "account_operation_ids", "account_report_delivered"):
        _set(order, name, [])
    _set(order, "account_operation_ptr", [[0]])
    _postings(result, [], quote=100000, base=0)
    packet, receipt = _audit(tmp_path, result)
    assert receipt["principal_counts"] == receipt["fee_counts"] == receipt["acquired_base_counts"] == 0
    assert packet.result.native.posting_metadata.size == packet.result.native.posting_counts.size == 0


def test_quote_reserve_and_release_remain_separate_neutral_operations(tmp_path):
    result = _golden()
    rows = [(59, 0, 0, 100000, 89996), (59, 0, 1, 0, 10004),
            (60, 0, 1, 10004, 0), (60, 0, 0, 89996, 100000)] + GOLDEN
    _postings(result, rows)
    packet, receipt = _audit(tmp_path, result)
    assert receipt["fee_counts"] == 4 and packet.result.native.posting_count == 7


@pytest.mark.parametrize("same_clock", [False, True])
def test_distinct_fill_operations_reconcile_individually_at_shared_or_distinct_clocks(tmp_path, same_clock):
    result = _two_fills()
    if not same_clock:
        order = result.native.order_execution
        result.native.posting_metadata.reshape(-1, 7)[3:, 2:4] = [3, 3]
        order.report_times.reshape(-1, 3)[3] = [3, 3, 4]
        _set(order, "account_report_ids", [[51, 81], [52, 82]])
        _set(order, "account_report_times", [[2, 2, 3], [3, 3, 4]])
        _set(order, "account_operation_ptr", [[0], [1], [2]])
        _set(order, "account_report_delivered", [[True], [True]])
        order.account_report_count = order.delivered_account_report_count = 2
    packet, receipt = _audit(tmp_path, result, order=replace(ORDER, lots=2, limit_ticks=200))
    assert (receipt["principal_counts"], receipt["fee_counts"], receipt["acquired_base_counts"]) == (30000, 12, 2)
    assert packet.result.native.posting_count == 6


@pytest.mark.parametrize("ordinal", [0, 2], ids=["principal", "fee"])
def test_identical_duplicate_debit_or_fee_breaks_before_after_continuity(tmp_path, ordinal):
    result = _golden()
    rows = GOLDEN[:ordinal + 1] + [GOLDEN[ordinal]] + GOLDEN[ordinal + 1:]
    _postings(result, rows)
    with pytest.raises(ValueError, match="continuity"):
        _audit(tmp_path, result)


@pytest.mark.parametrize("amount", [10000, 4], ids=["principal", "fee"])
def test_continuous_duplicate_debit_or_fee_fails_independent_operation_cost(tmp_path, amount):
    result = _golden()
    _postings(result, GOLDEN + [(61, 0, 0, 89996, 89996 - amount)], quote=89996 - amount)
    with pytest.raises(ValueError, match="per-operation.*multiplicity"):
        _audit(tmp_path, result)


@pytest.mark.parametrize("currency", [0, 1], ids=["quote", "base"])
def test_offsetting_extra_postings_fail_despite_continuity_and_unchanged_terminal(tmp_path, currency):
    result = _golden()
    before = 89996 if currency == 0 else 1
    _postings(result, GOLDEN + [(61, currency, 0, before, before - 1),
                               (61, currency, 0, before - 1, before)])
    with pytest.raises(ValueError, match="per-operation"):
        _audit(tmp_path, result)


def test_offsetting_principal_and_fee_corruption_cannot_hide_in_net_quote_debit(tmp_path):
    result = _golden()
    _postings(result, [(61, 0, 0, 100000, 90001), (61, 1, 0, 0, 1), (61, 0, 0, 90001, 89996)])
    with pytest.raises(ValueError, match="principal/base/fee"):
        _audit(tmp_path, result)


@pytest.mark.parametrize("component", ["principal", "base", "fee"])
def test_same_clock_cross_operation_offsetting_corruption_fails(tmp_path, component):
    result = _two_fills()
    rows = list(TWO_FILLS)
    if component == "principal":
        rows[0], rows[2], rows[3] = ((61, 0, 0, 100000, 89999), (61, 0, 0, 89999, 89995),
                                     (62, 0, 0, 89995, 69996))
    elif component == "base":
        rows[1], rows[4] = (61, 1, 0, 0, 2), (62, 1, 0, 2, 2)
    else:
        rows[2], rows[3], rows[5] = ((61, 0, 0, 90000, 89992), (62, 0, 0, 89992, 69992),
                                     (62, 0, 0, 69992, 69988))
    _postings(result, rows, quote=69988, base=2)
    with pytest.raises(ValueError, match="per-operation"):
        _audit(tmp_path, result, order=replace(ORDER, lots=2, limit_ticks=200))


@pytest.mark.parametrize("mode", ["split_principal", "split_base", "split_fee", "merged_fee",
                                 "missing_principal", "missing_base", "missing_fee", "zero_posting"])
def test_posting_amounts_and_multiplicity_are_not_replaced_by_net_totals(tmp_path, mode):
    result = _golden()
    rows = list(GOLDEN)
    if mode == "split_principal":
        rows[:1] = [(61, 0, 0, 100000, 95000), (61, 0, 0, 95000, 90000)]
    elif mode == "split_base":
        rows[1:2] = [(61, 1, 0, 0, 0), (61, 1, 0, 0, 1)]
    elif mode == "split_fee":
        rows[2:] = [(61, 0, 0, 90000, 89998), (61, 0, 0, 89998, 89996)]
    elif mode == "merged_fee":
        rows = [(61, 0, 0, 100000, 89996), GOLDEN[1]]
    elif mode == "zero_posting":
        rows.append((61, 0, 0, 89996, 89996))
    else:
        ordinal = {"missing_principal": 0, "missing_base": 1, "missing_fee": 2}[mode]
        rows.pop(ordinal)
        if mode == "missing_principal":
            rows[-1] = (61, 0, 0, 100000, 99996)
    _postings(result, rows)
    with pytest.raises(ValueError, match="per-operation"):
        _audit(tmp_path, result)


@pytest.mark.parametrize("ordinals", [(1, 0, 2), (0, 2, 1)], ids=["base_first", "fee_before_base"])
def test_posting_ordinal_corruption_fails_even_with_independent_bucket_continuity(tmp_path, ordinals):
    result = _golden()
    _postings(result, [GOLDEN[i] for i in ordinals])
    with pytest.raises(ValueError, match="order"):
        _audit(tmp_path, result)


@pytest.mark.parametrize("mode", ["split_operation", "noncontiguous_operation", "wrong_operation",
                                 "wrong_source", "inconsistent_clock", "wrong_clock"])
def test_operation_identity_and_clock_corruption_fail(tmp_path, mode):
    result = _golden()
    metadata = result.native.posting_metadata.reshape(-1, 7)
    if mode == "split_operation":
        metadata[2, :2] = [62, 62]
    elif mode == "noncontiguous_operation":
        metadata[1, :2] = [62, 62]
    elif mode == "wrong_operation":
        metadata[:, :2] = [62, 62]
    elif mode == "wrong_source":
        metadata[0, 1] = 62
    elif mode == "inconsistent_clock":
        metadata[2, 3] = 3
    else:
        metadata[:, 2:4] = [3, 3]
    with pytest.raises(ValueError, match="operation|identity|clock"):
        _audit(tmp_path, result)


@pytest.mark.parametrize("mode", ["unknown_operation", "duplicate_operation", "bad_pointer", "wrong_clock"])
def test_account_report_operation_and_clock_joins_stay_enforced(tmp_path, mode):
    result = _golden()
    order = result.native.order_execution
    if mode == "unknown_operation":
        order.account_operation_ids[0] = 62
    elif mode == "duplicate_operation":
        _set(order, "account_operation_ids", [[61], [61]])
        order.account_operation_ptr[-1] = 2
    elif mode == "bad_pointer":
        order.account_operation_ptr[-1] = 0
    else:
        order.account_report_times[:] = [3, 3, 4]
    with pytest.raises(ValueError, match="account report.*(operation|clock)"):
        _audit(tmp_path, result)


@pytest.mark.parametrize("mode", ["terminal", "counter", "account", "currency", "bucket", "negative",
                                 "truncated", "wrong_dtype", "unexpected_position"])
def test_unrelated_ledger_corruption_still_fails_closed(tmp_path, mode):
    result = _golden()
    native = result.native
    if mode == "terminal":
        native.balance_counts[0] += 1
    elif mode == "counter":
        native.audit_posting_rows += 1
    elif mode in ("account", "currency", "bucket"):
        native.posting_metadata[{"account": 4, "currency": 5, "bucket": 6}[mode]] = 3
    elif mode == "negative":
        native.posting_counts[1] = -1
    elif mode == "truncated":
        native.posting_counts = native.posting_counts[:-1]
    elif mode == "wrong_dtype":
        native.posting_counts = native.posting_counts.astype("float64")
    else:
        _set(native, "position_keys", [[0, 7]])
        _set(native, "position_lots", [[1]])
    with pytest.raises(ValueError):
        _audit(tmp_path, result)
