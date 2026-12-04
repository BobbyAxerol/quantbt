"""Parent-seal-gated SYNTHETIC_TEST_ONLY whole-packet controls; no native calls.

Includes the source-reconciled five-command D01N cancel-reserve control.
"""
import numpy as np
import pytest

from tools.q121_runtime.limited165.combined_case_goldens import (
    CASES, case_result, write_case_packet,
)
from tools.q121_runtime.limited165.combined_oracle import audit_combined


def _positive(case, request, packet):
    verdict = audit_combined(case, request, packet)
    assert verdict["status"] == "PASS", verdict.get("reason", repr(verdict))
    assert verdict["proof"] == "SYNTHETIC_TEST_ONLY"
    assert verdict["native_execution_authorized"] is False
    expected = {
        "D01N": (1, 10, "2000", 0, {1: 10}),
        "D05": (1, 6000, "2", 0, {52: 6000}),
        "D06": (1, 1, "2502/25", 0, {1: 1}),
        "D07": (3, 1, "2502/25", 0, {54: 1}),
        "D08": (5, 10000, "101", -30000, {55: 10000, 1: 30000, 2: 20000, 3: 5000, 4: 5000}),
        "D09": (5, 10000, "101", 10000, {55: 10000, 1: 30000, 2: 20000, 3: 5000, 56: 35000}),
    }[case]
    assert (verdict["fills_checked"], verdict["algorithm_task77_fill_lots"],
            verdict["nav"], verdict["position_lots"], verdict["opportunity_consumption"]) == expected
    assert verdict["matched_units"] == (2 if case == "D07" else 0)
    if case in ("D08", "D09"):
        assert verdict["residual"]["absolute_residual_seconds"] == (
            "27/1000000000" if case == "D08" else "49/1000000000")
    return verdict


@pytest.mark.parametrize("case", CASES)
def test_night165_whole_packet_positive(tmp_path, case):
    request, packet = write_case_packet(tmp_path / case, case)
    _positive(case, request, packet)


def _cell(obj, name, index, value):
    old = getattr(obj, name)
    copy = old.copy()
    copy.reshape(-1)[index] = value
    setattr(obj, name, np.frombuffer(copy.tobytes(), dtype=old.dtype).reshape(old.shape))


@pytest.mark.parametrize("case", CASES)
def test_night165_targeted_corruption_requires_positive(tmp_path, case):
    request, packet = write_case_packet(tmp_path / "positive", case)
    _positive(case, request, packet)
    if case == "D08":
        from tools.q121_runtime.limited165.combined_oracle import _liquidity
        first = dict(id=1, clock=(16,16,18), symbol=1, side=-1, price=10, lots=20000)
        second = dict(id=2, clock=(22,22,24), symbol=1, side=-1, price=10, lots=5000)
        assert _liquidity(case,request.financial,[first,second],0) == {2:20000,3:5000}
        with pytest.raises(ValueError,match="shared opportunity overdrawn/reissued"):
            _liquidity(case,request.financial,[dict(first,lots=20001)],0)
        with pytest.raises(ValueError,match="unknown/ambiguous opportunity provenance"):
            _liquidity(case,request.financial,[first,dict(second,clock=(16,16,18))],0)
    result = case_result(case)
    orders = result.native.order_execution
    if case == "D01N":
        _cell(orders.algorithms, "task_values", 19, 6)
        reason = "D01N natural rejection/retry/maximum-actions correction missing"
    elif case == "D05":
        orders.report_reasons[1] = "UNRELATED_REJECTION"
        reason = "D05 actual rejection/fill history"
    elif case == "D06":
        orders.packages.trace_kinds[0] = "ATOMIC_COMMITTED"
        reason = "failed atomic package left ghost committed state"
    elif case == "D07":
        _cell(orders.packages, "match_values", 0, 3)
        reason = "actual private quote match provenance"
    elif case == "D08":
        _cell(orders.packages, "package_risk", 3, 28e-9)
        reason = "residual integral/unknown clock unit"
    else:
        _cell(orders.packages, "mandate_values", 0, 0)
        reason = "received mandate"
    _, corrupted = write_case_packet(tmp_path / "corrupted", case, result)
    verdict = audit_combined(case, request, corrupted)
    assert verdict["status"] == "FAIL_CLOSED", verdict
    expected = ("pilot oracle: received mandate differs from independent arithmetic"
                if case == "D09" else "combined oracle: " + reason)
    assert verdict["reason"] == expected
