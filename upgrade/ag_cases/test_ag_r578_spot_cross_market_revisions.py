"""AG578. spot cross market revisions."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_spot_cross_market_revision_rights import orders, pair, simulate, wallet

SEED = 20261578


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG578",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("flip", [False, True])
@pytest.mark.parametrize("net", [5, 6])
@pytest.mark.parametrize("interest", [0, 1])
def test_ag578_h1a_two_shrinks_order_and_interest_boundary(
    request, mode: str, flip: bool, net: int, interest: int
):
    edits = [(13, 11, 3), (13, 12, 2)]
    if flip:
        edits.reverse()
    loan = 2
    out = simulate(pair(net + interest, loan=loan, interest=interest, edits=edits, mode=mode))
    accepted = int(net == 6)
    held = 7 - 2 * accepted
    got = {
        "orders": [[int(s["working"]), int(s["revision_id"])] for s in orders(out)[1:]],
        "wallet": [list(x) for x in wallet(out.native)],
    }
    exp = {
        "orders": [[4 - accepted, 1 + accepted], [3 - accepted, 1 + accepted]],
        "wallet": [
            [0, 2000 - 98 * (net + interest), 0],
            [1, net + interest + loan - held, held],
            [2, 50, 0],
        ],
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["wallet"][1][2] += 1
    assert _first_diff(mut, exp) == "root.wallet[1][2]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"mode": mode, "flip": flip, "net": net, "interest": interest},
        "clock": {"edit_at": 13},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.wallet[1][2]"},
    })


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("flip", [False, True])
def test_ag578_h1b_loan_variation_keeps_revision_decision_invariant(request, mode: str, flip: bool):
    edits = [(13, 11, 3), (13, 12, 2)]
    if flip:
        edits.reverse()
    r0 = pair(7, loan=0, interest=1, edits=edits, mode=mode)
    r5 = pair(7, loan=5, interest=1, edits=edits, mode=mode)
    assert r0.operations != r5.operations
    o0, o5 = simulate(r0), simulate(r5)
    g0 = {"orders": [[int(s["working"]), int(s["revision_id"])] for s in orders(o0)[1:]], "held": int(wallet(o0.native)[1][2])}
    g5 = {"orders": [[int(s["working"]), int(s["revision_id"])] for s in orders(o5)[1:]], "held": int(wallet(o5.native)[1][2])}
    assert _first_diff(g0, g5) is None
    mut = deepcopy(g0)
    mut["held"] += 1
    assert _first_diff(mut, g5) == "root.held"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"mode": mode, "flip": flip},
        "clock": {"loans": [0, 5]},
        "got": g0,
        "exp": g5,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.held"},
    })


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_ag578_h2_regression_rebate_first_finances_second(request, mode: str):
    sales = [(15, 11, 1, -1, 1), (15, 12, 3, 1, 1)]
    out = simulate(pair(8, loan=2, second=7, second_at=15, mode=mode, sales=sales))
    got_wal = wallet(out.native)
    assert got_wal == [(0, 1425, 0), (1, 2, 3), (2, 410, 0)]
    assert int(out.nav) == 2135
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"mode": mode},
        "clock": {"regression": "credit_first_rebate"},
        "got": {"nav": int(out.nav), "held": int(got_wal[1][2])},
        "exp": {"nav": 2135, "held": 3},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_ag578_h3_reversed_rebate_rejected_guard(request, mode: str):
    sales = [(15, 12, 3, 1, 1), (15, 11, 1, -1, 1)]
    raw = pair(8, loan=2, second=7, second_at=15, mode=mode, sales=sales)
    with pytest.raises(ValueError, match="exceeds owned base") as err:
        simulate(raw)
    n = err.value.quantbt_financial_partial
    assert wallet(n) == [(0, 1321, 0), (1, 2, 7), (2, 50, 0)]
    orig_cnt = int(n.order_execution.original_fill_count)
    assert orig_cnt == 1
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"mode": mode},
        "clock": {"guard": "exceeds owned base"},
        "got": {"error_type": type(err.value).__name__, "original_fills": orig_cnt},
        "exp": {"error_type": "ValueError", "original_fills": 1},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": "exceeds owned base"},
    })
