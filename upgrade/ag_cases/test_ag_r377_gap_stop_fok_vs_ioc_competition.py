"""AG377 independent audit: Gap stop competition — two reduce-only stops compete
for tight Open capacity (`budget in (1, 2)`) after an adverse opening gap
(`-10`). Toggles ONLY the leading STOP_MARKET's TIF between `FOK` (all-or-none,
fails at `budget=1`, expires immediately) and `IOC` (takes `1`, cancels
remainder), varying ONLY bar-2 recovery (`-4` vs `-3`) against a resting
`GTC` `STOP_LIMIT` follower (`limit=-3`). Checks exact fills, remaining qty on
retouch, expired working_qty, fees, and equity.

Hypotheses:
  - H1 [new, ENGINE] (32 cases): backend in ("python", "rust"), side in (-1, 1),
    first_tif in (TimeInForce.FOK, TimeInForce.IOC), budget in (1, 2),
    recovery in (-4, -3) at version=4, fee=1/128.
  - H2 [regression, ENGINE] (4 cases): reference `test_stop_through_gap_and_recovery`
    subset (backend in ("python", "rust"), side in (-1, 1), limit=True, budget=1, recovery=-3).
  - H3 [new, GUARD] (4 cases): `budget=1, first_tif=FOK` vs `IOC` at `recovery=-4`:
    `lead` has `working_qty == 0` and fills `0` (`FOK`) vs `1` (`IOC`), never
    stealing bar 3 capacity from `follower`.

Seed: 20261377.
Route: QuantBTEndpoint.event_driven_chronological (V4, python/rust).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderSide, OrderType, TimeInForce
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run

SEED = 20261377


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


def _run_comp_case(backend: str, side: int, first_tif: TimeInForce, budget: int, recovery: int):
    data = _market(
        FLAT, FLAT,
        candle(side, -10, -13, recovery, -6),
        candle(side, 3, 5, -2, 0),
        FLAT,
    )
    enter, leave = (OrderSide.BUY, OrderSide.SELL) if side == 1 else (OrderSide.SELL, OrderSide.BUY)
    lead_qty = 2
    orders = [
        _command(data, 1, "entry", qty=3, side=enter),
        _command(
            data, 1, "lead", qty=lead_qty, side=leave, reduce_only=True,
            kind=OrderType.STOP_MARKET, trigger_price=100 - 4 * side, tif=first_tif,
        ),
        _command(
            data, 1, "follower", qty=2, side=leave, reduce_only=True,
            kind=OrderType.STOP_LIMIT, trigger_price=100 - 4 * side, price=100 - 3 * side,
            tif=TimeInForce.GTC,
        ),
    ]
    out = _run(data, orders, 4, backend, capacity=(0, 3, budget, 3, 3), fee=1 / 128)
    open_px = 100 - 10 * side
    lim_px = 100 - 3 * side
    rebound_px = 100 + 3 * side

    # At Open=-10: lead triggers and sees `budget`.
    if first_tif is TimeInForce.FOK:
        lead_fill = lead_qty if budget >= lead_qty else 0
    else:
        lead_fill = min(lead_qty, budget)
    rem_budget = budget - lead_fill
    rem_pos = 3 - lead_fill
    foll_bar2 = min(2, rem_pos, rem_budget) if recovery >= -3 else 0
    foll_bar3 = min(2 - foll_bar2, rem_pos - foll_bar2)

    exp_fills = [["entry", 3.0, 100.0]]
    if lead_fill:
        exp_fills.append(["lead", float(lead_fill), float(open_px)])
    if foll_bar2:
        exp_fills.append(["follower", float(foll_bar2), float(lim_px)])
    if foll_bar3:
        exp_fills.append(["follower", float(foll_bar3), float(rebound_px)])
    exp_pos = float(side * (3 - lead_fill - foll_bar2 - foll_bar3))
    exp_fees = sum(q * p for _, q, p in exp_fills) / 128.0
    exp_pnl = side * (
        lead_fill * (open_px - 100.0)
        + foll_bar2 * (lim_px - 100.0)
        + foll_bar3 * (rebound_px - 100.0)
    )
    exp_eq = 1000.0 + exp_pnl - exp_fees
    audit = _commands(out)

    got = {
        "fills": [[str(f.order_id), round(float(f.qty), 8), round(float(f.price), 8)] for f in out.fills],
        "lead_working": round(float(audit.loc["lead", "working_qty"]), 8),
        "follower_working": round(float(audit.loc["follower", "working_qty"]), 8),
        "terminal_pos": round(float(out.positions.iloc[-1, 0]), 8),
        "fees": round(float(out.fees.sum()), 8),
        "equity": round(float(out.equity.iloc[-1]), 8),
    }
    exp = {
        "fills": exp_fills,
        "lead_working": 0.0,
        "follower_working": 0.0,
        "terminal_pos": round(exp_pos, 8),
        "fees": round(exp_fees, 8),
        "equity": round(exp_eq, 8),
    }
    return got, exp


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("first_tif", [TimeInForce.FOK, TimeInForce.IOC])
@pytest.mark.parametrize("budget", [1, 2])
@pytest.mark.parametrize("recovery", [-4, -3])
def test_ag377_h1_fok_vs_ioc_lead_at_gap_open(
    request, backend: str, side: int, first_tif: TimeInForce, budget: int, recovery: int
):
    got, exp = _run_comp_case(backend, side, first_tif, budget, recovery)
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fees"] += 0.25
    assert _first_diff(bad, exp) == "fees"

    _record(
        {
            "round": "AG377",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "backend": backend, "side": side,
                "first_tif": first_tif.name, "budget": budget, "recovery": recovery,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [-1, 1])
def test_ag377_h2_reg_single_stop_through_gap_baseline(request, backend: str, side: int):
    data = _market(FLAT, FLAT, candle(side, -10, -13, -3, -6), candle(side, 3, 5, -2, 0), FLAT)
    enter, leave = (OrderSide.BUY, OrderSide.SELL) if side == 1 else (OrderSide.SELL, OrderSide.BUY)
    orders = [
        _command(data, 1, "entry", qty=3, side=enter),
        _command(
            data, 1, "exit", qty=3, side=leave, reduce_only=True,
            kind=OrderType.STOP_LIMIT, trigger_price=100 - 4 * side, price=100 - 3 * side,
        ),
    ]
    out = _run(data, orders, 4, backend, capacity=(0, 3, 1, 3, 3), fee=1 / 128)
    assert [(f.order_id, f.qty, f.price) for f in out.fills] == [
        ("entry", 3, 100), ("exit", 1, 100 - 3 * side), ("exit", 2, 100 + 3 * side),
    ]
    assert out.positions.iloc[-1, 0] == 0
    _record(
        {
            "round": "AG377",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "side": side},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("first_tif", [TimeInForce.FOK, TimeInForce.IOC])
def test_ag377_h3_lead_tif_expires_without_stealing_bar3(request, backend: str, first_tif: TimeInForce):
    got, exp = _run_comp_case(backend, 1, first_tif, 1, -4)
    assert _first_diff(got, exp) is None
    assert got["lead_working"] == 0.0
    lead_qty = sum(q for oid, q, _ in got["fills"] if oid == "lead")
    assert lead_qty == (0.0 if first_tif is TimeInForce.FOK else 1.0)
    _record(
        {
            "round": "AG377",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend, "first_tif": first_tif.name},
            "expected": "lead_expires_on_bar2",
        }
    )
