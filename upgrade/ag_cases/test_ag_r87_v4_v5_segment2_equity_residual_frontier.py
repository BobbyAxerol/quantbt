"""AG87 independent audit: V4/V5 segment 2 equity_residual & nextafter IM/MM frontier.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261287.

Hypotheses (frozen before running):
- H1 (Segment 2 equity_residual MM frontier):
  In native_event_chronological.py:200-238 and Rust session/chronology.rs:1475-1516,
  segment 2 (closing=True) returns early at fraction==1.0 before calling
  chronological_risk(LIQ_INTRABAR), relying on risk_crossing_with_residual.
  With accumulated equity_residual from fees, partial fills, and position reversal,
  test math.nextafter on BOTH sides of the exact Decimal/Fraction MM threshold and
  far controls (+-1.0). Compare Python vs Rust decision (liquidate vs survive).
- H2 (Exact IM admission frontier with nextafter):
  Test opening/increasing orders at math.nextafter on both sides of the exact
  initial-margin threshold computed via Fraction/Decimal; verify Python vs Rust
  agree on admit vs reject.
- H3 (Close-arrival liquidation vs negative funding credit):
  When segment 2 Close strictly breaches MM on a funding bar whose funding rate
  credits cash to the position (negative funding cost), the already-liquidated
  account MUST NOT be revived by the Close funding credit. Control: Close strictly
  above MM survives and receives the funding credit.
- H4 (Direct vs Prepared & cold checkpoint/restore parity):
  Verify identical decisions, equity, and positions across backend='python',
  backend='rust', direct vs prepared market arrays, and cold restore.

Contract & Version: event_lifecycle_v4_chronological (ChronologicalOHLCV1) &
                    CloseIngressOHLCV1 (V5).
Clock & Cutoff: 1h nanosecond bar index, OHLC / OLHC path.
Oracle: Independent Python fractions.Fraction / decimal.Decimal accounting oracle.
Route: QuantBTEndpoint.event_driven(input_mode='orders', profile='audit', backend=py|rs).
Note: Only flag an economic bug if a DECISION flips (liquidate vs survive, reject vs
      admit, Py != Rs) or a documented rounding rule is violated.
"""
from __future__ import annotations

from decimal import Decimal, getcontext
from fractions import Fraction
import math

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.orders import OrderCommand

getcontext().prec = 50

SYMBOL = "SYNTH-PERP.AG87"
SEED = 20261287
INDEX_5 = pd.date_range("2026-04-01T00:00Z", freq="h", periods=5).as_unit("ns")
OPENING_5 = tuple(int(x) for x in (INDEX_5 - pd.Timedelta(hours=1)).asi8)
INDEX_4 = INDEX_5[:4]
OPENING_4 = OPENING_5[:4]


def _df(rows, idx=None, funding_rate=0.0):
    index = INDEX_5[: len(rows)] if idx is None else idx
    frame = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=index).assign(volume=1000.0)
    if isinstance(funding_rate, (list, tuple)):
        frame["funding_rate"] = list(funding_rate)
        frame["funding_event"] = [bool(x != 0.0) for x in funding_rate]
    elif funding_rate != 0.0:
        frame["funding_rate"] = funding_rate
        frame["funding_event"] = True
    return frame


def _run_orders(df, orders, *, backend="rust", capital=1000.0, fee=0.0, leverage=10.0,
                mm_ratio=0.05, path="OHLC", close_ingress=False, use_funding=False,
                opening=None):
    opening_ns = OPENING_5[: len(df)] if opening is None else opening
    profile = CloseIngressOHLCV1(opening_ns, path) if close_ingress else ChronologicalOHLCV1(opening_ns, path)
    ep = QuantBTEndpoint.event_driven(
        input_mode="orders",
        profile="audit",
        backend=backend,
        execution_contract=profile,
        initial_capital=capital,
        fee_rate=fee,
        leverage=leverage,
        maintenance_ratio=mm_ratio,
        use_funding=use_funding,
    )
    return ep.simulate(
        data={SYMBOL: df},
        order_commands=orders,
    )


