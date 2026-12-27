"""AG307 independent audit: Two same-price manual amends on a resting order —
first a size decrease (5->4, must KEEP FIFO ahead of peer #20 arriving between
edits), then an optional size increase (remaining 2->5 total / 3 working, must
LOSE FIFO behind peer #20), with Print #1 (2 lots) between the two edits and
Print #2 (3 lots) after, plus swapped ACK receipt ordering (`received_at=14` vs
`6` for amend #1, `10` for amend #2) proving economic FIFO depends on effective
clock, never client ACK arrival order.

Hypotheses:
  - H1 [ENGINE] (new, 16 cases): s in (1, -1), mode in (incremental, cumulative),
    swap_ack in (False, True), do_increase in (False, True).
    Independent integer oracle verifies fill tape, fees, reserved/available
    wallet, NAV, amend receipt clocks, and cold restore parity at cut=9.
  - H2 [ENGINE] (regression, 4 cases): two chase amends retain/move priority at
    cancel boundary.
  - H3 [GUARD] (new, 2 cases): second business response cannot claim first
    amend or peer order.

Seed: 20261307.
Route: native Q121 manual depth + OrderBusinessResponsePlan & AlgorithmChase.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_business import OrderBusinessResponse as Response
from quantbt.core.order_business import OrderBusinessResponsePlan as Plan
from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports, run
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from tests.q12116.test_algorithm_feedback_budget import replay, restart
from tests.q12116.test_chase_revision_races import check_snapshot, race
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261307


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("tape", "fees", "wallet_quote", "wallet_base", "nav", "ack_clocks"):
        if got[k] != exp[k]:
            return k
    return None


def _replay_manual(raw, cut: int, end: int = 20):
    full = _audited(raw, end)
    batch = _simulate(full)
    with NativeFinancialStreamSessionV2(full) as stream:
        _advance(stream)
        warm = stream.result(finalize=True)
    # Filter business_response_plan to commands live by `cut` BEFORE `_audited(raw, cut)`
    # validates the prefix bundle's command_id namespaces.
    rb = raw.order_bundle
    raw_cut = raw
    if rb.business_response_plan is not None:
        live_cids = {
            c.command.command_id for c in rb.scheduled_commands if c.available_at <= cut
        }
        kept = tuple(
            r for r in rb.business_response_plan.responses if r.command_id in live_cids
        )
        raw_cut = replace(
            raw,
            order_bundle=replace(
                rb,
                business_response_plan=Plan(responses=kept) if kept else None,
            ),
        )
    prefix = _audited(raw_cut, cut)
    cold = restart(prefix, full)
    assert reports(cold) == reports(warm) == reports(batch)
    assert orders(cold) == orders(warm)
    assert fills(cold) == fills(warm) == fills(batch)
    assert balances(cold) == balances(warm) == balances(batch)
    assert int(cold.nav) == int(warm.nav) == int(batch.nav)
    return warm, cold, batch


def _amend_cmd(cid: int, oid: int, rev: int, at: int, total_lots: int, price: int):
    cmd = OrderExecutionCommand(
        command_id=cid,
        order_id=oid,
        action="amend",
        revision_id=rev,
        demand_unit="lots",
        demand_count=total_lots,
        price_ticks=price,
    )
    return OrderExecutionScheduledCommand(
        command=cmd,
        event_id=1000 + cid,
        source_id=1000 + cid,
        source_sequence=0,
        economic_at=at,
        available_at=at,
        received_at=at,
    )


def _manual_session(s: int, *, mode: str, swap_ack: bool, do_increase: bool):
    events = [
        book_event(1, 1, epoch=1, levels=((s, 100, 1), (-s, 100 + s * 5, 10))),
        book_event(
            2, 8, epoch=1, kind="trade", trade_id=2, previous=1,
            aggressor_side=-s, price_ticks=100, lots=3,  # 1 ext + 2 for #10
        ),
        book_event(
            3, 13, epoch=1, kind="trade", trade_id=3, previous=2,
            aggressor_side=-s, price_ticks=100, lots=3,
        ),
    ]
    cmds = [
        place(10, 2, lots=5, side=s, price=100, post_only=True),
        _amend_cmd(11, 10, 2, 6, 4, 100),  # same-price decrease 5 -> 4 (keep FIFO)
        place(20, 7, lots=2, side=s, price=100, post_only=True),  # peer arrives between edits
    ]
    responses = [
        Response(
            event_id=601,
            source_id=600,
            source_sequence=1,
            economic_at=6,
            effective_at=7,
            available_at=7,
            received_at=15 if swap_ack else 7,
            command_id=11,
            order_id=10,
            revision_id=2,
            outcome="amend_accepted",
        )
    ]
    if do_increase:
        cmds.append(_amend_cmd(12, 10, 3, 10, 5, 100))  # same-price increase (2 filled, 2->3 working)
        responses.append(
            Response(
                event_id=602,
                source_id=600,
                source_sequence=2,
                economic_at=10,
                effective_at=11,
                available_at=11,
                received_at=11,
                command_id=12,
                order_id=10,
                revision_id=3,
                outcome="amend_accepted",
            )
        )
    raw = charged(request(events, cmds, balances=20000), 1)
    b = raw.order_bundle
    return replace(
        raw,
        opening_balances=(
            (0, 0, (20000, 0, 0, 0, 0, 0, 0)),
            (0, 1, (10, 0, 0, 0, 0, 0, 0)),
        ),
        order_bundle=replace(
            b,
            profile=replace(b.profile, report_mode=mode),
            business_response_plan=Plan(responses=tuple(responses)),
        ),
    )


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("swap_ack", [False, True])
@pytest.mark.parametrize("do_increase", [False, True])
def test_ag307_h1_same_price_decrease_then_increase_ack_swap_fifo(
    request, s: int, mode: str, swap_ack: bool, do_increase: bool
):
    raw = _manual_session(s, mode=mode, swap_ack=swap_ack, do_increase=do_increase)
    if do_increase:
        # Increase at t=11 drops #10 behind #20 AND re-attaches snapshot displayed_lots=1
        # ahead of #10 (liquidity_queue.rs:334), so print #2 (3 lots) fills #20(2) + ext(1).
        exp_tape = [[10, 100, 2], [20, 100, 2]]
        exp_leaves_10 = 3
        exp_leaves_20 = 0
        exp_ack = [[11, 2, 7, 15 if swap_ack else 7], [12, 3, 11, 11]]
    else:
        # Decrease at t=7 keeps #10 ahead of #20 -> print #2 (3 lots) fills #10(2) then #20(1)
        exp_tape = [[10, 100, 2], [10, 100, 2], [20, 100, 1]]
        exp_leaves_10 = 0
        exp_leaves_20 = 1
        exp_ack = [[11, 2, 7, 15 if swap_ack else 7]]

    exp_quote = 20000 - s * sum(px * q for _, px, q in exp_tape) - len(exp_tape)
    exp_base = 10 + s * sum(q for _, _, q in exp_tape)
    rem_lots = exp_leaves_10 + exp_leaves_20
    held_q = 101 * rem_lots if s == 1 else 0
    held_b = rem_lots if s == -1 else 0
    exp = {
        "tape": exp_tape,
        "fees": [1] * len(exp_tape),
        "wallet_quote": [exp_quote - held_q, held_q],
        "wallet_base": [exp_base - held_b, held_b],
        "nav": exp_quote + 100 * exp_base,
        "ack_clocks": exp_ack,
    }
    got = None
    # Use cut=10 (after cmd 12 is dispatched at t=10, before effective_at=11 and print #2 at t=13)
    # so prefix keeps exact external event alignment with full stream.
    for out in _replay_manual(raw, 10):
        tape = [list(x) for x in fills(out)]
        fees = list(out.native.order_execution.report_fee_counts)
        w = balances(out)
        o_map = {row["order_id"]: row for row in orders(out)}
        assert o_map[10]["working"] == exp_leaves_10
        assert o_map[20]["working"] == exp_leaves_20
        acks = sorted(
            [
                [r["command_id"], r["revision_id"], r["available_at"], r["received_at"]]
                for r in reports(out)
                if r["report_kind"] == 9
            ]
        )
        got = {
            "tape": tape,
            "fees": fees,
            "wallet_quote": list(w[0, 0][:2]),
            "wallet_base": list(w[0, 1][:2]),
            "nav": int(out.nav),
            "ack_clocks": acks,
        }
        assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["wallet_quote"][1] += 1
    assert _first_diff(bad, exp) == "wallet_quote"

    _record(
        {
            "round": "AG307",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"s": s, "mode": mode, "swap_ack": swap_ack, "do_increase": do_increase},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("accepted", [True, False])
def test_ag307_h2_reg_two_amends_cancel_boundary(request, s: int, accepted: bool):
    raw = race(s, accepted, 14, 17, mode="incremental", first_ack=9)
    for out in replay(raw, 13):
        check_snapshot(out, s, accepted, 14, 17, 21)
    _record(
        {
            "round": "AG307",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"s": s, "accepted": accepted},
        }
    )


@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("revision_id", 3, "command identity/frontier"),
        ("order_id", 20, "must belong to the command owner"),
    ],
)
def test_ag307_h3_second_response_cannot_claim_first_or_peer(
    request, field: str, value: int, reason: str
):
    raw = race(1, True, 14, 17)
    b = raw.order_bundle
    first, second = b.business_response_plan.responses
    with pytest.raises(ValueError, match=reason):
        plan = Plan(responses=(first, replace(second, **{field: value})))
        run(replace(raw, order_bundle=replace(b, business_response_plan=plan)))
    _record(
        {
            "round": "AG307",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"field": field, "value": value, "reason": reason},
            "expected": "ValueError",
        }
    )
