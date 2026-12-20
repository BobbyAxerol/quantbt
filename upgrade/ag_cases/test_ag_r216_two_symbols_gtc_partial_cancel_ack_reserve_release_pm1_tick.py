"""AG216 independent audit: Two registered symbols A (symbol=0) and B (symbol=1)
in ONE session sharing one quote wallet (cash=500)!
A places GTC BUY 5@100 (fills 2@100 at t=3, leaves 3 working reserving 300).
While A's cancel ACK is pending (cancel sent at t=10, latency=2 -> effective release at t=12),
B places GTC BUY 1@99 competing for the exact cash needed.
Shift B's order arrival across A's cancel-release clock ±1 tick (11, 12, 13) AND
compare against a real non-cancel control where A's remaining 3 lots fill at t=14!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261216.
Route: QuantBTEndpoint.event_driven(input_mode='orders', profile='audit', backend='rust', accounting_backend='native_currency_v1').
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionCommand,
    OrderExecutionFee,
    OrderExecutionInstrument,
    OrderExecutionOpportunity,
    OrderExecutionProfile,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills

SEED = 20261216


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _sched(cmd: OrderExecutionCommand, at: int) -> OrderExecutionScheduledCommand:
    return OrderExecutionScheduledCommand(
        command=cmd, event_id=2000 + cmd.command_id, source_id=2000 + cmd.command_id,
        source_sequence=0, economic_at=at, available_at=at, received_at=at,
    )


def _run_two_sym(*, cancel_a: bool, b_at: int):
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=0)
    inst_a = OrderExecutionInstrument(
        symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
        price_quantum="1", quantity_quantum="1", minimum_lots=1, maximum_lots=100,
        minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000,
        maker_fees=(fee,), taker_fees=(fee,),
    )
    inst_b = replace(inst_a, symbol=1, base=2)
    opps = (
        OrderExecutionOpportunity(event_id=1, source_id=101, source_sequence=0, economic_at=3, available_at=3, received_at=3, liquidity_id=1, symbol=0, side=1, price_ticks=100, lots=2, role="taker", maximum_age_ns=0),
        OrderExecutionOpportunity(event_id=2, source_id=102, source_sequence=0, economic_at=14, available_at=14, received_at=14, liquidity_id=2, symbol=0, side=1, price_ticks=100, lots=3, role="taker", maximum_age_ns=0),
        OrderExecutionOpportunity(event_id=3, source_id=103, source_sequence=0, economic_at=15, available_at=15, received_at=15, liquidity_id=3, symbol=1, side=1, price_ticks=99, lots=1, role="taker", maximum_age_ns=0),
    )
    cmds = [
        _sched(OrderExecutionCommand(
            command_id=10, order_id=10, task_id=10, revision_id=1, action="place",
            account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="gtc",
            demand_unit="lots", demand_count=5, post_only=False, reduce_only=False,
        ), 2),
        _sched(OrderExecutionCommand(
            command_id=20, order_id=20, task_id=20, revision_id=1, action="place",
            account=0, symbol=1, side=1, style="limit", price_ticks=99, tif="gtc",
            demand_unit="lots", demand_count=1, post_only=False, reduce_only=False,
        ), b_at),
    ]
    if cancel_a:
        cmds.insert(1, _sched(OrderExecutionCommand(command_id=11, order_id=10, action="cancel"), 10))
    px = lambda v: FinancialPrice(v, 0, 0, maximum_age_ns=1000)
    b = OrderExecutionBundle(
        profile=OrderExecutionProfile(
            revision=1, maximum_orders=32, maximum_reports_per_order=64, maximum_commands_per_callback=8,
            submit_latency_ns=0, cancel_latency_ns=2, amend_latency_ns=0, feedback_latency_ns=0,
        ),
        instruments=(inst_a, inst_b),
        scheduled_commands=tuple(sorted(cmds, key=lambda c: (c.available_at, c.command.command_id))),
        opportunities=opps,
    )
    req = FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency("1"), FinancialCurrency("1"), FinancialCurrency("1")),
        operations=(), as_of=25, reporting_currency=0, fx=(px(1.0), px(100.0), px(99.0)), marks=(),
        opening_balances=((0, 0, (500, 0, 0, 0, 0, 0, 0)),),
        retention="audit", admission="model_proposal", order_bundle=b,
    )
    return QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    ).simulate(financial_request=req)


def _compare(got_fills, got_bal: tuple[int, int], exp_fills, exp_bal: tuple[int, int]):
    assert got_fills == exp_fills, (got_fills, exp_fills)
    assert got_bal == exp_bal, (got_bal, exp_bal)


@pytest.mark.parametrize("cancel_a,b_at,exp_fills,exp_bal,exp_b_rej", [
    (True, 11, [(10, 100, 2)], (300, 0), True),
    (True, 12, [(10, 100, 2), (20, 99, 1)], (201, 0), False),
    (True, 13, [(10, 100, 2), (20, 99, 1)], (201, 0), False),
    (False, 12, [(10, 100, 2), (10, 100, 3)], (0, 0), True),
])
def test_ag216_h1_h2_h3_two_symbols_cancel_ack_release_pm1_tick(cancel_a, b_at, exp_fills, exp_bal, exp_b_rej):
    out = _run_two_sym(cancel_a=cancel_a, b_at=b_at)
    got_f = fills(out)
    got_b = balances(out)[(0, 0)][:2]
    _compare(got_f, got_b, exp_fills, exp_bal)

    b_rejs = [r for r in reports(out) if r["order_id"] == 20 and r["report_kind"] == 2]
    assert bool(b_rejs) is exp_b_rej
    if exp_b_rej:
        assert b_rejs[-1]["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
    if cancel_a:
        cancels = [r for r in reports(out) if r["order_id"] == 10 and r["report_kind"] == 7]
        assert cancels and cancels[-1]["economic_at"] == 12

    with pytest.raises(AssertionError):
        _compare(got_f, (got_b[0] + 1, got_b[1]), exp_fills, exp_bal)

    _record({"round": "AG216", "tag": "ENGINE", "cancel_a": cancel_a, "b_at": b_at, "fills": got_f, "bal": list(got_b), "b_rej": exp_b_rej})
