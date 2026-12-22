"""AG592. hedge pool shared print."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports

from tests.q12116.test_hedge_pool_maker_transition import balances
from tests.q12116.test_hedge_pool_shared_print import run_hedge, shared, verify

SEED = 20261592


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
            "round": "AG592",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "cents",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("edit", ["cancel", "shrink", "increase", "reprice"])
@pytest.mark.parametrize("effect", [24, 25])
def test_ag592_h1a_edit_cannot_reassign_print(request, first: int, edit: str, effect: int):
    other = 882 - first
    sizes = (2, 2) if edit == "increase" else (3, 3)
    if edit == "increase":
        grants = [(other, 2), (first, 2)] if effect < 25 else [(other, 2)]
    elif edit == "shrink":
        grants = [(first, 1), (other, 3)]
    else:
        grants = [(other, 3)]
    rows = verify(24, [(oid, 25, n) for oid, n in grants], first=first, sizes=sizes, edit=edit, effect=effect)
    actual_fills = [[int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"])] for r in rows if r["order_id"] >= 300 and r["fill_delta_lots"]]
    exp_fills = [[first, 22, 1], *[[oid, 25, n] for oid, n in grants]]
    got = {"fills": actual_fills}
    exp = {"fills": exp_fills}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["fills"][0][2] += 1
    assert _first_diff(mut, exp) == "root.fills[0][2]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"first": first, "edit": edit, "effect": effect},
        "clock": {"print": 25, "effect": effect},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.fills[0][2]"},
    })


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("tied", [False, True])
def test_ag592_h1b_command_reverse_invariance(request, first: int, tied: bool):
    rf = shared(first=first, tied=tied, prints=((25, 5),), reverse=False)
    rt = shared(first=first, tied=tied, prints=((25, 5),), reverse=True)
    assert rf.financial.order_bundle.scheduled_commands != rt.financial.order_bundle.scheduled_commands
    of, ot = run_hedge(rf), run_hedge(rt)
    gf = {"fills": [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in reports(of) if r["order_id"] >= 300 and r["fill_delta_lots"]], "bal": {str(k): list(v) for k, v in balances(of).items()}}
    gt = {"fills": [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in reports(ot) if r["order_id"] >= 300 and r["fill_delta_lots"]], "bal": {str(k): list(v) for k, v in balances(ot).items()}}
    assert _first_diff(gf, gt) is None
    mut = deepcopy(gf)
    mut["bal"]["0"][0] += 1
    assert _first_diff(mut, gt) == "root.bal.0[0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"first": first, "tied": tied},
        "clock": {"reverse": [False, True]},
        "got": gf,
        "exp": gt,
        "fills": gf["fills"],
        "raw_row_count": len(gf["fills"]),
        "raw_total_lots": sum(r[1] for r in gf["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.bal.0[0]"},
    })


@pytest.mark.parametrize("first", [401, 481])
def test_ag592_h2_regression_rejected_maker_no_burn(request, first: int):
    rows = verify(25, [(882 - first, 25, 2)], first=first, sizes=(2, 2), maker=125, prints=((25, 3),))
    reason = "pending SELL risk repricing requires deficit-free baselines"
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in rows if r["order_id"] >= 300 and r["fill_delta_lots"]]
    has_r = any(r["order_id"] == first and r["economic_at"] == 25 and r["reason"] == reason for r in rows)
    assert has_r
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"first": first},
        "clock": {"regression": "rejected_maker_no_burn"},
        "got": {"has_reason": has_r, "fills": actual_fills},
        "exp": {"has_reason": True, "fills": [[first, 1], [882 - first, 2]]},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("first", [401, 481])
def test_ag592_h3_wallet_holds_before_print_guard(request, first: int):
    out = run_hedge(shared(first=first, horizon=23))
    owner = 0 if first == 401 else 7
    bal_got = dict(sorted((str(k), list(v)) for k, v in balances(out).items()))
    bal_exp = dict(sorted([(str(owner), [450, 7850]), (str(7 - owner), [300, 12000])]))
    assert _first_diff(bal_got, bal_exp) is None
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in reports(out) if r["order_id"] >= 300 and r["fill_delta_lots"]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"first": first},
        "clock": {"guard": "wallet_holds_cut23"},
        "got": bal_got,
        "exp": bal_exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"guard": "wallet_holds_cut23"},
    })
