"""AG606. seeded bracket walks."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
from random import Random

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

from quantbt.core.candle_capacity import CandleFillCapacityV1
from tests.q12116.test_intrabar_literal_dual_touch import COSTS, INDEX, OPENINGS, SYMBOL, bracket
from tests.q12116.test_seeded_bracket_walks import expected

SEED = 20261606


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
            "round": "AG606",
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


def _build_walk(clock, side, path: str, seed: int):
    spec = replace(
        bracket(bar=1 if clock is CloseIngressOHLCV1 else 2, waiting_limit=True),
        side=side, stop_loss_price=100 - 2 * side.sign, take_profit_price=100 + 5 * side.sign,
    )
    rng = Random(seed + 711)
    low = rng.choice([99, 100, 101])
    high = rng.randint(103, 109)
    gap = (97, 106, 101, 99)[seed % 4]

    def candle(o, h, l, c):
        return (o, h, l, c) if side is OrderSide.BUY else (200 - o, 200 - l, 200 - h, 200 - c)

    rows = [candle(102, high, low, rng.randint(low, high)), candle(gap, 108, 96, rng.randint(97, 107))]
    frame = pd.DataFrame([candle(102, 102, 102, 102)] * 2 + rows, index=INDEX, columns=["open", "high", "low", "close"], dtype=float).assign(volume=15.0)
    return spec, frame, rows


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("seed", [0, 1])
def test_ag606_h1a_seeded_bracket_walk(request, clock, side, path: str, seed: int):
    spec, frame, rows = _build_walk(clock, side, path, seed)
    oracle = expected(rows, path, side.sign)
    res = QuantBTEndpoint.native_event_bracket_orders(
        spec=spec, execution_contract=clock(OPENINGS, path), native_backend="rust", report_level="audit", **COSTS,
    ).simulate(data=frame)
    entry_px, exit_px = [x[2] for x in oracle]
    fees = (entry_px + exit_px) * 0.001
    actual_fills = [[int(INDEX.get_loc(f.timestamp)), str(f.metadata["leg_role"]), float(f.price)] for f in res.fills]
    cancels = int((res.metadata["chronology_lifecycle_v1"].event_name == "cancel").sum())
    got = {
        "fills": actual_fills,
        "fees": round(float(res.fees.sum()), 10),
        "equity": round(float(res.equity.iloc[-1]), 10),
        "cancels": cancels,
        "end_pos": int(res.positions.iloc[-1, 0]),
    }
    exp = {
        "fills": [[int(b), str(r), float(p)] for b, r, p in oracle],
        "fees": round(fees, 10),
        "equity": round(1000.0 + side.sign * (exit_px - entry_px) - fees, 10),
        "cancels": 1,
        "end_pos": 0,
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["cancels"] += 1
    assert _first_diff(mut, exp) == "root.cancels"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"clock": clock.__name__, "side": side.name, "path": path, "seed": seed},
        "clock": {"path": path},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": len(actual_fills),
        "branch_evidence": {"mut_check": "root.cancels"},
    })


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
def test_ag606_h1b_python_rust_parity(request, clock, side):
    spec, frame, _ = _build_walk(clock, side, "OHLC", 0)
    r_py = QuantBTEndpoint.native_event_bracket_orders(spec=spec, execution_contract=clock(OPENINGS, "OHLC"), native_backend="python", report_level="audit", **COSTS).simulate(data=frame)
    r_rs = QuantBTEndpoint.native_event_bracket_orders(spec=spec, execution_contract=clock(OPENINGS, "OHLC"), native_backend="rust", report_level="audit", **COSTS).simulate(data=frame)
    g_py = {"fills": [[str(f.metadata["leg_role"]), float(f.price)] for f in r_py.fills], "eq": round(float(r_py.equity.iloc[-1]), 10)}
    g_rs = {"fills": [[str(f.metadata["leg_role"]), float(f.price)] for f in r_rs.fills], "eq": round(float(r_rs.equity.iloc[-1]), 10)}
    assert _first_diff(g_py, g_rs) is None
    mut = deepcopy(g_py)
    mut["eq"] += 1.0
    assert _first_diff(mut, g_rs) == "root.eq"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"clock": clock.__name__, "side": side.name},
        "clock": {"backends": ["python", "rust"]},
        "got": g_py,
        "exp": g_rs,
        "fills": g_py["fills"],
        "raw_row_count": len(g_py["fills"]),
        "raw_total_lots": len(g_py["fills"]),
        "branch_evidence": {"mut_check": "root.eq"},
    })


@pytest.mark.parametrize("seed", [2, 3])
def test_ag606_h2_regression_seeds(request, seed: int):
    spec, frame, rows = _build_walk(ChronologicalOHLCV1, OrderSide.BUY, "OHLC", seed)
    oracle = expected(rows, "OHLC", 1)
    res = QuantBTEndpoint.native_event_bracket_orders(spec=spec, execution_contract=ChronologicalOHLCV1(OPENINGS, "OHLC"), native_backend="rust", report_level="audit", **COSTS).simulate(data=frame)
    actual_fills = [[int(INDEX.get_loc(f.timestamp)), str(f.metadata["leg_role"]), float(f.price)] for f in res.fills]
    exp_fills = [[int(b), str(r), float(p)] for b, r, p in oracle]
    assert actual_fills == exp_fills
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"seed": seed},
        "clock": {"regression": f"seed_{seed}"},
        "got": {"fills": actual_fills},
        "exp": {"fills": exp_fills},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": len(actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize("cap", [2, 3])
def test_ag606_h3_partial_tp_then_gap_sl(request, clock, side, cap: int):
    # qty=4, entry fills 4 @ 100 on bar 2 (V4 submits at bar 2 open; V5 submits at bar 1 close after bar 0 warmup).
    # TP partial-fills `cap` lots on bar 3 via explicit CandleFillCapacityV1 (NOT volume!).
    # Keep volume fixed at 15.0 and verify volume=100.0 leaves fills/NAV strictly invariant!
    # Bar 4 gaps past SL to 97 (BUY) / 103 (SELL) and closes at 96 / 104.
    qty = 4
    s = side.sign
    entry_px = 100.0
    tp_px = 100.0 + 5.0 * s
    sl_px = 100.0 - 2.0 * s
    gap_px = 100.0 - 3.0 * s
    close4_px = 100.0 - 4.0 * s

    def candle(o, h, l, c):
        return (o, h, l, c) if s == 1 else (200.0 - o, 200.0 - l, 200.0 - h, 200.0 - c)

    idx5 = pd.date_range("2024-01-01", periods=5, freq="D", tz="UTC")
    openings5 = tuple(int((ts - pd.Timedelta(hours=12)).value) for ts in idx5)
    bar_entry = 1 if clock is CloseIngressOHLCV1 else 2
    spec = BracketOrderSpec(
        symbol=SYMBOL,
        side=side,
        qty=float(qty),
        entry_timestamp=idx5[bar_entry],
        entry_order_type=OrderType.LIMIT,
        entry_tif=TimeInForce.GTC,
        entry_price=entry_px,
        stop_loss_price=sl_px,
        take_profit_price=tp_px,
    )
    rows = [
        candle(100.0, 100.0, 100.0, 100.0),
        candle(100.0, 100.0, 100.0, 100.0),
        candle(100.0, 100.0, 100.0, 100.0),
        candle(101.0, 106.0, 101.0, 105.0),
        candle(97.0, 97.0, 96.0, 96.0),
    ]
    cap_obj = CandleFillCapacityV1(((4.0,), (4.0,), (4.0,), (float(cap),), (4.0,)))

    def run_with_vol(vol: float):
        frame = pd.DataFrame(rows, index=idx5, columns=["open", "high", "low", "close"], dtype=float)
        frame["volume"] = vol
        return QuantBTEndpoint.native_event_bracket_orders(
            spec=spec,
            execution_contract=clock(openings5, "OHLC", fill_capacity=cap_obj),
            native_backend="rust",
            report_level="audit",
            **COSTS,
        ).simulate(data=frame)

    res = run_with_vol(15.0)
    res_hi_vol = run_with_vol(100.0)
    vol_invariant = (
        [(int(idx5.get_loc(f.timestamp)), str(f.metadata["leg_role"]), float(f.qty), float(f.price)) for f in res.fills]
        == [(int(idx5.get_loc(f.timestamp)), str(f.metadata["leg_role"]), float(f.qty), float(f.price)) for f in res_hi_vol.fills]
        and round(float(res.equity.iloc[-1]), 10) == round(float(res_hi_vol.equity.iloc[-1]), 10)
    )
    assert vol_invariant
    lc = res.metadata["chronology_lifecycle_v1"]
    sl_cancels = lc[(lc.event_name == "cancel") & (lc.order_id.str.endswith("stop-loss"))]
    sl_cancel_bars = [int(idx5.get_loc(ts)) for ts in sl_cancels.timestamp]
    actual_fills = [[int(idx5.get_loc(f.timestamp)), str(f.metadata["leg_role"]), float(f.qty), float(f.price)] for f in res.fills]
    rem_pos = int(round(float(res.positions.iloc[-1, 0])))
    fees_exp = (qty * entry_px + cap * tp_px) * 0.001
    nav_exp = 1000.0 + cap * 5.0 - (qty - cap) * 4.0 - fees_exp
    got = {
        "fills": actual_fills,
        "sl_cancel_bars": sl_cancel_bars,
        "rem_pos": rem_pos,
        "fees": round(float(res.fees.sum()), 10),
        "nav_close": round(float(res.equity.iloc[-1]), 10),
        "vol_invariant": vol_invariant,
    }
    exp = {
        "fills": [[bar_entry, "entry", float(qty), entry_px], [3, "take_profit", float(cap), tp_px]],
        "sl_cancel_bars": [3],
        "rem_pos": int(round(s)) * (qty - cap),
        "fees": round(fees_exp, 10),
        "nav_close": round(nav_exp, 10),
        "vol_invariant": True,
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"clock": clock.__name__, "side": side.name, "cap": cap, "qty": qty},
        "clock": {
            "guard": "partial_tp_then_gap_sl",
            "oco_policy": "cancel_sibling_on_first_exit_fill",
            "entry_bar_submitted": bar_entry,
            "entry_bar_filled": bar_entry,
        },
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(int(r[2]) for r in actual_fills),
        "branch_evidence": {
            "oco_policy": "cancel_sibling_on_first_exit_fill",
            "gap_px": gap_px,
            "close4_px": close4_px,
            "capacity_source": "CandleFillCapacityV1",
            "volume_control": [15.0, 100.0],
            "open_after_gap": int(round(s)) * (qty - cap),
        },
    })
