"""AG608. owned partial priority."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderCommand, OrderSide
from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids

from tests.q12116.test_r3_b_chronology import FLAT, _command, _market, _run

SEED = 20261608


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
            "round": "AG608",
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


def _run_owned(backend: str, version: int, side: int, partial: int, leg: int, action: str, *, stop_cap: int = 4):
    entry = OrderSide.BUY if side == 1 else OrderSide.SELL
    basis = 100 - 4 * side
    scale = 100 - 8 * side
    profit = basis * (1 + side * 0.25)
    stop = basis * (1 - side / 16)
    later = 100 - 30 * side
    frame = _market(FLAT, FLAT, (scale,) * 4, (profit,) * 4, FLAT, (stop,) * 4, (later,) * 4, FLAT)
    first = _command(frame, 1, "A", side=entry, qty=2, strategy_id="a", group_id="book", owned_protection=OwnedProtectionV2(0.25, 0.25))
    add = replace(first, timestamp=frame.index[2], order_id="A2")
    peer = replace(first, order_id="B", strategy_id="b", owned_protection=OwnedProtectionV2(0.4, 0.25))
    target = protection_ids(first)[leg]
    args = dict(timestamp=frame.index[4], symbol="X", target_order_id=target, strategy_id="a", group_id="book")
    if action == "amend":
        change = OrderCommand(**args, action=OrderAction.AMEND, owned_protection=OwnedProtectionV2(0.3, 1 / 16))
    elif action == "cancel":
        change = OrderCommand(**args, action=OrderAction.CANCEL)
    else:
        change = OrderCommand(**args, action=OrderAction.REPLACE, side=entry, order_type=first.order_type, qty=1, order_id="other")
    out = _run(frame, [first, peer, add, change], version, backend, capacity=(0, 4, 2, partial, 4, stop_cap, 6, 6), fee=1 / 256)
    rem_a = 4 - partial
    at_stop = min(rem_a, stop_cap) if action == "amend" else 0
    at_later = rem_a - at_stop
    exp_fills = [
        ["a", 2 * side, 100.0], ["b", 2 * side, 100.0], ["a", 2 * side, float(scale)],
        ["a", -partial * side, float(profit)],
    ]
    if at_stop:
        exp_fills.append(["a", -at_stop * side, float(stop)])
    if at_later:
        exp_fills.append(["a", -at_later * side, float(later)])
    exp_fills.append(["b", -2 * side, float(later)])
    exp_pos = [0, side * 4, side * 6, side * (6 - partial), side * (6 - partial), side * (2 + at_later), 0, 0]
    return out, exp_fills, exp_pos


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("partial,stop_cap", [(1, 2), (2, 1)])
@pytest.mark.parametrize("action", ["amend", "cancel", "replace"])
def test_ag608_h1a_revise_after_profit(request, version: int, partial: int, stop_cap: int, action: str):
    # Shift 1 lot between bar 3 (profit touch) and bar 5 (stop touch), total depth fixed = 3!
    out, exp_fills, exp_pos = _run_owned("rust", version, 1, partial, 0, action, stop_cap=stop_cap)
    fees = sum(abs(n) * p for _, n, p in exp_fills) / 256
    eq = 1000.0 - sum(n * p for _, n, p in exp_fills) - fees
    actual_fills = [[str(f.metadata["strategy_id"]), int(f.signed_qty), float(f.price)] for f in out.fills]
    got = {
        "fills": actual_fills,
        "positions": [int(x) for x in out.positions.iloc[:, 0].tolist()],
        "fees": round(float(out.fees.sum()), 10),
        "equity": round(float(out.equity.iloc[-1]), 10),
    }
    exp = {"fills": exp_fills, "positions": exp_pos, "fees": round(fees, 10), "equity": round(eq, 10)}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["positions"][5] += 1
    assert _first_diff(mut, exp) == "root.positions[5]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"version": version, "partial": partial, "stop_cap": stop_cap, "action": action},
        "clock": {"version": version, "total_touch_depth": partial + stop_cap},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"mut_check": "root.positions[5]", "shifted_total_depth": 3},
    })


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
def test_ag608_h1b_python_rust_parity(request, version: int, side: int):
    o_py, _, _ = _run_owned("python", version, side, 2, 0, "amend")
    o_rs, _, _ = _run_owned("rust", version, side, 2, 0, "amend")
    g_py = {"fills": [[str(f.metadata["strategy_id"]), int(f.signed_qty), float(f.price)] for f in o_py.fills], "eq": round(float(o_py.equity.iloc[-1]), 10)}
    g_rs = {"fills": [[str(f.metadata["strategy_id"]), int(f.signed_qty), float(f.price)] for f in o_rs.fills], "eq": round(float(o_rs.equity.iloc[-1]), 10)}
    assert _first_diff(g_py, g_rs) is None
    mut = deepcopy(g_py)
    mut["eq"] += 1.0
    assert _first_diff(mut, g_rs) == "root.eq"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"version": version, "side": side},
        "clock": {"backends": ["python", "rust"]},
        "got": g_py,
        "exp": g_rs,
        "fills": g_py["fills"],
        "raw_row_count": len(g_py["fills"]),
        "raw_total_lots": sum(abs(r[1]) for r in g_py["fills"]),
        "branch_evidence": {"mut_check": "root.eq"},
    })


@pytest.mark.parametrize("action", ["amend", "cancel"])
def test_ag608_h2_regression_short_leg1(request, action: str):
    out, exp_fills, _ = _run_owned("rust", 4, -1, 2, 1, action)
    actual_fills = [[str(f.metadata["strategy_id"]), int(f.signed_qty), float(f.price)] for f in out.fills]
    assert actual_fills == exp_fills
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"action": action},
        "clock": {"regression": "short_leg1"},
        "got": {"fills": actual_fills},
        "exp": {"fills": exp_fills},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("action", ["cancel", "replace"])
def test_ag608_h3_non_amend_keeps_later_exit_guard(request, action: str):
    out, exp_fills, _ = _run_owned("rust", 5, 1, 2, 0, action)
    actual_fills = [[str(f.metadata["strategy_id"]), int(f.signed_qty), float(f.price)] for f in out.fills]
    assert actual_fills[4][2] == 70.0
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"action": action},
        "clock": {"guard": "non_amend_later_exit"},
        "got": {"a_exit_px": actual_fills[4][2]},
        "exp": {"a_exit_px": 70.0},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"guard": action},
    })
