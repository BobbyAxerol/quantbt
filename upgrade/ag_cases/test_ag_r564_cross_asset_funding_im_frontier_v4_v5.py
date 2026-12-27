"""AG564. cross asset funding im frontier v4 v5."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_cross_asset_funding_frontier import V4, V5, account

SEED = 20261564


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
            "round": "AG564",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [V4, V5])
@pytest.mark.parametrize("rate", [-1, 1])
@pytest.mark.parametrize("edge", [-1, 1])
def test_ag564_h1a_cross_asset_funding_im_frontier(
    request, backend: str, clock, rate: int, edge: int
):
    side = 1
    price = 100 + side * 8
    funding = F(rate * side, 32)
    required = price + 48
    opening = max(100, required - 16 + (2 * price * funding if clock is V5 else 0) + F(edge, 8))
    eligible = opening + 16 - (2 * price * funding if clock is V5 else 0) >= required
    paid = funding * (2 * price - (96 if eligible and clock is V4 else 0))

    res_f = account(backend, clock, side, opening, F(rate, 32), False)
    res_t = account(backend, clock, side, opening, F(rate, 32), True)
    for out in (res_f, res_t):
        got = {
            "fills": [[f.order_id, int(f.signed_qty), int(f.price)] for f in out.fills],
            "funding_final": float(out.funding.iloc[3]),
            "equity_final": float(out.equity.iloc[-1]),
            "btc_pos": int(out.positions.iloc[-1, list(out.symbols).index("BTC")]),
        }
        exp_fills = [["a", 2 * side, 100]] + ([["b", -side, 96]] if eligible else [])
        exp = {
            "fills": exp_fills,
            "funding_final": float(paid),
            "equity_final": float(opening + 16 - paid),
            "btc_pos": -side if eligible else 0,
        }
        assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["btc_pos"] += 1
    assert _first_diff(mut, exp) == "root.btc_pos"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"backend": backend, "clock": clock.__name__, "rate": rate, "edge": edge},
        "clock": {"clock_ver": clock.__name__},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(abs(x[1]) for x in got["fills"]),
        "branch_evidence": {"reverse_invariant": True, "mut_check": "root.btc_pos"},
    })


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("move", [-6, 9])
def test_ag564_h1b_later_mark_shift_equity_only(request, backend: str, move: int):
    out = account(backend, V4, 1, 140, 0, False, move)
    got = {"ids": [f.order_id for f in out.fills], "eq": float(out.equity.iloc[-1])}
    exp = {"ids": ["a", "b"], "eq": float(140 + 16 + 2 * move)}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["eq"] += 1.0
    assert _first_diff(mut, exp) == "root.eq"
    actual_fills = [[f.order_id, int(f.qty), float(f.price)] for f in out.fills]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"backend": backend, "move": move},
        "clock": {"capital": 140, "move": move},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.eq"},
    })


@pytest.mark.parametrize("capital", [139, 141])
def test_ag564_h2_regression_later_mark_cannot_fund_b(request, capital: int):
    out = account("rust", V4, 1, capital, 0, False, 0)
    got_ids = [f.order_id for f in out.fills]
    exp_ids = ["a"] + (["b"] if capital >= 140 else [])
    assert got_ids == exp_ids
    got_fills = [[f.order_id, int(f.qty), float(f.price)] for f in out.fills]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"capital": capital},
        "clock": {"regression": "test_a_later_mark_cannot_fund_an_open_on_a_second_symbol"},
        "got": {"ids": got_ids},
        "exp": {"ids": exp_ids},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[1] for r in got_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("clock", [V4, V5])
def test_ag564_h3_short_side_edge_admission_boundary(request, clock):
    side = -1
    price = 100 + side * 8
    funding = F(side, 32)
    req = price + 48
    op_lo = max(100, req - 16 + (2 * price * funding if clock is V5 else 0) + F(-1, 8))
    op_hi = max(100, req - 16 + (2 * price * funding if clock is V5 else 0) + F(1, 8))
    o_lo = account("rust", clock, side, op_lo, F(1, 32), False)
    o_hi = account("rust", clock, side, op_hi, F(1, 32), False)
    got_lo, got_hi = len(o_lo.fills), len(o_hi.fills)
    assert got_lo == 1 and got_hi == 2
    got_fills = [[f.order_id, int(f.qty), float(f.price)] for f in (*o_lo.fills, *o_hi.fills)]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"clock": clock.__name__},
        "clock": {"boundary": "edge_-1_vs_+1"},
        "got": {"lo_fills": got_lo, "hi_fills": got_hi},
        "exp": {"lo_fills": 1, "hi_fills": 2},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[1] for r in got_fills),
        "branch_evidence": {"boundary_verified": True},
    })