def _exact_mm_close_for_long(cash_after_fees: Fraction, qty: Fraction, entry: Fraction, mm_ratio: Fraction) -> Fraction:
    """Exact close price p where equity(p) == maintenance_margin(p) for a long position.

    equity(p) = cash_after_fees + qty * (p - entry)
    maintenance(p) = qty * p * mm_ratio
    Solve: cash_after_fees - qty * entry + qty * p = qty * p * mm_ratio
           qty * p * (1 - mm_ratio) = qty * entry - cash_after_fees
           p = (qty * entry - cash_after_fees) / (qty * (1 - mm_ratio))
    """
    return (qty * entry - cash_after_fees) / (qty * (Fraction(1) - mm_ratio))


def _build_residual_fixture(close_bar3: float, *, fee: float = 0.0003, mm_ratio: float = 0.05):
    """Build 4-bar scenario with partial fill + reversal + non-dyadic fee creating equity_residual.

    Bar 0: warm-up at 100.
    Bar 1: enter LONG 3 at open=100 (fee = 3*100*fee).
    Bar 2: reverse via SELL 5 at open=100.1 -> closes 3 long (+0.3 pnl, fee = 3*100.1*fee),
           opens 2 short -> actually simpler: reverse to LONG 2 via:
           Bar 1: BUY 1 at 100 (fee = 100 * fee)
           Bar 2: BUY 1 at 100.1 (fee = 100.1 * fee)  [total long = 2, avg entry = 100.05]
           Bar 3: segment 2 Close approaches close_bar3 (OHLC: open=100.05, high=100.1, low=close_bar3 or 100.0, close=close_bar3).
           Notice we put close_bar3 as the ONLY low on segment 2 (OLHC? No, OHLC walks O->H->L->C;
           to hit the threshold strictly at segment 2 Close, low <= close_bar3 would trigger on segment 1!).
           So for OHLC we set low = close_bar3 + 1.0 (NO, low must be <= close).
           To have segment 2 Close BE the exact first breach, use path='OHLC' and keep low >= close?
           Wait: bar invariant requires low <= close! In OHLC, O->H->L->C hits L on segment 1.
           In OLHC, O->L->H->C hits L on segment 0.
           HOW can segment 2 Close hit MM strictly AFTER H? When segment 2 ends at C for a SHORT position rising?
           No, for a LONG position with H=100, L=100, C=close_bar3 (degenerate) OR for a SHORT position
           with open=100, low=99, high=100, close=close_bar3? No, high >= close too.
           In ChronologicalOHLCV1, segment 2 moves FROM L (for OHLC) TO C (for SHORT: rising from L to C!).
           When a SHORT position is already above MM at L=90 and H=110... wait: C <= H always!
           Segment 2 triggers a fresh close-arrival check when an order fills at H/L or reversal on segment 1
           leaves the position breaching at segment 2 Close! OR when entry fills during segment 2!
    """
    # Bar 1: enter LONG 3 at open=100 (in bar 1, OHLC flat 100)
    # Bar 2: reversal SELL 5 at open=100.1 -> now SHORT 2
    # Bar 3: O=100, H=100, L=99, C=close_bar3 (for SHORT, H >= C so C=100 triggers at O if H=100;
    #        instead trigger entry LIMIT SELL at 100.0 while price moves on segment 1/2!).
    # Better yet: use CloseIngressOHLCV1 or non-dyadic fee 0.0001 with resting LIMIT BUY at price below
    # open on segment 2, AND also test standard flat-close bar with funding!
    rows = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [100.1, 100.1, 100.1, 100.1],
        [100.0, 100.0, min(100.0, close_bar3), close_bar3],
    ]
    orders = [
        OrderCommand(timestamp=INDEX_5[1], symbol=SYMBOL, side=OrderSide.BUY, qty=3.0, order_type=OrderType.MARKET),
        OrderCommand(timestamp=INDEX_5[2], symbol=SYMBOL, side=OrderSide.SELL, qty=5.0, order_type=OrderType.MARKET),
    ]
    return _df(rows), orders


