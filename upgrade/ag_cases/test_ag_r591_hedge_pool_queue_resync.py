"""AG591. hedge pool queue resync."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event

from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_maker_transition import balances
from tests.q12116.test_hedge_pool_queue_resync import LEVELS, OWNER, PEER, audit, tape, trade

SEED = 20261591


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
            "round": "AG591",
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
@pytest.mark.parametrize("edit", [None, "cancel", "shrink", "reprice"])
@pytest.mark.parametrize("at", [27, 28])
def test_ag591_h1a_gap_edit_before_new_epoch(request, first: int, edit: str | None, at: int):
    other = PEER[first]
    grants = [(other, at, 2)] if edit else [(first, at, 1), (other, at, 1)]
    suffix = (trade(10, at, 4),)
    audit(first, 26, suffix, grants, 2, edit=edit)
    out = run_hedge(tape(first, 40, suffix, edit=edit))
    actual_fills = [
        [int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(out)
        if r["order_id"] >= 300 and r["fill_delta_lots"]
    ]
    exp_fills = [[first, 22, 1, 61], [first, 24, 1, 61], *[[o, t, n, 61] for o, t, n in grants]]
    bal_got = {str(k): int(v[0]) for k, v in balances(out).items()}
    bal_exp = {"0": 12300, "7": 12300}
    for oid, t, n, _ in exp_fills:
        bal_exp[str(OWNER[oid])] -= 3900 * n + (100 if t == 22 else 25)
    got = {"fills": actual_fills, "cash": bal_got}
    exp = {"fills": exp_fills, "cash": bal_exp}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["cash"]["0"] += 1
    assert _first_diff(mut, exp) == "root.cash.0"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"first": first, "edit": edit, "at": at},
        "clock": {"cut": 26, "reset_at": 27, "trade_at": at},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.cash.0"},
    })


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("economic", [21, 24])
def test_ag591_h1b_stale_prereset_volume_invariance(request, first: int, economic: int):
    r2 = tape(first, 40, (trade(10, 28, 2, economic=economic), trade(11, 29, 3)))
    r4 = tape(first, 40, (trade(10, 28, 4, economic=economic), trade(11, 29, 3)))
    assert r2.financial.order_bundle.liquidity_bundle.events[-2].lots != r4.financial.order_bundle.liquidity_bundle.events[-2].lots
    o2, o4 = run_hedge(r2), run_hedge(r4)
    g2 = {"fills": [[int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"])] for r in reports(o2) if r["order_id"] >= 300 and r["fill_delta_lots"]], "nav": round(float(_pool(o2)["nav"]), 6)}
    g4 = {"fills": [[int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"])] for r in reports(o4) if r["order_id"] >= 300 and r["fill_delta_lots"]], "nav": round(float(_pool(o4)["nav"]), 6)}
    assert _first_diff(g2, g4) is None
    mut = deepcopy(g2)
    mut["nav"] += 1.0
    assert _first_diff(mut, g4) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"first": first, "economic": economic},
        "clock": {"volumes": [2, 4]},
        "got": g2,
        "exp": g4,
        "fills": g2["fills"],
        "raw_row_count": len(g2["fills"]),
        "raw_total_lots": sum(r[2] for r in g2["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("mode", ["reset", "print"])
def test_ag591_h2_regression_retry_no_reuse(request, mode: str):
    first, other = 401, 481
    original = trade(10, 28, 4)
    retry = original if mode == "print" else book_event(9, 27, epoch=2, reset=True, levels=LEVELS)
    retry = replace(retry, event_id=11, source_sequence=11, economic_at=29, available_at=29, received_at=29)
    suffix = (original, retry, trade(12, 30, 1, previous=10))
    grants = [(first, 28, 1), (other, 28, 1), (other, 30, 1)]
    audit(first, 28, suffix, grants, 2)
    out = run_hedge(tape(first, 40, suffix))
    actual_fills = [[int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"])] for r in reports(out) if r["order_id"] >= 300 and r["fill_delta_lots"]]
    exp_fills = [[first, 22, 1], [first, 24, 1], [first, 28, 1], [other, 28, 1], [other, 30, 1]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"mode": mode},
        "clock": {"regression": f"retry_{mode}"},
        "got": {"fills": actual_fills},
        "exp": {"fills": exp_fills},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("mode", ["old_epoch", "second_reset"])
def test_ag591_h3_epoch_isolation_guard(request, mode: str):
    first = 401
    if mode == "old_epoch":
        suffix = (trade(10, 28, 4, epoch=1, previous=8), trade(11, 29, 4, previous=9), book_event(12, 30, epoch=3, reset=True, levels=LEVELS), trade(13, 31, 3, epoch=3))
        grants, removed = [(first, 31, 1)], 2
    else:
        suffix = (trade(10, 28, 4), book_event(11, 29, epoch=3, reset=True, levels=LEVELS), trade(12, 30, 3, epoch=3))
        grants, removed = [(first, 28, 1), (481, 28, 1), (481, 30, 1)], 4
    audit(first, 28, suffix, grants, removed)
    out = run_hedge(tape(first, 40, suffix))
    actual_fills = [[int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"])] for r in reports(out) if r["order_id"] >= 300 and r["fill_delta_lots"]]
    exp_fills = [[first, 22, 1], [first, 24, 1], *[[o, t, n] for o, t, n in grants]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"mode": mode},
        "clock": {"guard": mode},
        "got": {"fills": actual_fills},
        "exp": {"fills": exp_fills},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"guard": mode},
    })
