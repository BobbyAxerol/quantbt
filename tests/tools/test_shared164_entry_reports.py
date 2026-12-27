"""Fixed shared pilot. One partially filled entry, one rejection, then two cancels."""
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tests.tools.test_stage3164_command_audit import witness
from tools.q121_runtime.shared164_entry_reports import validate_entries
from tools.q121_runtime.stage3164_shared_actual import reports
from tools.q121_runtime.stage3164_shared import make_shared
from tools.q121_runtime.clock164_inputs import amend
from tests.tools.test_spot164_facts import market


def packet():
    pilot = amend(make_shared(market(), "adverse"))
    setup = pilot.policy_setup
    policy = pilot.request.order_bundle.profile
    start, cancel = setup.entry_at, setup.cancel_at
    fill = cancel + policy.cancel_latency_ns // 2
    end = cancel + policy.cancel_latency_ns
    order = witness()[0].order_execution
    for name, value in vars(order).items():
        setattr(order, name, np.concatenate((value, value)))
    order.command_times[:, 0] = start, cancel, start, cancel
    order.command_ids[2:] = [[51712, 51712, 202, 1], [302, 51712, 0, 0]]
    order.command_keys[2, 1] = 1
    order.command_counts[::2, 1] = setup.upper_ticks
    order.reports_available = True
    order.correction_count = 0
    order.original_fill_count = 1
    order.report_ids = np.array([[1, 51456, 201, 51456, 1, 0], [2, 51712, 202, 51712, 1, 0],
                                 [3, 51456, 201, 301, 1, 3], [4, 51456, 201, 301, 1, 3],
                                 [5, 51712, 202, 302, 1, 0]], dtype=np.uint64)
    order.report_ids_valid = order.report_ids != 0
    order.report_keys = np.array([[0, 0], [1, 0], [0, 0], [0, 0], [1, 0]])
    order.report_keys_valid = np.ones((5, 2), bool)
    order.report_sides = np.ones(5, np.int8)
    order.report_sides_valid = np.ones(5, bool)
    order.report_codes = np.array([[1, 0], [2, 0], [3, 1], [7, 0], [2, 0]])
    order.report_codes_valid = order.report_codes != 0
    order.report_times = np.array([[t, t, t + policy.feedback_latency_ns]
                                   for t in (start, start, fill, end, end)])
    order.report_fill_price_ticks = np.array([0, 0, 300000, 0, 0])
    order.report_fill_price_valid = order.report_fill_price_ticks != 0
    order.report_fill_delta_lots = np.array([0, 0, 1, 0, 0])
    order.report_fee_report_ids = np.array([3])
    order.report_fee_currencies = np.array([0])
    order.report_fee_counts = np.array([12000])
    budget, paid = 200_000_000_000, 30_012_000
    order.report_quantities = np.array([
        [budget, 0, budget, 0, 0], [0, 0, 0, budget, 0],
        [budget, paid, budget-paid, 0, 1], [budget, paid, 0, budget-paid, 1],
        [0, 0, 0, budget, 0]])
    order.report_quantities_valid = np.ones((5, 5), bool)
    return NS(order_execution=order), pilot.request


def check(native, request):
    _, fills = reports(native, request)
    validate_entries(native.order_execution, request, fills)


@pytest.mark.parametrize("row", [1, 3, 4])
@pytest.mark.parametrize("field,col", [
    ("ids", 1), ("ids", 2), ("ids", 3), ("ids", 4), ("ids_valid", 2), ("ids_valid", 4),
    ("ids_valid", 5), ("keys", 0), ("keys", 1), ("keys_valid", 0), ("keys_valid", 1),
    ("sides", None), ("sides_valid", None), ("codes", 0), ("codes_valid", 1),
    ("times", 2), ("fill_price_valid", None), ("quantities", 0), ("quantities", 1),
    ("quantities", 2), ("quantities", 3), ("quantities", 4), ("quantities_valid", 4),
])
def test_reject_mutated_entry_or_cancel(row, field, col):
    native, request = packet()
    check(native, request)
    data = getattr(native.order_execution, "report_" + field)
    key = row if col is None else (row, col)
    if field == "codes":
        data[key] = 7 if data[key] == 2 else 2
    elif field == "sides":
        data[key] = -1
    elif data.dtype.kind == "b":
        data[key] = not data[key]
    else:
        data[key] += 1
    with pytest.raises((ValueError, AssertionError)):
        check(native, request)


@pytest.mark.parametrize("row,col,value", [(2, 3, 51456), (2, 5, 2), (3, 5, 4)])
def test_reject_lost_pending_command_or_changed_fill_watermark(row, col, value):
    native, request = packet()
    check(native, request)
    native.order_execution.report_ids[row, col] = value
    with pytest.raises((ValueError, AssertionError)):
        check(native, request)
