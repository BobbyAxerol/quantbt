"""AG572. reduce only 3level mid shift sweep."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from itertools import groupby
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.liquidity_q12109.test_public_depth import book_event, request

from tests.q12116.test_manual_exit_before_maintenance import compare_restart, rows
from tests.q12116.test_modeled_immediate_match_frontier import _command, _fills
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_reduce_only_depth_reversal import sweep

SEED = 20261572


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
        rows_out = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows_out.append({
            "round": "AG572",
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
        wpath.write_text(json.dumps(rows_out, indent=2) + "\n", encoding="utf-8")


def _sweep3(sign: int, mid: int, first: int, tif: str, *, horizon: int = 60, future_lots: int | None = None):
    limit = 100 - sign
    cmds = (
        _command(10, 1, 0, -sign, first, limit, tif="ioc"),
        _command(11, 2, 0, -sign, 4, limit, tif=tif, reduce_only=True),
        _command(12, 3, 0, -sign, 10, limit, tif="ioc"),
    )
    levels = (
        (sign, 100 + sign, 2),
        (sign, 100, mid),
        (sign, limit, 5 - mid),
        (-sign, 100 + 2 * sign, 4),
    )
    events = [book_event(1, 1, levels=levels)]
    if future_lots is not None and 10 <= horizon:
        events.append(book_event(2, 10, epoch=1, previous=1, kind="absolute", levels=((sign, 100, future_lots),)))
    book = request(events, []).order_bundle.liquidity_bundle
    f = gross(cmds, opening_lots=4 * sign, fees=(fee(1, 1),), horizon=horizon).financial
    return FinancialExecutionRequestV1(financial=replace(f, order_bundle=replace(f.order_bundle, liquidity_bundle=book)))


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("mid", [1, 2, 3])
@pytest.mark.parametrize("first", [1, 3])
@pytest.mark.parametrize("tif", ["ioc", "fok"])
def test_ag572_h1a_three_level_mid_shift_sweep(
    request, sign: int, mid: int, first: int, tif: str
):
    full = _sweep3(sign, mid, first, tif)
    out = _simulate(full)
    tape = [100 + sign] * 2 + [100] * mid + [100 - sign] * (5 - mid)
    second = 0 if tif == "fok" else max(0, 4 - first)
    exp_fills = []
    for order, prices in enumerate((tape[:first], tape[first : first + second], tape[first + second :]), 10):
        for px, grp in groupby(prices):
            exp_fills.append([order, 0, order - 7, -sign * len(list(grp)), str(px)])
    got_fills = [[int(o), int(s), int(t), int(q), str(p)] for o, s, t, q, p in _fills(out)]
    # Realized PnL from closing 4 lots (entry 100) at tape[:4] + open 3 lots @ tape[4:] marked at 100
    realized = sum(sign * (p - 100) for p in tape[:4])
    cash = 20000 + realized - len(exp_fills)
    # Every fill in tape is side=-sign; mark=100 -> unrealized on open tape[4:] is also sign * (p - 100).
    nav = cash + sum(sign * (p - 100) for p in tape[4:])
    (wallet,) = rows(out, "account.terminal_balances")
    got = {"fills": got_fills, "cash": int(wallet["available"]), "nav": int(out.nav), "consumed": int(out.native.order_execution.liquidity.counters[3])}
    exp = {"fills": exp_fills, "cash": cash, "nav": nav, "consumed": 7}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    compare_restart(_sweep3(sign, mid, first, tif, horizon=4), full, out)
    mut = deepcopy(got)
    mut["cash"] += 1
    assert _first_diff(mut, exp) == "root.cash"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"sign": sign, "mid": mid, "first": first, "tif": tif},
        "clock": {"ord10": 3, "ord11": 4, "ord12": 5},
        "got": got,
        "exp": exp,
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": 7,
        "branch_evidence": {"total_depth_fixed": 7, "mut_check": "root.cash"},
    })


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("tif", ["ioc", "fok"])
def test_ag572_h1b_future_depth_divergence_invariance(request, sign: int, tif: str):
    r_a = _sweep3(sign, 2, 1, tif, future_lots=2)
    r_b = _sweep3(sign, 2, 1, tif, future_lots=9)
    assert r_a.financial.order_bundle.liquidity_bundle.events[-1].levels != r_b.financial.order_bundle.liquidity_bundle.events[-1].levels
    o_a, o_b = _simulate(r_a), _simulate(r_b)
    g_a = {"nav": int(o_a.nav), "n": len(_fills(o_a))}
    g_b = {"nav": int(o_b.nav), "n": len(_fills(o_b))}
    assert _first_diff(g_a, g_b) is None
    mut = deepcopy(g_a)
    mut["nav"] += 1
    assert _first_diff(mut, g_b) == "root.nav"
    actual_fills = [[int(o), int(q)] for o, _, _, q, _ in _fills(o_a) if q]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"sign": sign, "tif": tif},
        "clock": {"future_depth_at": 10},
        "got": g_a,
        "exp": g_b,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(q) for _, q in actual_fills),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("first", [1, 3])
def test_ag572_h2_regression_exact_fok(request, first: int):
    out = _simulate(sweep(1, first, "exact_fok"))
    actual_fills = [[int(o), int(q)] for o, _, _, q, _ in _fills(out) if q]
    got_has11 = any(o == 11 for o, _ in actual_fills)
    assert sum(abs(q) for _, q in actual_fills) == 7
    assert got_has11
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"first": first},
        "clock": {"regression": "exact_fok"},
        "got": {"ord11_filled": got_has11},
        "exp": {"ord11_filled": True},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(q) for _, q in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("sign", [1, -1])
def test_ag572_h3_first_exceeds_inv_no_ord11_reversal(request, sign: int):
    out = _simulate(sweep(sign, 5, "ioc"))
    actual_fills = [[int(o), int(q)] for o, _, _, q, _ in _fills(out) if q]
    ord11_cnt = sum(1 for o, _ in actual_fills if o == 11)
    assert ord11_cnt == 0
    (pos,) = rows(out, "account.terminal_positions")
    got_lots = int(pos["lots"])
    assert got_lots == -3 * sign
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"sign": sign},
        "clock": {"guard": "ord11_no_reversal"},
        "got": {"ord11_fills": ord11_cnt, "final_lots": got_lots},
        "exp": {"ord11_fills": 0, "final_lots": -3 * sign},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(q) for _, q in actual_fills),
        "branch_evidence": {"guard": True},
    })
