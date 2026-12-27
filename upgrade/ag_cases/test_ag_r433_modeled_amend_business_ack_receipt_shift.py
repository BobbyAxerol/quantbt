"""AG433 independent audit: Modeled amend business ACK clocks
(`test_modeled_amend_business_ack.py`). Uses a same-time quote at `t=16`
(`microstep in (0, 4)`) competing with the amend ACK (`effective_at=16,
microstep=3`), and shifts ONLY `received_at` of the ACK (`ack_recv in (19, 22)`)
across the client's last fill receipt (`t=21` or `20`!) — comparing `isolated`
vs `pooled-cross`, `accepted` vs `rejected`! Proves:
  - Quote microstep `0` beats ACK `3` (fills at `49` under old rev `1`!).
  - Quote microstep `4` trails ACK `3` (`accepted` reprices to `52`, missing
    `49` and filling at `53`!).
  - Shifting ACK `received_at` NEVER rewrites physical fills, realized PnL,
    or terminal cash!

Hypotheses:
  - H1 [new, ENGINE] (16 cases): cross in (False, True), case in ("accepted", "rejected"),
    same_time_quote in (0, 4), ack_recv in (19, 22).
  - H2 [regression, ENGINE] (2 cases): `cross in (False, True), case="accepted"`
    baseline (`same_time_quote=None`).
  - H3 [new, GUARD] (3 cases): `response_changes` with wrong `revision_id=1`,
    `order_id=102`, or `outcome="cancel_accepted"` raises `ValueError`.

Seed: 20261433.
Route: NativeFinancialStreamSessionV2 / modeled amend business ACK.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.q12116.test_business_response_stream_frontier import _continuous
from tests.q12116.test_modeled_amend_business_ack import (
    _balances,
    _fills,
    _order_reports,
    _position_facts,
    _rows,
    amendment_request,
)

SEED = 20261433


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


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("case", ["accepted", "rejected"])
@pytest.mark.parametrize("same_time_quote", [0, 4])
@pytest.mark.parametrize("ack_recv", [19, 22])
def test_ag433_h1_same_time_quote_microstep_vs_ack_receipt_shift(
    request, cross: bool, case: str, same_time_quote: int, ack_recv: int
):
    req = amendment_request(
        24, cross, case=case,
        same_time_quote=same_time_quote,
        response_changes={"microstep": 3, "received_at": ack_recv},
    )
    _, result = _continuous(req)
    fills = _fills(result)

    # Quote 99 at t=16 (1 lot @ 49) vs ACK at t=16 microstep=3 (reprices 103 to 52 if accepted):
    # - If quote microstep=0 (<3) OR case=="rejected": quote 99 fills 1@49 at t=16 -> order 103 COMPLETE (total 3 lots)!
    # - If quote microstep=4 (>3) AND case=="accepted": order 103 reprices to 52 before quote 99 -> misses 49, fills 1@53 at t=18!
    hits_49 = (same_time_quote == 0) or (case == "rejected")
    exp_last = [103, 0, 16 if hits_49 else 18, -1, "49" if hits_49 else "53"]
    exp_fills = [
        [101, 0, 5, 4, "100"],
        [102, 1, 7, -1, "100"],
        [103, 0, 11, -1, "50"],
        [103, 0, 14, -1, "49"],
        exp_last,
    ]
    exp_real = -50 - 51 - (51 if hits_49 else 47)  # -152 vs -148
    exp_cash = 218 - 40 + exp_real - 4  # 22 vs 26

    reps = _order_reports(result, 103)
    amend_rep = [r for r in reps if r[0] == 105 and r[2] in ("Amended", "Rejected")]
    assert len(amend_rep) == 1
    # If quote 99 (microstep=0) already filled the final lot at t=16, the ACK arriving at
    # microstep=3 meets an already-terminal order -> Rejected (rev stays 1)!
    accepted_alive = (case == "accepted") and (same_time_quote == 4)
    exp_kind = "Amended" if accepted_alive else "Rejected"
    exp_rev = 2 if accepted_alive else 1

    got = {
        "fills": [list(x) for x in fills],
        "positions": [list(x) for x in _position_facts(result)],
        "cash_0_1": list(_balances(result)[(0, 1)]),
        "fees": [[int(r["currency"]), int(r["count"])] for r in _rows(result, "account.fees")],
        "amend_report": [amend_rep[0][1], amend_rep[0][2], list(amend_rep[0][3])],
    }
    exp = {
        "fills": exp_fills,
        "positions": [[0, 1, exp_real], [1, -1, 0]],
        "cash_0_1": [exp_cash, 0, 0, 0],
        "fees": [[1, 1]] * 5,
        "amend_report": [exp_rev, exp_kind, [16, 16, ack_recv]],
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][-1][4] = "53" if hits_49 else "49"
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG433",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross, "case": case, "same_time_quote": same_time_quote, "ack_recv": ack_recv},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_ag433_h2_reg_accepted_baseline(request, cross: bool):
    _, result = _continuous(amendment_request(24, cross, case="accepted"))
    assert _position_facts(result) == [(0, 1, -148), (1, -1, 0)]
    assert _balances(result)[(0, 1)] == (26, 0, 0, 0)
    _record(
        {
            "round": "AG433",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross},
        }
    )


@pytest.mark.parametrize("changes", [{"revision_id": 1}, {"order_id": 102}, {"outcome": "cancel_accepted"}])
def test_ag433_h3_invalid_response_binding_rejected(request, changes: dict):
    with pytest.raises(ValueError, match="revision_id|action/order_id"):
        amendment_request(24, False, response_changes=changes)
    _record(
        {
            "round": "AG433",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"changes": changes},
            "expected": "ValueError_binding_mismatch",
        }
    )
