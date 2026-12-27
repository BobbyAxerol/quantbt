"""AG574. late print reserve frontier shift."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills

from tests.q12116.test_late_print_reserve_frontier import check, frontier, oracle
from tests.q12116.test_same_tick_reserve_competition import replay

SEED = 20261574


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
            "round": "AG574",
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


@pytest.mark.parametrize("style", ["fok", "ioc", "gtc"])
@pytest.mark.parametrize("size", [6, 8, 10])
@pytest.mark.parametrize("at", [7, 9])
def test_ag574_h1a_late_print_arrival_shift_around_hold(
    request, style: str, size: int, at: int
):
    out = replay(frontier(style, size, at=at, fee=1), 8)
    expected, held = oracle(style, size, at)
    check(out, expected, 1, held=held)
    assert all(row["working"] == 0 for row in orders(out) if row["order_id"] == 12)
    actual_fills = [[int(o), int(px), int(n)] for o, px, n in fills(out)]
    actual_held = int(balances(out).get((0, 1), (0, 0))[1])
    cash_exp = 20000 + sum(n * (99 if oid == 15 else 101) - 1 for _, oid, n in expected)
    exp_nav = cash_exp + 100 * (10 - sum(n for _, _, n in expected))
    got = {"fills": actual_fills, "held": actual_held, "nav": int(out.nav)}
    exp = {"fills": [[int(o), 99 if o == 15 else 101, int(n)] for _, o, n in expected], "held": int(held), "nav": int(exp_nav)}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["held"] += 1
    assert _first_diff(mut, exp) == "root.held"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"style": style, "size": size, "at": at},
        "clock": {"print_at": at, "econ_clock": 7},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.held"},
    })


@pytest.mark.parametrize("style", ["fok", "ioc"])
@pytest.mark.parametrize("cut", [7, 10])
def test_ag574_h1b_economic_clock_shift_invariance(request, style: str, cut: int):
    r6 = frontier(style, 8, at=8, clock=6, fee=1)
    r7 = frontier(style, 8, at=8, clock=7, fee=1)
    assert r6.order_bundle.liquidity_bundle.events[2].economic_at != r7.order_bundle.liquidity_bundle.events[2].economic_at
    o6, o7 = replay(r6, cut), replay(r7, cut)
    g6, g7 = {"nav": int(o6.nav)}, {"nav": int(o7.nav)}
    assert _first_diff(g6, g7) is None
    mut = deepcopy(g6)
    mut["nav"] += 1
    assert _first_diff(mut, g7) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"style": style, "cut": cut},
        "clock": {"econ_clock": [6, 7]},
        "got": g6,
        "exp": g7,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.nav"},
    })


@pytest.mark.parametrize("edit", ["cancel", "amend"])
def test_ag574_h2_regression_edit_before_client_fill(request, edit: str):
    out = replay(frontier("fok", 7, edit=edit, fee=1), 10)
    rows = [r for r in reports(out) if r["order_id"] == 12 and r["economic_at"] == 10]
    assert [r["report_kind"] for r in rows] == [7 if edit == "cancel" else 9]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"edit": edit},
        "clock": {"regression": edit},
        "got": {"kind": int(rows[0]["report_kind"])},
        "exp": {"kind": 7 if edit == "cancel" else 9},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("style", ["fok", "ioc"])
def test_ag574_h3_split_prints_guard(request, style: str):
    out = replay(frontier(style, 7, fee=1, split=True), 8)
    expected, _ = oracle(style, 8, 8)
    check(out, expected, 1)
    actual_fills = [[int(o), int(px), int(n)] for o, px, n in fills(out)]
    cash_exp = 20000 + sum(n * (99 if oid == 15 else 101) - 1 for _, oid, n in expected)
    exp_nav = cash_exp + 100 * (10 - sum(n for _, _, n in expected))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"style": style},
        "clock": {"guard": "split_prints_no_pending_capacity"},
        "got": {"nav": int(out.nav), "fills": actual_fills},
        "exp": {"nav": int(exp_nav), "fills": [[int(o), 99 if o == 15 else 101, int(n)] for _, o, n in expected]},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"guard": True},
    })
