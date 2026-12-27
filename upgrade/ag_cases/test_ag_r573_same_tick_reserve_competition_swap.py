"""AG573. same tick reserve competition swap."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.liquidity_q12109.test_public_depth import fills

from tests.q12116.test_reserve_release_priority import wallet
from tests.q12116.test_same_tick_reserve_competition import check_race, race, replay

SEED = 20261573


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
            "round": "AG573",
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


@pytest.mark.parametrize("symbols", [(0, 1), (1, 0)])
@pytest.mark.parametrize("styles", [("fok", "ioc"), ("ioc", "fok"), ("gtc", "fok"), ("fok", "gtc")])
@pytest.mark.parametrize("split", [False, True])
def test_ag573_h1a_same_tick_fok_ioc_gtc_reserve_swap(
    request, symbols, styles, split: bool
):
    out = replay(race(symbols, styles, 1, split), 8)
    check_race(out, symbols, styles, 1, split)
    fls = [[int(o), int(p), int(l)] for o, p, l in fills(out)]
    w0_base = list(wallet(out, 0, 1))
    got = {"fills": fls, "w0_base": w0_base, "nav": int(out.nav)}
    used = len({sym for sym, st in zip(symbols, styles, strict=True) if st in ("gtc", "ioc")})
    exp_fills = []
    seen_s = set()
    for j, (sym, st) in enumerate(zip(symbols, styles, strict=True)):
        if st in ("gtc", "ioc") and sym not in seen_s:
            seen_s.add(sym)
            exp_fills.append([15 + j, 99, 1])
    exp_fills.extend([12, 101, n] for n in ([1, 1] if split else [2]))
    exp = {"fills": exp_fills, "w0_base": [0, 8 - used - 2], "nav": 21002 - used - len(exp_fills)}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"symbols": list(symbols), "styles": list(styles), "split": split},
        "clock": {"print_at": 11, "cut": 8},
        "got": got,
        "exp": exp,
        "fills": fls,
        "raw_row_count": len(fls),
        "raw_total_lots": sum(r[2] for r in fls),
        "branch_evidence": {"mut_check": "root.nav"},
    })


@pytest.mark.parametrize("symbols", [(0, 1), (1, 0)])
@pytest.mark.parametrize("styles", [("fok", "ioc"), ("ioc", "fok")])
def test_ag573_h1b_cut5_vs_cut8_invariance(request, symbols, styles):
    o5 = replay(race(symbols, styles, 1, True), 5)
    o8 = replay(race(symbols, styles, 1, True), 8)
    g5 = {"nav": int(o5.nav), "fills": [[int(o), int(p), int(l)] for o, p, l in fills(o5)]}
    g8 = {"nav": int(o8.nav), "fills": [[int(o), int(p), int(l)] for o, p, l in fills(o8)]}
    assert _first_diff(g5, g8) is None
    mut = deepcopy(g5)
    mut["nav"] += 1
    assert _first_diff(mut, g8) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"symbols": list(symbols), "styles": list(styles)},
        "clock": {"cuts": [5, 8]},
        "got": g5,
        "exp": g8,
        "fills": g5["fills"],
        "raw_row_count": len(g5["fills"]),
        "raw_total_lots": sum(r[2] for r in g5["fills"]),
        "branch_evidence": {"mut_check": "root.nav"},
    })


@pytest.mark.parametrize("styles", [("gtc", "fok"), ("ioc", "gtc")])
def test_ag573_h2_regression_real_gtc_release(request, styles):
    out = replay(race((0, 1), styles, 1, True, release=True), 8)
    check_race(out, (0, 1), styles, 1, True, True)
    actual_fills = [[int(o), int(p), int(l)] for o, p, l in fills(out)]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"styles": list(styles)},
        "clock": {"regression": "real_gtc_release"},
        "got": {"nav": int(out.nav)},
        "exp": {"nav": 21002 - 1 - 3},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("symbols,stagger", [((0, 0), 0), ((1, 0), 1)])
def test_ag573_h3_same_symbol_staggered_guard(request, symbols, stagger: int):
    out = replay(race(symbols, ("ioc", "fok"), 1, True, stagger=stagger), 8)
    check_race(out, symbols, ("ioc", "fok"), 1, True)
    actual_fills = [[int(o), int(p), int(l)] for o, p, l in fills(out)]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"symbols": list(symbols), "stagger": stagger},
        "clock": {"guard": "staggered_same_symbol"},
        "got": {"nav": int(out.nav)},
        "exp": {"nav": 21002 - 1 - 3},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"guard": True},
    })
