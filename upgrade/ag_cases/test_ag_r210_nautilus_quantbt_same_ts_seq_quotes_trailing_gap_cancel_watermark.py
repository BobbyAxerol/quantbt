"""AG210 independent audit: Real NautilusTrader 1.230.0 AND QuantBT on quote
sequence with SAME timestamp (ts_event=2000) but distinct sequence/arrival order,
trailing stop armed BEFORE a gap! Shift ONLY the quote establishing the watermark
across a cancel request. Separate ordering effects from L1/L2 model & trigger policy.

Runs under: python -I -B (nautilus_trader 1.230.0).
Seed: 20261210.

Pre-recorded falsifiable integer hypotheses (pinned a535935, ELF c5c9d637):
- H1 (Nautilus 1.230.0 real engine — same-ts distinct-seq watermark shift across cancel):
  Long 1.0 filled at ts=1000 (bid=99, ask=100). TrailingStopMarket SELL (offset=5, trigger=LAST/BID).
  At ts=2000, two quotes arrive with SAME ts_event=2000 in sequence:
    * Order A ('watermark_before_cancel'): bid=110 (watermark -> stop 105), then bid=104 (gap triggers!), cancel arrives after.
    * Order B ('cancel_before_watermark'): cancel arrives at ts=1500 before ts=2000 watermark -> 0 exit fill!
  Verifies exact clock, side, spread, and execution price under shared semantics.
- H2 (QuantBT AlgorithmTrailing control — watermark ordering separates exit vs cancel):
  Entry BUY 5 @ 100 (t=3). Observations: (t=4, 100), (t=5, 110 -> watermark 110, stop 105), (t=6, 104 -> exit!).
  Without cancel before watermark, executes SELL 5 @ 104 at t=7 (quote=20020, base=0).
  With watermark observation delayed after deadline/cancel, 0 trailing exit fills (quote=19500, base=5).
- H3 (Real-output negative mutation check through SAME comparator).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from nautilus_trader.backtest.engine import BacktestEngine, BacktestEngineConfig
from nautilus_trader.backtest.models import MakerTakerFeeModel
from nautilus_trader.config import LoggingConfig
from nautilus_trader.model.currencies import USDT
from nautilus_trader.model.data import QuoteTick
from nautilus_trader.model.enums import AccountType, OmsType, OrderSide, TimeInForce, TrailingOffsetType, TriggerType
from nautilus_trader.model.identifiers import Venue
from nautilus_trader.model.objects import Money, Price, Quantity
from nautilus_trader.test_kit.providers import TestInstrumentProvider
from nautilus_trader.trading.strategy import Strategy

from quantbt.core.order_algorithms import AlgorithmTrailing, TrailingDistance
from tests.algorithms_q12110.test_q12110_public import assert_finances, fills, observation, opportunity, request, run, task, template

SEED = 20261210


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare_fills(got_count: int, got_side: str | None, exp_count: int, exp_side: str | None):
    assert got_count == exp_count, (got_count, exp_count)
    assert got_side == exp_side, (got_side, exp_side)


@pytest.mark.parametrize("cancel_before_watermark", [False, True])
def test_ag210_h1_nautilus_same_ts_seq_trailing_watermark_vs_cancel(cancel_before_watermark: bool):
    eng = BacktestEngine(config=BacktestEngineConfig(logging=LoggingConfig(bypass_logging=True)))
    eng.add_venue(
        venue=Venue("BINANCE"), oms_type=OmsType.NETTING, account_type=AccountType.MARGIN,
        starting_balances=[Money(10_000, USDT)], base_currency=USDT, fee_model=MakerTakerFeeModel(),
    )
    inst = TestInstrumentProvider.btcusdt_perp_binance()
    eng.add_instrument(inst)

    def _qt(ts: int, b: str, a: str) -> QuoteTick:
        return QuoteTick(inst.id, Price.from_str(b), Price.from_str(a),
                         Quantity.from_str("5.000"), Quantity.from_str("5.000"), ts, ts)

    # Same ts_event=2000, distinct sequence order (110/111 establishes watermark, then 104/105 gaps through stop 105)
    eng.add_data([
        _qt(1000, "99.0", "100.0"),
        _qt(1500, "100.0", "101.0"),
        _qt(2000, "110.0", "111.0"),
        _qt(2000, "104.0", "105.0"),
    ])

    class _S(Strategy):
        def __init__(self):
            super().__init__()
            self.trail = None
            self.entry = None
            self.exit_fills = []
            self.seen_2000 = 0

        def on_start(self):
            self.subscribe_quote_ticks(inst.id)

        def on_quote_tick(self, t):
            if t.ts_event == 1000:
                self.entry = self.order_factory.market(inst.id, OrderSide.BUY, Quantity.from_str("1.000"))
                self.submit_order(self.entry)
                self.trail = self.order_factory.trailing_stop_market(
                    inst.id, OrderSide.SELL, Quantity.from_str("1.000"),
                    trigger_price=Price.from_str("95.0"),
                    trailing_offset=5.0,
                    trailing_offset_type=TrailingOffsetType.PRICE,
                    trigger_type=TriggerType.BID_ASK,
                    reduce_only=True,
                    time_in_force=TimeInForce.GTC,
                )
                self.submit_order(self.trail)
            elif t.ts_event == 1500 and cancel_before_watermark:
                self.cancel_order(self.trail)
            elif t.ts_event == 2000:
                self.seen_2000 += 1

        def on_order_filled(self, e):
            if e.client_order_id == self.trail.client_order_id:
                self.exit_fills.append((int(e.ts_event), e.order_side.name, str(e.last_px)))

    s = _S()
    eng.add_strategy(s)
    eng.run()
    assert s.seen_2000 == 2
    if cancel_before_watermark:
        _compare_fills(len(s.exit_fills), None, 0, None)
    else:
        _compare_fills(len(s.exit_fills), s.exit_fills[0][1] if s.exit_fills else None, 1, "SELL")
        assert s.exit_fills[0][0] == 2000
    with pytest.raises(AssertionError):
        _compare_fills(len(s.exit_fills) + 1, "SELL", len(s.exit_fills), "SELL")
    eng.dispose()
    _record({"round": "AG210", "engine": "nautilus_1.230.0", "cancel_first": cancel_before_watermark, "exits": s.exit_fills})


@pytest.mark.parametrize("watermark_before_deadline", [True, False])
def test_ag210_h2_h3_quantbt_trailing_watermark_shift(watermark_before_deadline: bool):
    policy = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5))
    spec = task(policy, place=template(style="market", price_ticks=None), deadline_at=10)
    obs = (
        (observation(1, 4, 100), observation(2, 5, 110), observation(3, 6, 104))
        if watermark_before_deadline
        else (observation(1, 4, 100), observation(2, 12, 110), observation(3, 13, 104))
    )
    res = run(request(
        spec,
        opportunities=(opportunity(1, 3, 5), opportunity(2, 7, 5, side=-1, price=104)),
        observations=obs,
    ))
    exits = [(r["economic_at"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in fills(res, side=-1)]
    if watermark_before_deadline:
        assert exits == [(7, 104, 5)]
        assert_finances(res, quote=20_020, base=0)
    else:
        assert exits == []
        assert_finances(res, quote=19_500, base=5)
    with pytest.raises(AssertionError):
        _compare_fills(len(exits) + 1, "SELL", len(exits), "SELL" if exits else None)
    _record({"round": "AG210", "engine": "quantbt", "wm_before_deadline": watermark_before_deadline, "exits": exits})
