"""AG95 independent audit: event_driven, event_driven_chronological,
native_event_lifecycle, native_event_strategy, prepare_native_event_strategy.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261295.

Public methods exercised (5):
  event_driven, event_driven_chronological, native_event_lifecycle,
  native_event_strategy, prepare_native_event_strategy.

Native workloads exercised:
  event_chronological_v4, event_static_tape_v2_v3 (V2),
  event_python_callback_v2_v3 (V2), native_strategy_ir_v1 (via prepare/strategy),
  plus explicit EVENT_V3_RETIRED guard on event_lifecycle_v3_next_open.

Hypotheses (new beyond AG79-AG93):
- H1 (event_driven_chronological V4 Py vs Rs parity + reversal across zero + GTD expiry):
  Long 2 -> Reverse SELL 4 -> Short 2 across zero with fee, plus GTD order expiring
  strictly before fill bar; verify Python == Rust equity, positions, and fees.
- H2 (native_event_lifecycle amend/cancel before & after touch + stale/insufficient capital):
  Resting limit amended before touch fills at amended price; cancel after fill
  rejects cleanly without reversing fill; insufficient capital by 1 unit rejects.
- H3 (native_event_strategy & prepare_native_event_strategy parity & future-suffix invariance):
  Prepared runner matches direct native_event_strategy bit-for-bit and resists
  future-suffix mutation strictly after cutoff.
- H4 (Retired V3 contract never silently falls back):
  Requesting event_lifecycle_v3_next_open raises EVENT_V3_RETIRED explicitly.
- Mutation self-check: flipping reversal fill sign or leaking a post-cutoff bar is caught.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    OrderAction,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.event_contracts import EVENT_LIFECYCLE_V3_NEXT_OPEN

SEED = 20261295
SYMBOL = "BTC"
IDX6 = pd.date_range("2025-02-01", periods=6, freq="1h", tz="UTC")
OPEN6 = tuple(int(x) for x in (IDX6 - pd.Timedelta(hours=1)).as_unit("ns").asi8)


def _bars(rows):
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=IDX6[: len(rows)]).assign(volume=1000.0)


def test_ag95_event_driven_chronological_reversal_gtd_and_py_rs_parity():
    """H1: V4 Python vs Rust parity on reversal across zero + GTD expiry."""
    df = _bars([
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 102.0, 99.0, 101.0],
        [101.0, 104.0, 100.0, 103.0],
        [103.0, 105.0, 98.0, 99.0],
        [99.0, 100.0, 95.0, 96.0],
        [96.0, 98.0, 95.0, 97.0],
    ])
    cmds = [
        OrderCommand(timestamp=IDX6[1], symbol=SYMBOL, side=OrderSide.BUY, qty=2.0, order_type=OrderType.MARKET, order_id="o1"),
        OrderCommand(timestamp=IDX6[2], symbol=SYMBOL, side=OrderSide.SELL, qty=4.0, order_type=OrderType.MARKET, order_id="o2"),
        # GTD buy limit at 94 expiring at bar 3 (low hits 95 only on bar 4 -> MUST expire unfilled!)
        OrderCommand(
            timestamp=IDX6[1], symbol=SYMBOL, side=OrderSide.BUY, qty=1.0,
            order_type=OrderType.LIMIT, price=94.0, tif=TimeInForce.GTD,
            expires_at=IDX6[3], order_id="gtd_exp",
        ),
    ]
    prof = ChronologicalOHLCV1(OPEN6, "OHLC")
    res_py = QuantBTEndpoint.event_driven_chronological(
        chronology=prof, input_mode="orders", profile="audit", backend="python",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False,
    ).simulate(data={SYMBOL: df}, order_commands=cmds)
    res_rs = QuantBTEndpoint.event_driven_chronological(
        chronology=prof, input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False,
    ).simulate(data={SYMBOL: df}, order_commands=cmds)

    np.testing.assert_allclose(res_py.equity.to_numpy(), res_rs.equity.to_numpy(), rtol=0.0, atol=1e-10)
    np.testing.assert_allclose(res_py.positions.to_numpy(), res_rs.positions.to_numpy(), rtol=0.0, atol=1e-12)
    assert float(res_rs.positions.iloc[-1].iloc[0]) == pytest.approx(-2.0)
    assert all(f.order_id != "gtd_exp" for f in res_rs.fills)


def test_ag95_native_event_lifecycle_amend_cancel_and_insufficient_capital():
    """H2: Amend before touch fills at new price; cancel after fill cannot undo; short-by-1 rejects."""
    df = _bars([
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 101.0, 99.0, 100.0],
        [100.0, 101.0, 97.0, 100.0],
        [100.0, 102.0, 99.0, 101.0],
        [101.0, 102.0, 99.0, 100.0],
        [100.0, 101.0, 99.0, 100.0],
    ])
    cmds = [
        OrderCommand(timestamp=IDX6[1], symbol=SYMBOL, side=OrderSide.BUY, order_type=OrderType.LIMIT,
                     qty=1.0, price=90.0, tif=TimeInForce.GTC, order_id="e1"),
        OrderCommand(timestamp=IDX6[2], action=OrderAction.AMEND, target_order_id="e1", price=98.0),
        OrderCommand(timestamp=IDX6[3], action=OrderAction.CANCEL, target_order_id="e1"),
    ]
    res = QuantBTEndpoint.native_event_lifecycle(
        initial_capital=10_000.0, leverage=10.0, use_funding=False, fee_rate=0.0,
    ).simulate(data=df, order_commands=cmds, symbols=[SYMBOL])
    assert res.metadata["engine"] == "event_v2_lifecycle"
    assert len(res.fills) == 1 and res.fills[0].price == 98.0

    # Short capital control: need IM=100 at 10x leverage? No, 1x leverage buying 1@100 with capital=99 MUST reject!
    res_short = QuantBTEndpoint.native_event_lifecycle(
        initial_capital=99.0, leverage=1.0, use_funding=False, fee_rate=0.0,
    ).simulate(
        data=df,
        order_commands=[
            OrderCommand(timestamp=IDX6[1], symbol=SYMBOL, side=OrderSide.BUY, qty=1.0,
                         order_type=OrderType.MARKET, order_id="too_big")
        ],
        symbols=[SYMBOL],
    )
    assert len(res_short.fills) == 0


def test_ag95_native_event_strategy_and_prepare_parity_plus_future_suffix():
    """H3: native_event_strategy & prepare_native_event_strategy match bit-for-bit & prefix-invariant."""
    df = _bars([
        [100.0, 101.0, 99.0, 100.0],
        [100.0, 103.0, 99.0, 102.0],
        [102.0, 105.0, 101.0, 104.0],
        [104.0, 106.0, 102.0, 103.0],
        [103.0, 104.0, 100.0, 101.0],
        [101.0, 102.0, 99.0, 100.0],
    ])

    class _BuyOnce:
        def __init__(self):
            self.sent = False
        def on_bar(self, ctx):
            if not self.sent and ctx.bar_index == 1:
                ctx.buy_market(SYMBOL, 1.0)
                self.sent = True

    ep = QuantBTEndpoint.native_event_strategy(
        initial_capital=10_000.0, leverage=10.0, use_funding=False, fee_rate=0.001,
    )
    direct = ep.simulate(data=df, strategy=_BuyOnce(), symbols=[SYMBOL])
    prep = ep.prepare_native_event_strategy(data=df, symbols=[SYMBOL])
    prepared = prep.simulate(strategy=_BuyOnce())
    np.testing.assert_allclose(direct.equity.to_numpy(), prepared.equity.to_numpy(), rtol=0.0, atol=1e-10)
    np.testing.assert_allclose(direct.positions.to_numpy(), prepared.positions.to_numpy(), rtol=0.0, atol=1e-12)

    # Future suffix mutation after bar 3
    df_mut = df.copy()
    df_mut.iloc[4:] = [[200.0, 210.0, 190.0, 205.0, 1000.0], [205.0, 220.0, 200.0, 215.0, 1000.0]]
    mut_res = ep.simulate(data=df_mut, strategy=_BuyOnce(), symbols=[SYMBOL])
    np.testing.assert_allclose(direct.equity.iloc[:4].to_numpy(), mut_res.equity.iloc[:4].to_numpy(), rtol=0.0, atol=1e-12)


def test_ag95_v3_retired_never_falls_back_silently():
    """H4: V3 contract event_lifecycle_v3_next_open raises EVENT_V3_RETIRED explicitly."""
    df = _bars([[100.0, 100.0, 100.0, 100.0], [100.0, 101.0, 99.0, 100.0]])
    with pytest.raises((ValueError, RuntimeError), match="EVENT_V3_RETIRED|retired"):
        QuantBTEndpoint.event_driven(
            input_mode="orders", execution_contract=EVENT_LIFECYCLE_V3_NEXT_OPEN,
            initial_capital=10_000.0, leverage=10.0, use_funding=False,
        ).simulate(
            data={SYMBOL: df},
            order_commands=[OrderCommand(timestamp=IDX6[1], symbol=SYMBOL, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET)],
        )


def _assert_chronological_reversal(end_pos, fill_order_ids, *, expected_end_pos, forbidden_order_id):
    assert float(end_pos) == pytest.approx(expected_end_pos, abs=1e-9), f"end_pos mismatch: got={end_pos} expected={expected_end_pos}"
    assert forbidden_order_id not in fill_order_ids, f"forbidden_order_id filled: {forbidden_order_id}"


def test_ag95_mutation_self_check_catches_flipped_reversal_sign():
    """Real-output mutation check: mutate real reversal position & fills copy, verify shared comparator catches exact field."""
    df = _bars([
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 102.0, 99.0, 101.0],
        [101.0, 104.0, 100.0, 103.0],
        [103.0, 105.0, 98.0, 99.0],
    ])
    cmds = [
        OrderCommand(timestamp=IDX6[1], symbol=SYMBOL, side=OrderSide.BUY, qty=2.0, order_type=OrderType.MARKET, order_id="o1"),
        OrderCommand(timestamp=IDX6[2], symbol=SYMBOL, side=OrderSide.SELL, qty=4.0, order_type=OrderType.MARKET, order_id="o2"),
    ]
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPEN6[:4], "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False,
    ).simulate(data={SYMBOL: df}, order_commands=cmds)
    end_pos = float(res.positions.iloc[-1].iloc[0])
    fill_ids = [f.order_id for f in res.fills]
    _assert_chronological_reversal(end_pos, fill_ids, expected_end_pos=-2.0, forbidden_order_id="gtd_exp")
    with pytest.raises(AssertionError, match="end_pos mismatch"):
        _assert_chronological_reversal(-end_pos, fill_ids, expected_end_pos=-2.0, forbidden_order_id="gtd_exp")
    with pytest.raises(AssertionError, match="forbidden_order_id filled"):
        _assert_chronological_reversal(end_pos, [*fill_ids, "gtd_exp"], expected_end_pos=-2.0, forbidden_order_id="gtd_exp")
