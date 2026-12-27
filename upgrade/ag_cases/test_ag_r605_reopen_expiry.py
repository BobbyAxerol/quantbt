"""AG605. reopen expiry."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import OrderAction, OrderType, TimeInForce

from tests.q12116.test_r3_b_chronology import _command, _commands, _run
from tests.q12116.test_reopen_expiry import interrupted

SEED = 20261605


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
            "round": "AG605",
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


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("expiry", [2, 3, 4])
def test_ag605_h1a_replacement_gtd_across_reopen(
    request, version: int, backend: str, side: int, expiry: int
):
    df, entry, stop = interrupted(side, OrderType.STOP_MARKET)
    new = _command(
        df, 3, "new", action=OrderAction.REPLACE, target_order_id="stop",
        qty=5, side=stop.side, kind=OrderType.LIMIT, price=100 - side * 12,
        reduce_only=True, tif=TimeInForce.GTD, expires_at=df.index[expiry],
    )
    out = _run(df, [entry, stop, new], version, backend, route="orders", capacity=(0, 5, 0, 0, 3, 5), fee=1 / 256)
    audit = _commands(out)
    late = expiry <= (2 if version == 4 else 3)
    exit_id = "stop" if late else "new"
    sold = 5 if late else {3: 0, 4: 3, 5: 5}[expiry]
    first = min(sold, 3)
    rest = sold - first
    exp_fills = [["entry", 5 * side, 100.0]]
    if first:
        exp_fills.append([exit_id, -side * first, float(100 + side * 20)])
    if rest:
        exp_fills.append([exit_id, -side * rest, float(100 + side * 4)])
    fees = sum(abs(q) * px for _, q, px in exp_fills) / 256
    eq = 1000.0 + 20 * first + 4 * (5 - first) - fees
    actual_fills = [[f.order_id, int(f.signed_qty), float(f.price)] for f in out.fills]
    got = {
        "fills": actual_fills,
        "stop_status": str(audit.loc["stop", "lifecycle_order_status"]),
        "new_outcome": str(audit.loc["new", "command_outcome"]),
        "fees": round(float(out.fees.sum()), 10),
        "equity": round(float(out.equity.iloc[-1]), 10),
    }
    exp = {
        "fills": exp_fills,
        "stop_status": "FILLED" if late else "CANCELED",
        "new_outcome": "REJECTED" if late else "ACCEPTED",
        "fees": round(fees, 10),
        "equity": round(eq, 10),
    }
    assert _first_diff(got, exp) is None
    if late:
        assert audit.loc["new", "reject_reason"] == "REPLACEMENT_EXPIRED_AT_INGRESS"
    mut = deepcopy(got)
    mut["equity"] += 1.0
    assert _first_diff(mut, exp) == "root.equity"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"version": version, "backend": backend, "side": side, "expiry": expiry},
        "clock": {"late": late},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"late": late, "mut_check": "root.equity"},
    })


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [-1, 1])
def test_ag605_h1b_orders_vs_strategy_route_invariance(request, version: int, side: int):
    df, entry, stop = interrupted(side, OrderType.STOP_MARKET)
    new = _command(
        df, 3, "new", action=OrderAction.REPLACE, target_order_id="stop",
        qty=5, side=stop.side, kind=OrderType.LIMIT, price=100 - side * 12,
        reduce_only=True, tif=TimeInForce.GTD, expires_at=df.index[4],
    )
    o_ord = _run(df, [entry, stop, new], version, "rust", route="orders", capacity=(0, 5, 0, 0, 3, 5), fee=1 / 256)
    o_str = _run(df, [entry, stop, new], version, "rust", route="strategy", capacity=(0, 5, 0, 0, 3, 5), fee=1 / 256)
    g1 = {"fills": [[f.order_id, int(f.signed_qty), float(f.price)] for f in o_ord.fills], "eq": round(float(o_ord.equity.iloc[-1]), 10)}
    g2 = {"fills": [[f.order_id, int(f.signed_qty), float(f.price)] for f in o_str.fills], "eq": round(float(o_str.equity.iloc[-1]), 10)}
    assert _first_diff(g1, g2) is None
    mut = deepcopy(g1)
    mut["eq"] += 1.0
    assert _first_diff(mut, g2) == "root.eq"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"version": version, "side": side},
        "clock": {"routes": ["orders", "strategy"]},
        "got": g1,
        "exp": g2,
        "fills": g1["fills"],
        "raw_row_count": len(g1["fills"]),
        "raw_total_lots": sum(abs(r[1]) for r in g1["fills"]),
        "branch_evidence": {"mut_check": "root.eq"},
    })


@pytest.mark.parametrize("delta", [0, 4])
def test_ag605_h2_regression_deadline_during_discontinuity(request, delta: int):
    df, entry, stop = interrupted(1, OrderType.STOP_LIMIT)
    opening = df.index[4] - pd.Timedelta(hours=4)
    stop = replace(stop, tif=TimeInForce.GTD, expires_at=opening + pd.Timedelta(hours=delta))
    out = _run(df, [entry, stop], 4, "rust", capacity=(0, 5, 0, 0, 3, 5), fee=1 / 256)
    st = _commands(out).loc["stop"]
    sold = 0 if delta == 0 else 3
    actual_fills = [[f.order_id, int(f.signed_qty), float(f.price)] for f in out.fills]
    assert str(st.lifecycle_order_status) == "EXPIRED"
    assert (int(st.fill_qty), int(st.cancelled_qty), int(st.working_qty)) == (sold, 5 - sold, 0)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"delta": delta},
        "clock": {"regression": "deadline_discontinuity"},
        "got": {"fill_qty": int(st.fill_qty), "status": str(st.lifecycle_order_status)},
        "exp": {"fill_qty": sold, "status": "EXPIRED"},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("version", [4, 5])
def test_ag605_h3_mid_halt_expiry_boundary_guard(request, version: int):
    df, entry, stop = interrupted(1, OrderType.STOP_MARKET)
    opening = df.index[4] - pd.Timedelta(hours=4)
    stop = replace(stop, tif=TimeInForce.GTD, expires_at=opening + pd.Timedelta(hours=-1))
    with pytest.raises(ValueError, match="explicit opening or closing boundary") as exc:
        _run(df, [entry, stop], version, "rust", capacity=(0, 5, 0, 0, 3, 5), fee=1 / 256)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"version": version},
        "clock": {"guard": "explicit_opening_closing_boundary"},
        "got": {"error_type": type(exc.value).__name__},
        "exp": {"error_type": "ValueError"},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": "mid_halt_expiry"},
    })
