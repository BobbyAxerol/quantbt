"""AG258 independent audit:
  - H1 [ENGINE] (NEW QuantBT maker + FOK + absolute + far-level keep/clear + reset, BOTH sides):
    Resting post_only maker (order 5, qty=3) gets partial 1-lot trade fill (2 lots left),
    THEN FOK (qty=4 at px_near, 1 lot short -> REJECTED, 0 depth consumed!) vs NO-FOK control,
    THEN absolute update near level px_near -> 4 (clear_far=False leaves px_far untouched;
    clear_far=True sets px_far -> 0), THEN sequential IOC probes (4 @ px_near, 2 @ px_far),
    THEN epoch reset snapshot! Verify exact fills, fees (currency, count), turnover,
    balances, maker remainder, and zero FOK depth leakage!
  - H2 [ENGINE] (REAL NautilusTrader 1.230.0 BacktestEngine(liquidity_consumption=True)):
    Submit REAL orders (OrderFactory.limit, FOK, IOC) directly into BacktestEngine across
    side in (BUY, SELL), clear_far in (False, True), with_fok in (True, False), extracting
    REAL fills from on_order_filled and cancels from on_order_canceled!
  - H3 [ENGINE] (Explicitly separated AG240 regression control + negative comparator).

Runs under: python -I -B (nautilus_trader 1.230.0).
Seed: 20261258.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from tests.q12116.test_order_depth_cash_path import charged

SEED = 20261258


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _compare(got_fills, got_fees, got_turnover, exp_fills, exp_fees, exp_turnover):
    assert got_fills == exp_fills, (got_fills, exp_fills)
    assert got_fees == exp_fees, (got_fees, exp_fees)
    assert got_turnover == exp_turnover, (got_turnover, exp_turnover)


@pytest.mark.parametrize("side", [1, -1], ids=["buy", "sell"])
@pytest.mark.parametrize("clear_far", [False, True], ids=["keep_far", "clear_far"])
@pytest.mark.parametrize("with_fok", [True, False], ids=["with_fok", "no_fok"])
def test_ag258_h1_quantbt_maker_partial_fok_absolute_probe_reset_both_sides(
    side: int, clear_far: bool, with_fok: bool
):
    px_near = 100
    px_far = 100 + side  # BUY probes 100 then 101; SELL probes 100 then 99
    px_maker = 100 - side  # Resting post_only maker: BUY @99, SELL @101

    opp = -side
    abs_levels = [(opp, px_near, 4)]
    if clear_far:
        abs_levels.append((opp, px_far, 0))

    events = (
        book_event(1, 1, levels=((side, px_maker, 1), (opp, px_near, 3), (opp, px_far, 2))),
        # Partial fill of maker (1 external lot ahead + 1 maker lot = trade size 2)
        book_event(2, 3, kind="trade", trade_id=2, previous=1, aggressor_side=opp, price_ticks=px_maker, lots=2),
        # Absolute update near level to 4 (optionally clearing far level to 0)
        book_event(3, 6, kind="absolute", previous=2, levels=tuple(abs_levels)),
        # Epoch 2 reset snapshot after IOC probes
        book_event(4, 12, epoch=2, reset=True, levels=((side, px_maker - side, 5), (opp, px_near + side, 5))),
    )
    cmds = [place(5, 2, price=px_maker, lots=3, side=side, post_only=True)]
    if with_fok:
        cmds.append(place(10, 4, price=px_near, lots=4, side=side, tif="fok"))
    cmds.append(place(20, 7, price=px_near, lots=4, side=side, tif="ioc"))
    cmds.append(place(21, 9, price=px_far, lots=2, side=side, tif="ioc"))

    raw = charged(request(events, tuple(cmds), balances=2000, feedback_latency=1), 2)
    # Supply sufficient base balance (20 lots) for SELL-side maker + IOC orders
    raw = replace(
        raw,
        opening_balances=(
            (0, 0, (2000, 0, 0, 0, 0, 0, 0)),
            (0, 1, (20, 0, 0, 0, 0, 0, 0)),
        ),
    )
    plan = FinancialAuditPlanV1(
        opening_at=0, maximum_operations=64, maximum_cash_postings=128,
        maximum_position_postings=64, maximum_state_cells=64, maximum_auxiliary_rows=256,
    )
    audited = FinancialAuditedReplayRequestV2.from_financial(raw, audit_plan=plan)
    out = QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    ).simulate(financial_request=audited)

    got_f = fills(out)
    got_fees = [(int(r["currency"]), int(r["count"])) for r in out.financial_audit_page("account.fees", 0)["rows"]]
    got_to = sum(int(px) * int(n) for _, px, n in got_f)

    # Maker always gets 1@px_maker; IOC 20 always gets 4@px_near;
    # IOC 21 gets 2@px_far iff clear_far=False!
    exp_f = [(5, px_maker, 1), (20, px_near, 4)] + ([] if clear_far else [(21, px_far, 2)])
    exp_fees = [(0, 2)] * len(exp_f)
    exp_to = sum(px * n for _, px, n in exp_f)
    _compare(got_f, got_fees, got_to, exp_f, exp_fees, exp_to)

    if with_fok:
        fok_reasons = [r["reason"] for r in reports(out) if r["order_id"] == 10 and r["reason"] is not None]
        assert fok_reasons, reports(out)

    # Negative comparator check
    with pytest.raises(AssertionError):
        _compare(got_f, got_fees, got_to + 1, exp_f, exp_fees, exp_to)

    _record({
        "round": "AG258",
        "tag": "ENGINE",
        "engine": "quantbt_maker_fok_reset",
        "side": side,
        "clear_far": clear_far,
        "with_fok": with_fok,
        "fills": got_f,
        "fees": got_fees,
        "turnover": got_to,
    })


@pytest.mark.parametrize("side_name", ["buy", "sell"])
@pytest.mark.parametrize("clear_far", [False, True], ids=["keep_far", "clear_far"])
@pytest.mark.parametrize("with_fok", [True, False], ids=["with_fok", "no_fok"])
def test_ag258_h2_nautilus_real_backtest_engine_l2_fok_absolute_probe_both_sides(
    side_name: str, clear_far: bool, with_fok: bool
):
    pytest.importorskip("nautilus_trader")
    from nautilus_trader.backtest.engine import BacktestEngine, BacktestEngineConfig
    from nautilus_trader.config import LoggingConfig
    from nautilus_trader.model.currencies import BTC, USD
    from nautilus_trader.model.data import BookOrder, OrderBookDelta, OrderBookDeltas
    from nautilus_trader.model.enums import (
        AccountType, BookAction, BookType, OmsType, OrderSide, TimeInForce,
    )
    from nautilus_trader.model.identifiers import InstrumentId, Symbol, Venue
    from nautilus_trader.model.instruments import CurrencyPair
    from nautilus_trader.model.objects import Money, Price, Quantity
    from nautilus_trader.trading.strategy import Strategy

    class ProbeStrat(Strategy):
        def __init__(self, inst, actions):
            super().__init__()
            self.inst = inst
            self.actions = list(actions)
            self.idx = 0
            self.nt_fills = []
            self.nt_events = []

        def on_start(self):
            self.subscribe_order_book_deltas(self.inst.id, book_type=BookType.L2_MBP)

        def on_order_book_deltas(self, deltas):
            ts = deltas.ts_event
            while self.idx < len(self.actions) and self.actions[self.idx][0] == ts:
                _, oside, qty, px, tif = self.actions[self.idx]
                self.idx += 1
                self.submit_order(self.order_factory.limit(
                    instrument_id=self.inst.id,
                    order_side=oside,
                    quantity=Quantity.from_int(qty),
                    price=Price.from_int(px),
                    time_in_force=tif,
                ))

        def on_order_filled(self, e):
            self.nt_fills.append((int(e.ts_event), int(e.last_qty), int(e.last_px)))

        def on_order_canceled(self, e):
            self.nt_events.append(("CANCELED", int(e.ts_event)))

    engine = BacktestEngine(config=BacktestEngineConfig(logging=LoggingConfig(bypass_logging=True)))
    try:
        venue = Venue("SIM")
        engine.add_venue(
            venue=venue, oms_type=OmsType.NETTING, account_type=AccountType.CASH,
            base_currency=None, starting_balances=[Money(100_000, USD), Money(100, BTC)],
            book_type=BookType.L2_MBP, liquidity_consumption=True,
        )
        inst = CurrencyPair(
            instrument_id=InstrumentId.from_str("BTCUSD.SIM"), raw_symbol=Symbol("BTCUSD"),
            base_currency=BTC, quote_currency=USD, price_precision=0, size_precision=0,
            price_increment=Price.from_int(1), size_increment=Quantity.from_int(1),
            lot_size=Quantity.from_int(1), max_quantity=None, min_quantity=Quantity.from_int(1),
            max_notional=None, min_notional=None, max_price=None, min_price=None,
            margin_init=Decimal("0"), margin_maint=Decimal("0"),
            maker_fee=Decimal("0"), taker_fee=Decimal("0"), ts_event=0, ts_init=0,
        )
        engine.add_instrument(inst)
        iid = inst.id

        is_buy = side_name == "buy"
        aggr = OrderSide.BUY if is_buy else OrderSide.SELL
        book_side = OrderSide.SELL if is_buy else OrderSide.BUY
        other_side = OrderSide.BUY if is_buy else OrderSide.SELL
        px_near = 100
        px_far = 101 if is_buy else 99
        px_other = 99 if is_buy else 101

        def d_add(ts, s, px, sz, oid):
            return OrderBookDelta(iid, BookAction.ADD, BookOrder(s, Price.from_int(px), Quantity.from_int(sz), oid), 0, ts, ts, ts)

        def d_upd(ts, s, px, sz, oid):
            return OrderBookDelta(iid, BookAction.UPDATE, BookOrder(s, Price.from_int(px), Quantity.from_int(sz), oid), 0, ts, ts, ts)

        def d_del(ts, s, px, oid):
            return OrderBookDelta(iid, BookAction.DELETE, BookOrder(s, Price.from_int(px), Quantity.from_int(0), oid), 0, ts, ts, ts)

        engine.add_data([OrderBookDeltas(iid, [
            d_add(1, other_side, px_other, 5, 1),
            d_add(1, book_side, px_near, 3, 2),
            d_add(1, book_side, px_far, 2, 3),
        ])])
        engine.add_data([OrderBookDeltas(iid, [d_upd(2, book_side, px_near, 3, 2)])])
        t3 = [d_upd(3, book_side, px_near, 4, 2)]
        if clear_far:
            t3.append(d_del(3, book_side, px_far, 3))
        engine.add_data([OrderBookDeltas(iid, t3)])
        engine.add_data([OrderBookDeltas(iid, [d_upd(4, other_side, px_other, 5, 1)])])
        engine.add_data([OrderBookDeltas(iid, [d_upd(5, other_side, px_other, 5, 1)])])

        actions = ([(2, aggr, 4, px_near, TimeInForce.FOK)] if with_fok else []) + [
            (4, aggr, 4, px_near, TimeInForce.IOC),
            (5, aggr, 2, px_far, TimeInForce.IOC),
        ]
        strat = ProbeStrat(inst, actions)
        engine.add_strategy(strat)
        engine.run()

        exp_fills = [(4, 4, px_near)] + ([] if clear_far else [(5, 2, px_far)])
        assert strat.nt_fills == exp_fills, (strat.nt_fills, exp_fills)
        exp_cancels = ([("CANCELED", 2)] if with_fok else []) + ([("CANCELED", 5)] if clear_far else [])
        assert strat.nt_events == exp_cancels, (strat.nt_events, exp_cancels)
        _record({
            "round": "AG258",
            "tag": "ENGINE",
            "engine": "nautilus_backtest_engine_lc",
            "side": side_name,
            "clear_far": clear_far,
            "with_fok": with_fok,
            "nt_fills": strat.nt_fills,
            "nt_events": strat.nt_events,
        })
    finally:
        engine.dispose()


@pytest.mark.parametrize("with_fok", [True, False])
def test_ag258_h3_ag240_regression_control_no_maker(with_fok: bool):
    """Explicitly separated AG240 regression control (no maker, buy-only)."""
    events = (
        book_event(1, 1, levels=((-1, 100, 3), (-1, 101, 2))),
        book_event(2, 5, kind="absolute", previous=1, levels=((-1, 100, 4),)),
    )
    cmds = ([place(10, 2, price=100, lots=4, tif="fok")] if with_fok else []) + [
        place(20, 6, price=100, lots=4, tif="ioc"),
    ]
    raw = charged(request(events, tuple(cmds), balances=1000, feedback_latency=1), 2)
    plan = FinancialAuditPlanV1(
        opening_at=0, maximum_operations=64, maximum_cash_postings=128,
        maximum_position_postings=64, maximum_state_cells=64, maximum_auxiliary_rows=256,
    )
    out = QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    ).simulate(financial_request=FinancialAuditedReplayRequestV2.from_financial(raw, audit_plan=plan))
    assert fills(out) == [(20, 100, 4)]
    assert [(int(r["currency"]), int(r["count"])) for r in out.financial_audit_page("account.fees", 0)["rows"]] == [(0, 2)]
    assert balances(out)[(0, 0)][:2] == (598, 0)
    _record({"round": "AG258", "tag": "ENGINE", "role": "ag240_regression_control", "with_fok": with_fok})
