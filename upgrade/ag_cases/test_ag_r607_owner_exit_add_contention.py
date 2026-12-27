"""AG607. owner exit add contention."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.portfolio_conditional import PortfolioTargetV1

from tests.q12116.test_opposing_owned_execution import reconcile
from tests.q12116.test_owned_amend_trigger_boundary import base
from tests.q12116.test_r3_b_chronology import FLAT, _market, _run
from tests.q12116.test_target_flat_bridge import POLICY

SEED = 20261607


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
            "round": "AG607",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "usd",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_cont(backend: str, version: int, side: int, gap: int, depth: int, qa: int = 5, qb: int = 2):
    price = 100 + gap * side
    frame = _market(FLAT, FLAT, (price,) * 4, (price,) * 4, FLAT)
    a = replace(base(frame, side), qty=qa, owned_protection=POLICY)
    b = replace(a, order_id="b", strategy_id="beta", qty=qb, owned_protection=replace(POLICY, take_profit_pct=0.25, stop_loss_pct=0.25))
    add = replace(b, timestamp=frame.index[2], order_id="add", group_id="more")
    return _run(frame, [a, b, add], version, backend, fee=1 / 256, capacity=(0, qa + qb, depth, qa + qb, qa + qb)), price


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("gap", [-12, 12])
@pytest.mark.parametrize("qa,qb", [(5, 2), (2, 5)])
def test_ag607_h1a_standing_protection_vs_add(request, version: int, side: int, gap: int, qa: int, qb: int):
    depth = 4
    out, price = _run_cont("rust", version, side, gap, depth, qa=qa, qb=qb)
    first = min(qa, depth)
    extra = min(qb, depth - first)
    exp_t = [("alpha", qa * side, 100), ("beta", qb * side, 100)]
    for leave, buy in ((first, extra), (qa - first, qb - extra)):
        if leave:
            exp_t.append(("alpha", -leave * side, price))
        if buy:
            exp_t.append(("beta", buy * side, price))
    reconcile(out, exp_t, {"alpha": (0, qa * gap, 0), "beta": (2 * qb * side, -qb * gap, 0)})
    actual_fills = [[str(f.metadata["strategy_id"]), int(f.signed_qty), float(f.price)] for f in out.fills]
    # Cost basis of beta after all adds = total buy notional / (2 * qb).
    beta_entries = [(abs(q), p) for s, q, p in exp_t if s == "beta"]
    exp_beta_basis = sum(q * p for q, p in beta_entries) / sum(q for q, _ in beta_entries)
    got_beta_entries = [(abs(r[1]), r[2]) for r in actual_fills if r[0] == "beta"]
    got_beta_basis = sum(q * p for q, p in got_beta_entries) / sum(q for q, _ in got_beta_entries)
    got = {
        "fills": actual_fills,
        "bar2_pos": int(out.positions.iloc[2, 0]),
        "beta_cost_basis": round(got_beta_basis, 10),
    }
    exp = {
        "fills": [[s, int(q), float(p)] for s, q, p in exp_t],
        "bar2_pos": side * (qa + qb - first + extra),
        "beta_cost_basis": round(exp_beta_basis, 10),
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["bar2_pos"] += 1
    assert _first_diff(mut, exp) == "root.bar2_pos"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"version": version, "side": side, "gap": gap, "qa": qa, "qb": qb},
        "clock": {"depth": depth, "total_qty": qa + qb},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"mut_check": "root.bar2_pos", "swapped_total": qa + qb},
    })


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [-1, 1])
def test_ag607_h1b_excess_depth_invariance(request, version: int, side: int):
    o7, _ = _run_cont("rust", version, side, 12, 7)
    o9, _ = _run_cont("rust", version, side, 12, 9)
    g7 = {"fills": [[str(f.metadata["strategy_id"]), int(f.signed_qty), float(f.price)] for f in o7.fills], "eq": round(float(o7.equity.iloc[-1]), 10)}
    g9 = {"fills": [[str(f.metadata["strategy_id"]), int(f.signed_qty), float(f.price)] for f in o9.fills], "eq": round(float(o9.equity.iloc[-1]), 10)}
    assert _first_diff(g7, g9) is None
    mut = deepcopy(g7)
    mut["eq"] += 1.0
    assert _first_diff(mut, g9) == "root.eq"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"version": version, "side": side},
        "clock": {"depths": [7, 9]},
        "got": g7,
        "exp": g9,
        "fills": g7["fills"],
        "raw_row_count": len(g7["fills"]),
        "raw_total_lots": sum(abs(r[1]) for r in g7["fills"]),
        "branch_evidence": {"mut_check": "root.eq"},
    })


@pytest.mark.parametrize("units", [0, -2])
def test_ag607_h2_regression_opposing_target(request, units: int):
    px = 104
    frame = _market(FLAT, FLAT, (px,) * 4, (px,) * 4, (px,) * 4)
    a = replace(base(frame, 1), owned_protection=POLICY)
    b = replace(a, order_id="b", strategy_id="beta", qty=3)
    target = replace(b, timestamp=frame.index[2], order_id="target", group_id="next", portfolio_target=PortfolioTargetV1(units))
    out = _run(frame, [a, b, target], 4, "rust", fee=1 / 256, capacity=(0, 8, 5, 10, 10))
    actual_fills = [[str(f.metadata["strategy_id"]), int(f.signed_qty), float(f.price)] for f in out.fills]
    delta = units - (8 if units < 0 else 3)
    first = min(abs(delta), 5) * (1 if delta > 0 else -1)
    exp_t = [["alpha", 5, 100.0], ["beta", 3, 100.0]] + [["beta", n, float(px)] for n in (first, delta - first) if n]
    assert actual_fills == exp_t
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"units": units},
        "clock": {"regression": "opposing_target"},
        "got": {"fills": actual_fills},
        "exp": {"fills": exp_t},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("depth", [0, 1])
def test_ag607_h3_alpha_exit_priority_guard(request, depth: int):
    out, _ = _run_cont("rust", 5, 1, -12, depth)
    # Bar 2 depth=0 defers alpha exit to bar 3 (still strictly before beta add!).
    # Bar 2 depth=1 executes 1 lot of alpha exit on bar 2, then remaining 4 lots on bar 3 before beta add.
    actual_fills = [[str(f.metadata["strategy_id"]), int(f.signed_qty)] for f in out.fills]
    assert actual_fills[2][0] == "alpha"
    assert actual_fills[-1] == ["beta", 2]
    exp_seq = (
        [["alpha", 5], ["beta", 2], ["alpha", -5], ["beta", 2]]
        if depth == 0
        else [["alpha", 5], ["beta", 2], ["alpha", -1], ["alpha", -4], ["beta", 2]]
    )
    assert actual_fills == exp_seq
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"depth": depth},
        "clock": {"guard": "alpha_exit_first"},
        "got": {"fills": actual_fills},
        "exp": {"fills": exp_seq},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"guard": f"depth:{depth}", "alpha_before_beta": True},
    })
