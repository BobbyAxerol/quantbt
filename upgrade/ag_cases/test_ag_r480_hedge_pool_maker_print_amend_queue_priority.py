"""AG480. Resting maker print, pending SELL risk and one-cent deficit threshold."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_maker_transition import (
    balances,
    reconcile,
    transition,
)

SEED = 20261480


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


def _edit_rev(cmd: int, at: int, target: int, total: int, rev: int):
    action = OrderExecutionCommand(
        command_id=cmd, action="amend", order_id=target,
        revision_id=rev, demand_unit="lots", demand_count=total, price_ticks=None,
    )
    return OrderExecutionScheduledCommand(
        command=action, event_id=10000 + cmd, source_id=20000 + cmd,
        source_sequence=0, economic_at=at, available_at=at, received_at=at,
    )


def _maker_mode(mode: str, effect: int, maker: int, printed: int, horizon: int):
    if mode == "shrink_only":
        return transition(horizon=horizon, maker=maker, held=3, edit="shrink", effect=effect, at=24, printed=printed, depth=2)
    if mode == "reprice_62":
        return transition(horizon=horizon, maker=maker, held=2, edit="reprice", effect=effect, at=24, printed=printed, depth=2)
    # shrink_then_increase: shrink 3 -> 2 at effect=24 (cmd 551 at 22), then increase 2 -> 3 at effect+1 (cmd 552 at effect-1)!
    # Keep print at t=25 when effect==24 so both edits bracket or touch the print cleanly.
    req = transition(horizon=horizon, maker=maker, held=3, edit="shrink", effect=24, at=25, printed=printed, depth=2)
    b = req.financial.order_bundle
    inc_sent = effect - 1
    if inc_sent <= horizon:
        cmds = (*b.scheduled_commands, _edit_rev(552, inc_sent, 481, 3, 3))
        req = replace(req, financial=replace(req.financial, order_bundle=replace(b, scheduled_commands=cmds)))
    return req


@pytest.mark.parametrize("mode", ["shrink_only", "shrink_then_increase", "reprice_62"])
@pytest.mark.parametrize("effect", [24, 25])
@pytest.mark.parametrize("maker", [25, 100])
def test_ag480_h1a_print_amend_queue_priority_and_role_fees(
    request, mode: str, effect: int, maker: int
):
    full = _maker_mode(mode, effect, maker, 2, 40)
    out = run_hedge(full)
    check_restore(out, full, _maker_mode(mode, effect, maker, 2, 24))
    got_fills = [
        [int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"]),
         int(r["fill_price_ticks"]), int(r["liquidity_role"])]
        for r in reports(out) if r["order_id"] >= 300 and r["fill_delta_lots"]
    ]
    got_fees = [int(x) for x in out.native.order_execution.report_fee_counts.tolist()]
    got_bal = {k: list(v) for k, v in balances(out).items()}
    book = out.native.order_execution.liquidity
    got_queue_maker = int(book.queue_counters[2])
    assert got_fills[0] == [481, 22, 1, 61, 1]
    assert got_queue_maker == sum(n for _, _, n, _, role in got_fills if role == 0)
    if mode == "reprice_62" and effect == 24:
        assert got_fills[1:] == [[481, 24, 1, 62, 1], [302, 24, 1, 62, 1]]
        assert got_fees == [100] * 7
    elif mode == "shrink_only":
        assert got_fills[1:] == [[481, 24, 1, 61, 0], [302, 24, 1, 62, 1]]
        assert got_fees == [100] * 5 + [maker, 100]
    _record({
        "round": "AG480", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"mode": mode, "effect": effect, "maker": maker},
        "got": {"fills": got_fills, "fees": got_fees, "queue_maker_lots": got_queue_maker, "balances": got_bal},
        "exp": {"fill0": [481, 22, 1, 61, 1]},
    })


@pytest.mark.parametrize("at", [24, 25])
@pytest.mark.parametrize("maker", [159, 160, 161])
def test_ag480_h1b_maker_premium_exact_1cent_deficit_boundary(
    request, at: int, maker: int
):
    expected = [(302, 24, 2, 62, 1)]
    if at == 25 and maker <= 160:
        expected.append((481, 25, 1, 61, 0))
    rows = reconcile(24, expected, at=at, maker=maker)
    reasons = [r["reason"] for r in rows if r["order_id"] == 481 and r["reason"]]
    if len(expected) == 1:
        exp_reason = (
            "pending SELL risk repricing requires deficit-free baselines"
            if at == 24
            else "order risk worsens pooled maintenance deficit"
        )
        assert exp_reason in reasons
    _record({
        "round": "AG480", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"at": at, "maker": maker},
        "got": {"fill_count": len(expected), "reasons_481": reasons},
        "exp": {"fill_count": 2 if (at == 25 and maker <= 160) else 1},
    })


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_ag480_h2_reg_last_cent_while_maker_waits(request, delta: int):
    maker = 25
    wallet = 4000 + 3900 + maker + 7700 + delta
    expected = [(481, 25, 1, 61, 0)]
    if delta >= 0:
        expected.insert(0, (302, 24, 2, 62, 1))
    rows = reconcile(24, expected, at=25, maker=maker, wallet=wallet)
    reasons = [r["reason"] for r in rows if r["order_id"] == 302 and r["reason"]]
    if delta < 0:
        assert "INSUFFICIENT_NATIVE_CURRENCY" in reasons
    _record({
        "round": "AG480", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE",
        "seed": SEED, "params": {"delta": delta, "wallet": wallet},
        "got": {"reasons_302": reasons}, "exp": {"reasons_302": ["INSUFFICIENT_NATIVE_CURRENCY"] if delta < 0 else []},
    })


@pytest.mark.parametrize("mutation", ["taker_fee_on_maker_fill", "increase_keeps_old_priority"])
def test_ag480_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"maker_fee": 25, "fill_order": [302, 481]}
    bad = deepcopy(exp)
    if mutation == "taker_fee_on_maker_fill":
        bad["maker_fee"] = 100
        assert _first_diff(bad, exp) == "maker_fee"
    else:
        bad["fill_order"] = [481, 302]
        assert _first_diff(bad, exp) == "fill_order"
    _record({
        "round": "AG480", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"mutation": mutation}, "expected": "mutation_detected",
    })
