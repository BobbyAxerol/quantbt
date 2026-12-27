"""AG376 independent audit: Gap skips stop-entry and its limit, then child TP/SL
sees only remaining ticks. Moves retrace recovery across the exact entry limit
(`5` = exact touch vs `6` = 1 tick short!) AND moves TP to a level already
passed at `Open=111` (`tp_offset=8 -> 108` vs `tp_offset=12 -> 112`) so the
test verifies TP cannot retroactively fill on pre-entry extremes (`OHLC` long /
`OLHC` short).

Hypotheses:
  - H1 [new, ENGINE] (32 cases): backend in ("python", "rust"), side in (-1, 1),
    path in ("OHLC", "OLHC"), recovery in (5, 6), tp_offset in (8, 12) at
    version=4, depth=4, fee=1/256. Asserts exact fills (order_id, signed_qty,
    price), owner/position, fees, equity, plus real-got single-field mutation.
  - H2 [regression, ENGINE] (8 cases): reference `recovery=4, tp_offset=12`
    matching `test_gap_linked_orders.py` across backend/side/path (depth=5).
  - H3 [new, GUARD] (4 cases): when TP (`tp_offset=8`) was already passed on
    the pre-entry leg (`OHLC` long / `OLHC` short), `tp` fill count MUST be 0
    even though bar high/low crossed `tp` twice.

Seed: 20261376.
Route: QuantBTEndpoint.event_driven_chronological (V4, python/rust).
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

SEED = 20261376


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


def _run_case(backend: str, version: int, side: int, path: str, depth: int, recovery: int, tp_offset: int):
    entry, exit_side = (OrderSide.BUY, OrderSide.SELL) if side > 0 else (OrderSide.SELL, OrderSide.BUY)
    frame = _market(
        FLAT,
        FLAT,
        candle(side, 11, 16, recovery, 7),
        candle(side, -4),
        FLAT,
    )
    tp_px = 100 + side * tp_offset
    sl_px = 100 - side
    entry_limit = 100 + side * 5
    orders = [
        _command(
            frame, 1, "break", side=entry, kind=OrderType.STOP_LIMIT,
            qty=2, trigger_price=100 + side * 4, price=entry_limit,
        ),
    ]
    opts = dict(
        side=exit_side, qty=2, reduce_only=True,
        parent_order_id="break", activation_policy="on_parent_full_fill", oco_group_id="child",
    )
    orders += [
        _command(frame, 1, "tp", kind=OrderType.LIMIT, price=tp_px, **opts),
        _command(frame, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=sl_px, **opts),
    ]
    out = _run(frame, orders, version, backend, path, capacity=(0, 0, depth, 5, 5), fee=1 / 256)

    retrace = recovery <= 5
    open3 = 100 - 4 * side
    profit_first = (path == "OLHC") == (side > 0)
    taken = min(2, depth - 2) if (profit_first and retrace) else 0
    exp_fills = [["break", side * 2, float(entry_limit if retrace else open3)]]
    if taken:
        exp_fills.append(["tp", -side * taken, float(tp_px)])
    else:
        exp_fills.append(["sl", -side * 2, float(open3)])
    exp_pos = sum(q for _, q, _ in exp_fills)
    exp_fee = sum(abs(q) * p for _, q, p in exp_fills) / 256.0
    exp_eq = 1000.0 + sum((100.0 - p) * q - abs(q) * p / 256.0 for _, q, p in exp_fills)

    got = {
        "fills": [[str(f.order_id), int(f.signed_qty), round(float(f.price), 8)] for f in out.fills],
        "terminal_pos": int(out.positions.iloc[-1, 0]),
        "fees": round(float(out.fees.sum()), 8),
        "equity": round(float(out.equity.iloc[-1]), 8),
        "child_owners": sorted({str(f.order_id) for f in out.fills if f.order_id != "break"}),
    }
    exp = {
        "fills": exp_fills,
        "terminal_pos": int(exp_pos),
        "fees": round(exp_fee, 8),
        "equity": round(exp_eq, 8),
        "child_owners": ["tp"] if taken else ["sl"],
    }
    return got, exp


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("recovery", [5, 6])
@pytest.mark.parametrize("tp_offset", [8, 12])
def test_ag376_h1_limit_boundary_and_prepassed_tp(
    request, backend: str, side: int, path: str, recovery: int, tp_offset: int
):
    got, exp = _run_case(backend, 4, side, path, 4, recovery, tp_offset)
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][0][2] += 1.0
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG376",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "backend": backend, "version": 4, "side": side,
                "path": path, "depth": 4, "recovery": recovery, "tp_offset": tp_offset,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_ag376_h2_reg_gap_linked_baseline(request, backend: str, side: int, path: str):
    got, exp = _run_case(backend, 4, side, path, 5, 4, 12)
    assert _first_diff(got, exp) is None
    _record(
        {
            "round": "AG376",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "side": side, "path": path},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [-1, 1])
def test_ag376_h3_prepassed_tp_cannot_fill_retroactively(request, backend: str, side: int):
    # Extreme leg runs first: OHLC for long (H=116 before L=105), OLHC for short (L=84 before H=95).
    path = "OHLC" if side > 0 else "OLHC"
    got, exp = _run_case(backend, 4, side, path, 4, 5, 8)
    assert _first_diff(got, exp) is None
    assert got["child_owners"] == ["sl"]
    assert all(row[0] != "tp" for row in got["fills"])
    _record(
        {
            "round": "AG376",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend, "side": side, "path": path},
            "expected": "no_retroactive_tp_fill",
        }
    )
