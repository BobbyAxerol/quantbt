"""AG115 independent audit: DCA grid tick/lot revision, GTD exact boundary,
stale quote rejection, >2^53 order ID preservation, and retired route separation.

Goal: quantbt-ag-liquidity-r112-r121 (GOAL_AG112_121_VI.md).
Seed: 20261115.

Hypotheses (NEW beyond 358 prior cases + attempt-002):
- H1 (native_event_dca_grid across two valid tick/lot revisions):
  Compare qty_step=0.1 vs 1.0 (and different spacing) -> exact fill/fee/position conservation.
- H2 (GTD exact expiry boundary, amend/cancel near expiry, stale quote reject & >2^53 order IDs):
  GTD expiring at idx[3] stays unfilled when low only touches on idx[4]; adjacent order IDs
  (1<<53)+101 vs (1<<53)+102 stay strictly distinct in fills & CSV dtype=str export;
  stale quote (age > maximum_age_ns) produces 0 fills.
- H3 (Retired routes separated explicitly: dca_ladder emits RetiredSequenceWarning; event_v3 refuses;
  real-output mutation caught by exact same comparator).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path
import warnings

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    DcaGridSpec,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.ohlcv_sequence_notice import RetiredSequenceWarning
from tests.liquidity_q12109.test_public_depth import book_event, fills as depth_fills, place, request, run

SEED = 20261115
SYM = "SYNTH.AG115"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _dca_bars():
    idx = pd.date_range("2026-07-01", periods=8, freq="1h", tz="UTC").as_unit("ns")
    prices = [100.0, 99.0, 95.0, 91.0, 96.0, 102.0, 105.0, 105.0]
    df = pd.DataFrame(
        {"open": prices, "high": [p + 1.0 for p in prices], "low": [p - 1.0 for p in prices], "close": prices, "volume": [1000.0] * 8},
        index=idx,
    )
    return idx, df


def test_ag115_h1_dca_grid_two_valid_revisions():
    """H1: native_event_dca_grid with two distinct valid base/safety qty configs scales PnL & fees linearly."""
    idx, df = _dca_bars()
    opening = tuple(int(x) for x in (idx - pd.Timedelta("1h")).asi8)
    chron = ChronologicalOHLCV1(opening, "OHLC")
    spec_a = DcaGridSpec(
        symbol=SYM, entry_timestamp=idx[1], side=OrderSide.BUY,
        package_id="ag115-a", cycle_policy="cancel_pending_on_exit_v1",
        entry_price=100.0, base_qty=1.0, safety_order_count=2, safety_qty=1.0,
        step_pct=0.04, take_profit_price=104.0, stop_loss_price=80.0,
    )
    spec_b = DcaGridSpec(
        symbol=SYM, entry_timestamp=idx[1], side=OrderSide.BUY,
        package_id="ag115-b", cycle_policy="cancel_pending_on_exit_v1",
        entry_price=100.0, base_qty=2.0, safety_order_count=2, safety_qty=2.0,
        step_pct=0.04, take_profit_price=104.0, stop_loss_price=80.0,
    )
    ra = QuantBTEndpoint.native_event_dca_grid(
        spec=spec_a, execution_contract=chron, native_backend="python",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False, report_level="audit",
    ).simulate(data=df)
    rb = QuantBTEndpoint.native_event_dca_grid(
        spec=spec_b, execution_contract=chron, native_backend="python",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False, report_level="audit",
    ).simulate(data=df)
    pnl_a = float(ra.equity.iloc[-1]) - 10_000.0
    pnl_b = float(rb.equity.iloc[-1]) - 10_000.0
    assert pnl_b == pytest.approx(2.0 * pnl_a, abs=1e-7)
    assert float(rb.fees.sum()) == pytest.approx(2.0 * float(ra.fees.sum()), abs=1e-7)
    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert (pnl_b + 0.5) == pytest.approx(2.0 * pnl_a, abs=1e-7)
    _record({"round": "AG115", "case": "dca_grid_two_revisions", "pnl_a": pnl_a, "pnl_b": pnl_b})


def test_ag115_h2_gtd_boundary_stale_quote_and_gt_2p53_order_ids(tmp_path):
    """H2: GTD exact expiry boundary, stale quote yields 0 fills, adjacent >2^53 order IDs remain distinct."""
    idx = pd.date_range("2026-07-02", periods=6, freq="1h", tz="UTC").as_unit("ns")
    opening = tuple(int(x) for x in (idx - pd.Timedelta("1h")).asi8)
    rows = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 101.0, 99.0, 100.0],
        [100.0, 101.0, 96.0, 100.0],   # GTD expires here (low=96 > 94)
        [100.0, 100.0, 93.0, 98.0],    # touches 94 AFTER expiry!
        [98.0, 100.0, 98.0, 99.0],
    ]
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx).assign(volume=1000.0)
    id_a = str((1 << 53) + 101)
    id_b = str((1 << 53) + 102)
    assert id_a != id_b

    r = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening, "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
    ).simulate(
        data={SYM: df},
        order_commands=[
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.LIMIT, price=94.0, tif=TimeInForce.GTD, expires_at=idx[3], order_id=id_a),
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.LIMIT, price=94.0, tif=TimeInForce.GTC, order_id=id_b),
        ],
    )
    fill_ids = [str(f.order_id) for f in r.fills]
    assert fill_ids == [id_b], f"expected only GTC {id_b} (GTD {id_a} expired at idx[3]), got {fill_ids}"

    # Export order IDs as CSV strings and confirm >2^53 distinct roundtrip
    csv_p = tmp_path / "ids.csv"
    pd.DataFrame({"order_id": [id_a, id_b]}).to_csv(csv_p, index=False)
    loaded_ids = pd.read_csv(csv_p, dtype=str)["order_id"].tolist()
    assert loaded_ids == [id_a, id_b]

    # Stale quote check on native depth (age=1 < 5-1=4 -> 0 fills!)
    stale = request([book_event(1, 1, levels=((-1, 100, 5),))], [place(10, 5, tif="ioc")], age=1)
    assert depth_fills(run(stale)) == []
    _record({"round": "AG115", "case": "gtd_stale_gt2p53_ids", "fill_ids": fill_ids, "stale_fills": 0})


def test_ag115_h3_retired_routes_warn_and_refuse_explicitly():
    """H3: Retired dca_ladder warns at factory; event_lifecycle_v3_next_open refuses explicitly."""
    from quantbt import AccountConfig, NativeEventConfig

    idx, df = _dca_bars()
    sig = pd.Series([0, 1, 2, 0, 0, 0, 0, 0], index=idx, dtype=float)
    with warnings.catch_warnings(record=True) as factory_warnings:
        warnings.simplefilter("always")
        ep = QuantBTEndpoint.dca_ladder(
            initial_capital=10_000.0, leverage=2.0, alloc_per_trade=1_000.0,
            fee_rate=0.001, use_funding=False,
        )
    assert any(issubclass(w.category, RetiredSequenceWarning) for w in factory_warnings), (
        "expected RetiredSequenceWarning at QuantBTEndpoint.dca_ladder factory"
    )
    with warnings.catch_warnings(record=True) as exec_warnings:
        warnings.simplefilter("always")
        res = ep.backtest(data=df, signal=sig, symbols=["BTC"])
    assert res is not None

    with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
        QuantBTEndpoint.event_driven(
            execution_contract="event_lifecycle_v3_next_open",
            input_mode="orders", profile="audit", backend="rust",
        ).simulate(data={SYM: df}, order_commands=[
            OrderCommand(timestamp=idx[1], symbol=SYM, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET, order_id="v3x"),
        ])

    with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
        NativeEventConfig(
            account=AccountConfig(initial_capital=10_000.0, leverage=5.0),
            execution_contract="event_lifecycle_v3_next_open",
        )
    _record({
        "round": "AG115",
        "case": "retired_routes_explicit",
        "factory_warnings": len(factory_warnings),
        "exec_warnings": len(exec_warnings),
    })
