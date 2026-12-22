"""AG644 independent audit: Cross-margin residual — recoverable wick tests the
exact same carried-fee balance as the equivalent opening gap across python/rust,
V4/V5 clocks, OHLC/OLHC paths, symbol-order reversal, and sub-ULP fee offsets!

Source fixture: `test_cross_margin_residual.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (16 cases): `backend in ("python", "rust")` x
    `clock in (V4, V5)` x `path in ("OHLC", "OLHC")` x `offset in (-1, 1)`
    checking gap==wick parity with exact `Fraction` fee carry!
  - H2 [regression, ENGINE] (2 cases): `reverse in (False, True)` symbol order
    invariance at `offset=0` (`rust`, `V4`, `OHLC`).
  - H3 [new, GUARD] (2 cases): Gap-vs-wick parity guard across `offset in (-1, 1)`
    + `_first_diff` negative mutation check.

Seed: 20261644.
Route: QuantBTEndpoint.event_driven_chronological (V4/V5, python/rust, orders).
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from tests.q12116.test_chronological_input_funding_replacement import IDX, OPENINGS, frame, place
from tests.q12116.test_endpoint_target_equivalence import V4, V5

SEED = 20261644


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
            "round": "AG644",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_pair(backend: str, clock, path: str, reverse: bool, offset: int, gap: bool):
    capital = F(80) + F(192, 1024)
    rate = F(1, 1024) + offset * F(1, 2**56)
    net = capital - 192 * rate
    survives = float(net - 64) > 16
    prices = frame([128.0] * 5)
    prices.loc[IDX[2], "low"] = 64.0
    if gap:
        prices.loc[IDX[2], "open"] = 64.0
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(OPENINGS, path), backend=backend, input_mode="orders", profile="audit",
        initial_capital=float(capital), leverage=4.0, maintenance_ratio=1 / 8,
        fee_rate=float(rate), qty_step=1.0, slippage_bps=0.0, use_funding=False,
    ).simulate(
        data={"A": prices, "B": frame([64.0] * 5)},
        symbols=list("BA" if reverse else "AB"),
        order_commands=[place(1, s, symbol=s) for s in "AB"],
    )
    got = {
        "fees": [float(f.fee) for f in res.fills],
        "eq1": float(res.equity.iloc[1]),
        "liquidated": bool(res.liquidated),
        "eq_end": float(res.equity.iloc[-1]),
    }
    exp = {
        "fees": [float(128 * rate), float(64 * rate)],
        "eq1": float(net),
        "liquidated": not survives,
        "eq_end": float(net) if survives else 0.0,
    }
    return got, exp


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("clock", (V4, V5))
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("offset", (-1, 1))
def test_ag644_h1a_gap_wick_fee_carry_parity(request, backend: str, clock, path: str, offset: int):
    for gap in (True, False):
        got, exp = _run_pair(backend, clock, path, False, offset, gap)
        assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"backend": backend, "clock": clock.__name__, "path": path, "offset": offset},
        "clock": {"gap_and_wick": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"gap_eq_wick": True},
    })


@pytest.mark.parametrize("reverse", (False, True))
def test_ag644_h2_regression_symbol_order_offset_zero(request, reverse: bool):
    got, exp = _run_pair("rust", V4, "OHLC", reverse, 0, False)
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"reverse": reverse},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"order_invariant": True},
    })


@pytest.mark.parametrize("offset", (-1, 1))
def test_ag644_h3_gap_wick_guard_and_mutation(request, offset: int):
    g_gap, exp = _run_pair("rust", V4, "OHLC", False, offset, True)
    g_wick, _ = _run_pair("rust", V4, "OHLC", False, offset, False)
    assert _first_diff(g_gap, g_wick) is None
    mut = deepcopy(g_gap)
    mut["liquidated"] = not mut["liquidated"]
    assert _first_diff(mut, exp) == "root.liquidated"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"offset": offset},
        "clock": {"guard": "gap_eq_wick"},
        "got": {"liquidated": g_gap["liquidated"]},
        "exp": {"liquidated": exp["liquidated"]},
        "branch_evidence": {"mut_check": "root.liquidated"},
    })
