"""AG227 independent audit: Long 10 lots (linear position, upper_price_ticks=200);
first liquidation/reduction IOC (4 lots) faces partial depth (3 lots -> remaining
long 7 lots), followed by GTC reduce_only=True sell (9 lots > remaining 7!) while
fresh bid depth publishes at shifted timestamp t_pub in (9, 10, 12) around order
arrival t=10! Verify zero double consumption of old depth, reduce_only clamps to 7
so final position NEVER flips negative (lots >= 0), exact fills, reserve & cash!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261227.
Route: QuantBTEndpoint.event_driven (input_mode='orders', backend='rust', native_currency_v1).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand
from tests.algorithms_q12110.test_q12110_public import balances, fills, opportunity, reports
from tests.q12116.test_oma_ordinary_margin import gross

SEED = 20261227


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _sched(cmd_id, order_id, at, side, lots, px, tif, *, reduce_only=False):
    cmd = OrderExecutionCommand(
        command_id=cmd_id, order_id=order_id, task_id=order_id, revision_id=1, action="place",
        account=0, symbol=0, side=side, style="limit", price_ticks=px, tif=tif,
        demand_unit="lots", demand_count=lots, post_only=False, reduce_only=reduce_only,
    )
    return OrderExecutionScheduledCommand(
        command=cmd, event_id=2000 + cmd_id, source_id=2000 + cmd_id, source_sequence=0,
        economic_at=at, available_at=at, received_at=at,
    )


def _compare(
    got_fills: list[tuple[int, int, int, int]],
    got_final_lots: int,
    got_avail: int,
    got_res: int,
    exp_fills: list[tuple[int, int, int, int]],
    exp_final_lots: int,
    exp_avail: int,
    exp_res: int,
):
    assert got_fills == exp_fills, (got_fills, exp_fills)
    assert got_final_lots == exp_final_lots, (got_final_lots, exp_final_lots)
    assert got_avail == exp_avail, (got_avail, exp_avail)
    assert got_res == exp_res, (got_res, exp_res)


@pytest.mark.parametrize(
    "t_pub,exp_fills,exp_final_lots,exp_avail,exp_res,exp_reduce_reason",
    [
        # t_pub=9 is 1 tick BEFORE order 30 arrives at t=10 (submit_latency_ns=2):
        # zero old-depth consumption; 70 reserved strictly for 7 remaining lots.
        (9, [(10, 10, 100, 3), (20, -3, 95, 7)], 7, 19_915, 70, None),
        # t_pub=10/12 is AT or AFTER order 30 arrives at t=10:
        # reduce_only clamps to remaining 7 (never flips short!), remainder canceled.
        (10, [(10, 10, 100, 3), (20, -3, 95, 7), (30, -7, 90, 10)], 0, 19_915, 0, "REDUCE_ONLY_REMAINDER_CANCELED"),
        (12, [(10, 10, 100, 3), (20, -3, 95, 7), (30, -7, 90, 12)], 0, 19_915, 0, "REDUCE_ONLY_REMAINDER_CANCELED"),
    ],
)
def test_ag227_h1_h2_h3_partial_ioc_then_reduce_only_gtc_depth_shift(
    t_pub: int,
    exp_fills: list[tuple[int, int, int, int]],
    exp_final_lots: int,
    exp_avail: int,
    exp_res: int,
    exp_reduce_reason: str | None,
):
    # gross() has submit_latency_ns=2: at=1 -> arrives t=3; at=5 -> t=7; at=8 -> t=10.
    cmds = (
        _sched(10, 10, 1, 1, 10, 100, "ioc"),
        _sched(20, 20, 5, -1, 4, 95, "ioc"),                       # partial depth=3 @ 95 -> fills 3, leaves long 7
        _sched(30, 30, 8, -1, 9, 90, "gtc", reduce_only=True),     # 9 > 7 remaining -> MUST clamp to 7 (never flip short -2!)
    )
    opps = (
        opportunity(1, 3, 10, side=1, price=100),
        opportunity(2, 7, 3, side=-1, price=95),
        opportunity(3, t_pub, 10, side=-1, price=90),
    )
    base = gross((), opps, horizon=30).financial
    b = base.order_bundle
    req = replace(base, order_bundle=replace(b, instruments=(replace(b.instruments[0], upper_price_ticks=200),), scheduled_commands=cmds))
    out = QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    ).simulate(financial_request=req)

    got_f = [(int(r["order_id"]), int(r["side"]) * int(r["fill_delta_lots"]), int(r["fill_price_ticks"]), int(r["economic_at"])) for r in fills(out)]
    got_final_lots = sum(x[1] for x in got_f)
    got_avail, got_res = map(int, balances(out)[(0, 1)][:2])
    assert got_final_lots >= 0
    _compare(got_f, got_final_lots, got_avail, got_res, exp_fills, exp_final_lots, exp_avail, exp_res)

    rep_reasons = [(int(r["order_id"]), r["reason"]) for r in reports(out) if r["reason"] is not None]
    assert (20, "IMMEDIATE_REMAINDER_CANCELED") in rep_reasons, rep_reasons
    if exp_reduce_reason is not None:
        assert (30, exp_reduce_reason) in rep_reasons, rep_reasons
    else:
        assert all(oid != 30 for oid, _ in rep_reasons), rep_reasons

    # Negative comparator: +1 cash or +1 lot mutation must fail strictly.
    with pytest.raises(AssertionError):
        _compare(got_f, got_final_lots, got_avail + 1, got_res, exp_fills, exp_final_lots, exp_avail, exp_res)
    with pytest.raises(AssertionError):
        _compare(got_f, got_final_lots - 1, got_avail, got_res, exp_fills, exp_final_lots, exp_avail, exp_res)

    _record({
        "round": "AG227",
        "tag": "ENGINE",
        "t_pub": t_pub,
        "fills": got_f,
        "final_lots": got_final_lots,
        "available": got_avail,
        "reserved": got_res,
        "reasons": rep_reasons,
    })
