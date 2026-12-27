"""AG392. Original admission, cumulative correction at 97, and the remaining hold."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from tests.q12116.test_recorded_cumulative_confirmation import reconciliation
from tests.q12116.test_recorded_cumulative_working_correction import spot
from tests.q12116.test_recorded_working_quantity_native import balances, simulate

SEED = 20261392


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("initial", [302, 303, 304])
@pytest.mark.parametrize("fee", [0, 1])
@pytest.mark.parametrize("lots", [0, 1])
def test_ag392_h1_bust_hold_plus_fee_capital_frontier(request, initial: int, fee: int, lots: int):
    # Admission requires 3 * 101 = 303 quote -> initial=302 rejects the order before
    # execution 301 ("recorded execution refers to a rejected order")!
    # The revised execution price in make_request() is 97/lot (so 1 lot costs 97 + fee,
    # remaining hold is 101 * (3 - lots)). Busting to lots=0 needs 303 + fee.
    if initial < 303:
        with pytest.raises(ValueError, match="recorded execution refers to a rejected order") as failure:
            simulate(spot(initial, 3, lots, fee))
        n = failure.value.quantbt_financial_partial
        assert balances(n) == (initial, 0, 0)
        assert n.order_execution.correction_count == 0
        assert n.order_execution.original_fill_count == 0
        got = {
            "admitted": bool(n.order_execution.original_fill_count),
            "error": "rejected_order" if "rejected order" in str(failure.value) else "other",
        }
        exp = {"admitted": False, "error": "rejected_order"}
    elif lots == 0 and initial < 303 + fee:
        with pytest.raises(ValueError, match="InsufficientSpendable") as err:
            simulate(spot(initial, 3, lots, fee))
        n = err.value.quantbt_financial_partial
        got = {
            "accepted": False,
            "balances": list(balances(n)),
            "correction_count": int(n.order_execution.correction_count),
        }
        exp = {
            "accepted": False,
            "balances": [0, 202, 1],
            "correction_count": 0,
        }
    else:
        n = simulate(spot(initial, 3, lots, fee)).native
        exp_hold = 101 * (3 - lots)
        exp_cost = 97 * lots + fee
        got = {
            "accepted": True,
            "balances": list(balances(n)),
            "correction_count": int(n.order_execution.correction_count),
            "fee_sum": int(sum(n.order_execution.report_fee_counts)),
        }
        exp = {
            "accepted": True,
            "balances": [initial - exp_cost - exp_hold, exp_hold, lots],
            "correction_count": 1,
            "fee_sum": int(fee),
        }
        if initial == 304 and fee == 1 and lots == 0:
            root = FinancialExecutionRequestV1(financial=spot(304, 3, 0, 1, horizon=20))
            with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports") as owner:
                _advance(owner)
                pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            cold, tag = NativeFinancialStreamSessionV2.restore(
                root, pkt, execution_source="recorded_reports",
                caller_schema=CALLER_SCHEMA, expected_sha256=sha256(pkt).hexdigest(),
            )
            with cold:
                assert tag == CALLER_BYTES
                assert balances(cold.result(finalize=True).native) == (0, 303, 0)
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    if "correction_count" in bad:
        bad["correction_count"] += 1
        assert _first_diff(bad, exp) == "correction_count"
    else:
        bad["admitted"] = True
        assert _first_diff(bad, exp) == "admitted"

    _record(
        {
            "round": "AG392",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"initial": initial, "fee": fee, "lots": lots},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("horizon", [7, 10, 12])
def test_ag392_h2_reg_cumulative_confirmation_restore(request, horizon: int):
    root = FinancialExecutionRequestV1(financial=spot(1000, 4, 2, 2, horizon=horizon, suffix=True))
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports") as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, caller = NativeFinancialStreamSessionV2.restore(
        root, packet, execution_source="recorded_reports",
        caller_schema=CALLER_SCHEMA, expected_sha256=sha256(packet).hexdigest(),
    )
    with owner:
        assert caller == CALLER_BYTES
        final = FinancialExecutionRequestV1(financial=spot(1000, 4, 2, 2, suffix=True))
        owner.append(final, expected_generation=0)
        _advance(owner)
        res = owner.result(finalize=True)
        assert balances(res.native) == (604, 0, 4)
        assert reconciliation(res.native.order_execution) == [((5, 7, 20), 0)]
    _record(
        {
            "round": "AG392",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"horizon": horizon},
        }
    )


@pytest.mark.parametrize("initial,ok", [(303, False), (304, True)])
def test_ag392_h2_reg_exact_one_unit_bust_fee_boundary(request, initial: int, ok: bool):
    if not ok:
        with pytest.raises(ValueError, match="InsufficientSpendable") as err:
            simulate(spot(initial, 3, 0, 1))
        n = err.value.quantbt_financial_partial
        assert balances(n) == (0, 202, 1)
        assert n.order_execution.correction_count == 0
    else:
        n = simulate(spot(initial, 3, 0, 1)).native
        assert balances(n) == (0, 303, 0)
        assert n.order_execution.correction_count == 1
    _record(
        {
            "round": "AG392",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"initial": initial, "ok": ok},
            "expected": "exact_303_vs_304_boundary",
        }
    )
