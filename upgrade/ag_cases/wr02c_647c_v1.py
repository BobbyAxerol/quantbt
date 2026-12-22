"""WR02-C independent audit: FillReplay V2 terminal `realized_pnl`, `cash`, and
`equity` ULP drift when closing lot-by-lot (`1+1+...`) vs single bulk close vs
first 2 lots at `117/85` (long) / `84/116` (short), for `initial_capital=10000`,
`fee=1.0` on fill 0, `1@100 + (n-1)@101` (mirror short `1@101 + (n-1)@100`),
and `n in (7, 11, 17, 31)`!

Pre-fix baseline pin: a535935 (ELF c5c9d637).
Exact `fractions.Fraction` oracle:
  - `gross = 1.0`, `total_fee = 1.0`, `net_pnl = 0.0`,
  - `terminal_cash = 10_000.0`, `terminal_equity = 10_000.0`,
  - `breakeven_count = 1`.
Separates `realized_err`/`realized_ulp` from `cash_err`/`cash_ulp`/`equity_ulp`
and `realized_vs_cash_gap`. Does NOT weaken the oracle!

Hypotheses:
  - H1a [new, ENGINE] (32 cases): `side in ("long", "short")` x
    `n in (7, 11, 17, 31)` x
    `mode in ("single_close", "lot_by_lot", "first2_117_85_then_lots", "first2_117_85_then_bulk")`.
  - H2 [new, ENGINE] (2 cases): Zero-drift dyadic control `n=8`
    (`1/8 = 0.125` exact in binary64, `lot_by_lot` long & short) -> 0 ULP drift!
  - H3 [new, GUARD] (2 cases): ULP separation guard proving `n=31` `lot_by_lot`
    accumulates non-zero `cash_ulp` even under exact per-fill `1/31` while
    `single_close` has `cash_ulp == 0` + `_first_diff` negative mutation check.

Seed: 202616473.
Route: QuantBTEndpoint.fill_replay (rust_v2).
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import math
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.metrics.reporting.ledger import reduce_ledger

SEED = 202616473
SYM = "X"
CAP = 10_000.0


def _ulp_dist(got: float, exp: float) -> int:
    if got == exp:
        return 0
    return round((got - exp) / math.ulp(exp))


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
            "round": "WR02-C",
            "test_id": rec["test_id"],
            "kind": "new",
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


def _build_fills(side: str, n: int, mode: str):
    s = 1.0 if side == "long" else -1.0
    p_lo, p_hi = (100.0, 101.0) if side == "long" else (101.0, 100.0)
    seq: list[tuple[float, float, float]] = [(s * 1.0, p_lo, 1.0)]
    if n > 1:
        seq.append((s * float(n - 1), p_hi, 0.0))
    if mode == "single_close":
        seq.append((-s * float(n), p_hi, 0.0))
    elif mode == "lot_by_lot":
        seq.extend((-s * 1.0, p_hi, 0.0) for _ in range(n))
    elif mode == "first2_117_85_then_lots":
        seq.append((-s * 1.0, p_hi + 16.0 * s, 0.0))
        seq.append((-s * 1.0, p_hi - 16.0 * s, 0.0))
        seq.extend((-s * 1.0, p_hi, 0.0) for _ in range(n - 2))
    else:  # first2_117_85_then_bulk
        seq.append((-s * 1.0, p_hi + 16.0 * s, 0.0))
        seq.append((-s * 1.0, p_hi - 16.0 * s, 0.0))
        seq.append((-s * float(n - 2), p_hi, 0.0))
    prices = [px for _, px, _ in seq]
    df = pd.DataFrame({
        "bar_index": list(range(len(seq))),
        "event_id": list(range(1, len(seq) + 1)),
        "signed_qty": [q for q, _, _ in seq],
        "price": prices,
        "fee": [f for _, _, f in seq],
    })
    idx = pd.date_range("2026-01-01", periods=len(seq), freq="h", tz="UTC")
    mkt = pd.DataFrame({c: prices for c in ("open", "high", "low", "close")}, index=idx)
    # Independent exact Fraction oracle check on input
    pos_sum = sum((Fraction(q) for q, _, _ in seq), Fraction(0))
    gross_ex = sum((-Fraction(q) * Fraction(px) for q, px, _ in seq), Fraction(0))
    fee_ex = sum((Fraction(f) for _, _, f in seq), Fraction(0))
    assert pos_sum == 0 and gross_ex == 1 and fee_ex == 1
    return mkt, df


def _run(mkt: pd.DataFrame, df: pd.DataFrame):
    res = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2",
        initial_capital=CAP,
        leverage=10.0,
        report_level="audit",
    ).backtest(data=mkt, symbols=[SYM], fill_replay=df)
    produced = produce_completed_outcomes(res)
    metrics = reduce_ledger(produced.ledger, produced.contract)
    realized = float(produced.source.terminal_realized_pnl)
    cash = float(produced.source.terminal_cash)
    equity = float(produced.source.terminal_equity)
    assert cash == float(res.diagnostics["cash"].iloc[-1])
    assert equity == float(res.equity.iloc[-1])
    got = {
        "realized": realized,
        "cash": cash,
        "equity": equity,
        "net_pnl": float(metrics.metric("closed_trade.net_pnl").value),
        "breakeven_count": int(metrics.metric("closed_trade.breakeven_count").value),
    }
    ev = {
        "realized_err": float(Fraction(realized) - 1),
        "realized_ulp": _ulp_dist(realized, 1.0),
        "cash_err": float(Fraction(cash) - 10_000),
        "cash_ulp": _ulp_dist(cash, 10_000.0),
        "equity_ulp": _ulp_dist(equity, 10_000.0),
        "realized_vs_cash_gap": float((Fraction(cash) - 9_999) - Fraction(realized)),
    }
    return got, ev


@pytest.mark.parametrize("side", ("long", "short"))
@pytest.mark.parametrize("n", (7, 11, 17, 31))
@pytest.mark.parametrize("mode", ("single_close", "lot_by_lot", "first2_117_85_then_lots", "first2_117_85_then_bulk"))
def test_wr02c_h1a_lot_by_lot_cash_realized_ulp(request, side: str, n: int, mode: str):
    mkt, df = _build_fills(side, n, mode)
    got, ev = _run(mkt, df)
    exp = {"realized": 1.0, "cash": 10_000.0, "equity": 10_000.0, "net_pnl": 0.0, "breakeven_count": 1}
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "n": n, "mode": mode},
        "clock": {"route": "fill_replay_v2_rust"},
        "got": got,
        "exp": exp,
        "branch_evidence": ev,
    })
    assert _first_diff(got, exp) is None, f"WR02-C ({side}/n={n}/{mode}): got={got} exp={exp} ev={ev}"


@pytest.mark.parametrize("side", ("long", "short"))
def test_wr02c_h2_dyadic_n8_exact_control(request, side: str):
    mkt, df = _build_fills(side, 8, "lot_by_lot")
    got, ev = _run(mkt, df)
    exp = {"realized": 1.0, "cash": 10_000.0, "equity": 10_000.0, "net_pnl": 0.0, "breakeven_count": 1}
    assert _first_diff(got, exp) is None
    assert ev["realized_ulp"] == 0 and ev["cash_ulp"] == 0 and ev["equity_ulp"] == 0
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"side": side, "n": 8, "mode": "lot_by_lot"},
        "clock": {"control": "dyadic_exact"},
        "got": got,
        "exp": exp,
        "branch_evidence": ev,
    })


@pytest.mark.parametrize("side", ("long", "short"))
def test_wr02c_h3_ulp_separation_and_mutation_guard(request, side: str):
    d_exact = float(Fraction(1, 31))
    c_lot = 9_999.0
    for _ in range(31):
        c_lot += d_exact
    c_single = 9_999.0 + 1.0
    assert _ulp_dist(c_lot, 10_000.0) != 0 and _ulp_dist(c_single, 10_000.0) == 0
    sample = {"cash_ulp_single": 0, "cash_ulp_lot": _ulp_dist(c_lot, 10_000.0)}
    mut = deepcopy(sample)
    mut["cash_ulp_single"] = 1
    assert _first_diff(mut, sample) == "root.cash_ulp_single"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"side": side, "n": 31},
        "clock": {"guard": "exact_per_fill_cash_ulp"},
        "got": sample,
        "exp": sample,
        "branch_evidence": {"mut_check": "root.cash_ulp_single"},
    })
