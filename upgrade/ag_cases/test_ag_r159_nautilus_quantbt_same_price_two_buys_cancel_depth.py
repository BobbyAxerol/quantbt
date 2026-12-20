"""AG159 independent audit: Real NautilusTrader 1.230.0 BacktestEngine (MakerTakerFeeModel)
vs QuantBT L2 FIFO depth queue on two same-price BUY LIMIT orders (@ 100) with cancel before/after
trades and quantity exceeding depth:
  - H1: QuantBT L2 FIFO (1 external lot ahead @ 100, prints at t=3, 5, 7):
        * cancel O1 @ t=2 (before external trade t=3) -> O2 fills @ t=5
        * cancel O1 @ t=4 (after external trade t=3, still before O1 fill t=5) -> O2 fills @ t=5
        * cancel O1 @ t=6 (strictly AFTER O1 fills @ t=5!) -> O1 filled @ t=5, cancel rejected
          with reason='ORDER_NOT_WORKING' (report_kind=2, economic_at=6), O2 fills @ t=7!
        * no cancel -> O1 fills @ t=5, O2 fills @ t=7 (strict FIFO!).
  - H2: Real Nautilus 1.230.0 L1 QuoteTick comparison (explicitly separated from L2 FIFO!):
        * cancel O1 before ask 100.0 arrives -> O1 canceled, O2 fills 1.000 @ 100.0 MAKER.
        * cancel O1 after / no-cancel -> L1 non-depleting QuoteTick fills BOTH O1 & O2 @ t=3
          despite ask_size=1.000!
  - H3: Quantity exceeding depth (BUY LIMIT 3 into ask=2 @ 100): QuantBT fills 2 taker + 1 resting
        maker (total 3, exact cash 19700); Nautilus L1 fills 2.000 + sibling 0.001 at t=3 and 1.000
        at t=4 (MakerTakerFeeModel commission 0.04 + 0.00002 + 0.02 USDT).

Goal: quantbt-ag-a535935-r154-r159 (GOAL_AG154_159_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261159.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand
from tests.algorithms_q12110.test_q12110_public import balances as ob_bal, reports as ob_rep
from tests.liquidity_q12109.test_public_depth import book_event, fills as ob_fills, place, request, run as ob_run
from tests.q12116.test_sibling_fee_priority import trade

SEED = 20261159


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _cancel_cmd(cid: int, at: int, oid: int):
    return OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(command_id=cid, order_id=oid, action="cancel"),
        event_id=cid, source_id=cid, source_sequence=0,
        economic_at=at, available_at=at, received_at=at,
    )


def _assert_fills(actual, expected) -> None:
    """Shared comparator for real execution fills and mutated real fills."""
    assert actual == expected, f"fills mismatch: {actual} != {expected}"


def _run_nautilus(cancel_o1_at_idx: int | None, q1: str = "1.000", q2: str = "1.000", asz3: str = "1.000", asz4: str = "1.000"):
    nt = pytest.importorskip("nautilus_trader")
    from nautilus_trader.backtest.engine import BacktestEngine, BacktestEngineConfig
    from nautilus_trader.backtest.models import MakerTakerFeeModel
    from nautilus_trader.config import LoggingConfig
    from nautilus_trader.model.currencies import USDT
    from nautilus_trader.model.data import QuoteTick
    from nautilus_trader.model.enums import AccountType, OmsType, OrderSide as NtSide, TimeInForce as NtTif
    from nautilus_trader.model.identifiers import Venue
    from nautilus_trader.model.objects import Money, Price, Quantity
    from nautilus_trader.test_kit.providers import TestInstrumentProvider
    from nautilus_trader.trading.strategy import Strategy

    inst = TestInstrumentProvider.btcusdt_perp_binance()
    eng = BacktestEngine(config=BacktestEngineConfig(logging=LoggingConfig(bypass_logging=True)))
    eng.add_venue(
        venue=Venue("BINANCE"), oms_type=OmsType.NETTING, account_type=AccountType.MARGIN,
        starting_balances=[Money(10_000, USDT)], base_currency=USDT, fee_model=MakerTakerFeeModel(),
    )
    eng.add_instrument(inst)

    class _S(Strategy):
        def __init__(self):
            super().__init__()
            self.i = 0; self.o1 = None; self.o2 = None; self.fills = []; self.cancels = []

        def on_start(self):
            self.subscribe_quote_ticks(inst.id)

        def on_quote_tick(self, tick):
            self.i += 1
            if self.i == 1:
                self.o1 = self.order_factory.limit(inst.id, NtSide.BUY, Quantity.from_str(q1), Price.from_str("100.0"), time_in_force=NtTif.GTC)
                self.o2 = self.order_factory.limit(inst.id, NtSide.BUY, Quantity.from_str(q2), Price.from_str("100.0"), time_in_force=NtTif.GTC)
                self.submit_order(self.o1); self.submit_order(self.o2)
            elif cancel_o1_at_idx is not None and self.i == cancel_o1_at_idx:
                self.cancel_order(self.o1)

        def on_order_filled(self, ev):
            self.fills.append((str(ev.client_order_id), str(ev.last_qty), str(ev.last_px), str(ev.liquidity_side), str(ev.commission), int(ev.ts_event)))

        def on_order_canceled(self, ev):
            self.cancels.append((str(ev.client_order_id), int(ev.ts_event)))

    s = _S()
    eng.add_strategy(s)
    base = 1_700_000_000_000_000_000
    quotes = [
        (base + 1_000_000_000, "99.0", "101.0", "5.000", "5.000"),
        (base + 2_000_000_000, "99.0", "101.0", "5.000", "5.000"),
        (base + 3_000_000_000, "99.0", "100.0", "5.000", asz3),
        (base + 4_000_000_000, "99.0", "100.0", "5.000", asz4),
    ]
    eng.add_data([QuoteTick(inst.id, Price.from_str(b), Price.from_str(a), Quantity.from_str(bs), Quantity.from_str(as_), t, t) for t, b, a, bs, as_ in quotes])
    eng.run()
    eng.dispose()
    return nt.__version__, s.fills, s.cancels


def test_ag159_h1_h2_same_price_two_buys_cancel_t2_t4_t6_and_l1_separation():
    """H1/H2: QuantBT L2 FIFO cancel @ t=2, t=4 (still before O1 fill @ t=5), and t=6 (strictly
    AFTER O1 fill @ t=5 -> ORDER_NOT_WORKING!) separated cleanly from Nautilus L1 QuoteTick."""
    events = [book_event(1, 0, levels=((1, 100, 1), (-1, 101, 5))), trade(2, 3, 1), trade(3, 5, 1), trade(4, 7, 1)]
    q_t2 = ob_run(request(events, [place(10, 1, price=100, lots=1, tif="gtc"), place(11, 1, price=100, lots=1, tif="gtc"), _cancel_cmd(12, 2, 10)]))
    q_t4 = ob_run(request(events, [place(10, 1, price=100, lots=1, tif="gtc"), place(11, 1, price=100, lots=1, tif="gtc"), _cancel_cmd(12, 4, 10)]))
    q_t6 = ob_run(request(events, [place(10, 1, price=100, lots=1, tif="gtc"), place(11, 1, price=100, lots=1, tif="gtc"), _cancel_cmd(12, 6, 10)]))
    q_none = ob_run(request(events, [place(10, 1, price=100, lots=1, tif="gtc"), place(11, 1, price=100, lots=1, tif="gtc")]))

    _assert_fills(ob_fills(q_t2), [(11, 100, 1)])
    _assert_fills(ob_fills(q_t4), [(11, 100, 1)])
    _assert_fills(ob_fills(q_t6), [(10, 100, 1), (11, 100, 1)])
    _assert_fills(ob_fills(q_none), [(10, 100, 1), (11, 100, 1)])

    # Check exact fill clocks (t=5 for O1, t=7 for O2) & cancel-after-fill rejection ORDER_NOT_WORKING @ t=6!
    t6_fills = [(int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"])) for r in ob_rep(q_t6) if r["fill_delta_lots"]]
    assert t6_fills == [(10, 5, 1), (11, 7, 1)]
    t6_cx_rej = [r for r in ob_rep(q_t6) if int(r["order_id"]) == 10 and int(r["command_id"]) == 12]
    assert len(t6_cx_rej) == 1
    assert (int(t6_cx_rej[0]["economic_at"]), int(t6_cx_rej[0]["report_kind"]), t6_cx_rej[0]["reason"]) == (6, 2, "ORDER_NOT_WORKING")
    assert ob_bal(q_none)[(0, 0)][0] == 19_800 and ob_bal(q_none)[(0, 1)][0] == 2

    # Real Nautilus 1.230.0 L1 QuoteTick comparison
    nt_ver, nt_b_fills, nt_b_cx = _run_nautilus(cancel_o1_at_idx=2)
    _, nt_a_fills, nt_a_cx = _run_nautilus(cancel_o1_at_idx=4)
    _, nt_n_fills, _ = _run_nautilus(cancel_o1_at_idx=None)

    assert len(nt_b_cx) == 1 and len(nt_b_fills) == 1 and nt_b_fills[0][1] == "1.000"
    assert nt_b_fills[0][3] == "1" and nt_b_fills[0][4] == "0.02000000 USDT"
    # L1 non-depleting divergence: BOTH resting orders fill 1.000 at t=3 despite ask_size=1.000!
    assert len(nt_a_fills) == 2 and nt_a_cx == []
    assert len(nt_n_fills) == 2 and nt_n_fills[0][5] == nt_n_fills[1][5]

    # Real-output mutation check through SAME comparator helper
    with pytest.raises(AssertionError, match="fills mismatch"):
        _assert_fills(ob_fills(q_none), [(10, 100, 1)])

    _record({
        "round": "AG159", "case": "h1_h2_queue_separation",
        "nautilus_version": nt_ver,
        "qbt_t6_fills": t6_fills,
        "qbt_t6_cancel_reject": "ORDER_NOT_WORKING",
        "nt_cancel_before": nt_b_fills,
        "nt_cancel_after_l1_non_depleting": nt_a_fills,
    })


def test_ag159_h3_exceed_depth_3_into_2_taker_plus_maker():
    """H3: BUY LIMIT 3 @ 100 into ask=2 @ 100: QuantBT fills 2 taker + 1 resting maker (total 3,
    cash=19700); Nautilus L1 fills 2.000 + sibling 0.001 at t=3 and 1.000 at t=4."""
    q_ex = ob_run(request(
        [book_event(1, 1, levels=((1, 99, 5), (-1, 100, 2))), book_event(2, 2, levels=((1, 100, 1), (-1, 101, 5)), previous=1), trade(3, 4, 2)],
        [place(10, 1, price=100, lots=3, tif="gtc")],
    ))
    _assert_fills(ob_fills(q_ex), [(10, 100, 2), (10, 100, 1)])
    assert ob_bal(q_ex)[(0, 0)][0] == 19_700 and ob_bal(q_ex)[(0, 1)][0] == 3

    nt_ver, nt_fills, _ = _run_nautilus(cancel_o1_at_idx=None, q1="3.000", q2="0.001", asz3="2.000", asz4="1.000")
    assert [(f[1], f[2], f[4]) for f in nt_fills] == [
        ("2.000", "100.0", "0.04000000 USDT"),
        ("0.001", "100.0", "0.00002000 USDT"),
        ("1.000", "100.0", "0.02000000 USDT"),
    ]
    _record({"round": "AG159", "case": "h3_exceed_depth_3_into_2", "nautilus_version": nt_ver, "qbt_fills": ob_fills(q_ex), "nt_fills": nt_fills})
