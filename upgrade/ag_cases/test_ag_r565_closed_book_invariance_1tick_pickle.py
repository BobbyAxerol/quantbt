"""AG565. closed book invariance 1tick pickle."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path
import pickle

import pytest

from quantbt import AccountConfig, LiquidationCloseoutV2
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.executed_outcomes import produce_completed_outcomes

from tests.q12116.test_chronological_decimal_matching import RUNTIMES
from tests.q12116.test_long_ledger_decimal import event, market

SEED = 20261565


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
            "round": "AG565",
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


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("tick", [-1, 0, 1])
@pytest.mark.parametrize("level", [100, 2**34])
def test_ag565_h1a_closed_book_1tick_precision_and_pickle(
    request, runtime, side: int, tick: int, level: int
):
    delta = tick / 16
    prices = [level, level, level + 1, level + 2 + delta, level]
    outcome = event(
        runtime, market(5, prices), [side, 2 * side, -side, -2 * side],
        initial_capital=2**38, leverage=4.0, qty_step=1.0, maintenance_ratio=0.01,
        use_funding=False, fee_rate=0.0, slippage_bps=0.0,
    )
    (row,) = produce_completed_outcomes(outcome).ledger.records
    (row_pkl,) = produce_completed_outcomes(pickle.loads(pickle.dumps(outcome))).ledger.records
    exp_pnl = float(F(side * tick, 16))
    got = {
        "net_pnl": float(row.net_pnl),
        "gross_pnl": float(row.gross_pnl),
        "pkl_net": float(row_pkl.net_pnl),
        "eq_delta": float(outcome.equity.iloc[-1] - 2**38),
    }
    exp = {"net_pnl": exp_pnl, "gross_pnl": exp_pnl, "pkl_net": exp_pnl, "eq_delta": exp_pnl}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["net_pnl"] += 1.0
    assert _first_diff(mut, exp) == "root.net_pnl"

    actual_fills = [[int(f.signed_qty), float(f.price)] for f in outcome.fills]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"runtime": str(runtime), "side": side, "tick": tick, "level": level},
        "clock": {"closed_bar": 3, "post_flat_bar": 4},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[0]) for r in actual_fills),
        "branch_evidence": {"pickle_invariant": True, "mut_check": "root.net_pnl"},
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("final_px", [100, 125])
def test_ag565_h1b_post_flat_price_invariance(request, side: int, final_px: int):
    # Bar 1: +side@100, bar 2: +2*side@101, bar 3: -side@102, bar 4: -2*side@100 (flat!), bar 5: post-flat final_px!
    prices = [100, 100, 101, 102, 100, final_px]
    outcome = event(
        RUNTIMES[0], market(6, prices), [side, 2 * side, -side, -2 * side, 0],
        initial_capital=2**38, leverage=4.0, qty_step=1.0, maintenance_ratio=0.01,
        use_funding=False, fee_rate=0.0, slippage_bps=0.0,
    )
    (row,) = produce_completed_outcomes(outcome).ledger.records
    got = {"net_pnl": float(row.net_pnl), "eq_delta": float(outcome.equity.iloc[-1] - 2**38)}
    exp = {"net_pnl": 0.0, "eq_delta": 0.0}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["eq_delta"] += 1.0
    assert _first_diff(mut, exp) == "root.eq_delta"
    actual_fills = [[int(f.signed_qty), float(f.price)] for f in outcome.fills]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "final_px": final_px},
        "clock": {"final_px": final_px},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[0]) for r in actual_fills),
        "branch_evidence": {"post_flat_invariant": True, "mut_check": "root.eq_delta"},
    })


@pytest.mark.parametrize("side", [-1, 1])
def test_ag565_h2_regression_two_forced_fills(request, side: int):
    prices = [100, 100, 100 + side, 100 - 30 * side, 100 - 31 * side]
    capacity = CandleFillCapacityV1(tuple((float(q),) for q in (0, 1, 2, 1, 2)))
    account = AccountConfig(100.0, leverage=8.0, maintenance_ratio=1 / 16, liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=1 / 256))
    out = event(RUNTIMES[0], market(5, prices), [side, 2 * side, 0, 0], capacity=capacity, account=account, fee_rate=1 / 512, slippage_bps=0.0, use_funding=False, qty_step=1.0)
    assert out.liquidated and len(out.fills) == 4
    (row,) = produce_completed_outcomes(out).ledger.records
    opened, closed = prices[1] + 2 * prices[2], prices[3] + 2 * prices[4]
    gross = side * (closed - opened)
    exp_net = gross - (opened + 3 * closed) / 512
    assert row.gross_pnl == gross and row.net_pnl == exp_net
    actual_fills = [[int(f.signed_qty), float(f.price)] for f in out.fills]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"side": side},
        "clock": {"regression": "test_scaled_inventory_closed_by_two_forced_fills"},
        "got": {"net_pnl": float(row.net_pnl)},
        "exp": {"net_pnl": float(exp_net)},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[0]) for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("size", [5, 9])
def test_ag565_h3_fragmented_flat_zero_winner_guard(request, size: int):
    prices = [100, 100, 101, 101] + [100] * (size - 1)
    quantities = [size - 1, 1] + [-1] * size
    out = event(RUNTIMES[0], market(len(prices), prices), quantities, initial_capital=5000.0, leverage=2.0, qty_step=1.0, maintenance_ratio=0.01, use_funding=False, fee_rate=0.0, slippage_bps=0.0)
    (row,) = produce_completed_outcomes(out).ledger.records
    got_net = float(row.net_pnl)
    got_fills = [[int(f.signed_qty), float(f.price)] for f in out.fills]
    assert row.net_pnl == row.gross_pnl == out.equity.iloc[-1] - 5000 == 0
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"size": size},
        "clock": {"guard": "fragmented_flat_zero_winner"},
        "got": {"net_pnl": got_net},
        "exp": {"net_pnl": 0.0},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(abs(r[0]) for r in got_fills),
        "branch_evidence": {"guard": True},
    })
