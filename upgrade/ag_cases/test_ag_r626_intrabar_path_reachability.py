"""AG626 independent audit: Intrabar path reachability, finite tick-walk oracle
after extrema order is fixed, and OHLC/OLHC unbounded-path disclosure on both
V4 (ChronologicalOHLCV1) and V5 (CloseIngressOHLCV1) Python/Rust!

Source fixture: `test_intrabar_path_reachability.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (8 cases): `clock in (V4, V5)` x `backend in ("python", "rust")`
    x `side in (BUY, SELL)` comparing `OHLC` and `OLHC` paths: fills `[entry, stop]`,
    flat terminal position, `not pnl_bounds_established`, `not observed_intrabar_order`,
    and exact `Fraction` NAV parity across paths.
  - H1b [new, FACT] (2 cases): `high_first in (False, True)` on finite 1-tick walk
    `reachable_paths(high_first=high_first)`: both `stop` and `take` remain reachable,
    `abs(a - b) == 1`, exact payouts `998.803` and `1005.796`, and `high_first` visits
    `106` before `97` while `take` visits `99 -> 105 -> 97`.
  - H2 [regression, ENGINE] (2 cases): Future bar 3 perturbation (after flat) leaves
    fills and terminal equity strictly invariant (`side in (BUY, SELL)`).
  - H3 [new, GUARD] (2 cases): `observed_intrabar_order == False` and
    `pnl_bounds_established == False` disclosure + `_first_diff` mutation check.

Seed: 20261626.
Route: QuantBTEndpoint.native_event_bracket_orders (V4/V5, python/rust).
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path
from itertools import pairwise

import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from tests.q12116.test_intrabar_path_reachability import reachable_paths

SEED = 20261626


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
            "round": "AG626",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else ("FACT" if hyp == "H1b" else "ENGINE"),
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


def _run_bracket(clock, backend: str, side: OrderSide, path: str, bar3_shift: float = 0.0):
    index = pd.date_range("2026-02-01T06:00Z", freq="min", periods=4).as_unit("ns")
    opens = tuple(int(v) for v in (index - pd.Timedelta(minutes=1)).asi8)
    bar = (100.0, 106.0, 97.0, 101.0) if side is OrderSide.BUY else (100.0, 103.0, 94.0, 99.0)
    bar3 = (bar[-1] + bar3_shift,) * 4
    data = pd.DataFrame(
        [(100.0,) * 4, (100.0,) * 4, bar, bar3],
        index=index,
        columns=["open", "high", "low", "close"],
    ).assign(volume=100.0)
    d = side.sign
    entry, stop, take = (100.0 - d, 100.0 - 2.0 * d, 100.0 + 5.0 * d)
    spec = BracketOrderSpec(
        "asset", index[1], side, 1.0,
        entry_order_type=OrderType.LIMIT, entry_price=entry, entry_tif=TimeInForce.GTC,
        stop_loss_price=stop, take_profit_price=take,
    )
    res = QuantBTEndpoint.native_event_bracket_orders(
        spec=spec, execution_contract=clock(opens, path), native_backend=backend,
        report_level="audit", initial_capital=1000.0, fee_rate=0.001, use_funding=False,
    ).simulate(data=data)
    return res, entry, stop


@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1), ids=("V4", "V5"))
@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
def test_ag626_h1a_canonical_paths_and_disclosure(request, clock, backend: str, side: OrderSide):
    navs = {}
    fills_log = []
    for path in ("OHLC", "OLHC"):
        res, entry, stop = _run_bracket(clock, backend, side, path)
        a = res.metadata["ohlcv_execution_assumptions_v1"]
        exp_nav = float(Fraction(1000) - Fraction(1) - (Fraction(int(entry)) + Fraction(int(stop))) * Fraction(1, 1000))
        got = {
            "prices": [float(f.price) for f in res.fills],
            "pos_end": float(res.positions.iloc[-1, 0]),
            "nav": round(float(res.equity.iloc[-1]), 10),
            "path": str(a["path"]),
            "bounds": bool(a["pnl_bounds_established"]),
            "observed": bool(a["observed_intrabar_order"]),
        }
        exp = {
            "prices": [entry, stop],
            "pos_end": 0.0,
            "nav": round(exp_nav, 10),
            "path": path,
            "bounds": False,
            "observed": False,
        }
        assert _first_diff(got, exp) is None
        navs[path] = got["nav"]
        fills_log = [[float(f.price), float(f.qty)] for f in res.fills]
    assert navs["OHLC"] == navs["OLHC"]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"clock": clock.__name__, "backend": backend, "side": side.name},
        "clock": {"paths": ["OHLC", "OLHC"]},
        "got": {"nav_ohlc": navs["OHLC"], "nav_olhc": navs["OLHC"]},
        "exp": {"nav_ohlc": navs["OLHC"], "nav_olhc": navs["OLHC"]},
        "fills": fills_log,
        "branch_evidence": {"disclosure_ok": True},
    })


@pytest.mark.parametrize("high_first", (False, True))
def test_ag626_h1b_tick_walk_reachability(request, high_first: bool):
    witnesses, state_count = reachable_paths(high_first=high_first)
    assert set(witnesses) == {"stop", "take"}
    for wp in witnesses.values():
        assert (wp[0], max(wp), min(wp), wp[-1]) == (100, 106, 97, 101)
        assert all(abs(a - b) == 1 for a, b in pairwise(wp))
        if high_first:
            assert wp.index(106) < wp.index(97)
    win = witnesses["take"]
    assert win.index(99) < win.index(105) < win.index(97)
    nav_stop = float(Fraction(1000) + Fraction(98 - 99) - Fraction(99 + 98, 1000))
    nav_take = float(Fraction(1000) + Fraction(105 - 99) - Fraction(99 + 105, 1000))
    got = {"outcomes": sorted(witnesses.keys()), "nav_stop": nav_stop, "nav_take": nav_take}
    exp = {"outcomes": ["stop", "take"], "nav_stop": 998.803, "nav_take": 1005.796}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"high_first": high_first},
        "clock": {"oracle": "1tick_bfs"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"visited_states": state_count},
    })


@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
def test_ag626_h2_future_bar_invariance(request, side: OrderSide):
    r0, _, _ = _run_bracket(ChronologicalOHLCV1, "rust", side, "OHLC", bar3_shift=0.0)
    r1, _, _ = _run_bracket(ChronologicalOHLCV1, "rust", side, "OHLC", bar3_shift=5.0 * side.sign)
    g0 = {"prices": [float(f.price) for f in r0.fills], "nav": round(float(r0.equity.iloc[-1]), 10)}
    g1 = {"prices": [float(f.price) for f in r1.fills], "nav": round(float(r1.equity.iloc[-1]), 10)}
    assert _first_diff(g0, g1) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"side": side.name, "bar3_shift": 5.0 * side.sign},
        "clock": {"future_invariance": True},
        "got": g1,
        "exp": g0,
        "branch_evidence": {"flat_before_bar3": True},
    })


@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1), ids=("V4", "V5"))
def test_ag626_h3_disclosure_guard_and_mutation(request, clock):
    res, _, _ = _run_bracket(clock, "rust", OrderSide.BUY, "OLHC")
    a = res.metadata["ohlcv_execution_assumptions_v1"]
    sample = {"observed": bool(a["observed_intrabar_order"]), "bounds": bool(a["pnl_bounds_established"])}
    assert sample == {"observed": False, "bounds": False}
    mut = deepcopy(sample)
    mut["observed"] = True
    assert _first_diff(mut, sample) == "root.observed"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"clock": clock.__name__},
        "clock": {"guard": "disclosure"},
        "got": sample,
        "exp": {"observed": False, "bounds": False},
        "branch_evidence": {"mut_check": "root.observed"},
    })
