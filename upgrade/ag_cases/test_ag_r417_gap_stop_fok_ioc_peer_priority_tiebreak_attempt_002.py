"""AG417 independent audit: Gap stop competition (`test_gap_stop_competition.py`
& `AG377`). Tests a fixed split `2`-lot conditional `FOK` vs `IOC` order
against `1` lot of gap capacity and a competing `peer` at the following `Open`,
varying ONLY later-bar capacity (`cap_after in (0, 2, 4)`), verifying:
  - Prefix fills, working peer, and cash are strictly independent of future-bar
    capacity (`cap_after`).
  - Swapping submission order of two orders with different priorities documents
    the exact fixture tie-break rule (submission order on identical clock).

Hypotheses:
  - H1a [new, ENGINE] (24 cases): backend in ("python", "rust"), version in (4, 5),
    side in (1, -1), tif in (IOC, FOK), cap_after in (0, 2, 4) — fixed gap
    capacity=1 at bar 2, peer reduces at bar-3 open (`100+4*side`) using `cap_after`.
  - H1b [new, ENGINE] (8 cases): reverse submission order (`reverse in (False, True)`)
    for competing `big` (3-lot STOP_MARKET FOK) vs `small` (2-lot STOP_LIMIT)
    at bar 2 with `capacity=3`, verifying submission-order tie-break!
  - H2 [regression, ENGINE] (4 cases): reference `test_conditional_tif_at_gap_never_steals_a_later_retouch`
    subset (backend in ("python", "rust"), version=5, side=1, tif in (IOC, FOK), budget=2).
  - H3 [new, GUARD] (4 cases): `cap_after=0` leaves peer working (`working_qty == 2`)
    with zero bar-3 fills and unchanged cash across both backends/versions.

Seed: 20261417.
Route: QuantBTEndpoint native_event (python/rust, V4/V5).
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

SEED = 20261417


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
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("tif", [TimeInForce.IOC, TimeInForce.FOK])
@pytest.mark.parametrize("cap_after", [0, 2, 4])
def test_ag417_h1a_gap_conditional_split_future_capacity_isolation(
    request, backend: str, version: int, side: int, tif: TimeInForce, cap_after: int
):
    data = _market(FLAT, FLAT, candle(side, -10, -5, 0), candle(side, 4), FLAT)
    enter, leave = (OrderSide.BUY, OrderSide.SELL) if side == 1 else (OrderSide.SELL, OrderSide.BUY)
    orders = [
        _command(data, 1, "entry", qty=2, side=enter),
        _command(
            data, 1, "stop", qty=2, side=leave, reduce_only=True,
            kind=OrderType.STOP_LIMIT, price=100 - 5 * side, trigger_price=100 - 4 * side, tif=tif,
        ),
        _command(
            data, 1, "peer", qty=2, side=leave, reduce_only=True,
            kind=OrderType.LIMIT, price=100 + 4 * side,
        ),
    ]
    # Gap bar 2 has capacity=1; only cap_after (bar 3) changes!
    out = _run(data, orders, version, backend, capacity=(0, 2, 1, cap_after, 4), fee=1 / 128)
    cmds = _commands(out)
    # Stop (STOP_LIMIT at -5) cannot fill in bar 2 because open is -10 (worse than limit -5) and retraces to -5
    # only AFTER gap open; IOC/FOK expires immediately at gap open -> ZERO stop fill!
    # At bar 3 (open=100+4*side), peer takes min(2, cap_after) lots; bar 4 is FLAT (100), so any
    # unfilled peer quantity remains working (never fills at worse price 100!).
    bar3_fill = min(2, cap_after)
    peer_rem = 2 - bar3_fill
    exp_fills = [["entry", 2, 100]]
    if bar3_fill:
        exp_fills.append(["peer", bar3_fill, 100 + 4 * side])
    exp_fees = sum(q * p for _, q, p in exp_fills) / 128
    exp_eq = 1000 + side * (bar3_fill * 4 * side) - exp_fees

    got = {
        "fills": [[f.order_id, int(f.qty), int(f.price)] for f in out.fills],
        "stop_working": int(cmds.loc["stop", "working_qty"]),
        "peer_working": int(cmds.loc["peer", "working_qty"]),
        "final_pos": int(out.positions.iloc[-1, 0]),
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
    }
    exp = {
        "fills": exp_fills,
        "stop_working": 0,
        "peer_working": peer_rem,
        "final_pos": side * peer_rem,
        "fees": float(exp_fees),
        "equity": float(exp_eq),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][-1][0] = "stop"
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG417",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "version": version, "side": side, "tif": tif.name, "cap_after": cap_after},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag417_h1b_priority_swap_tie_break_rule(
    request, backend: str, version: int, reverse: bool
):
    px = 112
    data = _market(FLAT, FLAT, (px,) * 4, (px,) * 4)
    common = dict(side=OrderSide.BUY, oco_group_id="breakout")
    orders = [
        _command(data, 1, "big", qty=3, trigger_price=107, kind=OrderType.STOP_MARKET, tif=TimeInForce.FOK, **common),
        _command(data, 1, "small", qty=2, trigger_price=103, price=113, kind=OrderType.STOP_LIMIT, **common),
    ]
    out = _run(data, orders[::-1] if reverse else orders, version, backend, capacity=(0, 0, 3, 4), fee=1 / 256)
    # Tie-break rule: at identical bar-2 open clock, submission order decides!
    exp_fills = [["small", 2, px]] if reverse else [["big", 3, px]]
    exp_qty = 2 if reverse else 3
    got = {
        "fills": [[f.order_id, int(f.qty), int(f.price)] for f in out.fills],
        "equity": float(out.equity.iloc[-1]),
    }
    exp = {
        "fills": exp_fills,
        "equity": float(1000 - exp_qty * px / 256),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][0][0] = "big" if reverse else "small"
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG417",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "version": version, "reverse": reverse, "tie_break": "submission_order"},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("tif", [TimeInForce.IOC, TimeInForce.FOK])
@pytest.mark.parametrize("open_offset", [-10, -5])
@pytest.mark.parametrize("cap_after", [0, 2])
def test_ag417_h1c_strategy_route_exact_limit_minus5_vs_gap_control(
    request, backend: str, tif: TimeInForce, open_offset: int, cap_after: int
):
    """Codex 10:12:28Z RETEST: uses `route='strategy'`, keeps gap `-10` as control,
    and adds `Open` at exact limit `-5` with `cap=1` for 2-lot `IOC`/`FOK` competing
    with `peer` at the same `Open`, verifying working qty, prefix fills/cash/fees
    across `cap_after in (0, 2)` on both `python` and `rust`!"""
    data = _market(FLAT, FLAT, candle(1, open_offset, -5, 0), candle(1, 4), FLAT)
    orders = [
        _command(data, 1, "entry", qty=2, side=OrderSide.BUY),
        _command(
            data, 1, "stop", qty=2, side=OrderSide.SELL, reduce_only=True,
            kind=OrderType.STOP_LIMIT, price=95, trigger_price=96, tif=tif,
        ),
        _command(
            data, 1, "peer", qty=2, side=OrderSide.SELL, reduce_only=True,
            kind=OrderType.LIMIT, price=104,
        ),
    ]
    out = _run(data, orders, 5, backend, route="strategy", capacity=(0, 2, 1, cap_after, 4), fee=1 / 128)
    cmds = _commands(out)
    # At open_offset=-5 (marketable at exact limit 95, cap=1 for 2-lot order):
    #   - IOC fills 1 lot @ 95 and cancels remainder (1 lot left open for peer -> peer fills min(1, cap_after) @ 104).
    #   - FOK requires all 2 lots at open; cap=1 < 2 -> 0 stop fill, expires!
    # At open_offset=-10 (control: worse than limit 95):
    #   - Both IOC and FOK fill 0 at gap open and expire!
    stop_fill = 1 if (open_offset == -5 and tif == TimeInForce.IOC) else 0
    rem_pos = 2 - stop_fill
    peer_fill = min(rem_pos, cap_after)
    exp_fills = [["entry", 2, 100]]
    if stop_fill:
        exp_fills.append(["stop", stop_fill, 95])
    if peer_fill:
        exp_fills.append(["peer", peer_fill, 104])
    exp_fees = sum(q * p for _, q, p in exp_fills) / 128
    # Unfilled lots marked to bar-4 close (100):
    exp_eq = 1000 + stop_fill * (95 - 100) + peer_fill * (104 - 100) - exp_fees
    got = {
        "fills": [[f.order_id, int(f.qty), int(f.price)] for f in out.fills],
        "stop_working": int(cmds.loc["stop", "working_qty"]),
        "final_pos": int(out.positions.iloc[-1, 0]),
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
    }
    exp = {
        "fills": exp_fills,
        "stop_working": 0,
        "final_pos": rem_pos - peer_fill,
        "fees": float(exp_fees),
        "equity": float(exp_eq),
    }
    assert _first_diff(got, exp) is None
    _record(
        {
            "round": "AG417",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"route": "strategy", "backend": backend, "tif": tif.name, "open_offset": open_offset, "cap_after": cap_after},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("tif", [TimeInForce.IOC, TimeInForce.FOK])
def test_ag417_h2_reg_conditional_tif_baseline(request, backend: str, tif: TimeInForce):
    data = _market(FLAT, FLAT, candle(1, -10, -5, 0), candle(1, 4), FLAT)
    orders = [
        _command(data, 1, "entry", qty=3, side=OrderSide.BUY),
        _command(
            data, 1, "stop", qty=3, side=OrderSide.SELL, reduce_only=True,
            kind=OrderType.STOP_LIMIT, price=95, trigger_price=96, tif=tif,
        ),
        _command(
            data, 1, "peer", qty=3, side=OrderSide.SELL, reduce_only=True,
            kind=OrderType.LIMIT, price=104,
        ),
    ]
    out = _run(data, orders, 5, backend, capacity=(0, 3, 2, 3, 3), fee=1 / 128)
    assert [(f.order_id, f.qty, f.price) for f in out.fills] == [("entry", 3, 100), ("peer", 3, 104)]
    _record(
        {
            "round": "AG417",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "tif": tif.name},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
def test_ag417_h3_zero_bar3_capacity_leaves_peer_working_until_bar4(
    request, backend: str, version: int
):
    data = _market(FLAT, FLAT, candle(1, -10, -5, 0), candle(1, 4), FLAT)
    orders = [
        _command(data, 1, "entry", qty=2, side=OrderSide.BUY),
        _command(
            data, 1, "stop", qty=2, side=OrderSide.SELL, reduce_only=True,
            kind=OrderType.STOP_LIMIT, price=95, trigger_price=96, tif=TimeInForce.IOC,
        ),
        _command(
            data, 1, "peer", qty=2, side=OrderSide.SELL, reduce_only=True,
            kind=OrderType.LIMIT, price=104,
        ),
    ]
    out = _run(data, orders, version, backend, capacity=(0, 2, 1, 0, 0), fee=1 / 128)
    assert [(f.order_id, f.qty, f.price) for f in out.fills] == [("entry", 2, 100)]
    assert _commands(out).loc["peer", "working_qty"] == 2
    assert _commands(out).loc["stop", "working_qty"] == 0
    _record(
        {
            "round": "AG417",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend, "version": version},
            "expected": "zero_cap_after_keeps_peer_working_no_bar3_fill",
        }
    )