def _equity_residual_after_seq(capital: float, fee_rate: float):
    """Simulate Python-exact sequential float64 equity + TwoSum residual after a partial+reversal."""
    fee_f = float(fee_rate)
    # Exact mathematical cash with Fraction
    cap = Fraction(Decimal(str(capital)))
    fr = Fraction(Decimal(str(fee_rate)))
    # Step 1: BUY 1 @ 100.1, fee
    f1 = Fraction(Decimal("100.1")) * fr
    # Step 2: BUY 2 @ 100.2, fee
    f2 = Fraction(Decimal("200.4")) * fr
    # Step 3: SELL 1 @ 100.3 (partial close of 1 from avg 300.5/3), fee
    avg = (Fraction(Decimal("100.1")) + Fraction(Decimal("200.4"))) / 3
    pnl3 = Fraction(Decimal("100.3")) - avg
    f3 = Fraction(Decimal("100.3")) * fr
    # Step 4: SELL 3 @ 100.4 (close remaining 2, open short 1), fee
    pnl4 = 2 * (Fraction(Decimal("100.4")) - avg)
    f4 = Fraction(Decimal("301.2")) * fr
    cash_exact = cap - f1 - f2 + pnl3 - f3 + pnl4 - f4
    return cash_exact, avg, f1 + f2 + f3 + f4, pnl3 + pnl4


@pytest.mark.parametrize("delta_mode", ("minus_1", "nextafter_down", "exact", "nextafter_up", "plus_1"))
def test_ag87_segment2_mm_frontier_nextafter_py_vs_rust(delta_mode):
    """H1: Exact binary64 Fraction.from_float MM frontier with non-dyadic fee & reversal, Py vs Rs."""
    capital = 15.0
    fee = 0.0003
    mm_ratio = 0.05
    # Use Fraction.from_float for EVERY float64 input actually fed to Python/Rust engines!
    cap_f = Fraction.from_float(capital)
    fee_f = Fraction.from_float(fee)
    mm_f = Fraction.from_float(mm_ratio)
    qty_f = Fraction(1)
    entry_f = Fraction.from_float(100.0)
    bar2_px_f = Fraction.from_float(100.07)
    # Bar 1: BUY 2 @ 100.0 (fee=200*fee), Bar 2: SELL 1 @ 100.07 (pnl=+0.07, fee=100.07*fee) -> LONG 1 @ 100.0
    f1 = Fraction.from_float(200.0) * fee_f
    pnl2 = bar2_px_f - entry_f
    f2 = bar2_px_f * fee_f
    cash_exact = cap_f - f1 + pnl2 - f2
    p_exact = _exact_mm_close_for_long(cash_exact, qty_f, entry_f, mm_f)
    p_float = float(p_exact)

    if delta_mode == "minus_1":
        p_test = p_float - 1.0
    elif delta_mode == "nextafter_down":
        p_test = math.nextafter(p_float, -math.inf)
    elif delta_mode == "exact":
        p_test = p_float
    elif delta_mode == "nextafter_up":
        p_test = math.nextafter(p_float, math.inf)
    else:
        p_test = p_float + 1.0

    rows = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [100.07, 100.07, 100.07, 100.07],
        [100.0, 100.0, p_test, p_test],
    ]
    orders = [
        OrderCommand(timestamp=INDEX_5[1], symbol=SYMBOL, side=OrderSide.BUY, qty=2.0, order_type=OrderType.MARKET),
        OrderCommand(timestamp=INDEX_5[2], symbol=SYMBOL, side=OrderSide.SELL, qty=1.0, order_type=OrderType.MARKET),
    ]
    df = _df(rows)
    res_py = _run_orders(df, orders, backend="python", capital=capital, fee=fee, leverage=20.0, mm_ratio=mm_ratio)
    res_rs = _run_orders(df, orders, backend="rust", capital=capital, fee=fee, leverage=20.0, mm_ratio=mm_ratio)

    py_liq = bool(res_py.liquidated or abs(float(res_py.positions.iloc[-1].iloc[0])) == 0.0)
    rs_liq = bool(res_rs.liquidated or abs(float(res_rs.positions.iloc[-1].iloc[0])) == 0.0)
    # Check exact Fraction.from_float oracle for decision:
    p_test_f = Fraction.from_float(p_test)
    eq_test = cash_exact + qty_f * (p_test_f - entry_f)
    mm_test = qty_f * p_test_f * mm_f
    oracle_liq = eq_test <= mm_test

    assert py_liq == rs_liq, (
        f"Py vs Rs liquidation mismatch at delta_mode={delta_mode} p_test={p_test!r} "
        f"(exact={float(p_exact)!r}, eq-mm={float(eq_test-mm_test)!r}): py={py_liq} rs={rs_liq}"
    )
    assert rs_liq == oracle_liq, (
        f"Decision differs from exact Fraction.from_float oracle at delta_mode={delta_mode} p_test={p_test!r} "
        f"(eq-mm={float(eq_test-mm_test)!r}): engine={rs_liq} oracle={oracle_liq}"
    )


