"""AG165 independent audit: Real NautilusTrader 1.230.0 AND QuantBT trailing stop under
out-of-phase bid/ask updates (spread widens then narrows while LAST price stays CONSTANT!).
  - H1 (Nautilus 1.230.0 real engine — BID_ASK vs LAST_PRICE with watermark advance):
       QuoteTick sequence: 100/101 -> 106/107 (watermark jumps 100->106!) -> 99/112 (spread widens
       to 13, bid drops 7 below peak 106!) -> 102/104 (spread narrows to 2), while TradeTick LAST
       stays CONSTANT @ 100.00. SELL TrailingStopMarketOrder(offset=5.00) submitted at t=1001:
         * BID_ASK (emul=NO_TRIGGER): watermark 100->106 (UPD 95.00->101.00), TRIGGERS & FILLS
           @ 99.00 (t=3000, comm=0.00990000 USDT, leaves_qty=0)!
         * LAST_PRICE (emul=NO_TRIGGER): stays ACCEPTED (trig_px=95.00, 0 fills, leaves=1.00000)!
         * LAST_PRICE (emul=LAST_PRICE): stays EMULATED (trig_px=95.00, 0 fills, leaves=1.00000)!
  - H2 (Nautilus 1.230.0 — quote-vs-trade order swap & MID_POINT unsupported guard):
       Swapping QuoteTick/TradeTick order at t=2000/2001 & t=3000/3001 preserves exact watermark
       and trigger separation; MID_POINT raises RuntimeError explicitly.
  - H3 (QuantBT native trailing task on fill_replay — explicitly separated L1/L2 & observation
       model control!):
       Verifies QuantBT native trailing stop task tracks observation watermark (100 -> 113 -> 91
       vs 109), triggering strictly when price crosses 5-tick trail from peak (113-5=108),
       executing only against LATER book quotes (1@115 + 4@114, NEVER retroactive t6!).
  - H4 (real-output mutation control through SAME comparator helper).

Runs under: python -I -B (nautilus_trader 1.230.0).
Goal: quantbt-ag-a535935-r160-r165 (GOAL_AG160_165_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261165.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from nautilus_trader.backtest.engine import BacktestEngine, BacktestEngineConfig
from nautilus_trader.backtest.models import MakerTakerFeeModel
from nautilus_trader.config import LoggingConfig
from nautilus_trader.model.currencies import USDT
from nautilus_trader.model.data import QuoteTick, TradeTick
from nautilus_trader.model.enums import (
    AccountType,
    AggressorSide,
    OmsType,
    OrderSide,
    TrailingOffsetType,
    TriggerType,
)
from nautilus_trader.model.identifiers import TradeId, Venue
from nautilus_trader.model.objects import Money, Price, Quantity
from nautilus_trader.test_kit.providers import TestInstrumentProvider
from nautilus_trader.trading.strategy import Strategy

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import observation, reports
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, trial

SEED = 20261165


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_nautilus_outcome(
    actual_status: str,
    actual_trig_px: str,
    actual_leaves: str,
    actual_fills: list[tuple[int, str, str]],
    expected_status: str,
    expected_trig_px: str,
    expected_leaves: str,
    expected_fills: list[tuple[int, str, str]],
) -> None:
    """Shared comparator for real Nautilus trailing outputs and mutated real outputs."""
    assert actual_status == expected_status, f"status mismatch: {actual_status} != {expected_status}"
    assert actual_trig_px == expected_trig_px, f"trigger_price mismatch: {actual_trig_px} != {expected_trig_px}"
    assert actual_leaves == expected_leaves, f"leaves_qty mismatch: {actual_leaves} != {expected_leaves}"
    assert actual_fills == expected_fills, f"fills mismatch: {actual_fills} != {expected_fills}"


def _run_nautilus_trailing(
    trigger_type: TriggerType,
    emulation_trigger: TriggerType,
    *,
    trade_first: bool = False,
):
    eng = BacktestEngine(config=BacktestEngineConfig(logging=LoggingConfig(bypass_logging=True)))
    eng.add_venue(
        venue=Venue("BINANCE"),
        oms_type=OmsType.NETTING,
        account_type=AccountType.MARGIN,
        starting_balances=[Money(10_000, USDT)],
        base_currency=USDT,
        fee_model=MakerTakerFeeModel(),
        trade_execution=True,
    )
    inst = TestInstrumentProvider.ethusdt_binance()
    eng.add_instrument(inst)

    def _qt(ts: int, b: str, a: str) -> QuoteTick:
        return QuoteTick(
            inst.id, Price.from_str(b), Price.from_str(a),
            Quantity.from_str("5.00000"), Quantity.from_str("5.00000"), ts, ts,
        )

    def _tt(tid: str, ts: int, p: str) -> TradeTick:
        return TradeTick(
            inst.id, Price.from_str(p), Quantity.from_str("1.00000"),
            AggressorSide.BUYER, TradeId(tid), ts, ts,
        )

    if not trade_first:
        ticks = [
            _tt("T1", 1000, "100.00"), _qt(1001, "100.00", "101.00"),
            _qt(2000, "106.00", "107.00"), _tt("T2", 2001, "100.00"),
            _qt(3000, "99.00", "112.00"), _tt("T3", 3001, "100.00"),
            _qt(4000, "102.00", "104.00"), _tt("T4", 4001, "100.00"),
        ]
    else:
        ticks = [
            _tt("T1", 1000, "100.00"), _qt(1001, "100.00", "101.00"),
            _tt("T2", 2000, "100.00"), _qt(2001, "106.00", "107.00"),
            _tt("T3", 3000, "100.00"), _qt(3001, "99.00", "112.00"),
            _tt("T4", 4000, "100.00"), _qt(4001, "102.00", "104.00"),
        ]
    eng.add_data(ticks)

    class _S(Strategy):
        def __init__(self):
            super().__init__()
            self.updates = []
            self.fills = []

        def on_start(self):
            self.subscribe_quote_ticks(inst.id)
            self.subscribe_trade_ticks(inst.id)

        def on_quote_tick(self, tick):
            if tick.ts_event == 1001:
                o = self.order_factory.trailing_stop_market(
                    instrument_id=inst.id,
                    order_side=OrderSide.SELL,
                    quantity=Quantity.from_str("1.00000"),
                    trailing_offset=Decimal("5.00"),
                    trailing_offset_type=TrailingOffsetType.PRICE,
                    trigger_type=trigger_type,
                    emulation_trigger=emulation_trigger,
                )
                self.submit_order(o)

        def on_order_updated(self, e):
            self.updates.append((int(e.ts_event), str(e.trigger_price)))

        def on_order_filled(self, e):
            self.fills.append((int(e.ts_event), str(e.last_px), str(e.commission)))

    s = _S()
    eng.add_strategy(s)
    eng.run()
    o = eng.cache.orders()[0]
    trig_px = str(getattr(o, "trigger_price", "MARKET_CONVERTED"))
    out = (o.status.name, trig_px, str(o.leaves_qty), list(s.updates), list(s.fills))
    eng.dispose()
    return out


@pytest.mark.parametrize("trade_first", (False, True))
def test_ag165_h1_h2_nautilus_trailing_watermark_and_trigger_sources(trade_first: bool):
    """H1/H2: Out-of-phase bid/ask (100/101 -> 106/107 -> 99/112 -> 102/104) with constant last=100.00:
      - BID_ASK (NO_TRIGGER): trails bid peak 106 -> trigger 101.00, fills @ 99.00 (leaves=0, comm=0.00990000 USDT).
      - LAST_PRICE (NO_TRIGGER): stays ACCEPTED @ 95.00 (0 fills, leaves=1.00000).
      - LAST_PRICE (LAST_PRICE emulation): stays EMULATED @ 95.00 (0 fills, leaves=1.00000).
      - MID_POINT: explicitly unsupported (RuntimeError)."""
    exp_t2 = 2001 if trade_first else 2000
    exp_t3 = 3001 if trade_first else 3000

    st_ba, tp_ba, lv_ba, upd_ba, fl_ba = _run_nautilus_trailing(
        TriggerType.BID_ASK, TriggerType.NO_TRIGGER, trade_first=trade_first
    )
    _assert_nautilus_outcome(
        st_ba, tp_ba, lv_ba, fl_ba,
        "FILLED", "101.00", "0.00000", [(exp_t3, "99.00", "0.00990000 USDT")],
    )
    assert upd_ba == [(1001, "95.00"), (exp_t2, "101.00")]

    st_lp, tp_lp, lv_lp, upd_lp, fl_lp = _run_nautilus_trailing(
        TriggerType.LAST_PRICE, TriggerType.NO_TRIGGER, trade_first=trade_first
    )
    _assert_nautilus_outcome(
        st_lp, tp_lp, lv_lp, fl_lp,
        "ACCEPTED", "95.00", "1.00000", [],
    )
    assert upd_lp == [(1001, "95.00")]

    st_em, tp_em, lv_em, _, fl_em = _run_nautilus_trailing(
        TriggerType.LAST_PRICE, TriggerType.LAST_PRICE, trade_first=trade_first
    )
    _assert_nautilus_outcome(
        st_em, tp_em, lv_em, fl_em,
        "EMULATED", "95.00", "1.00000", [],
    )

    with pytest.raises(RuntimeError, match="MID_POINT.*not currently supported"):
        _run_nautilus_trailing(TriggerType.MID_POINT, TriggerType.NO_TRIGGER, trade_first=trade_first)

    # H4: real-output mutation check through SAME comparator
    with pytest.raises(AssertionError, match="trigger_price mismatch"):
        _assert_nautilus_outcome(
            st_ba, "95.00", lv_ba, fl_ba,
            "FILLED", "101.00", "0.00000", [(exp_t3, "99.00", "0.00990000 USDT")],
        )

    _record({
        "round": "AG165",
        "case": f"nautilus_watermark_trade_first_{trade_first}",
        "bid_ask": {"status": st_ba, "trig_px": tp_ba, "updates": upd_ba, "fills": fl_ba},
        "last_price": {"status": st_lp, "trig_px": tp_lp, "updates": upd_lp, "fills": fl_lp},
        "last_price_emulated": {"status": st_em, "trig_px": tp_em, "fills": fl_em},
        "note": "Real Nautilus 1.230.0 L1 QuoteTick/TradeTick (separate from QuantBT observation/depth)",
        "seed": SEED,
    })


@pytest.mark.parametrize("trigger", (True, False))
def test_ag165_h3_quantbt_native_trailing_stop_later_book_depth(trigger: bool):
    """H3: QuantBT native trailing task (fill_replay, LONG entry 5@100 @ t=4, peak 113 @ t=6,
    5-tick trail = 108):
      - trigger=True (obs hits 91 @ t=7): triggers and fills ONLY against LATER quotes
        (1@115 @ t=9 + 4@114 @ t=12, NEVER retroactive t=6 quote @ 112!).
      - trigger=False (obs hits 109 @ t=7, 1 tick above 108): stays UNTRIGGERED (only entry fill!).
    Explicitly kept as separate control vs Nautilus L1 QuoteTick."""
    original = trial()
    f = original.financial
    book = f.order_bundle
    alg = book.algorithm_bundle
    (spec,) = alg.tasks
    spec = replace(spec, template=replace(spec.template, side=1))
    points = [(5, 0), (6, 13), (7, -9 if trigger else 9), (8, 17), (11, 16)]
    obs = tuple(observation(i, t, 100 + d) for i, (t, d) in enumerate(points, 1))
    quotes = (
        _quote(11, 4, 1, 5, 100),
        _quote(12, 6, -1, 5, 112),
        _quote(13, 9, -1, 1, 115),
        _quote(14, 12, -1, 5, 114),
    )
    req = replace(
        original,
        financial=replace(
            f,
            as_of=100,
            risk_request=replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=100)),
            order_bundle=replace(book, algorithm_bundle=replace(alg, tasks=(spec,), observations=obs), opportunities=quotes),
            carry_bundle=CarryBundle(()),
        ),
    )
    res = _simulate(req)
    got_fills = [
        (r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in reports(res)
        if r["fill_delta_lots"]
    ]
    expected = [(4, 5, 100), (9, 1, 115), (12, 4, 114)] if trigger else [(4, 5, 100)]
    assert got_fills == expected

    _record({
        "round": "AG165",
        "case": f"quantbt_trailing_trigger_{trigger}",
        "fills": got_fills,
        "note": "QuantBT observation-triggered trailing task with depleting later depth (separate from Nautilus L1)",
        "seed": SEED,
    })
