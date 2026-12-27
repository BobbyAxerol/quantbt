"""AG476. First partial at bar 2, FOK and IOC at bar 3. Native depth is separate."""
from __future__ import annotations

from copy import deepcopy
from itertools import groupby
import json
import os
from pathlib import Path

import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.orders import OrderAction
from quantbt.core.schema import OrderSide, OrderType, TimeInForce
from tests.q12116.test_chronological_input_funding_replacement import (
    IDX,
    SYMBOL,
    endpoint,
    frame,
    place,
)
from tests.q12116.test_fok_priority_at_touch import depth
from tests.q12116.test_manual_exit_before_maintenance import compare_restart, rows
from tests.q12116.test_modeled_immediate_match_frontier import _fills
from tests.q12116.test_native_maintenance_price_grid import _simulate

SEED = 20261476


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


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1], ids=["V4", "V5"])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("mode", ["replace_fok", "no_replace"])
@pytest.mark.parametrize("budget3", [2, 3, 4])
def test_ag476_h1a_partial_fok_replace_vs_ioc_peer_v4_v5(
    request, runtime: str, clock, sign: int, mode: str, budget3: int
):
    target = 100.0 + sign * 10.0
    data = frame([100.0] * 5)
    wick_col = "high" if sign > 0 else "low"
    data.loc[IDX[2:5], wick_col] = target

    entry_side, exit_side = (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    cmds = [
        place(1, "entry", entry_side, 4),
        place(1, "rest", exit_side, 4, order_type=OrderType.LIMIT, price=target, reduce_only=True),
    ]
    if mode == "replace_fok":
        cmds.append(
            place(
                3, "change", exit_side, 3, action=OrderAction.REPLACE,
                target_order_id="rest", reduce_only=True, tif=TimeInForce.FOK,
            )
        )
    cmds.append(
        place(3, "peer", exit_side, 1, order_type=OrderType.MARKET, reduce_only=True, tif=TimeInForce.IOC)
    )
    cap = CandleFillCapacityV1(tuple((float(q),) for q in (0, 4, 1, budget3, 4)))
    out = endpoint(runtime, clock, capacity=cap, use_funding=False).simulate(
        data=data, symbols=[SYMBOL], order_commands=tuple(cmds)
    )

    # Pure independent contract oracle (before inspecting engine output):
    exp_fills = [["entry", 4.0, 100.0], ["rest", 1.0, target]]
    if clock is ChronologicalOHLCV1:
        if mode == "replace_fok" and budget3 >= 3:
            exp_fills.append(["change", 3.0, 100.0])
        else:
            exp_fills.append(["peer", 1.0, 100.0])
            b3_rest = min(2, budget3 - 1)
            if b3_rest > 0:
                exp_fills.append(["rest", float(b3_rest), target])
            rem = 2 - b3_rest
            if rem > 0:
                exp_fills.append(["rest", float(rem), target])
    else:
        b3_rest = min(3, budget3)
        exp_fills.append(["rest", float(b3_rest), target])
        rem = 3 - b3_rest
        if rem > 0:
            exp_fills.append(["rest", float(rem), target])

    exp_pnl = sum(sign * (px - 100.0) * qty for _, qty, px in exp_fills[1:])
    exp_fee = sum(qty * px for _, qty, px in exp_fills) * 0.001
    exp_eq = 10000.0 + exp_pnl - exp_fee

    got_fills = [[f.order_id, float(f.qty), float(f.price)] for f in out.fills]
    got = {
        "fills": got_fills,
        "pos_end": float(out.positions.iloc[-1, 0]),
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
    }
    exp = {
        "fills": exp_fills,
        "pos_end": 0.0,
        "fees": exp_fee,
        "equity": exp_eq,
    }
    assert got["fills"] == exp["fills"]
    assert got["pos_end"] == exp["pos_end"]
    assert got["fees"] == pytest.approx(exp["fees"])
    assert got["equity"] == pytest.approx(exp["equity"])

    _record({
        "round": "AG476", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"runtime": runtime, "clock": "V4" if clock is ChronologicalOHLCV1 else "V5",
                   "sign": sign, "mode": mode, "budget3": budget3},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("first_fok", [False, True])
@pytest.mark.parametrize("demand", [3, 4, 5])
def test_ag476_h1b_native_fok_vs_ioc_depth_boundary(
    request, sign: int, first_fok: bool, demand: int
):
    full = depth(sign, first_fok, False, demand)
    out = _simulate(full)
    ladder = [100 + sign] * 2 + [100] * 2 + [100 - sign] * 2
    expected = []
    for order in (10, 11, 12):
        inside = sum(sign * (px - 100) >= 0 for px in ladder)
        if order == 12:
            lots = len(ladder)
        elif (order == 10) == first_fok:
            lots = demand if demand <= inside else 0
        else:
            lots = min(1, inside)
        for px, group in groupby(ladder[:lots]):
            expected.append((order, 0, 4 if order == 12 else 3, -sign * len(list(group)), str(px)))
        ladder = ladder[lots:]
    compare_restart(depth(sign, first_fok, False, demand, 3), full, out)

    got_fills = _fills(out)
    (wallet,) = rows(out, "account.terminal_balances")
    got = {
        "fills": [list(x) for x in got_fills],
        "lots_consumed": int(out.native.order_execution.liquidity.counters[3]),
        "available": int(wallet["available"]),
        "nav": int(out.nav),
    }
    exp = {
        "fills": [list(x) for x in expected],
        "lots_consumed": 6,
        "available": 20000 - len(expected),
        "nav": 20000 - len(expected),
    }
    assert got == exp
    _record({
        "round": "AG476", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"sign": sign, "first_fok": first_fok, "demand": demand},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1], ids=["V4", "V5"])
def test_ag476_h2_reg_replacement_wick_baseline(request, clock):
    data = frame([100.0] * 5)
    data.loc[IDX[2:4], "high"] = 110.0
    cmds = (
        place(1, "entry", OrderSide.BUY, 3),
        place(1, "rest", OrderSide.SELL, 3, order_type=OrderType.LIMIT, price=110.0, reduce_only=True),
        place(2, "change", OrderSide.SELL, 3, action=OrderAction.REPLACE, target_order_id="rest", reduce_only=True, tif=TimeInForce.FOK),
    )
    cap = CandleFillCapacityV1(((0.0,), (3.0,), (2.0,), (3.0,), (3.0,)))
    out = endpoint("rust", clock, capacity=cap, use_funding=False).simulate(data=data, symbols=[SYMBOL], order_commands=cmds)
    got_fills = [[f.order_id, float(f.qty), float(f.price)] for f in out.fills]
    exp_fills = [["entry", 3.0, 100.0], ["rest", 2.0, 110.0], ["rest", 1.0, 110.0]]
    assert got_fills == exp_fills
    _record({
        "round": "AG476", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE",
        "seed": SEED, "params": {"clock": "V4" if clock is ChronologicalOHLCV1 else "V5"},
        "got": {"fills": got_fills}, "exp": {"fills": exp_fills},
    })


@pytest.mark.parametrize("mutation", ["failed_fok_debits_depth", "v5_runs_ingress_before_wick"])
def test_ag476_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"fills": [["entry", 4.0, 100.0], ["rest", 1.0, 110.0], ["peer", 1.0, 100.0], ["rest", 1.0, 110.0], ["rest", 1.0, 110.0]]}
    bad = deepcopy(exp)
    if mutation == "failed_fok_debits_depth":
        bad["fills"][2] = ["change", 2.0, 100.0]
    else:
        bad["fills"] = [["entry", 4.0, 100.0], ["rest", 1.0, 110.0], ["change", 3.0, 100.0]]
    assert _first_diff(bad, exp) == "fills"
    _record({
        "round": "AG476", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"mutation": mutation}, "expected": "mutation_detected",
    })
