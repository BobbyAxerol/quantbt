"""AG433. Move the amend ACK relative to the final receipt at 19 or 21.
Keep the economic fill at 16 or 18 according to quote microstep and revision."""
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

    # Record EVERY report observable between t=19 and t=22 (inclusive), with order_id and revision!
    oe = result.native.order_execution
    kind_map = dict(dict(oe.enum_schema)["report_kind"])
    window_reports = sorted(
        [
            {
                "report_id": int(ids[0]),
                "order_id": int(ids[1]),
                "command_id": int(ids[3]),
                "revision_id": int(ids[4]),
                "kind": kind_map[codes[0]],
                "economic_at": int(times[0]),
                "available_at": int(times[1]),
                "received_at": int(times[2]),
                "fill_delta_lots": int(fill),
            }
            for ids, codes, times, fill in zip(
                oe.report_ids.reshape(-1, 6),
                oe.report_codes.reshape(-1, 2),
                oe.report_times.reshape(-1, 3),
                oe.report_fill_delta_lots,
                strict=True,
            )
            if 19 <= int(times[2]) <= 22
        ],
        key=lambda r: (r["received_at"], r["report_id"]),
    )
    # INDEPENDENT expected tuple list for every report in 19 <= received_at <= 22 (feedback_latency_ns=3):
    # - Fill report for final lot of order 103:
    #     hits_49=True  -> econ=16, recv=19, rev=1, kind="Filled", fill=1
    #     hits_49=False -> econ=18, recv=21, rev=2, kind="Filled", fill=1
    # - Amend ACK report for command 105:
    #     econ=16, recv=ack_recv, rev=exp_rev, kind=exp_kind, fill=0
    got_window_tuples = sorted(
        (r["order_id"], r["revision_id"], r["kind"], r["economic_at"], r["received_at"], r["fill_delta_lots"])
        for r in window_reports
    )
    exp_window_tuples = sorted([
        (103, 1 if hits_49 else 2, "Filled", 16 if hits_49 else 18, 19 if hits_49 else 21, 1),
        (103, exp_rev, exp_kind, 16, ack_recv, 0),
    ])
    # Convert to lists for JSON serialization & _first_diff comparison:
    got_wt = [list(t) for t in got_window_tuples]
    exp_wt = [list(t) for t in exp_window_tuples]

    got = {
        "fills": [list(x) for x in fills],
        "positions": [list(x) for x in _position_facts(result)],
        "cash_0_1": list(_balances(result)[(0, 1)]),
        "fees": [[int(r["currency"]), int(r["count"])] for r in _rows(result, "account.fees")],
        "amend_report": [amend_rep[0][1], amend_rep[0][2], list(amend_rep[0][3])],
        "window_19_22_tuples": got_wt,
    }
    exp = {
        "fills": exp_fills,
        "positions": [[0, 1, exp_real], [1, -1, 0]],
        "cash_0_1": [exp_cash, 0, 0, 0],
        "fees": [[1, 1]] * 5,
        "amend_report": [exp_rev, exp_kind, [16, 16, ack_recv]],
        "window_19_22_tuples": exp_wt,
    }
    assert _first_diff(got, exp) is None

    bad_wt = deepcopy(got)
    bad_wt["window_19_22_tuples"][0][4] += 1
    assert _first_diff(bad_wt, exp) == "window_19_22_tuples"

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
            "window_19_22_reports": window_reports,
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
