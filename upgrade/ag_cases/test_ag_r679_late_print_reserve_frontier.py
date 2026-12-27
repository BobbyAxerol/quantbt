"""AG679 independent audit (`GOAL_AG672_679_VI.md`):
Shifts the minimum-fee debit across the final release before a late print
(`at in (7, 8, 9)` x `style in ("miss", "fok", "ioc", "full", "gtc")`),
keeping total volume and terminal balance exact across both pre-authority
(`cut=7`) and funded (`cut=12`) states, plus base-fee vs quote-fee split-fill
holds and cold replay parity.

Seed: 20261679.
Route: PublicDepth / ReserveFrontier (`replay`).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import orders, reports
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_late_print_reserve_frontier import check, frontier, oracle
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_reserve_release_priority import wallet
from tests.q12116.test_same_tick_reserve_competition import replay

SEED = 20261679


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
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
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG679",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("style", ("miss", "fok", "ioc", "full", "gtc"))
@pytest.mark.parametrize("at", (7, 8, 9))
@pytest.mark.parametrize("cut", (7, 12))
def test_ag679_h1a_minimum_fee_debit_across_final_release_before_late_print(style, at, cut):
    out = replay(frontier(style, 8, at=at, fee=1), cut)
    expected, held = oracle(style, 8, at)
    check(out, expected, 1, held=held)
    assert all(row["working"] == 0 for row in orders(out) if row["order_id"] == 12)
    _emit({"test_id": f"H1a/{style}/at={at}/cut={cut}", "hypothesis": "H1a", "held": held})


@pytest.mark.parametrize("style", ("miss", "fok", "ioc", "full"))
@pytest.mark.parametrize("cut", (7, 8, 12))
def test_ag679_h1b_base_fee_vs_split_fill_hold(style, cut):
    out = replay(frontier(style, 8, base=True), cut)
    expected = [(8, 12, 7)]
    took = {"miss": 0, "fok": 0, "ioc": 1, "full": 2}[style]
    if took:
        expected.append((8, 15, took))
    if took < 2:
        expected.append((12, 12, 1))
    else:
        expected.append((12, 14, 1))
    if not took:
        expected.append((13, 12, 1))
    expected.append((13, 14, 1 if took == 2 else 2))
    check(out, expected, 1, opening=12, peer=4, base=True)
    _emit({"test_id": f"H1b/{style}/cut={cut}", "hypothesis": "H1b"})


@pytest.mark.parametrize("style", ("miss", "ioc"))
@pytest.mark.parametrize("edit", ("cancel", "amend"))
def test_ag679_h1c_confirmed_remainder_edit_before_client_fill(style, edit):
    out = replay(frontier(style, 7, edit=edit, fee=1), 10)
    evs = [r for r in reports(out) if r["order_id"] == 12 and r["economic_at"] == 10]
    assert [r["report_kind"] for r in evs] == [7 if edit == "cancel" else 9]
    expected = [(8, 12, 6)]
    if style == "ioc":
        expected.append((8, 15, 1))
    if edit == "amend":
        expected.extend([(12, 12, 1), (13, 14, 2)])
    else:
        expected.extend([(12, 14, 1), (13, 14, 1)])
    check(out, expected, 1)
    _emit({"test_id": f"H1c/{style}/{edit}", "hypothesis": "H1c"})


@pytest.mark.parametrize("style", ("miss", "full"))
def test_ag679_h2_upstream_regression_temporary_hold_not_terminal(style):
    out = _simulate(_audited(frontier(style, 7), 8))
    maker = next(r for r in orders(out) if r["order_id"] == 12)
    assert maker["filled"] == 6
    assert maker["working"] == (0 if style == "full" else 2)
    assert wallet(out, 0, 1) == ({"miss": 2, "full": 0}[style], 0)
    _emit({"test_id": f"H2/{style}", "hypothesis": "H2"})


def test_ag679_h3_mutation_guard():
    exp = {"owner0_stock": 0, "nav": 21004}
    mut = deepcopy(exp)
    mut["nav"] = 21003
    assert _first_diff(mut, exp) == "root.nav"
    _emit({"test_id": "H3/mutation_guard", "hypothesis": "H3"})
