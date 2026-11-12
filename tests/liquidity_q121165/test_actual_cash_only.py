"""Explicit zero-inventory omission oracle, not a financial-engine change."""
import numpy as np
import pytest

from test_limited_packets import output, seal, UNITS
from tools.q121_runtime.limited165 import cold


def cash_only():
    value = output()
    n, o = value.native, value.native.order_execution
    for name, _, width, _ in o.array_schema:
        setattr(o, name, getattr(o, name)[:0])
    o.account_operation_ptr = np.array([0], dtype="uint64")
    for name in ("command_count", "order_count", "report_count", "original_fill_count", "correction_count",
                 "rejected_count", "account_report_count", "delivered_account_report_count"):
        setattr(o, name, 0)
    o.report_reasons = []
    n.balance_keys = np.array([0, 0], dtype="uint32")
    n.balance_counts = np.array([1000, 0, 0, 0, 0, 0, 0], dtype="int64")
    n.posting_metadata, n.posting_counts = n.posting_metadata[:0], n.posting_counts[:0]
    n.posting_count = n.audit_posting_rows = 0
    return value


def test_quote_only_output_requires_explicit_native_absent_zero_policy(tmp_path):
    _, _, packet = seal(tmp_path, cash_only())
    with pytest.raises(ValueError, match="explicit terminal"):
        cold.validate_spot(packet, units=UNITS, expected_orders=())
    receipt = cold.validate_spot(packet, units=UNITS, expected_orders=(), zero_base_policy="native_absent_zero_v1")
    assert receipt["filled_lots"] == {} and receipt["principal_counts"] == receipt["fee_counts"] == 0
    assert receipt["zero_base_policy"] == "native_absent_zero_v1"
    assert len(packet.result.native.balance_counts) == 7  # No synthetic base row inserted.


@pytest.mark.parametrize("field,change", [("balance_counts", 1), ("balance_keys", 1), ("posting_count", 1)])
def test_omission_never_licenses_missing_or_corrupt_quote_and_postings(tmp_path, field, change):
    value = cash_only()
    if field == "posting_count": value.native.posting_count = change
    else: getattr(value.native, field)[0] += change
    _, _, packet = seal(tmp_path, value)
    with pytest.raises(ValueError):
        cold.validate_spot(packet, units=UNITS, expected_orders=(), zero_base_policy="native_absent_zero_v1")


def test_base_cannot_be_omitted_when_actual_fill_ledger_exists(tmp_path):
    from test_limited_packets import EXPECTED
    value = output()
    value.native.balance_keys = value.native.balance_keys[:2]
    value.native.balance_counts = value.native.balance_counts[:7]
    _, _, packet = seal(tmp_path, value)
    with pytest.raises(ValueError, match="explicit terminal"):
        cold.validate_spot(packet, units=UNITS, expected_orders=EXPECTED, zero_base_policy="native_absent_zero_v1")
