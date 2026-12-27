"""AG580. spot fee debt frontier rebate."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place

from tests.q12116.test_spot_fee_debt_frontier import competing, maker, replay, wallet

SEED = 20261580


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
            "round": "AG580",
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
@pytest.mark.parametrize("liability", [None, "accrue_interest", "accrue_payable"])
@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_ag580_h1a_rebate_debt_frontier(request, route: str, liability: str | None, delta: int):
    step = 500
    n = step + delta
    raw = maker(n * step, n + 3, [(5, n + 2), (7, 4)], liability=liability, step=step, tier=0, route=route)
    out = replay(raw, 6)
    again = delta >= 0
    exp_sales = [(12, 101, n)] + ([(12, 101, 1)] if again else [])
    exp_fees = [-n] + ([0] if again else [])
    wallet(out, n * step, exp_sales, exp_fees, liability=liability, step=step, volume=True)
    got_times = [int(r["economic_at"]) for r in reports(out) if r["report_kind"] == 3]
    exp_times = [5] + ([7] if again else [])
    got = {
        "fills": [list(x) for x in fills(out)],
        "fees": [int(x) for x in out.native.order_execution.report_fee_counts.tolist()],
        "times": got_times,
        "nav": int(out.nav),
    }
    owned_end = n * step - n * step + n - (step if again else 0)
    gross = 101 * (n + int(again)) * step
    exp = {
        "fills": [list(x) for x in exp_sales],
        "fees": exp_fees,
        "times": exp_times,
        "nav": 20000 + gross + 100 * owned_end,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"route": route, "liability": liability, "delta": delta},
        "clock": {"cut": 6, "step": step},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(x[2] for x in got["fills"]),
        "branch_evidence": {"again": again, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("liability", ["accrue_interest", "accrue_payable"])
def test_ag580_h1b_second_print_volume_keeps_first_grant_invariant(request, route: str, liability: str):
    step = 500
    n = step
    r4 = maker(n * step, n + 3, [(5, n + 2), (7, 4)], liability=liability, step=step, tier=0, route=route)
    r6 = maker(n * step, n + 3, [(5, n + 2), (7, 6)], liability=liability, step=step, tier=0, route=route)
    assert r4.order_bundle != r6.order_bundle
    o4, o6 = replay(r4, 6), replay(r6, 6)
    g4 = {"first_fill": list(fills(o4)[0]), "first_fee": int(o4.native.order_execution.report_fee_counts.tolist()[0])}
    g6 = {"first_fill": list(fills(o6)[0]), "first_fee": int(o6.native.order_execution.report_fee_counts.tolist()[0])}
    assert _first_diff(g4, g6) is None
    mut = deepcopy(g4)
    mut["first_fee"] += 1
    assert _first_diff(mut, g6) == "root.first_fee"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"route": route, "liability": liability},
        "clock": {"second_print": [4, 6]},
        "got": g4,
        "exp": g6,
        "fills": [g4["first_fill"]],
        "raw_row_count": 1,
        "raw_total_lots": g4["first_fill"][2],
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.first_fee"},
    })


@pytest.mark.parametrize("route", ["depth", "quote"])
def test_ag580_h2_regression_net_zero_inventory_replenishes(request, route: str):
    out = replay(maker(2, 4, [(5, 2), (7, 5)], route=route, step=1), 5)
    wallet(out, 2, [(12, 101, 2), (12, 101, 2)], [-2, -2], step=1)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"route": route},
        "clock": {"regression": "net_zero_inventory"},
        "got": {"fills": [list(x) for x in fills(out)]},
        "exp": {"fills": [[12, 101, 2], [12, 101, 2]]},
        "fills": [list(x) for x in fills(out)],
        "raw_row_count": 2,
        "raw_total_lots": 4,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("amount", [100, 101])
def test_ag580_h3_other_market_turnover_reprices_seller_guard(request, amount: int):
    raw = competing(
        maker(amount, 2, [(8, 4)], tier=1),
        101,
        place(15, 5, lots=1, price=101, tif="fok"),
        ((-1, 101, 2),),
        different_base=True,
    )
    out = replay(raw, 5)
    got_fills = [list(x) for x in fills(out)]
    got_funded = any(r[0] == 12 for r in got_fills)
    exp_funded = amount >= 101
    if not exp_funded:
        assert balances(out)[0, 1][1] == 0
        assert [(r["reason"], r["economic_at"]) for r in reports(out) if r["order_id"] == 12 and r["reason"]] == [("NO_TRADABLE_REMAINDER", 5)]
    else:
        assert got_fills == [[15, 101, 1], [12, 101, 1]]
    assert got_funded == exp_funded
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"amount": amount},
        "clock": {"guard": "NO_TRADABLE_REMAINDER"},
        "got": {"funded": got_funded, "fill_count": len(got_fills)},
        "exp": {"funded": exp_funded, "fill_count": 2 if exp_funded else 1},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(x[2] for x in got_fills),
        "branch_evidence": {"guard": "NO_TRADABLE_REMAINDER" if not exp_funded else "funded_control"},
    })
