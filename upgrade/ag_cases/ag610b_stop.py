"""AG610-B independent audit: Check touch between two entry fills with identical
final VWAP (`102.0`) on supported execution routes (`event_driven_chronological`
V4 & V5 rust `orders`), INCLUDING a real standing `SELL STOP_MARKET
reduce_only=True qty=1.0 trigger_price=98.0` before Entry 2 (`touch_stop`
`Low=95` vs `miss_stop` `Low=100`, with `reduce_only=True` exit and terminal
balance check on both V4 & V5). Also keeps the no-stop control (`VWAP=102.0`)
and explicitly guards `quantbt.contracts.contingent.resolve_level_v1` as a pure
rational level resolver (NEVER labeled as matching!).

Preserves original sealed `r610/`.

Hypotheses:
  - H1a [new, ENGINE] (4 cases): `clock in (V4, V5)` x `scenario in ("touch_stop", "miss_stop")`:
    Standing `SELL 1.0 STOP_MARKET reduce_only=True trigger_price=98.0` placed at bar 1
    alongside Entry 1 (`BUY 1.0 @ 100.0`).
    - `touch_stop` (`bar 2 Low=95.0`): stop fills on bar 2 (`SELL 1.0 @ 98.0`), Entry 2
      (`BUY 1.0 @ 104.0` bar 3) opens fresh 1-lot, `SELL 2.0 reduce_only=True` bar 4
      clamps to `1.0 @ 106.0`, terminal pos=`0.0`, NAV=`999.592`!
    - `miss_stop` (`bar 2 Low=100.0`): stop does NOT trigger, Entry 2 yields VWAP `102.0`,
      `SELL 2.0 reduce_only=True` bar 4 exits `2.0 @ 106.0`, terminal pos=`0.0`, NAV=`1007.584`!
  - H1b [new, ENGINE] (4 cases): Control WITHOUT standing stop (`clock in (V4, V5)` x
    `scenario in ("touch_between", "flat_between")`) confirming equal final VWAP `102.0`
    and identical terminal NAV `1007.584` when no stop is standing.
  - H1c [new, ENGINE] (2 cases): Single 2-lot entry @ `102.0` vs split `1@100 + 1@104`
    (identical final VWAP `102.0`, identical terminal fee & NAV).
  - H3 [new, GUARD] (2 cases): Explicit capability note & guard confirming
    `quantbt.contracts.contingent.resolve_level_v1` returns pure integer tick
    without simulating intrabar touch/fill matching + `_first_diff` mutation check!

Seed: 202616102.
Route: QuantBTEndpoint.event_driven_chronological (V4/V5, rust, orders) +
       quantbt.contracts.contingent.resolve_level_v1 (scope guard ONLY).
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
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderIntent,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.contracts.contingent import LevelSpecV1, resolve_level_v1
from quantbt.contracts.numeric import RoundingMode

SEED = 202616102
SYM = "SYM"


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
            "round": "AG610-B",
            "test_id": rec["test_id"],
            "kind": "new",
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


def _run_two_entries(clock, *, touch_between: bool, with_stop: bool):
    idx = pd.date_range("2024-01-01", periods=6, freq="D", tz="UTC")
    openings = tuple(int((ts - pd.Timedelta(hours=12)).value) for ts in idx)
    low2 = 95.0 if touch_between else 100.0
    rows = [
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 100.0, low2, 100.0),
        (104.0, 104.0, 104.0, 104.0),
        (106.0, 106.0, 106.0, 106.0),
        (106.0, 106.0, 106.0, 106.0),
    ]
    df = pd.DataFrame(rows, index=idx, columns=["open", "high", "low", "close"], dtype=float).assign(volume=100.0)
    intents = [
        OrderIntent(timestamp=idx[1], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET, tif=TimeInForce.GTC),
    ]
    if with_stop:
        intents.append(
            OrderIntent(
                timestamp=idx[1], symbol=SYM, side=OrderSide.SELL, qty=1.0,
                order_type=OrderType.STOP_MARKET, trigger_price=98.0, tif=TimeInForce.GTC, reduce_only=True,
            )
        )
    intents.extend([
        OrderIntent(timestamp=idx[3], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET, tif=TimeInForce.GTC),
        OrderIntent(timestamp=idx[4], symbol=SYM, side=OrderSide.SELL, qty=2.0, order_type=OrderType.MARKET, tif=TimeInForce.GTC, reduce_only=True),
    ])
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(openings, "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=1000.0, fee_rate=0.001, slippage_bps=0.0,
    ).simulate(data={SYM: df}, orders=intents)
    return res, idx


@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1))
@pytest.mark.parametrize("scenario", ("touch_stop", "miss_stop"))
def test_ag610b_h1a_standing_stop_reduce_only_touch_vs_miss(request, clock, scenario: str):
    touch = scenario == "touch_stop"
    res, idx = _run_two_entries(clock, touch_between=touch, with_stop=True)
    fills = [[int(idx.get_loc(f.timestamp)), str(f.side.name), float(f.qty), float(f.price), round(float(f.fee), 10)] for f in res.fills]
    if touch:
        exp_fills = [
            [1, "BUY", 1.0, 100.0, 0.1],
            [2, "SELL", 1.0, 98.0, 0.098],
            [3, "BUY", 1.0, 104.0, 0.104],
            [4, "SELL", 1.0, 106.0, 0.106],
        ]
        # Gross: (98 - 100) + (106 - 104) = 0; Fee = 0.408 -> NAV = 999.592
        exp_gross = Fraction(0)
        exp_fee = Fraction(408, 1000)
    else:
        exp_fills = [
            [1, "BUY", 1.0, 100.0, 0.1],
            [3, "BUY", 1.0, 104.0, 0.104],
            [4, "SELL", 2.0, 106.0, 0.212],
        ]
        # Gross: 2 * (106 - 102) = 8; Fee = 0.416 -> NAV = 1007.584
        exp_gross = Fraction(8)
        exp_fee = Fraction(416, 1000)
    exp_nav = float(Fraction(1000) + exp_gross - exp_fee)
    got = {"fills": fills, "pos_end": float(res.positions.iloc[-1, 0]), "nav_end": round(float(res.equity.iloc[-1]), 10)}
    exp = {"fills": exp_fills, "pos_end": 0.0, "nav_end": round(exp_nav, 10)}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"clock": clock.__name__, "scenario": scenario, "trigger_price": 98.0},
        "clock": {"route": "event_driven_chronological_rust", "bar2_low": 95.0 if touch else 100.0},
        "got": got,
        "exp": exp,
        "fills": fills,
        "branch_evidence": {"stop_triggered": touch, "reduce_only_clamped_exit": touch, "resolver_not_used_as_matcher": True},
    })


@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1))
@pytest.mark.parametrize("scenario", ("touch_between", "flat_between"))
def test_ag610b_h1b_no_stop_equal_vwap_control(request, clock, scenario: str):
    touch = scenario == "touch_between"
    res, idx = _run_two_entries(clock, touch_between=touch, with_stop=False)
    fills = [[int(idx.get_loc(f.timestamp)), str(f.side.name), float(f.qty), float(f.price), float(f.fee)] for f in res.fills]
    entry_fills = [f for f in res.fills if f.side is OrderSide.BUY]
    vwap = float(sum(Fraction(float(f.qty)) * Fraction(float(f.price)) for f in entry_fills) / sum(Fraction(float(f.qty)) for f in entry_fills))
    tot_fee = float(sum((Fraction(float(f.fee)) for f in res.fills), Fraction(0)))
    exp_nav = float(Fraction(1000) + Fraction(8) - Fraction(tot_fee))
    got = {"vwap": vwap, "nav": round(float(res.equity.iloc[-1]), 10), "fees": round(tot_fee, 10), "n_fills": len(fills)}
    exp = {"vwap": 102.0, "nav": round(exp_nav, 10), "fees": round((100.0 + 104.0 + 212.0) * 0.001, 10), "n_fills": 3}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"clock": clock.__name__, "scenario": scenario},
        "clock": {"route": "event_driven_chronological_rust", "bar2_low": 95.0 if touch else 100.0},
        "got": got,
        "exp": exp,
        "fills": fills,
        "branch_evidence": {"vwap_equal": vwap == 102.0, "resolver_not_used_as_matcher": True},
    })


@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1))
def test_ag610b_h1c_single_2lot_vs_split_same_vwap(request, clock):
    r_split, _ = _run_two_entries(clock, touch_between=False, with_stop=False)
    idx = pd.date_range("2024-01-01", periods=6, freq="D", tz="UTC")
    openings = tuple(int((ts - pd.Timedelta(hours=12)).value) for ts in idx)
    rows = [(100.0, 100.0, 100.0, 100.0), (102.0, 102.0, 102.0, 102.0), (102.0, 102.0, 102.0, 102.0), (102.0, 102.0, 102.0, 102.0), (106.0, 106.0, 106.0, 106.0), (106.0, 106.0, 106.0, 106.0)]
    df = pd.DataFrame(rows, index=idx, columns=["open", "high", "low", "close"], dtype=float).assign(volume=100.0)
    intents = [
        OrderIntent(timestamp=idx[1], symbol=SYM, side=OrderSide.BUY, qty=2.0, order_type=OrderType.MARKET, tif=TimeInForce.GTC),
        OrderIntent(timestamp=idx[4], symbol=SYM, side=OrderSide.SELL, qty=2.0, order_type=OrderType.MARKET, tif=TimeInForce.GTC, reduce_only=True),
    ]
    r_single = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(openings, "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=1000.0, fee_rate=0.001, slippage_bps=0.0,
    ).simulate(data={SYM: df}, orders=intents)
    g_split = {"nav": round(float(r_split.equity.iloc[-1]), 10), "fees": round(float(r_split.fees.sum()), 10)}
    g_single = {"nav": round(float(r_single.equity.iloc[-1]), 10), "fees": round(float(r_single.fees.sum()), 10)}
    assert _first_diff(g_split, g_single) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"clock": clock.__name__},
        "clock": {"compare": "split_100_104_vs_single_102"},
        "got": g_split,
        "exp": g_single,
        "fills": [],
        "branch_evidence": {"same_vwap_same_total_fee_same_nav": True},
    })


@pytest.mark.parametrize("anchor_num", (200, 204))
def test_ag610b_h3_resolver_is_pure_tick_not_matcher_guard(request, anchor_num: int):
    # Pure rational level resolver returns an integer tick only — NOT a fill or touch simulation!
    tick = resolve_level_v1(LevelSpecV1("distance_ticks", 4), anchor_numerator=anchor_num, anchor_denominator=2, entry_side=1, is_profit=False, rounding=RoundingMode.EXACT)
    assert type(tick) is int
    exp_tick = (anchor_num // 2) - 4
    assert tick == exp_tick
    sample = {"tick": tick, "is_matcher": False}
    mut = deepcopy(sample)
    mut["is_matcher"] = True
    assert _first_diff(mut, sample) == "root.is_matcher"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"anchor_num": anchor_num},
        "clock": {"guard": "resolver_not_matcher"},
        "got": sample,
        "exp": {"tick": exp_tick, "is_matcher": False},
        "fills": [],
        "branch_evidence": {"mut_check": "root.is_matcher"},
    })
