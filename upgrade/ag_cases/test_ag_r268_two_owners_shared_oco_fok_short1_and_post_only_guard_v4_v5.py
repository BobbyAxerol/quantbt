"""AG268 independent audit: Two owners sharing the SAME `oco_group_id` name on
one symbol; one owner's REPLACE is rejected by FOK short-1-lot (V4/V5 Python/Rust)
while exact-fit control fills ahead of the peer's IOC. Separate native Q121 run
tests crossing `post_only=True` placement against a resting GTC + peer IOC, and
candle metadata guard rejects `post_only`.

Hypotheses:
  - H1 [ENGINE] (V4 & V5, Python & Rust): Owners `alpha` and `beta` (swapped when
    `swap=True`) share `oco_group_id="shared_oco"` on `"X"`. Bar 1 opens 3 lots
    (first owner) and 2 lots (second owner), each with TP/SL in `shared_oco`.
    Bar 2 (`capacity=budget in (2, 3)`): first owner submits REPLACE (`FOK`, qty=3)
    ahead of second owner's reduce-only IOC (`qty=1`). Bar 3 moves to `px`.
    * `budget=2` (short 1 lot): REPLACE fails (`fill_qty==0`), original 3 lots &
      priority/OCO intact, second owner's IOC fills 1 lot at bar 2, bar 3 closes
      3 (first) + 1 (second) independently (no cross-owner OCO leak!).
    * `budget=3` (exact fit): REPLACE fills 3 lots at bar 2 ahead of peer IOC
      (0 lots), canceling ONLY first owner's SL while second owner's 2 lots
      survive to close on bar 3!
  - H2 [ENGINE] (Separate native Q121 run explicitly noted): Resting GTC (id=10,
    qty=2, px=100) + crossing `post_only=True` order (id=11, px=100) + peer IOC
    (id=12, qty=1, px=100) on the same book. Crossing `post_only` is rejected
    without consuming depth or cancelling GTC #10; GTC #10 keeps priority ahead
    of peer IOC #12.
  - H3 [GUARD]: Candle `OrderCommand(..., metadata={"post_only": True})` raises
    `NotImplementedError("post_only cannot be enforced through candle order metadata")`.

Seed: 20261268.
Routes: QuantBTEndpoint.event_driven_chronological (V4/V5 python/rust) +
        QuantBTEndpoint.fill_replay (separate native post_only run H2).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderCommand, OrderSide, OrderType, TimeInForce
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import (
    book_event as _book_event,
    place as _depth_place,
    request as _depth_request,
    run as _depth_run,
)
from tests.q12116.test_r3_b_chronology import _command, _commands, _market, _run

SEED = 20261268


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    if len(got["fills"]) != len(exp["fills"]):
        return ("fills_len", len(got["fills"]), len(exp["fills"]))
    for i, (gf, ef) in enumerate(zip(got["fills"], exp["fills"], strict=True)):
        for k in ("order_id", "strategy_id", "qty", "price"):
            if gf[k] != ef[k]:
                return (i, k)
    for k in ("terminal_pos", "fees", "equity", "rep_fill_qty"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("budget", [2, 3])
@pytest.mark.parametrize("profit", [True, False])
@pytest.mark.parametrize("swap", [False, True])
def test_ag268_h1_two_owners_shared_oco_fok_short1_vs_exact_fit(
    version: int, backend: str, sign: int, budget: int, profit: bool, swap: bool
):
    o1, o2 = ("beta", "alpha") if swap else ("alpha", "beta")
    px = 100 + sign * (12 if profit else -10)
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, px, px)])
    opening, closing = (
        (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    )
    common1 = dict(side=closing, qty=3.0, reduce_only=True, oco_group_id="shared_oco", strategy_id=o1)
    common2 = dict(side=closing, qty=2.0, reduce_only=True, oco_group_id="shared_oco", strategy_id=o2)
    orders = [
        _command(data, 1, "e1", side=opening, qty=3.0, strategy_id=o1),
        _command(data, 1, "tp1", kind=OrderType.LIMIT, price=100 + sign * 10, **common1),
        _command(data, 1, "sl1", kind=OrderType.STOP_MARKET, trigger_price=100 - sign * 5, **common1),
        _command(data, 1, "e2", side=opening, qty=2.0, strategy_id=o2),
        _command(data, 1, "tp2", kind=OrderType.LIMIT, price=100 + sign * 10, **common2),
        _command(data, 1, "sl2", kind=OrderType.STOP_MARKET, trigger_price=100 - sign * 5, **common2),
        _command(
            data,
            2,
            "rep1",
            action=OrderAction.REPLACE,
            target_order_id="tp1",
            tif=TimeInForce.FOK,
            **common1,
        ),
        _command(
            data,
            2,
            "ioc2",
            side=closing,
            qty=1.0,
            reduce_only=True,
            tif=TimeInForce.IOC,
            strategy_id=o2,
        ),
    ]
    out = _run(
        data, orders, version, backend, capacity=(0, 5, budget, 5, 5), fee=1 / 128
    )

    exp_fills = [
        {"order_id": "e1", "strategy_id": o1, "qty": 3.0, "price": 100.0},
        {"order_id": "e2", "strategy_id": o2, "qty": 2.0, "price": 100.0},
    ]
    leg1 = "tp1" if profit else "sl1"
    leg2 = "tp2" if profit else "sl2"
    if budget >= 3:
        exp_fills.append({"order_id": "rep1", "strategy_id": o1, "qty": 3.0, "price": 100.0})
        exp_fills.append({"order_id": leg2, "strategy_id": o2, "qty": 2.0, "price": float(px)})
    else:
        exp_fills.append({"order_id": "ioc2", "strategy_id": o2, "qty": 1.0, "price": 100.0})
        exp_fills.append({"order_id": leg1, "strategy_id": o1, "qty": 3.0, "price": float(px)})
        exp_fills.append({"order_id": leg2, "strategy_id": o2, "qty": 1.0, "price": float(px)})

    exp_fee = sum(f["qty"] * f["price"] for f in exp_fills) / 128
    exp_pnl = sign * sum(f["qty"] * (f["price"] - 100.0) for f in exp_fills[2:])
    exp = {
        "fills": exp_fills,
        "terminal_pos": 0.0,
        "fees": exp_fee,
        "equity": 1000.0 + exp_pnl - exp_fee,
        "rep_fill_qty": 3.0 if budget >= 3 else 0.0,
    }
    audit = _commands(out)
    assert not audit["working_qty"].any()
    got = {
        "fills": [
            {
                "order_id": r.order_id,
                "strategy_id": r.metadata["strategy_id"],
                "qty": float(r.qty),
                "price": float(r.price),
            }
            for r in out.fills
        ],
        "terminal_pos": float(out.positions.iloc[-1, 0]),
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
        "rep_fill_qty": float(audit.loc["rep1", "fill_qty"]),
    }
    assert _first_diff(got, exp) is None, (got, exp)

    if version == 5 and backend == "rust" and sign == 1 and budget == 2 and profit and not swap:
        mut = deepcopy(got)
        mut["fills"][3]["strategy_id"] = o2
        assert _first_diff(mut, exp) == (3, "strategy_id")
        _record({
            "round": "AG268",
            "tag": "ENGINE",
            "mechanism": "two_owners_shared_oco_fok_short1",
            "budget": budget,
            "mut_pinpoint": [3, "strategy_id"],
        })


@pytest.mark.parametrize("side", (1, -1))
def test_ag268_h2_separate_native_crossing_post_only_rejected_keeps_gtc_priority(side: int):
    # Separate native Q121 L2 run (per Codex REVIEW & liquidity_queue.rs:305):
    # - Initial snapshot includes BOTH opposite side at 100 (2 lots) AND maker side at
    #   passive_px (1 lot queue ahead so GTC #10 has a valid queue rank!).
    # - Crossing post_only=True #11 at t=3 (price=100, 1 lot) MUST reject cleanly
    #   without consuming depth or disturbing GTC #10.
    # - Peer IOC #12 at t=4 (price=100, 2 lots!) takes ALL 2 lots (catches 1-lot leak!).
    # - Trade print at t=6 (aggressor_side=-side, passive_px, 3 lots = 1 ahead + 2 GTC)
    #   fills GTC #10 (2 lots @ passive_px).
    # - Control omitting the trade print leaves GTC #10 resting (0 fills).
    book_side = -side
    passive_px = 100 - side
    base_events = [
        _book_event(1, 1, levels=((book_side, 100, 2), (side, passive_px, 1))),
    ]
    with_print = [
        *base_events,
        _book_event(
            2,
            6,
            kind="trade",
            trade_id=900 + int(side > 0),
            aggressor_side=-side,
            price_ticks=passive_px,
            lots=3,
            previous=1,
        ),
    ]
    cmds = [
        _depth_place(10, 2, side=side, lots=2, price=passive_px, tif="gtc"),
        _depth_place(11, 3, side=side, lots=1, price=100, tif="gtc", post_only=True),
        _depth_place(12, 4, side=side, lots=2, price=100, tif="ioc"),
    ]

    def run_case(events):
        req = _depth_request(events, cmds, balances=20000)
        if side == -1:
            req = replace(req, opening_balances=((0, 0, (20000, 0, 0, 0, 0, 0, 0)), (0, 1, (10, 0, 0, 0, 0, 0, 0))))
        return _depth_run(req)

    res = run_case(with_print)
    reps = reports(res)
    po_reps = [r for r in reps if r["order_id"] == 11]
    assert po_reps and all(r["fill_delta_lots"] == 0 for r in po_reps), po_reps
    assert any(r["report_kind"] == 2 for r in po_reps), po_reps
    fills_list = [(r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"]) for r in reps if r["fill_delta_lots"]]
    assert fills_list == [(12, 2, 100), (10, 2, passive_px)], (fills_list, reps)

    # Control: omitting the trade print keeps GTC #10 resting unfilled
    ctrl = run_case(base_events)
    ctrl_fills = [(r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"]) for r in reports(ctrl) if r["fill_delta_lots"]]
    assert ctrl_fills == [(12, 2, 100)], ctrl_fills

    if side == 1:
        _record({
            "round": "AG268",
            "tag": "ENGINE",
            "mechanism": "native_post_only_separate_run_with_trade_print_and_control",
            "po_report_kinds": [r["report_kind"] for r in po_reps],
            "po_reasons": [r["reason"] for r in po_reps],
            "fills": fills_list,
            "ctrl_fills": ctrl_fills,
        })


def test_ag268_h3_candle_post_only_metadata_guard():
    data = _market((100, 100, 100, 100))
    with pytest.raises(NotImplementedError, match="post_only cannot be enforced through candle order metadata"):
        _command(data, 0, "bad_po", kind=OrderType.LIMIT, price=100.0, metadata={"post_only": True})
    _record({"round": "AG268", "tag": "GUARD", "guard": "candle_post_only_metadata"})
