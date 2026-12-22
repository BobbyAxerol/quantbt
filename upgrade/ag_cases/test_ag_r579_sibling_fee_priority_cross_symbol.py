"""AG579. sibling fee priority cross symbol."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, run

from tests.q12116.test_fee_tier_working_cash import crossing, restore
from tests.q12116.test_modeled_opportunity_eligibility import _audited
from tests.q12116.test_sibling_fee_priority import ladder, passive, prior_fill, setup, trade

SEED = 20261579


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
            "round": "AG579",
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


@pytest.mark.parametrize("cross_symbol", [False, True])
@pytest.mark.parametrize("first_size", [2, 3, 6])
@pytest.mark.parametrize("threshold", [100, 101, 102])
def test_ag579_h1a_committed_volume_tier_priority(
    request, cross_symbol: bool, first_size: int, threshold: int
):
    budget = 202
    eligible = 101 >= threshold
    lots = min(first_size - 1, 2 if eligible else 1)
    cost = 100 * lots + (1 if eligible else 3)
    held = 101 if budget - cost >= 101 else 0
    full = prior_fill(cross_symbol, budget, threshold, first_size, False, 15)
    out = (
        restore(_audited(prior_fill(cross_symbol, budget, threshold, first_size, False, 4), 4), _audited(full, 15))
        if (first_size == 3 and threshold == 101)
        else run(full)
    )
    got = {
        "fills": [list(x) for x in fills(out)],
        "fees": [int(x) for x in out.native.order_execution.report_fee_counts.tolist()],
        "volume": [int(x) for x in out.native.order_execution.fee_volume_counts.tolist()],
        "cash": [int(x) for x in balances(out)[0, 0][:2]],
        "nav": int(out.nav),
    }
    exp = {
        "fills": [[11, 101, 1], [10, 100, lots]],
        "fees": [3, cost - 100 * lots],
        "volume": [101 + 100 * lots],
        "cash": [1000 - 104 - cost - held, held],
        "nav": 996 - (cost - 100 * lots),
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["volume"][0] += 1
    assert _first_diff(mut, exp) == "root.volume[0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"cross_symbol": cross_symbol, "first_size": first_size, "threshold": threshold},
        "clock": {"budget": budget},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(x[2] for x in got["fills"]),
        "branch_evidence": {"mut_check": "root.volume[0]"},
    })


@pytest.mark.parametrize("cross_symbol", [False, True])
@pytest.mark.parametrize("threshold", [100, 102])
def test_ag579_h1b_duplicate_snapshot_invariance(request, cross_symbol: bool, threshold: int):
    r0 = prior_fill(cross_symbol, 202, threshold, 3, False, 15)
    r1 = prior_fill(cross_symbol, 202, threshold, 3, True, 15)
    assert len(r0.order_bundle.liquidity_bundle.events) != len(r1.order_bundle.liquidity_bundle.events)
    o0, o1 = run(r0), run(r1)
    g0 = {"fills": [list(x) for x in fills(o0)], "fees": [int(x) for x in o0.native.order_execution.report_fee_counts.tolist()], "nav": int(o0.nav)}
    g1 = {"fills": [list(x) for x in fills(o1)], "fees": [int(x) for x in o1.native.order_execution.report_fee_counts.tolist()], "nav": int(o1.nav)}
    assert _first_diff(g0, g1) is None
    mut = deepcopy(g0)
    mut["nav"] += 1
    assert _first_diff(mut, g1) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cross_symbol": cross_symbol, "threshold": threshold},
        "clock": {"pulse": [False, True]},
        "got": g0,
        "exp": g1,
        "fills": g0["fills"],
        "raw_row_count": len(g0["fills"]),
        "raw_total_lots": sum(x[2] for x in g0["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("cross_symbol", [False, True])
def test_ag579_h2_regression_failed_fok_keeps_maker(request, cross_symbol: bool):
    out = run(prior_fill(cross_symbol, 202, 100, 4, False, 15, True))
    got_fills = [list(x) for x in fills(out)]
    got_cash = int(balances(out)[0, 0][0])
    assert got_fills == [[10, 100, 1]]
    assert got_cash == 897
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cross_symbol": cross_symbol},
        "clock": {"regression": "failed_sibling_fok"},
        "got": {"fills": got_fills, "cash_avail": got_cash},
        "exp": {"fills": [[10, 100, 1]], "cash_avail": 897},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[2] for r in got_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("failed", [True, False])
def test_ag579_h3_growth_moves_maker_behind_peer(request, failed: bool):
    raw = crossing("depth", 3, 1, threshold=100, delay=4)
    events = [book_event(1, 1, levels=ladder()), trade(2, 7, 2)]
    cmds = [
        passive(2, 201),
        place(12, 3, lots=1, price=100, post_only=True),
        place(11, 4, lots=3 if failed else 1, price=101, tif="fok"),
    ]
    out = run(setup(raw, events, cmds, 15))
    got_fills = [list(x) for x in fills(out)]
    got_winner = int(got_fills[-1][0])
    exp_winner = 10 if failed else 12
    assert got_fills == ([] if failed else [[11, 101, 1]]) + [[exp_winner, 100, 1]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"failed": failed},
        "clock": {"guard": "queue_loss_on_tier_growth"},
        "got": {"winner": got_winner},
        "exp": {"winner": exp_winner},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[2] for r in got_fills),
        "branch_evidence": {"guard": "queue_loss_on_tier_growth"},
    })
