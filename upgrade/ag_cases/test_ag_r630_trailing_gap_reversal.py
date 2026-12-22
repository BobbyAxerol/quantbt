"""AG630 independent audit: Trailing ratchet gap reversal after TP1 — close-set
trail ignores prior wick, cannot loosen stop on later close, and executes
residual inventory at `min(jump, 12)` across rust/reference/numba (single &
multi-TP) on both OHLC and OLHC!

Source fixture: `test_trailing_gap_reversal.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (24 cases): `side in (-1, 1)` x `(runtime, multi)` in
    `(("rust", True), ("rust", False), ("reference", False), ("numba", False))`
    x `jump in (11, 12, 13)` on `OHLC` checking exact fills, exit bar 3,
    position path, `Fraction` fees, and terminal equity.
  - H1b [new, ENGINE] (6 cases): `side in (-1, 1)` x `jump in (11, 12, 13)`
    on `OLHC` (`runtime="rust", multi=True`).
  - H2 [regression, ENGINE] (2 cases): Exact `Fraction` fee/equity conservation
    at `jump=12` (`side in (-1, 1)`).
  - H3 [new, GUARD] (2 cases): Prior wick (`98`) ignored before close-set ratchet
    (`side in (-1, 1)`) + `_first_diff` negative mutation check.

Seed: 20261630.
Route: test_resolution_chronology.signal (rust/reference/numba, single/multi-TP).
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path

import numpy as np
import pytest

from tests.q12116.test_resolution_chronology import COSTS, reduced, signal, tape

SEED = 20261630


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
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG630",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_ratchet(side: int, runtime: str, multi: bool, jump: int, path: str):
    prices = tape(((100, 98, 121, 117), (117, 119, 114, 115), (100 + jump, 121, 109, 119)), side)
    frame = reduced(prices, 60)
    out = signal(
        frame, side, path, runtime,
        stop=8, target=np.nan, trail=np.array([np.nan, 5, 9, np.nan]),
        quantity=4, costs=dict(COSTS, fee_rate=1 / 256), multi=multi,
    )
    exit_px = 100 + side * min(jump, 12)
    exp_fills = [[100.0, 4.0]] + ([[float(100 + side * 20), 1.0]] if multi else []) + [[float(exit_px), float(4 - int(multi))]]
    fees = sum(Fraction(int(px)) * Fraction(int(q)) for px, q in exp_fills) / 256
    exp_eq = float(Fraction(1000) + 20 * int(multi) + (4 - int(multi)) * min(jump, 12) - fees)
    return out, frame, exp_fills, float(fees), exp_eq


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("runtime,multi", [("rust", True), ("reference", False), ("rust", False), ("numba", False)])
@pytest.mark.parametrize("jump", (11, 12, 13))
def test_ag630_h1a_ratchet_gap_ohlc(request, side: int, runtime: str, multi: bool, jump: int):
    out, frame, exp_fills, exp_fees, exp_eq = _run_ratchet(side, runtime, multi, jump, "OHLC")
    got = {
        "fills": [[float(f.price), float(f.qty)] for f in out.fills],
        "exit_at_3": out.fills[-1].timestamp == frame.index[3],
        "reason": str(out.metadata["fills_report"]["reason"].tolist()[-1]),
        "positions": [float(x) for x in out.positions.iloc[:, 0].tolist()],
        "fees": float(out.fees.sum()),
        "eq": float(out.equity.iloc[-1]),
    }
    exp = {
        "fills": exp_fills,
        "exit_at_3": True,
        "reason": "stop_loss",
        "positions": [0.0, float((4 - int(multi)) * side), float((4 - int(multi)) * side), 0.0],
        "fees": exp_fees,
        "eq": exp_eq,
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "runtime": runtime, "multi": multi, "jump": jump},
        "clock": {"path": "OHLC"},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "branch_evidence": {"exit_price": exp_fills[-1][0]},
    })


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("jump", (11, 12, 13))
def test_ag630_h1b_ratchet_gap_olhc_rust_multi(request, side: int, jump: int):
    out, frame, exp_fills, exp_fees, exp_eq = _run_ratchet(side, "rust", True, jump, "OLHC")
    got = {"fills": [[float(f.price), float(f.qty)] for f in out.fills], "fees": float(out.fees.sum()), "eq": float(out.equity.iloc[-1])}
    exp = {"fills": exp_fills, "fees": exp_fees, "eq": exp_eq}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "jump": jump},
        "clock": {"path": "OLHC", "runtime": "rust", "multi": True},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "branch_evidence": {"exit_bar": 3},
    })


@pytest.mark.parametrize("side", (-1, 1))
def test_ag630_h2_regression_exact_touch_conservation(request, side: int):
    out, _, exp_fills, exp_fees, exp_eq = _run_ratchet(side, "rust", True, 12, "OHLC")
    got = {"fees": float(out.fees.sum()), "eq": float(out.equity.iloc[-1])}
    exp = {"fees": exp_fees, "eq": exp_eq}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"side": side, "jump": 12},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "fills": exp_fills,
        "branch_evidence": {"exact_touch": True},
    })


@pytest.mark.parametrize("side", (-1, 1))
def test_ag630_h3_prior_wick_ignored_and_mutation_guard(request, side: int):
    out, _, exp_fills, _, _ = _run_ratchet(side, "rust", False, 13, "OHLC")
    sample = {"exit_px": float(out.fills[-1].price)}
    assert sample["exit_px"] == float(100 + side * 12)
    mut = deepcopy(sample)
    mut["exit_px"] = float(100 + side * 13)
    assert _first_diff(mut, sample) == "root.exit_px"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"side": side},
        "clock": {"guard": "ratchet_no_loosen"},
        "got": sample,
        "exp": {"exit_px": float(100 + side * 12)},
        "fills": exp_fills,
        "branch_evidence": {"mut_check": "root.exit_px"},
    })
