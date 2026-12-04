"""Literal fixed-account joins, including adversarial report/fee corruption."""
from copy import deepcopy

import pytest

from tools.q121_runtime import controller_actual_money as money
from tools.q121_runtime.controller_output_golden import result


def change(native, field, index, value):
    array = getattr(native.order_execution, field).copy()
    array.flat[index] = value
    setattr(native.order_execution, field, array)


def test_paid_open_full_execution_join_has_literal_fees_basis_and_postings():
    proof = money.audit("paid_open", result("paid_open").native)
    assert proof["joined_fills"] == 1
    assert proof["fees_count"] == 4_000_000
    assert proof["execution_report_fee_position_posting_join"] is True


@pytest.mark.parametrize("field,index,value", [
    ("report_fee_currencies", 0, 0), ("report_fee_report_ids", 0, 999),
    ("report_fee_counts", 0, 3_999_999), ("report_fill_price_ticks", 1, 9999),
    ("report_keys", 2, 1), ("report_ids", 7, 999),
    ("report_fill_delta_lots", 1, 999), ("report_fill_price_valid", 1, False),
])
def test_corrupt_report_fees_or_fill_join_rejects(field, index, value):
    native = result("paid_open").native
    change(native, field, index, value)
    with pytest.raises(ValueError):
        money.audit("paid_open", native)


@pytest.mark.parametrize("field,index,value", [
    ("position_basis", 0, 99.), ("position_posting_basis", 1, 99.),
    ("position_posting_lots", 1, 999), ("position_posting_keys", 4, 1),
    ("position_posting_keys", 0, 12345),
])
def test_terminal_money_alone_does_not_hide_wrong_position_postings(field, index, value):
    native = result("paid_open").native
    array = getattr(native, field).copy()
    array.flat[index] = value
    setattr(native, field, array)
    with pytest.raises(ValueError):
        money.audit("paid_open", native)
