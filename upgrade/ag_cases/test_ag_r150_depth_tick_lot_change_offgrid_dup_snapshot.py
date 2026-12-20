"""AG150 independent audit: Orderbook depth across price-tick / lot-size definition change
between two snapshots (epoch 1 -> definition rev 2 -> epoch 2 reset), off-grid resting order
quarantine, opposing post-only & IOC contention, duplicate snapshot event_id rejection/no-double-depth,
and cold NativeFinancialStreamSessionV2 restore parity.

Goal: quantbt-ag-a535935-r148-r153 (GOAL_AG148_153_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261150.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_execution_rules import OrderExecutionDefinition
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from tests.q12116.test_depth_definition_epoch import _audited, _run
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261150


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_depth_summary(actual_fills, actual_consumed: int, exp_fills, exp_consumed: int) -> None:
    """Shared comparator for real output and mutated real output."""
    assert actual_fills == exp_fills, f"fills mismatch: {actual_fills} != {exp_fills}"
    assert actual_consumed == exp_consumed, f"consumed mismatch: {actual_consumed} != {exp_consumed}"


def _tick_change_req(*, fidelity: str = "synthetic", fee: int = 1, dup_epoch2: bool = False):
    """Epoch 1 (t=1): asks 100 (3), 102 (3).
    Definition rev 2 (t=4): price_tick_multiple=5 (so 102 is off-grid!).
    Epoch 2 reset (t=6): ask 105 (2).
    Commands:
      - 10 (t=2): IOC BUY 1 @ 100 (fills on epoch 1!)
      - 11 (t=3): GTC post-only BUY 1 @ 102 (off-grid under tick=5!)
      - 12 (t=5): IOC BUY 1 @ 105 (quarantined before epoch-2 reset -> NO_ELIGIBLE_IMMEDIATE_LIQUIDITY!)
      - 13 (t=7): IOC BUY 1 @ 105 (fills on epoch 2!)
      - 14 (t=7): post-only BUY 1 @ 105 (crossing epoch-2 ask 105 -> rejected!)"""
    e1 = book_event(1, 1, levels=((-1, 100, 3), (-1, 102, 3)))
    e2 = book_event(2, 6, epoch=2, reset=True, levels=((-1, 105, 2),))
    events = (e1, e2, e2) if dup_epoch2 else (e1, e2)
    cmds = (
        place(10, 2, tif="ioc", price=100, lots=1),
        place(11, 3, tif="gtc", price=102, lots=1, post_only=True),
        place(12, 5, tif="ioc", price=105, lots=1),
        place(13, 7, tif="ioc", price=105, lots=1),
        place(14, 7, tif="gtc", price=105, lots=1, post_only=True),
    )
    raw = request(events, cmds, fidelity=fidelity)
    b = raw.order_bundle
    fees = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=fee),) if fee else ()
    old = replace(b.instruments[0], upper_price_ticks=200, maker_fees=fees, taker_fees=fees)
    rule = OrderExecutionDefinition(
        event_id=90, source_id=91, source_sequence=0, economic_at=4, available_at=4, received_at=8,
        binding=replace(old, definition_revision=2),
        display_alias="tick5", price_tick_multiple=5,
    )
    return replace(raw, order_bundle=replace(b, instruments=(old,), definition_events=(rule,)))


@pytest.mark.parametrize("fidelity", ("synthetic", "observed_l2"))
def test_ag150_h1_tick_multiple_change_offgrid_postonly_and_ioc_quarantine(fidelity: str):
    """H1: Tick change 1 -> 5 quarantines epoch 1 until epoch-2 reset; off-grid 102 does NOT match
    epoch-2, crossing post-only 14 @ 105 rejects, on-grid 10 & 13 fill with exact fees & consumed=2."""
    out = _run(_tick_change_req(fidelity=fidelity, fee=1))
    got = fills(out)
    orders = out.native.order_execution
    consumed = int(dict(zip(orders.liquidity.counter_names, orders.liquidity.counters, strict=True))["lots_consumed"])
    exp = [(10, 100, 1), (13, 105, 1)]
    _assert_depth_summary(got, consumed, exp, 2)
    assert "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY" in orders.report_reasons

    # Exact quote cash (20_000 - 100 - 105 - 2 fees = 19_793), base=2, no crossed post-only fill 14!
    bals = balances(out)
    assert bals[(0, 0)][0] == 20_000 - 100 - 105 - 2
    assert bals[(0, 1)][0] == 2
    charges = [int(r["count"]) for r in out.financial_audit_page("account.fees", 0)["rows"]]
    assert charges == [1, 1]

    # Real-output mutation check through SAME comparator helper
    with pytest.raises(AssertionError, match="consumed mismatch"):
        _assert_depth_summary(got, consumed + 1, exp, 2)

    _record({"round": "AG150", "case": "h1_tick_change_quarantine", "fidelity": fidelity, "fills": got, "consumed": consumed, "cash": bals[(0, 0)][0]})


def test_ag150_h2_duplicate_epoch2_snapshot_never_doubles_depth_and_cold_restore():
    """H2: Duplicate epoch-2 snapshot event_id either rejects explicitly or deduplicates idempotently
    (never doubling depth or lots_consumed); cold restore across rev-2 activation preserves book quarantine."""
    try:
        out_dup = _run(_tick_change_req(dup_epoch2=True, fee=1))
    except (ValueError, RuntimeError) as err:
        assert "duplicate" in str(err).lower() or "event" in str(err).lower() or "sequence" in str(err).lower() or "epoch" in str(err).lower()
        dup_mode = f"REJECTED:{type(err).__name__}"
    else:
        orders_d = out_dup.native.order_execution
        consumed_d = int(dict(zip(orders_d.liquidity.counter_names, orders_d.liquidity.counters, strict=True))["lots_consumed"])
        assert fills(out_dup) == [(10, 100, 1), (13, 105, 1)]
        assert consumed_d == 2
        dup_mode = "IDEMPOTENT"

    # Cold restore across definition rev-2 activation (cut at t=4, append full t=8)
    raw = _tick_change_req(fee=1)
    root = _audited(raw, 4)
    full = _audited(raw, 8)
    schema = "ag150.epoch.v1"
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        pkt = owner.checkpoint(caller_schema=schema, caller_state=b"ep2-q")
    cold_o, st = NativeFinancialStreamSessionV2.restore(
        root, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=schema
    )
    assert st == b"ep2-q"
    with cold_o:
        assert cold_o.continuation_work()["inherited_nonzero_fills"] == 1
        cold_o.append(full, expected_generation=0)
        _advance(cold_o)
        cold_res = cold_o.result(finalize=True)
    assert fills(cold_res) == [(10, 100, 1), (13, 105, 1)]
    _record({"round": "AG150", "case": "h2_dup_snapshot_and_restore", "dup_mode": dup_mode, "cold_fills": fills(cold_res)})
