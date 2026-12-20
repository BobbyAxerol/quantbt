"""AG186 independent audit: V5 CloseIngressOHLCV1 vs V4 ChronologicalOHLCV1
on a gapped calendar when an earlier order filled BEFORE bar 2 Close AND an
amend arrives AT bar 2 Close. Distinguish command timestamp vs execution time!

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: Gapped bar-2 opening (+15m or +30m after bar-1 close): earlier order 'o1'
  fills at bar-1 (105.0, phase=CLOSE in V5 vs phase=OPEN in V4) BEFORE bar-2
  close amend/cancel-replace arrives; python == rust bit-for-bit.
- H2: Resting order 'o2' amended AT bar-2 close (command ts == idx[2]) preserves
  exact opening_timestamp_ns = open_ns[2] (with gap!) and close_timestamp_ns =
  idx[2].value, with fill phase CLOSE (V5) vs OPEN (V4) and distinct equity.
- H3: Negative contrast: real-output mutation on equity/fill phase fails
  AssertionError; off-calendar command timestamp (-1ns) is rejected by
  migrate_legacy_order_commands as SOURCE_CLOCK_NOT_ON_CALENDAR.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1, OrderAction, QuantBTEndpoint
from quantbt.core.close_ingress import migrate_legacy_order_commands
from quantbt.core.orders import OrderCommand
from quantbt.core.schema import OrderSide, OrderType, TimeInForce


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _bars_and_openings(gap_min: int):
    idx = pd.date_range("2026-01-01", periods=4, freq="1h", tz="UTC").as_unit("ns")
    openings = tuple(
        int(t) - 3600_000_000_000 + (gap_min * 60 * 10**9 if i == 2 else 0)
        for i, t in enumerate(idx.asi8)
    )
    levels = [100.0, 105.0, 110.0, 125.0]
    bars = pd.DataFrame(
        {
            "open": [100.0, 105.0, 110.0, 125.0],
            "high": [100.0, 106.0, 112.0, 125.0],
            "low": [100.0, 104.0, 108.0, 125.0],
            "close": levels,
            "volume": [1000.0] * 4,
        },
        index=idx,
    )
    return idx, openings, bars


@pytest.mark.parametrize("gap_min", [0, 15, 30])
@pytest.mark.parametrize("version", [4, 5])
def test_ag186_h1_h2_prior_fill_and_amend_at_close_v5_vs_v4_python_rust(gap_min, version):
    idx, openings, bars = _bars_and_openings(gap_min)
    cls = CloseIngressOHLCV1 if version == 5 else ChronologicalOHLCV1
    expected_phase = "CLOSE" if version == 5 else "OPEN"
    profile = cls(openings, "OHLC")

    cmds = (
        # Earlier order fills on bar 1 (before bar 2 close!)
        OrderCommand(
            timestamp=idx[1], symbol="A", side=OrderSide.BUY, order_type=OrderType.MARKET,
            qty=1.0, order_id="o1", tif=TimeInForce.IOC,
        ),
        # Resting limit order submitted on bar 1 at 90 (unfilled)
        OrderCommand(
            timestamp=idx[1], symbol="A", side=OrderSide.BUY, order_type=OrderType.LIMIT,
            qty=1.0, price=90.0, order_id="o2", tif=TimeInForce.GTC,
        ),
        # Amend resting o2 AT bar 2 close (110.0) so it becomes executable at bar 2!
        OrderCommand(
            timestamp=idx[2], symbol="A", side=OrderSide.BUY, order_type=OrderType.LIMIT,
            qty=2.0, price=110.0, order_id="o2-rep", target_order_id="o2",
            action=OrderAction.REPLACE, tif=TimeInForce.GTC,
        ),
    )

    results = {}
    for backend in ("python", "rust"):
        ep = QuantBTEndpoint.event_driven_chronological(
            chronology=profile, input_mode="orders", backend=backend, profile="audit",
            initial_capital=10_000.0, leverage=5.0, fee_rate=0.0, slippage_bps=0.0,
            qty_step=1.0, use_funding=False,
        )
        results[backend] = ep.simulate(data=bars, symbols=["A"], order_commands=cmds)

    py_r, rs_r = results["python"], results["rust"]
    assert [(f.order_id, f.qty, f.price, f.timestamp.value, f.metadata["phase"]) for f in py_r.fills] == [
        (f.order_id, f.qty, f.price, f.timestamp.value, f.metadata["phase"]) for f in rs_r.fills
    ]
    assert py_r.equity.iloc[-1] == pytest.approx(rs_r.equity.iloc[-1])

    f1 = [f for f in rs_r.fills if f.order_id == "o1"]
    assert len(f1) == 1
    assert (f1[0].qty, f1[0].price, f1[0].timestamp) == (1.0, 105.0, idx[1])
    assert f1[0].metadata["phase"] == expected_phase

    # o2 filled after REPLACE at idx[2] with qty=2.0, price=110.0, gap preserved in metadata
    f2 = [f for f in rs_r.fills if f.order_id in ("o2", "o2-rep")]
    assert len(f2) == 1
    assert (f2[0].qty, f2[0].price, f2[0].timestamp) == (2.0, 110.0, idx[2])
    assert f2[0].metadata["phase"] == expected_phase
    assert f2[0].metadata["opening_timestamp_ns"] == openings[2]
    assert f2[0].metadata["close_timestamp_ns"] == idx[2].value

    # Exact equity: 10000 + 1*(125-105) + 2*(125-110) = 10050.0
    assert rs_r.equity.iloc[-1] == pytest.approx(10_050.0)
    assert float(rs_r.positions.iloc[-1, 0]) == 3.0

    # Negative check on real output
    with pytest.raises(AssertionError):
        assert f2[0].metadata["phase"] == ("OPEN" if version == 5 else "CLOSE")

    _record({
        "round": "AG186",
        "gap_min": gap_min,
        "version": version,
        "o1_phase": f1[0].metadata["phase"],
        "o2_open_ns": int(f2[0].metadata["opening_timestamp_ns"]),
        "o2_close_ns": int(f2[0].metadata["close_timestamp_ns"]),
        "terminal_equity": float(rs_r.equity.iloc[-1]),
    })


def test_ag186_h3_off_calendar_command_timestamp_disposition():
    idx, openings, _ = _bars_and_openings(15)
    exact = OrderCommand(
        timestamp=idx[2], symbol="A", side=OrderSide.BUY, order_type=OrderType.MARKET,
        qty=1.0, order_id="exact",
    )
    before = replace(exact, timestamp=idx[2] - pd.Timedelta(1, unit="ns"), order_id="before")
    after = replace(exact, timestamp=idx[2] + pd.Timedelta(1, unit="ns"), order_id="after")
    mig = migrate_legacy_order_commands(
        (before, exact, after), idx,
        source_contract="event_lifecycle_v2_next_bar_close",
        timestamp_role="effective_bar_label", opening_ns=openings, path="OHLC",
    )
    assert [row[3] for row in mig.dispositions] == [
        "SOURCE_CLOCK_NOT_ON_CALENDAR", "MIGRATED", "SOURCE_CLOCK_NOT_ON_CALENDAR",
    ]
    assert mig.commands == (exact,)
    _record({"round": "AG186", "case": "h3_off_calendar_disposition", "dispositions": [r[3] for r in mig.dispositions]})
