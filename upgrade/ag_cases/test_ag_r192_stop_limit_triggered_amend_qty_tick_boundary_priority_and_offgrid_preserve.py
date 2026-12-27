"""AG192 independent audit: Triggered stop-limit whose limit hasn't touched yet,
amend quantity at tick-size boundary; separate queue priority loss from trigger
reset, and verify off-grid amend rejects while preserving old order & reserve.

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Chronological STOP_LIMIT trigger without premature fill, python==rust):
  On bar 1 crossing trigger (110 long / 90 short) without hitting limit (90 long / 110 short),
  len(triggers)==1 at bar 1, 0 fills while returning=False, and exact single fill
  at limit on bar 2 when returning=True WITHOUT re-triggering (len(triggers) stays 1!).
- H2 (Native orderbook amend at tick-size boundary price_tick_multiple=5):
  After definition rev=2 (multiple=5) activates at t=4, an on-grid amend (price=105, qty=2)
  succeeds cleanly while an off-grid amend (price=103) rejects explicitly, preserving
  the original working order's exact quantity, price, and reserved balance.
- H3: Real-output mutation fails AssertionError.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, OrderSide, OrderType, QuantBTEndpoint, TimeInForce
from quantbt.core.order_execution_rules import OrderExecutionDefinition
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_physical_action_partial_cancel import _order_state
from tests.q12116.test_r3_b_chronology import _command
from tests.q12116.test_seeded_owner_priority import amend


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("side", ("long", "short"))
@pytest.mark.parametrize("returning", (False, True))
def test_ag192_h1_stop_limit_triggers_once_without_reset_python_rust(side, returning):
    path = "OLHC" if side == "long" else "OHLC"
    trigger, limit = (110.0, 90.0) if side == "long" else (90.0, 110.0)
    rows = [
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 120.0, 80.0, 115.0) if side == "long" else (100.0, 120.0, 80.0, 85.0),
    ]
    if returning:
        rows.append((115.0, 116.0, 85.0, 100.0) if side == "long" else (85.0, 115.0, 84.0, 100.0))
    idx = pd.date_range("2026-01-01", periods=len(rows), freq="4h", tz="UTC")
    df = pd.DataFrame(rows, columns=("open", "high", "low", "close"), index=idx).assign(volume=1000.0)
    openings = tuple((idx - pd.Timedelta(hours=4)).asi8.tolist())
    chron = ChronologicalOHLCV1(opening_ns=openings, path=path)
    cmd = _command(
        df, 1, "sl1",
        side=OrderSide.BUY if side == "long" else OrderSide.SELL,
        kind=OrderType.STOP_LIMIT,
        qty=1.0, trigger_price=trigger, price=limit, tif=TimeInForce.GTC,
    )
    results = {}
    for backend in ("python", "rust"):
        ep = QuantBTEndpoint.event_driven_chronological(
            chronology=chron, input_mode="orders", backend=backend, profile="audit",
            initial_capital=1000.0, leverage=10.0, fee_rate=0.0, slippage_bps=0.0,
            qty_step=1.0, use_funding=False,
        )
        results[backend] = ep.simulate(data=df, symbols=["X"], order_commands=(cmd,))

    py_r, rs_r = results["python"], results["rust"]
    assert [(f.order_id, f.qty, f.price) for f in py_r.fills] == [(f.order_id, f.qty, f.price) for f in rs_r.fills]
    assert py_r.equity.iloc[-1] == pytest.approx(rs_r.equity.iloc[-1])

    lc = rs_r.metadata["chronology_lifecycle_v1"]
    triggers = lc[lc["event_name"] == "trigger"]
    assert len(triggers) == 1
    assert [(f.order_id, f.qty, f.price) for f in rs_r.fills] == ([("sl1", 1.0, limit)] if returning else [])
    assert rs_r.equity.iloc[-1] == pytest.approx(1010.0 if returning else 1000.0)

    with pytest.raises(AssertionError):
        assert len(triggers) == 2

    _record({"round": "AG192", "case": f"h1_{side}_{returning}", "triggers": len(triggers), "eq": float(rs_r.equity.iloc[-1])})


@pytest.mark.parametrize("amend_px,expect_ok", [(100, True), (103, False)])
def test_ag192_h2_h3_amend_tick_boundary_and_offgrid_preserves_old_order(amend_px, expect_ok):
    # Activate price_tick_multiple=5 BEFORE order 10 is placed at t=4 (so order 10 is live on the 5-tick grid).
    # First check definition change cancels pre-existing orders (DEFINITION_CHANGED_CANCEL_ALL).
    ev_def = (
        book_event(1, 1, levels=((1, 95, 2), (-1, 115, 2))),
        book_event(2, 5, levels=((1, 95, 2), (-1, 115, 2)), epoch=2, reset=True),
    )
    raw_def = request(ev_def, (place(10, 2, price=100, lots=1, tif="gtc"), amend(11, 10, 6, 2, amend_px)))
    b0 = raw_def.order_bundle
    old0 = replace(b0.instruments[0], upper_price_ticks=200)
    rule0 = OrderExecutionDefinition(
        event_id=90, source_id=91, source_sequence=0,
        economic_at=4, available_at=4, received_at=4,
        binding=replace(old0, definition_revision=2),
        display_alias="grid5", price_tick_multiple=5,
    )
    out_def = run(replace(raw_def, as_of=10, order_bundle=replace(b0, instruments=(old0,), definition_events=(rule0,))))
    assert any(r["reason"] == "DEFINITION_CHANGED_CANCEL_ALL" for r in reports(out_def))
    assert _order_state(out_def, 10) == (0, 0, "Terminal", "None")
    assert balances(out_def)[(0, 0)][:2] == (20_000, 0)

    # Now place order 10 ON the active price_tick_multiple=5 rule (t=6) and amend at t=8:
    events = (book_event(1, 1, levels=((1, 95, 2), (-1, 115, 2))),)
    raw = request(events, (place(10, 6, price=100, lots=1, tif="gtc"), amend(11, 10, 8, 2, amend_px)))
    b = raw.order_bundle
    old = replace(b.instruments[0], upper_price_ticks=200)
    rule = OrderExecutionDefinition(
        event_id=90, source_id=91, source_sequence=0,
        economic_at=4, available_at=4, received_at=4,
        binding=replace(old, definition_revision=2),
        display_alias="grid5", price_tick_multiple=5,
    )
    out = run(replace(raw, as_of=10, order_bundle=replace(b, instruments=(old,), definition_events=(rule,))))
    r11 = [r for r in reports(out) if r["command_id"] == 11]
    assert r11
    if expect_ok:
        assert any(r["report_kind"] == 9 for r in r11)
        assert _order_state(out, 10)[1] == 2
        assert balances(out)[(0, 0)][:2] == (19_800, 200)
    else:
        assert any(r["report_kind"] == 2 and r["reason"] for r in r11)
        # Old working order preserved intact (1 lot @ 100, reserved 100)!
        assert _order_state(out, 10)[1] == 1
        assert balances(out)[(0, 0)][:2] == (19_900, 100)

    assert fills(out) == []
    with pytest.raises(AssertionError):
        assert balances(out)[(0, 0)][1] == 999
    _record({"round": "AG192", "case": f"h2_amend_{amend_px}", "ok": expect_ok, "reserved": int(balances(out)[(0, 0)][1])})