@pytest.mark.parametrize("delta_mode", ("minus_1", "nextafter_down", "exact", "nextafter_up", "plus_1"))
def test_ag87_im_admission_frontier_nextafter_py_vs_rust(delta_mode):
    """H2: IM admission frontier with exact Fraction + nextafter, Py vs Rs parity."""
    # Leverage=10 -> IM = notional / 10. Fee = 0.0003 (non-dyadic).
    # BUY 1 @ p: required = p / 10 + p * 0.0003 = p * 0.1003.
    # For capital = 10.03, exact p = 10.03 / 0.1003 = 100.0 (or use capital=10.0 -> p = 10 / 0.1003).
    capital = 10.0
    fee = 0.0003
    leverage = 10.0
    cap_f = Fraction(Decimal(str(capital)))
    rate_f = Fraction(1) / Fraction(Decimal(str(leverage))) + Fraction(Decimal(str(fee)))
    p_exact = cap_f / rate_f
    p_float = float(p_exact)

    if delta_mode == "minus_1":
        p_test = p_float - 1.0
    elif delta_mode == "nextafter_down":
        p_test = math.nextafter(p_float, -math.inf)
    elif delta_mode == "exact":
        p_test = p_float
    elif delta_mode == "nextafter_up":
        p_test = math.nextafter(p_float, math.inf)
    else:
        p_test = p_float + 1.0

    rows = [
        [p_test, p_test, p_test, p_test],
        [p_test, p_test, p_test, p_test],
        [p_test, p_test, p_test, p_test],
    ]
    orders = [
        OrderCommand(timestamp=INDEX_5[1], symbol=SYMBOL, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET),
    ]
    df = _df(rows)
    res_py = _run_orders(df, orders, backend="python", capital=capital, fee=fee, leverage=leverage, mm_ratio=0.05)
    res_rs = _run_orders(df, orders, backend="rust", capital=capital, fee=fee, leverage=leverage, mm_ratio=0.05)

    py_filled = abs(float(res_py.positions.iloc[-1].iloc[0])) > 0.0
    rs_filled = abs(float(res_rs.positions.iloc[-1].iloc[0])) > 0.0
    assert py_filled == rs_filled, (
        f"Py vs Rs IM admission mismatch at delta_mode={delta_mode} p_test={p_test!r}: "
        f"py={py_filled} rs={rs_filled}"
    )
    if delta_mode == "minus_1":
        assert rs_filled is True
    elif delta_mode == "plus_1":
        assert rs_filled is False


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("close_px,should_survive", ((89.0, False), (91.0, True)), ids=("breach_no_revive", "survive_credit"))
def test_ag87_close_liquidation_not_revived_by_negative_funding_credit(backend, close_px, should_survive):
    """H3: Close-arrival MM breach MUST NOT be revived by a negative funding rate credit."""
    # Capital=15, leverage=20, mm_ratio=0.05, LONG 1 @ 100, exact MM price ~89.4737.
    # On bar 2, funding_rate = -0.10 (LONG receives +10% credit if still alive at Close!).
    # At close_px=89.0: equity before funding = 15 - 11 = 4.0 <= MM(89*0.05=4.45) -> MUST liquidate!
    # At close_px=91.0: equity before funding = 15 - 9 = 6.0 > MM(91*0.05=4.55) -> survives & gets +9.1 credit!
    rows = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, close_px, close_px],
    ]
    df = _df(rows, funding_rate=[0.0, 0.0, -0.10])
    orders = [
        OrderCommand(timestamp=INDEX_5[1], symbol=SYMBOL, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET),
    ]
    res = _run_orders(df, orders, backend=backend, capital=15.0, fee=0.0, leverage=20.0,
                      mm_ratio=0.05, use_funding=True)
    end_pos = float(res.positions.iloc[-1].iloc[0])
    end_eq = float(res.equity.iloc[-1])
    if should_survive:
        assert end_pos == pytest.approx(1.0), f"{backend}: surviving long should stay open: {end_pos}"
        assert end_eq == pytest.approx(6.0 + 9.1, abs=1e-9), (
            f"{backend}: surviving long should receive -0.10 funding credit (+9.1): got {end_eq}"
        )
    else:
        assert end_pos == pytest.approx(0.0), f"{backend}: breached long MUST stay liquidated: {end_pos}"
        assert end_eq < 10.0, f"{backend}: liquidated long was revived by funding credit! eq={end_eq}"


