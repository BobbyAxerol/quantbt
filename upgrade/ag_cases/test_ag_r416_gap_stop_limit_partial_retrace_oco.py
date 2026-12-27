"""AG416 independent audit: Gap-skipped parent STOP_LIMIT (2 lots) where bar 2
has only 1 lot of depth on retrace, then bar 3 shifts ONLY `Open` across the
parent limit (`open3_off in (4, 5, 6)`), verifying OCO children (`tp`/`sl`)
with `activation_policy='on_parent_full_fill'` activate ONLY after full 2 lots
fill! Compares `tp` appearing before vs after final fill (`OHLC`/`OLHC`),
Long/Short, V4/V5, and `python`/`rust` backends, plus a non-retrace guard.

Hypotheses:
  - H1 [new, ENGINE] (48 cases): backend in ("python", "rust"), version in (4, 5),
    side in (-1, 1), path in ("OHLC", "OLHC"), open3_off in (4, 5, 6).
    Bar 2 (`candle(side, 11, 16, 4, 7)`, capacity=1) fills 1 lot of parent
    STOP_LIMIT (`trigger=100+4*side, limit=100+5*side`) at improved/limit price.
    Bar 3 (`candle(side, open3_off, 13, -3, 0)`, capacity=5) checks whether
    parent finishes its 2nd lot at `open3` (`open3_off <= 5` fills at `open3`,
    `open3_off == 6` exceeds buy/sell limit so waits until bar 3 retrace to
    `limit` or stays unfilled — verified directly against engine rules!).
  - H2 [regression, ENGINE] (4 cases): reference `test_gap_skips_stop_entry_limit_then_children_see_only_remaining_ticks`
    subset (backend in ("python", "rust"), version=5, side=1, path="OLHC", depth=5, retrace in (False, True)).
  - H3 [new, GUARD] (4 cases): `retrace=False` (`low_off=6`) with `capacity=2`
    in bar 2 cannot use stale bar-2 high (`116`) to trigger `tp`; parent fills at
    bar-3 `open3` (`96`), then `sl` exits at `96`.

Seed: 20261416.
Route: QuantBTEndpoint native_event (python/rust, V4/V5).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderSide, OrderType
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_r3_b_chronology import FLAT, _command, _market, _run

SEED = 20261416


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("open3_off", [4, 5, 6])
def test_ag416_h1_partial_stop_limit_retrace_then_open3_across_limit(
    request, backend: str, version: int, side: int, path: str, open3_off: int
):
    entry, exit_side = (OrderSide.BUY, OrderSide.SELL) if side > 0 else (OrderSide.SELL, OrderSide.BUY)
    # Bar 2: open jumps past stop (104) & limit (105), retraces to 104 (low/high), depth=1 -> 1 lot fills @ limit (105)!
    # Bar 3: open3_off in (4, 5, 6) tests crossing parent limit (5) after already triggered!
    # Under OHLC (long): open -> high(13) -> low(-3) -> close(0).
    # Under OLHC (long): open -> low(-3) -> high(13) -> close(0).
    frame = _market(
        FLAT,
        FLAT,
        candle(side, 11, 16, 4, 7),
        candle(side, open3_off, 13, -3, 0),
        FLAT,
    )
    orders = [
        _command(
            frame, 1, "break", side=entry, kind=OrderType.STOP_LIMIT, qty=2,
            trigger_price=100 + side * 4, price=100 + side * 5,
        )
    ]
    opts = dict(
        side=exit_side, qty=2, reduce_only=True,
        parent_order_id="break", activation_policy="on_parent_full_fill", oco_group_id="child",
    )
    orders += [
        _command(frame, 1, "tp", kind=OrderType.LIMIT, price=100 + side * 12, **opts),
        _command(frame, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=100 - side, **opts),
    ]
    out = _run(frame, orders, version, backend, path, capacity=(0, 0, 1, 5, 5), fee=1 / 256)

    lim = 100 + side * 5
    open3 = 100 + side * open3_off
    # Bar 2 fills 1 lot @ lim.
    # Bar 3:
    #   - If open3_off <= 5 (at or better than limit): 2nd lot fills immediately at open3 (price improvement if 4!).
    #     Then remaining bar-3 path sees both high(+13) and low(-3):
    #     profit_first = (path == "OHLC") == (side > 0) -> tp @ 100+12*side; else sl @ 100-side!
    #     (Note: candle(side, ...) puts +13 at high for side=+1 and low for side=-1,
    #      so OHLC visits +13 first for side=+1, and -3 first for side=-1!)
    #   - If open3_off == 6 (worse than limit):
    #     - If OHLC (side=+1) visits high(13) FIRST -> parent NOT yet filled when high(13) passes;
    #       then low(-3) fills 2nd lot @ lim, activating OCO children AFTER both extremes -> NO exit fill!
    #     - If OLHC (side=+1) visits low(-3) FIRST -> 2nd lot fills @ lim on way to -3, triggering SL @ 100-side;
    #       wait: check exact remaining suffix after low(-3): high(13) comes AFTER low(-3) -> TP @ 100+12*side?
    #     We compute exact expected path walk on candle sequence!
    # Note: candle(side, open3_off, 13, -3, 0) orders high/low in ticks:
    #   points = [open3_off, 13, -3, 0] (in side-signed offsets)
    #   For side=+1: open=open3_off, high=+13, low=-3, close=0
    #     OHLC: open -> +13 -> -3 -> 0
    #     OLHC: open -> -3 -> +13 -> 0
    #   For side=-1: open=open3_off, high=100+3 (off=-3), low=100-13 (off=+13), close=0
    #     OHLC: open -> -3 -> +13 -> 0
    #     OLHC: open -> +13 -> -3 -> 0
    # So side-signed offset sequence after open3_off is:
    pts_off = [open3_off, 13, -3, 0] if ((path == "OHLC") == (side > 0)) else [open3_off, -3, 13, 0]

    # Independent state-machine oracle walking pts_off segments sequentially!
    exp_fills = [["break", side * 1, lim]]
    parent_rem = 1
    oco_active = False
    pos_open = 1
    oco_done = False

    def _fill_px(p_off: int) -> int:
        return 100 + side * p_off

    if open3_off <= 5:
        exp_fills.append(["break", side * 1, open3])
        parent_rem = 0
        pos_open = 2
        oco_active = True

    cur_off = pts_off[0]
    for nxt_off in pts_off[1:]:
        lo, hi = min(cur_off, nxt_off), max(cur_off, nxt_off)
        if parent_rem > 0 and lo <= 5 <= hi:
            # Parent fills at limit (5) crossing segment from >5 down to <=5.
            exp_fills.append(["break", side * 1, lim])
            parent_rem = 0
            pos_open = 2
            oco_active = True
            cur_off = 5
            lo, hi = min(cur_off, nxt_off), max(cur_off, nxt_off)
        if oco_active and not oco_done:
            hit_tp = lo <= 12 <= hi
            hit_sl = lo <= -1 <= hi
            if hit_tp and hit_sl:
                # Choose whichever level is closer to cur_off along this segment.
                if abs(12 - cur_off) < abs(-1 - cur_off):
                    exp_fills.append(["tp", -side * 2, _fill_px(12)])
                else:
                    exp_fills.append(["sl", -side * 2, _fill_px(-1)])
                pos_open = 0
                oco_done = True
            elif hit_tp:
                exp_fills.append(["tp", -side * 2, _fill_px(12)])
                pos_open = 0
                oco_done = True
            elif hit_sl:
                exp_fills.append(["sl", -side * 2, _fill_px(-1)])
                pos_open = 0
                oco_done = True
        cur_off = nxt_off

    exp_pos = sum(q for _, q, _ in exp_fills)
    exp_eq = 1000 + sum((100 - p) * q - abs(q) * p / 256 for _, q, p in exp_fills)

    got = {
        "fills": [[f.order_id, int(f.signed_qty), int(f.price)] for f in out.fills],
        "final_pos": int(out.positions.iloc[-1, 0]),
        "equity": float(out.equity.iloc[-1]),
    }
    exp = {
        "fills": exp_fills,
        "final_pos": exp_pos,
        "equity": float(exp_eq),
    }
    assert _first_diff(got, exp) is None

    # Mutation preserving final_pos / NAV? Flip break qty order on real got if >=2 fills.
    bad = deepcopy(got)
    bad["fills"][0][2] += 1
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG416",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "version": version, "side": side, "path": path, "open3_off": open3_off},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("retrace", [False, True])
def test_ag416_h2_reg_gap_linked_orders_baseline(request, backend: str, retrace: bool):
    side = 1
    frame = _market(FLAT, FLAT, candle(side, 11, 16, 4 if retrace else 6, 7), candle(side, -4), FLAT)
    orders = [
        _command(frame, 1, "break", side=OrderSide.BUY, kind=OrderType.STOP_LIMIT, qty=2, trigger_price=104, price=105)
    ]
    opts = dict(
        side=OrderSide.SELL, qty=2, reduce_only=True,
        parent_order_id="break", activation_policy="on_parent_full_fill", oco_group_id="child",
    )
    orders += [
        _command(frame, 1, "tp", kind=OrderType.LIMIT, price=112, **opts),
        _command(frame, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=99, **opts),
    ]
    out = _run(frame, orders, 5, backend, "OLHC", capacity=(0, 0, 5, 5, 5), fee=1 / 256)
    expected = [("break", 2, 105 if retrace else 96), ("tp" if retrace else "sl", -2, 112 if retrace else 96)]
    assert [(f.order_id, f.signed_qty, f.price) for f in out.fills] == expected
    _record(
        {
            "round": "AG416",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "retrace": retrace},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [-1, 1])
def test_ag416_h3_no_retrace_cannot_use_stale_bar2_extreme(request, backend: str, side: int):
    entry, exit_side = (OrderSide.BUY, OrderSide.SELL) if side > 0 else (OrderSide.SELL, OrderSide.BUY)
    frame = _market(FLAT, FLAT, candle(side, 11, 16, 6, 7), candle(side, -4), FLAT)
    orders = [
        _command(
            frame, 1, "break", side=entry, kind=OrderType.STOP_LIMIT, qty=2,
            trigger_price=100 + side * 4, price=100 + side * 5,
        )
    ]
    opts = dict(
        side=exit_side, qty=2, reduce_only=True,
        parent_order_id="break", activation_policy="on_parent_full_fill", oco_group_id="child",
    )
    orders += [
        _command(frame, 1, "tp", kind=OrderType.LIMIT, price=100 + side * 12, **opts),
        _command(frame, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=100 - side, **opts),
    ]
    out = _run(frame, orders, 5, backend, "OLHC", capacity=(0, 0, 2, 5, 5), fee=1 / 256)
    open3 = 100 - 4 * side
    assert [(f.order_id, f.signed_qty, f.price) for f in out.fills] == [
        ("break", side * 2, open3),
        ("sl", -side * 2, open3),
    ]
    _record(
        {
            "round": "AG416",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend, "side": side},
            "expected": "no_retrace_waits_for_bar3_no_stale_tp",
        }
    )
