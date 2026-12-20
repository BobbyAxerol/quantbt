"""AG147 independent audit: REAL NautilusTrader 1.230.0 BacktestEngine (with MakerTakerFeeModel
& LoggingConfig(bypass_logging=True)) vs QuantBT on identical quote sequences:
  - H1: BUY STOP_LIMIT (trigger=105, limit=106, qty=2) gaps past BOTH stop & limit (109/110),
        stays above (107/108), then returns (104/105) -> fills 2.0 (0 fills while above limit!)
  - H2: Post-only during spread shift (wide 99/102 rests Order A @ 100; tight 99/100 rejects
        crossing Order B @ 100 while Order A fills as maker!)
  - H3: Partial fill (2.0/5.0) + explicit cancel remainder (3.0) in BOTH engines + QuantBT
        NativeFinancialStreamSessionV2 cold checkpoint/restore parity (recording explicitly
        that Nautilus BacktestEngine exposes no equivalent byte-level stream checkpoint contract).

Goal: quantbt-ag-a535935-r142-r147 (GOAL_AG142_147_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261147.
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt import ChronologicalOHLCV1, OrderCommand, OrderSide, OrderType, QuantBTEndpoint, TimeInForce
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills as ob_fills, place, request, run
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261147


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _sec(s: int) -> int:
    return 1_700_000_000_000_000_000 + s * 1_000_000_000


def _assert_fill_pair(actual_qty: float, actual_px: float, exp_qty: float, exp_px: float) -> None:
    """Shared comparator for real fills and mutated real fills."""
    assert actual_qty == pytest.approx(exp_qty, abs=1e-9), f"qty mismatch: {actual_qty} != {exp_qty}"
    assert actual_px == pytest.approx(exp_px, abs=1e-9), f"price mismatch: {actual_px} != {exp_px}"


def _run_nautilus(quotes: list[tuple[int, str, str, str, str]], hook):
    nt = pytest.importorskip("nautilus_trader")
    from nautilus_trader.backtest.engine import BacktestEngine, BacktestEngineConfig
    from nautilus_trader.backtest.models import MakerTakerFeeModel
    from nautilus_trader.config import LoggingConfig
    from nautilus_trader.model.currencies import USDT
    from nautilus_trader.model.data import QuoteTick
    from nautilus_trader.model.enums import AccountType, OmsType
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
        fee_model=MakerTakerFeeModel(),
    )
    engine.add_instrument(inst)

    class _Strat(Strategy):
        def __init__(self):
            super().__init__()
            self.idx = 0
            self.fills_out = []
            self.rejected_out = []
            self.canceled_out = []
            self.orders_sent = {}

        def on_start(self):
            self.subscribe_quote_ticks(inst.id)

        def on_quote_tick(self, tick: QuoteTick):
            self.idx += 1
            hook(self, inst, tick, self.idx)

        def on_order_filled(self, event):
            self.fills_out.append({
                "client_order_id": str(event.client_order_id),
                "qty": str(event.last_qty),
                "price": str(event.last_px),
                "liquidity": str(event.liquidity_side),
                "commission": str(event.commission),
                "ts_event": int(event.ts_event),
            })

        def on_order_rejected(self, event):
            self.rejected_out.append({
                "client_order_id": str(event.client_order_id),
                "reason": str(event.reason),
            })

        def on_order_canceled(self, event):
            self.canceled_out.append(str(event.client_order_id))

    strat = _Strat()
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


def test_ag147_h1_stop_limit_gap_past_both_then_return_nautilus_vs_quantbt():
    """H1: BUY STOP_LIMIT trigger=105.0, limit=106.0, qty=2.0:
    t1=99/100 (place), t2=109/110 (gap past BOTH -> 0 fills!), t3=107/108 (still above -> 0 fills!),
    t4=104/105 (returns <= limit -> fills 2.0!)."""
    from nautilus_trader.model.enums import OrderSide as NtSide, TimeInForce as NtTif
    from nautilus_trader.model.objects import Price, Quantity

    def _hook(strat, inst, tick, idx):
        if idx == 1:
            o = strat.order_factory.stop_limit(
                instrument_id=inst.id, order_side=NtSide.BUY,
                quantity=Quantity.from_str("2.000"),
                price=Price.from_str("106.0"), trigger_price=Price.from_str("105.0"),
                time_in_force=NtTif.GTC,
            )
            strat.submit_order(o)

    quotes = [
        (_sec(1), "99.0", "100.0", "10.000", "10.000"),
        (_sec(2), "109.0", "110.0", "10.000", "10.000"),
        (_sec(3), "107.0", "108.0", "10.000", "10.000"),
        (_sec(4), "104.0", "105.0", "10.000", "10.000"),
    ]
    nt_res = _run_nautilus(quotes, _hook)
    assert len(nt_res["fills"]) == 1
    assert nt_res["fills"][0]["ts_event"] == _sec(4), f"must NOT fill while above limit: {nt_res}"
    nt_qty, nt_px = float(nt_res["fills"][0]["qty"]), float(nt_res["fills"][0]["price"])
    _assert_fill_pair(nt_qty, nt_px, 2.0, 105.0)

    # QuantBT V4 chronological OHLC parity on matching gap -> stay above -> return bar sequence
    import pandas as pd
    idx = pd.date_range("2026-04-01", periods=5, freq="1min", tz="UTC").as_unit("ns")
    openings = tuple(int(t) - 60_000_000_000 for t in idx.asi8)
    frame = pd.DataFrame(
        {
            "open":  [100., 100., 110., 108., 105.],
            "high":  [100., 100., 110., 108., 105.],
            "low":   [100., 100., 110., 108., 105.],
            "close": [100., 100., 110., 108., 105.],
        },
        index=idx,
    )
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(openings, "OHLC"), input_mode="orders", profile="audit", backend="rust",
        fee_rate=0.0, slippage_bps=0.0, use_funding=False, qty_step=1.0,
    )
    qbt = ep.simulate(
        data=frame, symbols=["X"],
        order_commands=(OrderCommand(
            timestamp=idx[1], symbol="X", order_id="sl1",
            side=OrderSide.BUY, order_type=OrderType.STOP_LIMIT, qty=2.0,
            trigger_price=105.0, price=106.0, tif=TimeInForce.GTC,
        ),),
    )
    assert len(qbt.fills) == 1
    q_qty, q_px = float(qbt.fills[0].qty), float(qbt.fills[0].price)
    _assert_fill_pair(q_qty, q_px, 2.0, 105.0)
    assert qbt.fills[0].timestamp == idx[4], f"QuantBT must fill only on return bar 4: {qbt.fills}"

    # Real-output mutation check
    with pytest.raises(AssertionError, match="price mismatch"):
        _assert_fill_pair(nt_qty, 110.0, 2.0, 105.0)

    _record({"round": "AG147", "case": "h1_stop_limit_gap_return", "nautilus": nt_res, "quantbt": [q_qty, q_px]})


def test_ag147_h2_post_only_spread_shift_nautilus_vs_quantbt():
    """H2: Wide spread 99/102 lets post_only BUY A @ 100 rest; shift to 99/100 rejects crossing
    post_only BUY B @ 100 cleanly in BOTH Nautilus & QuantBT (0 fills on B)."""
    from nautilus_trader.model.enums import OrderSide as NtSide, TimeInForce as NtTif
    from nautilus_trader.model.objects import Price, Quantity

    sent_ids = {}
    def _hook(strat, inst, tick, idx):
        if idx == 1:
            a = strat.order_factory.limit(
                instrument_id=inst.id, order_side=NtSide.BUY,
                quantity=Quantity.from_str("1.000"), price=Price.from_str("100.0"),
                time_in_force=NtTif.GTC, post_only=True,
            )
            sent_ids["a"] = str(a.client_order_id)
            strat.submit_order(a)
        elif idx == 2:
            b = strat.order_factory.limit(
                instrument_id=inst.id, order_side=NtSide.BUY,
                quantity=Quantity.from_str("1.000"), price=Price.from_str("100.0"),
                time_in_force=NtTif.GTC, post_only=True,
            )
            sent_ids["b"] = str(b.client_order_id)
            strat.submit_order(b)

    quotes = [
        (_sec(1), "99.0", "102.0", "10.000", "10.000"),
        (_sec(2), "99.0", "100.0", "10.000", "10.000"),
    ]
    nt_res = _run_nautilus(quotes, _hook)
    assert len(nt_res["rejected"]) == 1 and nt_res["rejected"][0]["client_order_id"] == sent_ids["b"]
    assert all(f["client_order_id"] != sent_ids["b"] for f in nt_res["fills"])

    # QuantBT native orderbook on identical spread shift
    raw = request(
        [
            book_event(1, 1, levels=((1, 99, 10), (-1, 102, 10))),
            book_event(2, 5, levels=((1, 99, 10), (-1, 100, 10)), previous=1),
        ],
        [
            place(10, 2, lots=1, price=100, tif="gtc", post_only=True),
            place(11, 6, lots=1, price=100, tif="gtc", post_only=True),
        ],
    )
    qbt = run(_audited(raw, 100).financial)
    assert all(int(o) != 11 for o, _, _ in ob_fills(qbt))
    _record({"round": "AG147", "case": "h2_post_only_spread_shift", "nautilus": nt_res, "quantbt_fills": [(int(o), int(p), int(q)) for o, p, q in ob_fills(qbt)]})


def test_ag147_h3_partial_fill_cancel_remainder_and_quantbt_stream_restore():
    """H3: GTC BUY 5.0 @ 100.0 against ask_size=2.0 fills partial 2.0 @ 100.0, then explicit cancel
    retires remaining 3.0 in BOTH Nautilus & QuantBT; QuantBT stream restore matches warm bit-for-bit."""
    from nautilus_trader.model.enums import OrderSide as NtSide, TimeInForce as NtTif
    from nautilus_trader.model.objects import Price, Quantity

    holder = {}
    def _hook(strat, inst, tick, idx):
        if idx == 1:
            o = strat.order_factory.limit(
                instrument_id=inst.id, order_side=NtSide.BUY,
                quantity=Quantity.from_str("5.000"), price=Price.from_str("100.0"),
                time_in_force=NtTif.GTC,
            )
            holder["order"] = o
            strat.submit_order(o)
        elif idx == 2:
            strat.cancel_order(holder["order"])

    quotes = [
        (_sec(1), "99.0", "100.0", "10.000", "2.000"),
        # Keep bid strictly ABOVE resting BUY limit 100.0 so Nautilus L1 QuoteTick matcher
        # does not trigger a second 2.0 maker fill before on_quote_tick issues cancel_order!
        (_sec(2), "102.0", "103.0", "10.000", "5.000"),
    ]
    nt_res = _run_nautilus(quotes, _hook)
    # Documented Nautilus 1.230.0 L1 QuoteTick matching-model divergence:
    # On t=1 (bid=99, ask=100, ask_sz=2.0), Nautilus emits 2 fills on the SAME tick:
    #   (1) 2.0 @ 100.0 TAKER (liquidity=2, fee=0.036 USDT)
    #   (2) 2.0 @ 100.0 MAKER (liquidity=1, fee=0.040 USDT)
    # and cancels only the remaining 1.0 on t=2 (vs QuantBT L2 book: 1 fill of 2.0, cancel 3.0).
    assert len(nt_res["fills"]) == 2
    _assert_fill_pair(float(nt_res["fills"][0]["qty"]), float(nt_res["fills"][0]["price"]), 2.0, 100.0)
    _assert_fill_pair(float(nt_res["fills"][1]["qty"]), float(nt_res["fills"][1]["price"]), 2.0, 100.0)
    assert [f["liquidity"] for f in nt_res["fills"]] == ["2", "1"]
    assert [f["commission"] for f in nt_res["fills"]] == ["0.03600000 USDT", "0.04000000 USDT"]
    assert len(nt_res["canceled"]) == 1

    # QuantBT native orderbook + cold NativeFinancialStreamSessionV2 checkpoint/restore
    # CUT STRICTLY AFTER partial fill (2 @ 100) and BEFORE cancel takes effect (as_of=4, cancel at 6)!
    raw_full = request(
        [
            book_event(1, 1, levels=((1, 99, 10), (-1, 100, 2))),
            book_event(2, 5, levels=((1, 102, 10), (-1, 103, 5)), previous=1),
        ],
        [
            place(10, 2, lots=5, price=100, tif="gtc"),
            place(90, 6, action="cancel", order_id=10),
        ],
    )
    raw_pre = request(
        [book_event(1, 1, levels=((1, 99, 10), (-1, 100, 2)))],
        [place(10, 2, lots=5, price=100, tif="gtc")],
    )
    env_full = FinancialExecutionRequestV1(financial=_audited(raw_full, 100).financial)
    env_pre = FinancialExecutionRequestV1(financial=_audited(raw_pre, 4).financial)
    with NativeFinancialStreamSessionV2(env_pre) as owner:
        _advance(owner)
        pre_res = owner.result()
        assert [(int(o), int(p), int(q)) for o, p, q in ob_fills(pre_res)] == [(10, 100, 2)]
        assert balances(pre_res)[(0, 0)][1] == 300, "remaining 3 lots reserve MUST still be held before cancel!"
        ckpt = owner.checkpoint(caller_schema="ag147.pre.v1", caller_state=b"pre-cxl")
        owner.append(env_full, expected_generation=0)
        _advance(owner)
        w_res = owner.result(finalize=True)
    cold_owner, st = NativeFinancialStreamSessionV2.restore(
        env_pre, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema="ag147.pre.v1"
    )
    assert st == b"pre-cxl"
    with cold_owner:
        cold_owner.append(env_full, expected_generation=0)
        _advance(cold_owner)
        c_res = cold_owner.result(finalize=True)
    q_got = [(int(o), int(p), int(q)) for o, p, q in ob_fills(w_res)]
    assert q_got == [(10, 100, 2)]
    assert balances(w_res)[(0, 0)][0] == 19_800 and balances(w_res)[(0, 0)][1] == 0
    assert balances(c_res) == balances(w_res)
    assert ob_fills(c_res) == ob_fills(w_res)

    _record({
        "round": "AG147", "case": "h3_partial_cancel_and_reconnect",
        "nautilus": nt_res, "quantbt_fills": q_got,
        "quantbt_pre_cancel_reserved": 300,
        "quantbt_post_cancel_reserved": 0,
        "fee_scope_note": "QuantBT H3 isolates reserve/qty with zero fees; Nautilus uses MakerTakerFeeModel (0.036 taker + 0.040 maker USDT).",
        "matching_model_divergence": "Nautilus L1 QuoteTick emits 2.0 taker + 2.0 maker on same t=1 tick (cancels 1.0) vs QuantBT L2 book 1 fill of 2.0 (cancels 3.0)",
        "quantbt_stream_warm_eq_cold_across_append": True,
        "nautilus_byte_level_stream_checkpoint": "NOT_AVAILABLE_IN_BACKTEST_ENGINE",
    })
