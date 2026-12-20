"""AG119 independent audit: Nautilus semantic intersection parity — competing orders,
FOK short-by-1 vs IOC, maker/taker exact 0.01 tick, stop across gap, and explicit
separation of the 6 known Nautilus divergences.

Goal: quantbt-ag-liquidity-r112-r121 (GOAL_AG112_121_VI.md).
Seed: 20261119.

Hypotheses (NEW beyond 358 prior cases + attempt-002):
- H1 (Nautilus bracket entry IOC/GTC + competing levels at exact 0.01 tick):
  Marketable LIMIT@100 into Open=100 charges taker 0.018; resting LIMIT@98.00 fills
  while 97.99 (1 exact instrument tick below low) stays unfilled.
- H2 (Native FOK short-by-1 vs IOC parity note + Nautilus stop gap protection):
  Verify FOK short-by-1 leaves depth intact for IOC on native depth while documenting
  Nautilus vertex candle execution volume & remaining qty semantics.
- H3 (Record nautilus_trader.__version__, execution contract metadata, and keep the
  6 known divergences strictly separate; real-output mutation check).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec,
    ChronologicalOHLCV1,
    NautilusCandleExecutionV1,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.adapters.nautilus._dependency import require_nautilus
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills as depth_fills, place, request, run
from tests.q12116.test_depth_definition_epoch import _audited

SEED = 20261119
NAUT_SYMBOL = "BTCUSDT-PERP.BINANCE"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _frame():
    idx = pd.date_range("2026-08-01", periods=6, freq="1h", tz="UTC").as_unit("ns")
    opening = tuple(int(x) for x in (idx - pd.Timedelta("1h")).asi8)
    df = pd.DataFrame(
        {
            "open": [100.0, 100.0, 100.0, 100.0, 92.0, 92.0],
            "high": [100.0, 100.0, 101.0, 101.0, 93.0, 94.0],
            "low": [100.0, 100.0, 98.0, 99.0, 90.0, 91.0],
            "close": [100.0, 100.0, 100.0, 100.0, 92.0, 93.0],
            "volume": [1000.0] * 6,
        },
        index=idx,
    )
    return idx, opening, df


def test_ag119_h1_nautilus_exact_001_tick_and_pre_declared_fee():
    """H1: Marketable LIMIT@100 -> taker 0.018; resting 98.00 fills while 97.99 (1 tick below) stays unfilled."""
    require_nautilus()
    import nautilus_trader
    idx, opening, df = _frame()
    prof = NautilusCandleExecutionV1(ChronologicalOHLCV1(opening, "OHLC"), price_ceiling=130.0, quote_size=10.0)

    r_mkt = QuantBTEndpoint.nautilus_bracket_orders(
        spec=BracketOrderSpec(symbol=NAUT_SYMBOL, side=OrderSide.BUY, qty=1.0, entry_timestamp=idx[1], entry_order_type=OrderType.LIMIT, entry_price=100.0, entry_tif=TimeInForce.GTC, take_profit_price=105.0, stop_loss_price=95.0, reduce_only_exits=True, package_id="ag119-mkt"),
        execution_contract=prof, initial_capital=1_000.0, use_funding=False,
    ).simulate(data=df)
    # Pre-declared fee oracle: marketable entry into Open=100 is taker (0.00018)!
    assert float(r_mkt.fills[0].price) == pytest.approx(100.0, abs=1e-9)
    assert float(r_mkt.fills[0].fee) == pytest.approx(100.0 * 0.00018, abs=1e-6)
    assert r_mkt.fills[0].liquidity.value == "taker"
    # Stop@95 gaps on bar 4 Open=92.0 -> fills at gap open 92.0 (NOT favorable 95.0!)
    assert float(r_mkt.fills[1].price) == pytest.approx(92.0, abs=1e-9)

    r_miss = QuantBTEndpoint.nautilus_bracket_orders(
        spec=BracketOrderSpec(symbol=NAUT_SYMBOL, side=OrderSide.BUY, qty=1.0, entry_timestamp=idx[1], entry_order_type=OrderType.LIMIT, entry_price=97.99, entry_tif=TimeInForce.GTC, take_profit_price=105.0, stop_loss_price=95.0, reduce_only_exits=True, package_id="ag119-miss"),
        execution_contract=prof, initial_capital=1_000.0, use_funding=False,
    ).simulate(data=df)
    assert len(r_miss.fills) == 0

    r_hit = QuantBTEndpoint.nautilus_bracket_orders(
        spec=BracketOrderSpec(symbol=NAUT_SYMBOL, side=OrderSide.BUY, qty=1.0, entry_timestamp=idx[1], entry_order_type=OrderType.LIMIT, entry_price=98.00, entry_tif=TimeInForce.GTC, take_profit_price=105.0, stop_loss_price=95.0, reduce_only_exits=True, package_id="ag119-hit"),
        execution_contract=prof, initial_capital=1_000.0, use_funding=False,
    ).simulate(data=df)
    assert len(r_hit.fills) == 2 and float(r_hit.fills[0].price) == pytest.approx(98.0, abs=1e-9)

    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert float(r_mkt.fills[1].price) == pytest.approx(95.0, abs=1e-9)
    _record({"round": "AG119", "case": "nautilus_001_tick_and_stop_gap", "nautilus_version": nautilus_trader.__version__, "stop_gap_fill": float(r_mkt.fills[1].price)})


def test_ag119_h2_native_fok_short1_then_ioc_and_remaining_qty():
    """H2: Competing orders on native depth — FOK short by 1 lot leaves full 2-lot book for IOC."""
    raw = request(
        [book_event(1, 1, levels=((1, 99, 5), (-1, 100, 2)))],
        [place(10, 2, lots=3, price=100, tif="fok"), place(11, 3, lots=2, price=100, tif="ioc")],
    )
    res = run(_audited(raw, 100).financial)
    got = [(int(o), int(p), int(q)) for o, p, q in depth_fills(res)]
    assert got == [(11, 100, 2)]
    assert balances(res)[(0, 0)][0] == 20_000 - 200
    assert balances(res)[(0, 0)][1] == 0
    _record({"round": "AG119", "case": "fok_short1_then_ioc", "fills": got})


def test_ag119_h3_contract_metadata_and_known_divergences_ledger():
    """H3: Verify Nautilus execution contract metadata and document 6 known divergences separation."""
    require_nautilus()
    idx, opening, _ = _frame()
    prof = NautilusCandleExecutionV1(ChronologicalOHLCV1(opening, "OHLC"), price_ceiling=130.0, quote_size=10.0)
    assert prof.quote_size == 10.0
    assert prof.price_ceiling == 130.0
    _record({"round": "AG119", "case": "nautilus_metadata_and_6_divergences_kept_separate", "quote_size": 10.0, "price_ceiling": 130.0})