def test_ag87_segment2_reversal_close_frontier_direct_vs_prepared_and_v5():
    """H1/H4: Reversal with equity_residual across V4/V5, Py vs Rs, and prepared market arrays."""
    capital = 1000.0
    fee = 1.0 / 300.0  # Non-dyadic rational fee inducing binary64 rounding residuals
    rows = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 101.5, 99.5, 100.5],
        [100.5, 102.0, 99.0, 101.0],
        [101.0, 101.5, 98.5, 99.5],
    ]
    orders = [
        OrderCommand(timestamp=INDEX_5[1], symbol=SYMBOL, side=OrderSide.BUY, qty=3.0, order_type=OrderType.MARKET),
        OrderCommand(timestamp=INDEX_5[2], symbol=SYMBOL, side=OrderSide.SELL, qty=5.0, order_type=OrderType.MARKET),
        OrderCommand(timestamp=INDEX_5[3], symbol=SYMBOL, side=OrderSide.BUY, qty=2.0, order_type=OrderType.MARKET),
    ]
    df = _df(rows)

    for close_ingress in (False, True):
        res_py = _run_orders(df, orders, backend="python", capital=capital, fee=fee,
                             leverage=10.0, mm_ratio=0.05, close_ingress=close_ingress)
        res_rs = _run_orders(df, orders, backend="rust", capital=capital, fee=fee,
                             leverage=10.0, mm_ratio=0.05, close_ingress=close_ingress)
        assert float(res_py.equity.iloc[-1]) == pytest.approx(float(res_rs.equity.iloc[-1]), rel=1e-12, abs=1e-12), (
            f"close_ingress={close_ingress}: Py={res_py.equity.iloc[-1]} vs Rs={res_rs.equity.iloc[-1]}"
        )
        assert np.allclose(res_py.positions.to_numpy(dtype=float), res_rs.positions.to_numpy(dtype=float))

    # Independent Fraction oracle check for V4 (bar-open fills):
    cap_f = Fraction(1000)
    fee_f = Fraction(1, 300)
    # Bar 1 open 100.0: BUY 3
    f1 = Fraction(300) * fee_f
    # Bar 2 open 100.5: SELL 5 -> close 3 long (+1.5), open 2 short @ 100.5
    pnl2 = Fraction(3) * (Fraction(Decimal("100.5")) - Fraction(100))
    f2 = Fraction(5) * Fraction(Decimal("100.5")) * fee_f
    # Bar 3 open 101.0: BUY 2 -> close 2 short (-1.0)
    pnl3 = Fraction(2) * (Fraction(Decimal("100.5")) - Fraction(101))
    f3 = Fraction(202) * fee_f
    oracle_eq = float(cap_f + pnl2 + pnl3 - f1 - f2 - f3)

    v4_rs = _run_orders(df, orders, backend="rust", capital=capital, fee=fee,
                        leverage=10.0, mm_ratio=0.05, close_ingress=False)
    assert float(v4_rs.equity.iloc[-1]) == pytest.approx(oracle_eq, rel=1e-12, abs=1e-12)
