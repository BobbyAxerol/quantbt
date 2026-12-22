"""AG594. hedge pool close rights."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports

from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_close_rights import exercise, pair
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261594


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
            "round": "AG594",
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


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("depth", [2, 4, 6])
@pytest.mark.parametrize("bill", [-4, 0, 2])
def test_ag594_h1a_disjoint_close_rights(request, side: str, depth: int, bill: int):
    held = 1
    free = 2 if side == "long" else 1
    taken = min(depth, held)
    expected = [(481, 24, taken, 1)]
    if depth > held:
        expected.append((401, 24, 1, 1))
    available = depth - taken - int(depth > held)
    nav = 100 * (10 + bill + taken - 1)
    mm = 60 * (22 - taken - int(depth > held))
    if available and free and nav < mm:
        expected.append((302, 24, min(free, available), 1))
    out = exercise(23, expected, side=side, held=held, bill=bill, depth=depth, reverse=depth % 2 == 0)
    actual_fills = [[int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"])] for r in reports(out) if r["order_id"] >= 301 and r["fill_delta_lots"]]
    exp_fills = [[o, t, n] for o, t, n, _ in expected]
    got = {"fills": actual_fills, "bal_count": len(_rows(out, "account.terminal_balances"))}
    exp = {"fills": exp_fills, "bal_count": 2}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["bal_count"] += 1
    assert _first_diff(mut, exp) == "root.bal_count"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "depth": depth, "bill": bill},
        "clock": {"cut": 23},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.bal_count"},
    })


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("depth", [4, 6])
def test_ag594_h1b_order_reverse_invariance(request, side: str, depth: int):
    rf = pair(side=side, held=1, bill=0, depth=depth, reverse=False, horizon=40)
    rt = pair(side=side, held=1, bill=0, depth=depth, reverse=True, horizon=40)
    assert rf.financial.order_bundle.scheduled_commands != rt.financial.order_bundle.scheduled_commands
    of, ot = run_hedge(rf), run_hedge(rt)
    gf = {"fills": [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in reports(of) if r["order_id"] >= 301 and r["fill_delta_lots"]], "nav": round(float(_pool(of)["nav"]), 6)}
    gt = {"fills": [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in reports(ot) if r["order_id"] >= 301 and r["fill_delta_lots"]], "nav": round(float(_pool(ot)["nav"]), 6)}
    assert _first_diff(gf, gt) is None
    mut = deepcopy(gf)
    mut["nav"] += 1.0
    assert _first_diff(mut, gt) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "depth": depth},
        "clock": {"reverse": [False, True]},
        "got": gf,
        "exp": gt,
        "fills": gf["fills"],
        "raw_row_count": len(gf["fills"]),
        "raw_total_lots": sum(r[1] for r in gf["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("cut", [22, 24])
def test_ag594_h2_regression_exhausted_owner_other_check(request, cut: int):
    expected = [(481, 24, 2, 1), (401, 24, 1, 1), (301, 24, 2, 1)]
    out = exercise(cut, expected, side="short", held=2, depth=6, bill=-4, retry_other=True)
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in reports(out) if r["order_id"] >= 301 and r["fill_delta_lots"]]
    assert not any(r["order_id"] == 302 for r in reports(out))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cut": cut},
        "clock": {"regression": "exhausted_owner_other_check"},
        "got": {"fills": actual_fills, "ord302_absent": not any(r["order_id"] == 302 for r in reports(out))},
        "exp": {"fills": [[481, 2], [401, 1], [301, 2]], "ord302_absent": True},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("transfer", [-12, 27])
def test_ag594_h3_unfunded_forced_packet_guard(request, transfer: int):
    expected = [(481, 24, 1, 1), (401, 24, 1, 1)]
    if transfer >= 27:
        expected.append((302, 24, 2, 1))
    out = exercise(24, expected, depth=4, transfer=transfer)
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in reports(out) if r["order_id"] >= 301 and r["fill_delta_lots"]]
    has_insuff = any(r["order_id"] == 302 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY" for r in reports(out))
    assert has_insuff == (transfer < 27)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"transfer": transfer},
        "clock": {"guard": "INSUFFICIENT_NATIVE_CURRENCY"},
        "got": {"insuff_302": has_insuff},
        "exp": {"insuff_302": transfer < 27},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"guard": "INSUFFICIENT_NATIVE_CURRENCY" if transfer < 27 else "funded_control"},
    })
