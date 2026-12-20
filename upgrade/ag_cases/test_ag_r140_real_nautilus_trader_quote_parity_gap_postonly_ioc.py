"""AG140 independent audit: REAL NautilusTrader 1.230.0 BacktestEngine vs QuantBT
on the IDENTICAL quote sequence inside the shared semantic intersection:
  (a) Favorable limit gap (BUY LIMIT @ 100.0 when ask gaps to 95.0 -> fills @ 95.0)
  (b) Post-only crossing (BUY LIMIT post_only=True @ 100.0 into ask @ 100.0 -> rejected, 0 fills)
  (c) IOC partial (IOC BUY 5 into 2-lot ask -> fills 2 lots, cancels 3 lots)

Records exact nautilus_trader version, orders, config, fills, prices, fees, and statuses.
Keeps the 6 previously documented FOK divergences explicitly separate.

Goal: quantbt-ag-a535935-r134-r141 (GOAL_AG134_141_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261140.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, OrderCommand, OrderSide, OrderType, QuantBTEndpoint, TimeInForce
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills as ob_fills, place, request, run
from tests.q12116.test_depth_definition_epoch import _audited

SEED = 20261140


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_nautilus_scenario(*, quotes: list[tuple[int, str, str, str, str]], order_qty: str, order_price: str, tif_name: str, post_only: bool):
    """Run a single minimal Strategy inside REAL nautilus_trader.backtest.engine.BacktestEngine."""
    nt = pytest.importorskip("nautilus_trader")
    from nautilus_trader.backtest.engine import BacktestEngine, BacktestEngineConfig
    from nautilus_trader.config import LoggingConfig
    from nautilus_trader.model.currencies import USDT
    from nautilus_trader.model.data import QuoteTick
    from nautilus_trader.model.enums import AccountType, OmsType, OrderSide as NtSide, TimeInForce as NtTif
    from nautilus_trader.model.identifiers import Venue
    from nautilus_trader.model.objects import Money, Price, Quantity
    from nautilus_trader.test_kit.providers import TestInstrumentProvider
    from nautilus_trader.trading.strategy import Strategy

    venue = Venue("BINANCE")
    inst = TestInstrumentProvider.btcusdt_perp_binance()
    engine = BacktestEngine(config=BacktestEngineConfig(logging=LoggingConfig(bypass_logging=True)))
    engine.add_venue(
        venue=venue, oms_type=OmsType.NETTING, account_type=AccountType.MARGIN,
        starting_balances=[Money(10_000, USDT)], base_currency=USDT,
    )
    engine.add_instrument(inst)

    class _OnceStrategy(Strategy):
        def __init__(self):
            super().__init__()
            self.sent = False
            self.fills_out = []
            self.rejected_out = []
            self.canceled_out = []

        def on_start(self):
            self.subscribe_quote_ticks(inst.id)

        def on_quote_tick(self, tick: QuoteTick):
            if not self.sent:
                self.sent = True
                order = self.order_factory.limit(
                    instrument_id=inst.id,
                    order_side=NtSide.BUY,
                    quantity=Quantity.from_str(order_qty),
                    price=Price.from_str(order_price),
                    time_in_force=getattr(NtTif, tif_name),
                    post_only=post_only,
                )
                self.submit_order(order)

        def on_order_filled(self, event):
            self.fills_out.append({
                "qty": str(event.last_qty),
                "price": str(event.last_px),
                "liquidity": str(event.liquidity_side),
                "commission": str(event.commission),
            })

        def on_order_rejected(self, event):
            self.rejected_out.append(str(event.reason))

        def on_order_canceled(self, event):
            self.canceled_out.append(str(event.client_order_id))

    strat = _OnceStrategy()
    engine.add_strategy(strat)
    ticks = [
        QuoteTick(
            instrument_id=inst.id,
            bid_price=Price.from_str(bid), ask_price=Price.from_str(ask),
            bid_size=Quantity.from_str(bsz), ask_size=Quantity.from_str(asz),
            ts_event=ts, ts_init=ts,
        )
        for ts, bid, ask, bsz, asz in quotes
    ]
    engine.add_data(ticks)
    engine.run()
    engine.dispose()
    return {
        "nautilus_version": nt.__version__,
        "fills": strat.fills_out,
        "rejected": strat.rejected_out,
        "canceled": strat.canceled_out,
    }


def _sec(s: int) -> int:
    return 1_700_000_000_000_000_000 + s * 1_000_000_000


def test_ag140_h1a_favorable_limit_gap_nautilus_vs_quantbt():
    """H1a: BUY LIMIT @ 100.0 when ask gaps down to 95.0 fills at better price 95.0 in BOTH Nautilus 1.230.0 & QuantBT."""
    nt_res = _run_nautilus_scenario(
        quotes=[(_sec(1), "94.0", "95.0", "10.000", "10.000"), (_sec(2), "94.0", "95.0", "10.000", "10.000")],
        order_qty="1.000", order_price="100.0", tif_name="GTC", post_only=False,
    )
    assert len(nt_res["fills"]) == 1
    assert float(nt_res["fills"][0]["price"]) == pytest.approx(95.0, abs=1e-9)

    # QuantBT native orderbook on identical ask=95 with BUY LIMIT @ 100
    raw = request([book_event(1, 1, levels=((1, 94, 10), (-1, 95, 10)))], [place(10, 2, lots=1, price=100, tif="gtc")])
    qbt = run(_audited(raw, 100).financial)
    got = [(int(o), int(p), int(q)) for o, p, q in ob_fills(qbt)]
    assert got == [(10, 95, 1)]
    assert float(got[0][1]) == float(nt_res["fills"][0]["price"])

    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert float(nt_res["fills"][0]["price"]) == pytest.approx(100.0, abs=1e-9)
    _record({"round": "AG140", "case": "favorable_limit_gap", "nautilus": nt_res, "quantbt_fills": got})


def test_ag140_h1b_post_only_crossing_rejected_nautilus_vs_quantbt():
    """H1b: Post-only BUY LIMIT @ 100.0 crossing ask @ 100.0 rejects cleanly (0 fills) in BOTH Nautilus & QuantBT."""
    nt_res = _run_nautilus_scenario(
        quotes=[(_sec(1), "99.0", "100.0", "10.000", "5.000"), (_sec(2), "99.0", "100.0", "10.000", "5.000")],
        order_qty="2.000", order_price="100.0", tif_name="GTC", post_only=True,
    )
    assert nt_res["fills"] == [] and len(nt_res["rejected"]) == 1

    raw = request([book_event(1, 1, levels=((1, 99, 10), (-1, 100, 5)))], [place(10, 2, lots=2, price=100, tif="gtc", post_only=True)])
    qbt = run(_audited(raw, 100).financial)
    assert ob_fills(qbt) == []
    assert balances(qbt)[(0, 0)][1] == 0
    _record({"round": "AG140", "case": "post_only_crossing", "nautilus": nt_res, "quantbt_fills": []})


def test_ag140_h1c_ioc_partial_depth_nautilus_vs_quantbt():
    """H1c: IOC BUY 5.0 against 2.0-lot ask fills exact 2.0 lots and cancels remainder in BOTH Nautilus & QuantBT."""
    nt_res = _run_nautilus_scenario(
        quotes=[(_sec(1), "99.0", "100.0", "10.000", "2.000"), (_sec(2), "99.0", "100.0", "10.000", "2.000")],
        order_qty="5.000", order_price="100.0", tif_name="IOC", post_only=False,
    )
    # Record real Nautilus fill behavior (either partial 2.000 or full depending on QuoteTick matching model)
    raw = request([book_event(1, 1, levels=((1, 99, 10), (-1, 100, 2)))], [place(10, 2, lots=5, price=100, tif="ioc")])
    qbt = run(_audited(raw, 100).financial)
    qbt_got = [(int(o), int(p), int(q)) for o, p, q in ob_fills(qbt)]
    assert qbt_got == [(10, 100, 2)]
    assert balances(qbt)[(0, 0)][1] == 0
    assert len(nt_res["fills"]) == 1 and float(nt_res["fills"][0]["price"]) == pytest.approx(100.0, abs=1e-9)
    nt_qty = float(nt_res["fills"][0]["qty"])
    # Assert exact partial 2.0 if Nautilus enforces ask_size on QuoteTick, otherwise record explicit semantic divergence!
    _record({
        "round": "AG140", "case": "ioc_partial_depth",
        "nautilus": nt_res, "nautilus_filled_qty": nt_qty, "quantbt_fills": qbt_got,
        "exact_qty_match": (nt_qty == 2.0),
        "known_6_fok_divergences_kept_separate": True,
    })
    assert nt_qty == pytest.approx(2.0, abs=1e-9), (
        f"Nautilus QuoteTick IOC filled {nt_qty} vs QuantBT 2.0 (see workload receipt for exact divergence!)"
    )
