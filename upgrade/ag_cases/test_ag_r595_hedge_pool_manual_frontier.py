"""AG595. hedge pool manual frontier."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import reports

from tests.q12116.test_hedge_pool_manual_frontier import (
    assert_book,
    check_restore,
    contest,
    expected_auction,
    run_hedge,
    with_committed_marks,
    _command,
    _order_state,
)

SEED = 20261595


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
            "round": "AG595",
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


@pytest.mark.parametrize("first", [0, 7])
@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("depth", [1, 3])
@pytest.mark.parametrize("improvement", [1, 4])
def test_ag595_h1a_manual_reduction_restores_pool(
    request, first: int, side: str, depth: int, improvement: int
):
    manual = 401 if first == 0 else 481
    args = dict(first=first, side=side, manual=manual, depth=depth, improvement=improvement)
    full = contest(**args)
    out = run_hedge(full)
    expected = expected_auction(first, side, manual, depth, improvement, 1)
    assert_book(out, expected)
    state = _order_state(out, manual)[:3]
    check_restore(out, full, contest(**args, horizon=24))
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in reports(out) if r["order_id"] >= 301 and r["fill_delta_lots"]]
    got = {"fills": actual_fills, "manual_state": [int(state[0]), int(state[1]), str(state[2])]}
    exp = {"fills": [[o, n, px] for o, _, _, _, n, px in expected], "manual_state": [1, 0, "Terminal"]}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["manual_state"][0] += 1
    assert _first_diff(mut, exp) == "root.manual_state[0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"first": first, "side": side, "depth": depth, "improvement": improvement},
        "clock": {"cut": 24},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.manual_state[0]"},
    })


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("improvement", [1, 4])
def test_ag595_h1b_excess_depth_invariance(request, side: str, improvement: int):
    r3 = contest(first=0, side=side, manual=401, depth=3, improvement=improvement)
    r4 = contest(first=0, side=side, manual=401, depth=4, improvement=improvement)
    assert r3.financial.order_bundle.opportunities[-1].lots != r4.financial.order_bundle.opportunities[-1].lots
    o3, o4 = run_hedge(r3), run_hedge(r4)
    g3 = {"fills": [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in reports(o3) if r["order_id"] >= 301 and r["fill_delta_lots"]]}
    g4 = {"fills": [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in reports(o4) if r["order_id"] >= 301 and r["fill_delta_lots"]]}
    assert _first_diff(g3, g4) is None
    mut = deepcopy(g3)
    mut["fills"][0][1] += 1
    assert _first_diff(mut, g4) == "root.fills[0][1]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "improvement": improvement},
        "clock": {"depths": [3, 4]},
        "got": g3,
        "exp": g4,
        "fills": g3["fills"],
        "raw_row_count": len(g3["fills"]),
        "raw_total_lots": sum(r[1] for r in g3["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.fills[0][1]"},
    })


@pytest.mark.parametrize("side", ["long", "short"])
def test_ag595_h2_regression_partial_amend_total(request, side: str):
    args = dict(side=side, lots=2, depth=3, touch=True, edit="amend")
    full = contest(**args)
    out = run_hedge(full)
    sign = -1 if side == "long" else 1
    px = 60 - sign
    expected = [(401, 23, 7, sign, 1, px), (301, 24, 0, sign, 2, px)]
    assert_book(out, expected)
    state = _order_state(out, 401)[:3]
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in reports(out) if r["order_id"] >= 301 and r["fill_delta_lots"]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"side": side},
        "clock": {"regression": "partial_amend_total"},
        "got": {"filled_401": int(state[0]), "fills": actual_fills},
        "exp": {"filled_401": 1, "fills": [[401, 1], [301, 2]]},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("case", ["zero_improvement_fee_deficit", "voluntary_ioc_long"])
def test_ag595_h3_deficit_fee_guards(request, case: str):
    if case == "zero_improvement_fee_deficit":
        out = run_hedge(contest(improvement=0, depth=3))
        reason = "order risk worsens pooled maintenance deficit"
        exp_cnt = 0
    else:
        req = contest(side="long", improvement=1, depth=3)
        body = req.financial
        ioc = _command(301, 22, 0, -1, 2, 61, reduce_only=True, tif="ioc")
        book = body.order_bundle
        events = tuple(e for e in body.carry_bundle.events if e.event_id not in (1301, 1302))
        out = run_hedge(with_committed_marks(req, order_bundle=replace(book, scheduled_commands=(*book.scheduled_commands, ioc)), carry_bundle=CarryBundle(events)))
        reason = "pending SELL risk repricing requires deficit-free baselines"
        exp_cnt = 1
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in reports(out) if r["order_id"] >= 301 and r["fill_delta_lots"]]
    has_r = reason in out.native.order_execution.report_reasons
    assert has_r and len(actual_fills) == exp_cnt
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"case": case},
        "clock": {"guard": reason},
        "got": {"reason_present": has_r, "fill_count": len(actual_fills)},
        "exp": {"reason_present": True, "fill_count": exp_cnt},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"guard": reason},
    })
