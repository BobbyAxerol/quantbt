"""AG577. shared spot quote wallets debt shift."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import fills

from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_spot_liability_frontier import replay, view
from tests.q12116.test_shared_spot_quote_wallets import assert_book, wallet

SEED = 20261577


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
            "round": "AG577",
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


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("edit,left", [("keep", 4), ("cancel", 0), ("shrink", 1)])
@pytest.mark.parametrize("debit_at", [6, 7, 8])
def test_ag577_h1a_debt_shift_across_edit_clock(request, route: str, edit: str, left: int, debit_at: int):
    raw = wallet(route, edit, kind="accrue_payable", charge=1, debit_at=debit_at, edit_at=7)
    snap7 = _simulate(view(raw, 7))
    payable_at_7 = int(balances(snap7)[0, 1][6])
    exp_payable_7 = 1 if debit_at <= 7 else 0

    out = replay(raw, 6)
    first = [[12, 101, left]] if left else []
    second = [[13, 103, 5 - left]]
    exp_fills = [[12, 101, 2], *second, *first]
    assert_book(out, [tuple(x) for x in exp_fills], 2, 1, 1, kind="accrue_payable")
    got = {
        "payable_at_7": payable_at_7,
        "fills": [list(x) for x in fills(out)],
        "base_avail_res": list(balances(out)[0, 1][:2]),
        "nav": int(out.nav),
    }
    # exact quote0 fee: 1 per fill on symbol 0 (2 fills if left else 1)
    q0_fee = 2 if left else 1
    cash0 = 20000 + 101 * (2 + left) - q0_fee
    cash2 = 1000 + 103 * (5 - left) - 2
    exp_nav = cash0 + cash2 + 100 * ((8 + 2 - 7) - 2 - 1)
    exp = {
        "payable_at_7": exp_payable_7,
        "fills": exp_fills,
        "base_avail_res": [3, 0],
        "nav": exp_nav,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["payable_at_7"] += 1
    assert _first_diff(mut, exp) == "root.payable_at_7"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"route": route, "edit": edit, "debit_at": debit_at},
        "clock": {"edit_at": 7, "debit_at": debit_at, "cut": 6},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(x[2] for x in got["fills"]),
        "branch_evidence": {"mut_check": "root.payable_at_7"},
    })


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("edit", ["keep", "shrink"])
def test_ag577_h1b_terminal_invariance_under_debit_clock_shift(request, route: str, edit: str):
    r6 = wallet(route, edit, kind="accrue_payable", charge=1, debit_at=6, edit_at=7)
    r8 = wallet(route, edit, kind="accrue_payable", charge=1, debit_at=8, edit_at=7)
    assert r6.operations != r8.operations
    o6, o8 = replay(r6, 6), replay(r8, 6)
    g6 = {"fills": [list(x) for x in fills(o6)], "fees": [int(x) for x in o6.native.order_execution.report_fee_counts.tolist()], "nav": int(o6.nav)}
    g8 = {"fills": [list(x) for x in fills(o8)], "fees": [int(x) for x in o8.native.order_execution.report_fee_counts.tolist()], "nav": int(o8.nav)}
    assert _first_diff(g6, g8) is None
    mut = deepcopy(g6)
    mut["nav"] += 1
    assert _first_diff(mut, g8) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"route": route, "edit": edit},
        "clock": {"debit_at": [6, 8]},
        "got": g6,
        "exp": g8,
        "fills": g6["fills"],
        "raw_row_count": len(g6["fills"]),
        "raw_total_lots": sum(x[2] for x in g6["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("route", ["depth", "quote"])
def test_ag577_h2_regression_sibling_lot_grid_dust(request, route: str):
    raw = wallet(route, senior=4, step=3, loan=2, charge=1, reverse=False)
    out = replay(raw, 7)
    exp = [(12, 101, 2), (13, 103, 1), (12, 101, 2)]
    assert_book(out, exp, 2, 1, 1, step=3)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"route": route, "step": 3},
        "clock": {"regression": "sibling_lot_grid_dust"},
        "got": {"fills": [list(x) for x in fills(out)], "base_avail": int(balances(out)[0, 1][0])},
        "exp": {"fills": [list(x) for x in exp], "base_avail": 3},
        "fills": [list(x) for x in fills(out)],
        "raw_row_count": 3,
        "raw_total_lots": 5,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("route", ["depth", "quote"])
def test_ag577_h3_odd_dust_stays_idle(request, route: str):
    raw = wallet(route, senior=4, step=2, loan=2, charge=1, reverse=False)
    out = replay(raw, 7)
    # 8 base - 1 debt = 7 spendable; A takes 2+2=4, leaving 3 -> B takes 3//2=1 lot (2 base), 1 odd unit idle!
    exp = [(12, 101, 2), (13, 103, 1), (12, 101, 2)]
    assert_book(out, exp, 2, 1, 1, step=2)
    base_avail = int(balances(out)[0, 1][0])
    assert base_avail == 4  # 2 loan + 1 debt + 1 odd dust!
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"route": route, "step": 2},
        "clock": {"guard": "odd_dust_idle"},
        "got": {"base_avail": base_avail, "odd_dust": 1},
        "exp": {"base_avail": 4, "odd_dust": 1},
        "fills": [list(x) for x in fills(out)],
        "raw_row_count": 3,
        "raw_total_lots": 5,
        "branch_evidence": {"guard": "odd_dust_idle"},
    })
