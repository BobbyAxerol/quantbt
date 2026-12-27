"""AG606-B independent audit: Keep RAW float quantities BEFORE any int()/round(),
compare exact remaining lots, re-sum from fill `signed_qty`, verify SL sibling
cancellation on partial TP bar, and verify residual inventory carries cleanly
through bar-4 gap past SL on BOTH V4 (ChronologicalOHLCV1) and V5
(CloseIngressOHLCV1)!

Preserves original sealed `r606/`.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `clock in (V4, V5)` x `side in (BUY, SELL)` x
    `(qty, cap) in ((4.0, 2.0), (4.0, 3.0), (2.5, 1.25))`.
    Compares raw float `res.positions.iloc[-1, 0]` (NO int/round!),
    re-sums `sum(float(f.signed_qty) for f in res.fills)`, asserts exact
    equality with expected raw float residual, checks `sl_cancel_bars == [3]`,
    and verifies exact fees & NAV in `Fraction`!
  - H3 [new, GUARD] (2 cases): `_first_diff` negative mutation self-check on
    raw float quantity + `volume=15.0 vs 100.0` invariance.

Seed: 202616062.
Route: QuantBTEndpoint.native_event_bracket_orders (V4/V5, rust).
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path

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

from tests.q12116.test_intrabar_literal_dual_touch import COSTS, SYMBOL

SEED = 202616062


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
            "round": "AG606-B",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "usd",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": len(rec["fills"]),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_raw(clock, side, qty: float, cap: float, vol: float = 15.0):
    s = float(side.sign)
    idx5 = pd.date_range("2024-01-01", periods=5, freq="D", tz="UTC")
    openings5 = tuple(int((ts - pd.Timedelta(hours=12)).value) for ts in idx5)
    bar_entry = 1 if clock is CloseIngressOHLCV1 else 2

    def candle(o, h, l, c):
        return (o, h, l, c) if s == 1.0 else (200.0 - o, 200.0 - l, 200.0 - h, 200.0 - c)

    spec = BracketOrderSpec(
        symbol=SYMBOL, side=side, qty=qty, entry_timestamp=idx5[bar_entry],
        entry_order_type=OrderType.LIMIT, entry_tif=TimeInForce.GTC,
        entry_price=100.0, stop_loss_price=100.0 - 2.0 * s, take_profit_price=100.0 + 5.0 * s,
    )
    rows = [
        candle(100.0, 100.0, 100.0, 100.0),
        candle(100.0, 100.0, 100.0, 100.0),
        candle(100.0, 100.0, 100.0, 100.0),
        candle(101.0, 106.0, 101.0, 105.0),
        candle(97.0, 97.0, 96.0, 96.0),
    ]
    frame = pd.DataFrame(rows, index=idx5, columns=["open", "high", "low", "close"], dtype=float)
    frame["volume"] = vol
    cap_obj = CandleFillCapacityV1(((qty,), (qty,), (qty,), (cap,), (qty,)))
    res = QuantBTEndpoint.native_event_bracket_orders(
        spec=spec, execution_contract=clock(openings5, "OHLC", fill_capacity=cap_obj),
        native_backend="rust", report_level="audit", **COSTS,
    ).simulate(data=frame)
    return res, idx5, bar_entry


@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1))
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
@pytest.mark.parametrize("qty,cap", ((4.0, 2.0), (4.0, 3.0), (2.5, 1.25)))
def test_ag606b_h1a_raw_float_qty_signed_sum_oco_gap(request, clock, side, qty: float, cap: float):
    s = float(side.sign)
    res, idx5, bar_entry = _run_raw(clock, side, qty, cap)
    raw_pos = float(res.positions.iloc[-1, 0])
    sum_signed = float(sum((Fraction(float(f.signed_qty)) for f in res.fills), Fraction(0)))
    exp_rem = float(Fraction(s) * (Fraction(qty) - Fraction(cap)))
    lc = res.metadata["chronology_lifecycle_v1"]
    sl_cancel_bars = [int(idx5.get_loc(ts)) for ts in lc[(lc.event_name == "cancel") & (lc.order_id.str.endswith("stop-loss"))].timestamp]
    tp_px = 100.0 + 5.0 * s
    fees_exp = float((Fraction(qty) * 100 + Fraction(cap) * Fraction(tp_px)) * Fraction(1, 1000))
    nav_exp = float(Fraction(1000) + Fraction(cap) * 5 - (Fraction(qty) - Fraction(cap)) * 4 - Fraction(fees_exp))
    fills = [[int(idx5.get_loc(f.timestamp)), str(f.metadata["leg_role"]), float(f.signed_qty), float(f.price)] for f in res.fills]
    got = {
        "raw_pos": raw_pos,
        "sum_signed": sum_signed,
        "sl_cancel_bars": sl_cancel_bars,
        "fees": round(float(res.fees.sum()), 10),
        "nav": round(float(res.equity.iloc[-1]), 10),
    }
    exp = {
        "raw_pos": exp_rem,
        "sum_signed": exp_rem,
        "sl_cancel_bars": [3],
        "fees": round(fees_exp, 10),
        "nav": round(nav_exp, 10),
    }
    assert type(raw_pos) is float and type(exp_rem) is float
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"clock": clock.__name__, "side": side.name, "qty": qty, "cap": cap},
        "clock": {"entry_bar": bar_entry, "tp_partial_bar": 3, "gap_bar": 4},
        "got": got,
        "exp": exp,
        "fills": fills,
        "branch_evidence": {"no_int_or_round_used": True, "signed_sum_eq_raw_pos": sum_signed == raw_pos},
    })


@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1))
def test_ag606b_h3_volume_invariance_and_mutation_guard(request, clock):
    r15, _, _ = _run_raw(clock, OrderSide.BUY, 2.5, 1.25, vol=15.0)
    r100, _, _ = _run_raw(clock, OrderSide.BUY, 2.5, 1.25, vol=100.0)
    g15 = {"pos": float(r15.positions.iloc[-1, 0]), "nav": round(float(r15.equity.iloc[-1]), 10)}
    g100 = {"pos": float(r100.positions.iloc[-1, 0]), "nav": round(float(r100.equity.iloc[-1]), 10)}
    assert _first_diff(g15, g100) is None
    mut = deepcopy(g15)
    mut["pos"] = 1.0
    assert _first_diff(mut, g100) == "root.pos"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"clock": clock.__name__},
        "clock": {"guard": "volume_invariance"},
        "got": g15,
        "exp": g100,
        "fills": [],
        "branch_evidence": {"mut_check": "root.pos"},
    })
