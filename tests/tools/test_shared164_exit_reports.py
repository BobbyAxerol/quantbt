"""Independent sell IOC arrays for the two-spot shared164 reader."""
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tests.tools.test_shared164_entry_reports import packet
from tools.q121_runtime.shared164_exit_reports import validate_exits


def example(*, symbol=0, sold=3, rejected=False):
    native, request = packet()
    order = native.order_execution
    at = request.order_bundle.decision_times[3]
    receipt = at + request.order_bundle.profile.feedback_latency_ns
    task = 401 + symbol
    parent = task * 256
    # Five acquired lots are known. The remaining two arrive after the exit decision.
    fills = [NS(task=task-200, received=t, fill=NS(lots=q))
             for t, q in ((at-1, 2), (at, 3), (at+1, 2))]
    for name, row in (
        ("ids", [parent, parent, task, 1]), ("ids_valid", [True]*4),
        ("keys", [0, symbol]), ("keys_valid", [True]*2),
        ("times", [at, 0]), ("times_valid", [True, False]),
        ("codes", [0, 0, 0, 1]), ("codes_valid", [True]*4),
        ("counts", [5, 0]), ("counts_valid", [True, False]),
        ("flags", [False]*2), ("flags_valid", [True]*2),
        ("sides", -1), ("sides_valid", True),
    ):
        key = "command_" + name
        old = getattr(order, key)
        setattr(order, key, np.concatenate([old, np.array([row], dtype=old.dtype)]))
    if sold:
        fills.append(NS(task=task, received=receipt, fill=NS(lots=sold, fill_id="8")))
    ids = [[7, parent, task, parent, 1, 0]]
    codes = [[2 if rejected else 1, 0]]
    quantities = [[0, 0, 0, 5, 0] if rejected else [5, 0, 5, 0, 0]]
    if not rejected:
        ids.append([8, parent, task, parent, 1, 8 if sold else 0])
        codes.append([3 if sold else 7, 1 if sold else 0])
        quantities.append([5, sold, 0, 5-sold, sold])
    n = len(ids)
    cols = dict(ids_valid=np.array(ids) != 0, keys=np.array([[symbol, 0]]*n),
                keys_valid=np.ones((n, 2), bool), sides=np.full(n, -1),
                sides_valid=np.ones(n, bool), times=np.array([[at, at, receipt]]*n),
                codes=np.array(codes), codes_valid=np.array(codes) != 0,
                fill_price_valid=np.array(codes)[:, 0] == 3,
                quantities=np.array(quantities), quantities_valid=np.ones((n, 5), bool))
    return order, request, fills, np.array(ids), cols


@pytest.mark.parametrize("symbol", [0, 1])
@pytest.mark.parametrize("sold,rejected", [(0, True), (0, False), (3, False), (5, False)])
def test_received_exit_boundary(symbol, sold, rejected):
    args = example(symbol=symbol, sold=sold, rejected=rejected)
    validate_exits(*args)
    args[0].command_counts[-1, 0] = 7
    with pytest.raises(AssertionError, match="exit command"):
        validate_exits(*args)


@pytest.mark.parametrize("row", [0, 1])
@pytest.mark.parametrize("key,col", [
    ("ids", 1), ("ids", 2), ("ids", 3), ("ids", 4), ("ids_valid", 4),
    ("ids_valid", 5), ("keys", 0), ("keys", 1), ("keys_valid", 1),
    ("sides", None), ("sides_valid", None), ("codes", 0), ("codes_valid", 0),
    ("codes_valid", 1), ("fill_price_valid", None), ("times", 0), ("times", 1),
    ("times", 2), ("quantities", 0), ("quantities", 1), ("quantities", 2),
    ("quantities", 3), ("quantities", 4), ("quantities_valid", 4),
])
def test_exit_report_cannot_change_without_money_moving(row, key, col):
    args = example()
    validate_exits(*args)
    arr = args[3] if key == "ids" else args[4][key]
    index = row if col is None else (row, col)
    if arr.dtype.kind == "b":
        arr[index] = not arr[index]
    else:
        arr[index] += 1
    with pytest.raises(AssertionError):
        validate_exits(*args)


def test_exit_fill_cannot_point_to_another_execution():
    args = example()
    validate_exits(*args)
    args[3][1, 5] = 7
    with pytest.raises(AssertionError, match="watermark"):
        validate_exits(*args)
