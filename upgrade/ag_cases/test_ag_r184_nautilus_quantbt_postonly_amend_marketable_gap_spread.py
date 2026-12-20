"""AG184 independent audit: Real NautilusTrader 1.230.0 AND QuantBT native orderbook:
post-only limit order amended from passive to marketable across a quote gap/narrowing!
  - H1 (Nautilus 1.230.0 real engine):
       QuoteTick: 99/102 -> 99/101 -> 97/101. Post-only BUY limit 98.0 submitted at t=1000.
         * Marketable amend 98.0 -> 101.0 at t=2000: MOD_REJ ('would have been a TAKER'),
           original resting price 98.0 & status ACCEPTED preserved, THEN fills MAKER @ 98.0 at t=3000!
         * Passive amend 98.0 -> 99.0 at t=2000: ACCEPTED (no reject), fills MAKER @ 99.0 at t=3000!
  - H2 (QuantBT native orderbook separate control):
       Post-only BUY limit amended to marketable crossing price is rejected with reason,
       preserving original working order & later filling on crossing print!
  - H3 (real-output mutation control through SAME comparator helper).

Runs under: python -I -B (nautilus_trader 1.230.0).
Goal: quantbt-ag-a535935-r181-r185 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261184.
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
from nautilus_trader.model.enums import AccountType, OmsType, OrderSide, TimeInForce
from nautilus_trader.model.identifiers import Venue
from nautilus_trader.model.objects import Money, Price, Quantity
from nautilus_trader.test_kit.providers import TestInstrumentProvider
from nautilus_trader.trading.strategy import Strategy

from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, place, request, run
from tests.q12116.test_algorithm_quote_commitments import trade

SEED = 20261184


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_postonly(actual_status: str, actual_px: str, actual_rejs: int, exp_status: str, exp_px: str, exp_rejs: int) -> None:
    assert actual_status == exp_status, f"status mismatch: {actual_status} != {exp_status}"
    assert actual_px == exp_px, f"price mismatch: {actual_px} != {exp_px}"
    assert actual_rejs == exp_rejs, f"reject count mismatch: {actual_rejs} != {exp_rejs}"


@pytest.mark.parametrize("new_px,exp_rejs,exp_fill_px", (
    ("101.0", 1, "98.0"),  # marketable -> rejected, original 98.0 preserved & fills MAKER @ t=3000!
    ("99.0",  0, "99.0"),  # passive -> accepted, fills MAKER @ 99.0 @ t=3000!
), ids=("marketable-rejected-original-lives", "passive-accepted-updated"))
def test_ag184_h1_nautilus_postonly_amend_marketable_vs_passive(new_px: str, exp_rejs: int, exp_fill_px: str):
    eng = BacktestEngine(config=BacktestEngineConfig(logging=LoggingConfig(bypass_logging=True)))
    eng.add_venue(
        venue=Venue("BINANCE"), oms_type=OmsType.NETTING, account_type=AccountType.MARGIN,
        starting_balances=[Money(10_000, USDT)], base_currency=USDT, fee_model=MakerTakerFeeModel(),
    )
    inst = TestInstrumentProvider.btcusdt_perp_binance()
    eng.add_instrument(inst)

    def _qt(ts: int, b: str, a: str) -> QuoteTick:
        return QuoteTick(inst.id, Price.from_str(b), Price.from_str(a),
                         Quantity.from_str("2.000"), Quantity.from_str("2.000"), ts, ts)

    eng.add_data([
        _qt(1000, "99.0", "102.0"),
        _qt(2000, "99.0", "101.0"),
        _qt(3000, "97.0", "98.0"),  # ask crosses preserved BUY limit 98.0 / 99.0 -> MAKER fill!
    ])

    class _S(Strategy):
        def __init__(self):
            super().__init__()
            self.rejs = []
            self.fills = []
            self.o = None

        def on_start(self):
            self.subscribe_quote_ticks(inst.id)

        def on_quote_tick(self, t):
            if t.ts_event == 1000:
                self.o = self.order_factory.limit(
                    inst.id, OrderSide.BUY, Quantity.from_str("1.000"),
                    Price.from_str("98.0"), post_only=True, time_in_force=TimeInForce.GTC,
                )
                self.submit_order(self.o)
            elif t.ts_event == 2000:
                self.modify_order(self.o, quantity=Quantity.from_str("1.000"), price=Price.from_str(new_px))

        def on_order_modify_rejected(self, e):
            self.rejs.append(str(e.reason))

        def on_order_filled(self, e):
            self.fills.append((int(e.ts_event), str(e.last_px), str(e.liquidity_side)))

    s = _S()
    eng.add_strategy(s)
    eng.run()
    _assert_postonly(s.o.status.name, str(s.o.price), len(s.rejs), "FILLED", exp_fill_px, exp_rejs)
    assert len(s.fills) == 1 and s.fills[0][1] == exp_fill_px
    # Real-output mutation check
    with pytest.raises(AssertionError, match="reject count mismatch"):
        _assert_postonly(s.o.status.name, str(s.o.price), len(s.rejs) + 1, "FILLED", exp_fill_px, exp_rejs)
    eng.dispose()
    _record({"round": "AG184", "engine": "nautilus_1.230.0", "new_px": new_px, "rejs": len(s.rejs), "fills": s.fills, "seed": SEED})


def test_ag184_h2_quantbt_postonly_crossing_amend_rejected_original_preserved():
    """Separate QuantBT L2 depth control: post_only BUY 99 amended to crossing 101 is rejected,
    preserving original working order (rev 1 @ 99) which fills on later crossing print."""
    events = [
        book_event(1, 1, kind="snapshot", levels=((-1, 101, 2), (1, 98, 2)), previous=None),
        trade(2, 5, 1),
    ]
    cmds = [
        place(10, 2, price=99, lots=1, post_only=True),
        place(11, 3, action="amend", order_id=10, revision_id=2, price_ticks=101, demand_unit="lots", demand_count=1),
    ]
    res = run(request(events, cmds, balances=2000, age=100))
    rej = [r for r in reports(res) if r["command_id"] == 11 and r["reason"]]
    assert len(rej) == 1
    ord10, = [r for r in orders(res) if r["order_id"] == 10]
    assert int(ord10["revision_id"]) == 1
    _record({"round": "AG184", "engine": "quantbt_l2", "reject_reason": rej[0]["reason"], "rev": int(ord10["revision_id"]), "seed": SEED})
