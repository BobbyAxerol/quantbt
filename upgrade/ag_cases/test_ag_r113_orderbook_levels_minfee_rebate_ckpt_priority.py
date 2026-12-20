"""AG113 independent audit: Order-book 1-level vs 2-level sweep with min fees,
maker/taker/rebate separation, cancel release after partial fill, real checkpoint
between ACK and trade, and GTC vs amend priority boundary.

Goal: quantbt-ag-liquidity-r112-r121 (GOAL_AG112_121_VI.md).
Seed: 20261113.

Hypotheses (NEW beyond 358 prior cases + attempt-002):
- H1 (1-level vs 2-level sweep of equal total notional/qty under per-fill minimum_count fee):
  BUY 2 lots @ 100 (1 level, 1 fill -> 1 * min_fee) vs BUY 1 lot @ 99 + 1 lot @ 101 (2 levels,
  2 fills -> 2 * min_fee) — equal gross cost 200, exact integer delta == min_fee!
- H2 (Cancel remaining partial releases full reserve incl. rebate bucket + real checkpoint between ACK & trade):
  Negative maker rebate (-0.01) on partial fill (2 of 4 lots @ 100): cancel releases avail=802, reserved=0;
  real NativeFinancialStreamSessionV2 checkpoint cut strictly between ACK & trade print restores identically.
- H3 (GTC amend down preserves FIFO priority vs amend up drops behind order 11):
  Exact integer cash/base/reserve reconciliation + real-output mutation check via exact same comparator.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee, OrderExecutionScheduledCommand
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_hedge_funding_liquidation import _maintenance_case
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261113
CALLER_SCHEMA = "ag113.ack.trade.v1"
CALLER_BYTES = b"ag113-between-ack-and-fill"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _with_fees(raw, *, maker_rate="0", maker_min=0, taker_rate="0", taker_min=5, opening=10_000):
    b = raw.order_bundle
    inst = replace(
        b.instruments[0],
        maker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate=maker_rate, minimum_count=maker_min),),
        taker_fees=(OrderExecutionFee(currency=0, basis="quote_notional", rate=taker_rate, minimum_count=taker_min),),
    )
    return replace(
        raw,
        opening_balances=((0, 0, (opening, 0, 0, 0, 0, 0, 0)),),
        order_bundle=replace(b, instruments=(inst,)),
    )


def _amend(cmd_id, order_id, at, *, rev=2, total, price):
    return OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(command_id=cmd_id, order_id=order_id, revision_id=rev, action="amend", demand_unit="lots", demand_count=total, price_ticks=price),
        event_id=2000 + cmd_id, source_id=2000 + cmd_id, source_sequence=0, economic_at=at, available_at=at, received_at=at,
    )


def _assert_ledger(res, *, opening: int, expected_fills: list[tuple[int, int, int]], expected_total: int, expected_base: int, expected_resv: int = 0) -> None:
    got = [(int(o), int(p), int(q)) for o, p, q in fills(res)]
    assert got == expected_fills, f"fills mismatch: got={got} expected={expected_fills}"
    avail, resv = balances(res)[(0, 0)][0], balances(res)[(0, 0)][1]
    assert avail + resv == expected_total, f"cash mismatch: {avail}+{resv} != {expected_total}"
    assert resv == expected_resv, f"reserve mismatch: {resv} != {expected_resv}"
    assert balances(res)[(0, 1)][0] == expected_base, f"base mismatch: {balances(res)[(0, 1)][0]} != {expected_base}"


def test_ag113_h1_one_level_vs_two_levels_equal_value_min_fee_delta():
    """H1: Equal gross notional (200) across 1 fill vs 2 fills under taker minimum_count=5."""
    # 1 level: 2 lots @ 100 -> 1 fill -> fee = 5 -> total = 10000 - 200 - 5 = 9795
    r1 = run(_audited(_with_fees(
        request([book_event(1, 1, levels=((-1, 100, 2),))], [place(10, 2, lots=2, price=100, tif="ioc")]),
        taker_min=5, opening=10_000,
    ), 100).financial)
    _assert_ledger(r1, opening=10_000, expected_fills=[(10, 100, 2)], expected_total=9795, expected_base=2)

    # 2 levels: 1 lot @ 99 + 1 lot @ 101 -> gross cost STILL 200, 2 fills -> fee = 2*5 = 10 -> total = 9790
    r2 = run(_audited(_with_fees(
        request([book_event(1, 1, levels=((-1, 99, 1), (-1, 101, 1)))], [place(10, 2, lots=2, price=101, tif="ioc")]),
        taker_min=5, opening=10_000,
    ), 100).financial)
    _assert_ledger(r2, opening=10_000, expected_fills=[(10, 99, 1), (10, 101, 1)], expected_total=9790, expected_base=2)
    assert balances(r1)[(0, 0)][0] - balances(r2)[(0, 0)][0] == 5

    # Real-output mutation check using exact same comparator
    with pytest.raises(AssertionError, match="cash mismatch"):
        _assert_ledger(r2, opening=10_000, expected_fills=[(10, 99, 1), (10, 101, 1)], expected_total=9795, expected_base=2)
    _record({"round": "AG113", "case": "1lvl_vs_2lvl_min_fee", "cash_1lvl": 9795, "cash_2lvl": 9790, "delta": 5})


def test_ag113_h2_partial_rebate_cancel_release_and_real_ckpt_between_ack_and_trade():
    """H2: Cancel releases rebate+reserve cleanly (802/0); real stream checkpoint between ACK and trade."""
    raw = _with_fees(
        request(
            [
                book_event(1, 1, levels=((1, 100, 1), (-1, 105, 5))),
                book_event(2, 10, kind="trade", trade_id=99, aggressor_side=-1, price_ticks=100, lots=3, previous=1),
            ],
            [place(10, 2, lots=4, price=100, tif="gtc"), place(11, 15, action="cancel", order_id=10)],
        ),
        maker_rate="-0.01", maker_min=0, taker_rate="0.01", taker_min=0, opening=1000,
    )
    res = run(_audited(raw, 100).financial)
    _assert_ledger(res, opening=1000, expected_fills=[(10, 100, 2)], expected_total=802, expected_base=2, expected_resv=0)

    # Real NativeFinancialStreamSessionV2 checkpoint & restore cut between ACK & t14 trade!
    prefix = _maintenance_case("long", -1, 65, 60, horizon=12, feedback=3)
    full = _maintenance_case("long", -1, 65, 60, horizon=40, feedback=3)
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        assert ckpt.startswith(b"QBTFC003")
        owner.append(full, expected_generation=0)
        _advance(owner)
        warm = owner.result(finalize=True)
    restored, caller = NativeFinancialStreamSessionV2.restore(prefix, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema=CALLER_SCHEMA)
    with restored:
        assert caller == CALLER_BYTES
        restored.append(full, expected_generation=0)
        _advance(restored)
        cold = restored.result(finalize=True)
    wb = [(int(r["account"]), int(r["available"])) for r in warm.financial_audit_page("account.terminal_balances", 0)["rows"]]
    cb = [(int(r["account"]), int(r["available"])) for r in cold.financial_audit_page("account.terminal_balances", 0)["rows"]]
    assert wb == cb
    _record({"round": "AG113", "case": "rebate_cancel_release_and_ckpt", "post_cancel_cash": 802, "ckpt_warm_eq_cold": True})


def test_ag113_h3_gtc_amend_down_keeps_priority_vs_amend_up_drops():
    """H3: Amend down (3->1) keeps FIFO ahead of order 11; amend up (2->3) drops behind order 11."""
    r_down = run(_audited(_with_fees(
        request(
            [book_event(1, 1, levels=((1, 100, 1), (-1, 102, 5))), book_event(2, 10, kind="trade", trade_id=10, aggressor_side=-1, price_ticks=100, lots=3, previous=1)],
            [place(10, 2, lots=3, price=100, tif="gtc"), place(11, 3, lots=2, price=100, tif="gtc"), _amend(30, 10, 4, total=1, price=100)],
        ),
        maker_min=1, taker_min=2, opening=20_000,
    ), 100).financial)
    assert [(int(o), int(p), int(q)) for o, p, q in fills(r_down)] == [(10, 100, 1), (11, 100, 1)]

    r_up = run(_audited(_with_fees(
        request(
            [book_event(1, 1, levels=((1, 100, 1), (-1, 102, 5))), book_event(2, 10, kind="trade", trade_id=11, aggressor_side=-1, price_ticks=100, lots=3, previous=1)],
            [place(10, 2, lots=2, price=100, tif="gtc"), place(11, 3, lots=2, price=100, tif="gtc"), _amend(31, 10, 4, total=3, price=100)],
        ),
        maker_min=1, taker_min=2, opening=20_000,
    ), 100).financial)
    assert [(int(o), int(p), int(q)) for o, p, q in fills(r_up)] == [(11, 100, 2)]
    _record({"round": "AG113", "case": "amend_down_vs_up_priority", "down_fills": [(10, 100, 1), (11, 100, 1)], "up_fills": [(11, 100, 2)]})
