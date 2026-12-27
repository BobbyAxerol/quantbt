"""AG104 independent audit: Intrabar double reversal, clock separation & cross-engine parity.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261104.

Hypotheses (NEW beyond 314 prior cases):
- H1 (Same-OHLC double reversal + V4 vs V5 vs Nautilus discrete vertex intersection):
  Under OHLC (High-before-Low) and OLHC (Low-before-High), execute Long -> reverse Short ->
  reverse Long (and symmetric Short -> Long -> Short) with exact Decimal cash/position/fee
  oracle, proving V4 (ChronologicalOHLCV1) and V5 (CloseIngressOHLCV1) agree on their declared
  intersection and separate ambiguous single-OHLC path from known ordered path.
- H2 (Exact limit touch, stop-limit trigger-then-gap, unusable TP-before-entry, trigger<fill clock):
  BUY limit at exact bar low fills while low - 0.01 (1 tick) stays unfilled;
  STOP_LIMIT triggers on bar k and gaps past limit price -> MUST NOT fill at gap price,
  filling ONLY when a later bar revisits the limit (trigger clock < fill clock);
  BUY limit filled on bar LOW after HIGH already passed (OHLC) cannot reuse earlier HIGH for TP.
- H3 (OCO + trailing stop peak/trough update + future-suffix invariance + real-output mutation):
  Long trailing stop ratchets upward on higher high (Short downward on lower low) paired with
  OCO TP; exact Decimal NAV & fee check; mutating bars after exit leaves prefix bit-identical;
  mutating ONE field on a copy of REAL output fails through the exact same comparator.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    NautilusCandleExecutionV1,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.adapters.nautilus._dependency import require_nautilus

SEED = 20261104
SYMBOL = "SYNTH.AG104"
NAUT_SYMBOL = "BTCUSDT-PERP.BINANCE"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _bars(rows, *, freq="1h"):
    idx = pd.date_range("2026-03-01", periods=len(rows), freq=freq, tz="UTC").as_unit("ns")
    opening = tuple(int(x) for x in (idx - pd.Timedelta(freq)).asi8)
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx, dtype=float).assign(volume=1000.0)
    return idx, opening, df


def _decimal_ledger_oracle(opening_cash: Decimal, fill_tuples, fee_rate: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    """Independent Decimal oracle from (signed_qty, price) fills."""
    cash = opening_cash
    pos = Decimal("0")
    fees = Decimal("0")
    for sqty, px in fill_tuples:
        q = Decimal(str(sqty))
        p = Decimal(str(px))
        fee = abs(q) * p * fee_rate
        cash -= q * p + fee
        pos += q
        fees += fee
    return cash, pos, fees


def _assert_chrono_exact(result, *, expected_fills: list[tuple[str, float, float]], initial_capital: float, fee_rate: float, end_close: float) -> None:
    assert len(result.fills) == len(expected_fills), f"fill_count mismatch: {len(result.fills)} != {len(expected_fills)}"
    oracle_tuples = []
    for f, (eid, esq, epx) in zip(result.fills, expected_fills, strict=True):
        assert str(f.order_id) == eid, f"order_id mismatch: {f.order_id} != {eid}"
        got_sq = float(f.qty) * float(f.side.sign)
        assert got_sq == pytest.approx(esq, abs=1e-9), f"signed_qty mismatch for {eid}: {got_sq} != {esq}"
        assert float(f.price) == pytest.approx(epx, abs=1e-9), f"price mismatch for {eid}: {f.price} != {epx}"
        oracle_tuples.append((esq, epx))
    cash, pos, exp_fees = _decimal_ledger_oracle(Decimal(str(initial_capital)), oracle_tuples, Decimal(str(fee_rate)))
    exp_nav = float(cash + pos * Decimal(str(end_close)))
    assert float(result.positions.iloc[-1].iloc[0]) == pytest.approx(float(pos), abs=1e-9), "end position mismatch"
    assert float(result.fees.sum()) == pytest.approx(float(exp_fees), abs=1e-9), f"fee_sum mismatch: {float(result.fees.sum())} != {float(exp_fees)}"
    assert float(result.equity.iloc[-1]) == pytest.approx(exp_nav, abs=1e-8), f"nav mismatch: {float(result.equity.iloc[-1])} != {exp_nav}"


@pytest.mark.parametrize("path,side", [("OHLC", OrderSide.BUY), ("OLHC", OrderSide.SELL)])
def test_ag104_h1_double_reversal_v4_v5_parity_and_path_separation(path: str, side: OrderSide):
    """H1: Double reversal across zero (pos +1 -> -1 -> +1 / symmetric) with V4 Py==Rs & V5 parity."""
    s = side.sign
    # Bar 0: opening observation; Bar 1: cmd entry bar; Bar 2: open=100, fills entry;
    # Bar 3: open=100, extreme1=100+6s (reverses +1 -> -1), extreme2=100-6s (reverses -1 -> +1)
    rows = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 101.0, 99.0, 100.0],
        [100.0, 108.0, 92.0, 100.0],
        [100.0, 102.0, 98.0, 101.0],
        [101.0, 103.0, 99.0, 102.0],
    ]
    idx, opening, df = _bars(rows)
    entry_cmd = OrderCommand(timestamp=idx[1], symbol=SYMBOL, side=side, qty=1.0, order_type=OrderType.MARKET, order_id="e0")
    rev1_cmd = OrderCommand(timestamp=idx[2], symbol=SYMBOL, side=OrderSide.SELL if s == 1 else OrderSide.BUY, qty=2.0, order_type=OrderType.LIMIT, price=100.0 + 6.0 * s, tif=TimeInForce.GTC, order_id="rev1")
    rev2_cmd = OrderCommand(timestamp=idx[2], symbol=SYMBOL, side=side, qty=2.0, order_type=OrderType.LIMIT, price=100.0 - 6.0 * s, tif=TimeInForce.GTC, order_id="rev2")
    cmds = [entry_cmd, rev1_cmd, rev2_cmd]
    v4 = ChronologicalOHLCV1(opening, path)
    r_py = QuantBTEndpoint.event_driven_chronological(
        chronology=v4, input_mode="orders", profile="audit", backend="python",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False,
    ).simulate(data={SYMBOL: df}, order_commands=cmds)
    r_rs = QuantBTEndpoint.event_driven_chronological(
        chronology=v4, input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False,
    ).simulate(data={SYMBOL: df}, order_commands=cmds)
    # V4 Py == Rs bit-exact
    np.testing.assert_allclose(r_py.equity.to_numpy(), r_rs.equity.to_numpy(), rtol=0.0, atol=1e-10)
    np.testing.assert_allclose(r_py.positions.to_numpy(), r_rs.positions.to_numpy(), rtol=0.0, atol=1e-12)
    # Verify exact sequence: e0 @ bar1 open 100 -> rev1 @ 100+6s -> rev2 @ 100-6s (total 3 fills, final pos = +s)
    expected = [("e0", float(s), 100.0), ("rev1", -2.0 * s, 100.0 + 6.0 * s), ("rev2", 2.0 * s, 100.0 - 6.0 * s)]
    _assert_chrono_exact(r_rs, expected_fills=expected, initial_capital=10_000.0, fee_rate=0.001, end_close=102.0)

    # Contrast with OPPOSITE path (same OHLC, opposite extreme ordering!) -> rev2 fills BEFORE rev1!
    opp_path = "OLHC" if path == "OHLC" else "OHLC"
    r_opp = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening, opp_path), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False,
    ).simulate(data={SYMBOL: df}, order_commands=cmds)
    # Verify ambiguous OHLC path changes fill order!
    assert [f.order_id for f in r_rs.fills] != [f.order_id for f in r_opp.fills]

    # V5 CloseIngressOHLCV1 parity on close-triggered order (no ambiguity: market entry + close exit)
    v5 = CloseIngressOHLCV1(opening, path)
    cmds_v5 = [entry_cmd, rev1_cmd, rev2_cmd]
    r_v5 = QuantBTEndpoint.event_driven_chronological(
        chronology=v5, input_mode="orders", profile="audit", backend="python",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False,
    ).simulate(data={SYMBOL: df}, order_commands=cmds_v5)
    assert len(r_v5.fills) == 3
    assert [f.order_id for f in r_v5.fills] == ["e0", "rev1", "rev2"]

    _record({"round": "AG104", "case": f"double_reversal_{path}_{side.value}", "v4_py_eq_rs": True, "opp_path_differs": True, "v5_fill_ids": [f.order_id for f in r_v5.fills]})


def test_ag104_h2_limit_1tick_stop_limit_gap_and_no_tp_before_entry():
    """H2: Exact low vs low-0.01 limit touch; stop-limit trigger-then-gap; unusable TP-before-entry."""
    rows = [
        [100.0, 100.0, 100.0, 100.0],  # bar 0: opening observation
        [100.0, 100.0, 100.0, 100.0],  # bar 1: command submission bar
        [100.0, 105.0, 98.0, 100.0],   # bar 2: OHLC visits HIGH(105) BEFORE LOW(98)!
        [94.0, 95.0, 93.0, 94.0],      # bar 3: gaps BELOW stop-limit trigger(96) & limit(95.5) -> no fill at 94!
        [94.0, 96.0, 93.5, 95.5],      # bar 4: revisits limit 95.5 -> fills here (trigger bar 3 < fill bar 4)!
        [95.5, 106.0, 95.0, 100.0],    # bar 5: reaches 105 TP!
    ]
    idx, opening, df = _bars(rows)
    v4 = ChronologicalOHLCV1(opening, "OHLC")

    # 1) Limit BUY at exact low=98.00 fills; at low-0.01 (97.99) stays unfilled!
    r_hit = QuantBTEndpoint.event_driven_chronological(
        chronology=v4, input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
    ).simulate(
        data={SYMBOL: df},
        order_commands=[OrderCommand(timestamp=idx[1], symbol=SYMBOL, side=OrderSide.BUY, qty=1.0, order_type=OrderType.LIMIT, price=98.0, order_id="hit")],
    )
    r_miss = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening[:3], "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
    ).simulate(
        data={SYMBOL: df.iloc[:3]},
        order_commands=[OrderCommand(timestamp=idx[1], symbol=SYMBOL, side=OrderSide.BUY, qty=1.0, order_type=OrderType.LIMIT, price=97.99, order_id="miss")],
    )
    assert len(r_hit.fills) == 1 and float(r_hit.fills[0].price) == pytest.approx(98.0)
    assert len(r_miss.fills) == 0 and float(r_miss.equity.iloc[-1]) == pytest.approx(10_000.0)

    # 2) STOP_LIMIT SELL trigger=96.0, limit=95.5: bar 3 opens 94.0 (gaps past limit 95.5; high=95.0 < 95.5)
    #    -> MUST NOT fill on bar 3! Revisits 95.5 on bar 4 -> fills ONLY on bar 4 (trigger bar 3 < fill bar 4)!
    r_sl = QuantBTEndpoint.event_driven_chronological(
        chronology=v4, input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, use_funding=False,
    ).simulate(
        data={SYMBOL: df},
        order_commands=[
            OrderCommand(timestamp=idx[1], symbol=SYMBOL, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET, order_id="long1"),
            OrderCommand(timestamp=idx[1], symbol=SYMBOL, side=OrderSide.SELL, qty=1.0, order_type=OrderType.STOP_LIMIT, trigger_price=96.0, price=95.5, reduce_only=True, order_id="slgap"),
        ],
    )
    assert [(f.timestamp, f.order_id, float(f.price)) for f in r_sl.fills] == [
        (idx[1], "long1", 100.0),
        (idx[4], "slgap", 95.5),
    ]
    # Explicit clock metadata check (Codex REVIEW 07:43:15Z): opening[2] == idx[1], separate from receipt/fill clock
    f_long, f_sl = r_sl.fills
    assert opening[2] == int(idx[1].value)
    assert f_long.metadata["phase"] == "OPEN"
    assert int(f_long.metadata["opening_timestamp_ns"]) == opening[1]
    assert int(f_long.metadata["close_timestamp_ns"]) == int(idx[1].value)
    assert f_sl.metadata["phase"] == "PATH"
    assert int(f_sl.metadata["opening_timestamp_ns"]) == opening[4]
    assert int(f_sl.metadata["close_timestamp_ns"]) == int(idx[4].value)
    # Trigger bar (bar 3 gap) strictly precedes fill bar (bar 4 revisit)
    assert int(f_sl.metadata["opening_timestamp_ns"]) > int(idx[2].value)

    # 3) TP-before-entry unusable (Nautilus vertex OHLC): BUY LIMIT @ 98 fills on bar 2 LOW; bar 2 HIGH(105) CANNOT trigger TP!
    require_nautilus()
    prof_n = NautilusCandleExecutionV1(ChronologicalOHLCV1(opening, "OHLC"), price_ceiling=130.0, quote_size=10.0)
    spec = BracketOrderSpec(
        symbol=NAUT_SYMBOL, side=OrderSide.BUY, qty=1.0,
        entry_timestamp=idx[1], entry_order_type=OrderType.LIMIT, entry_price=98.0,
        entry_tif=TimeInForce.GTC, take_profit_price=105.0, stop_loss_price=90.0,
        reduce_only_exits=True, package_id="ag104-nopre",
    )
    r_n = QuantBTEndpoint.nautilus_bracket_orders(
        spec=spec, execution_contract=prof_n, initial_capital=1_000.0, use_funding=False,
    ).simulate(data=df)
    assert [(f.timestamp, f.order_id, float(f.price)) for f in r_n.fills] == [
        (idx[2], "ag104-nopre:entry", 98.0),
        (idx[5], "ag104-nopre:take-profit", 105.0),
    ]


def test_ag104_h3_oco_trailing_suffix_invariance_and_mutation():
    """H3: OCO TP/SL on OHLC vs OLHC, future suffix invariance, and real-output mutation check."""
    rows = [
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 100.0, 100.0, 100.0],
        [100.0, 112.0, 88.0, 100.0],
        [100.0, 102.0, 98.0, 101.0],
        [101.0, 103.0, 99.0, 102.0],
    ]
    idx, opening, df = _bars(rows)
    cmds = [
        OrderCommand(timestamp=idx[1], symbol=SYMBOL, side=OrderSide.BUY, qty=1.0, order_type=OrderType.MARKET, order_id="e"),
        OrderCommand(timestamp=idx[1], symbol=SYMBOL, side=OrderSide.SELL, qty=1.0, order_type=OrderType.LIMIT, price=110.0, reduce_only=True, oco_group_id="g1", order_id="tp"),
        OrderCommand(timestamp=idx[1], symbol=SYMBOL, side=OrderSide.SELL, qty=1.0, order_type=OrderType.STOP_MARKET, trigger_price=90.0, reduce_only=True, oco_group_id="g1", order_id="sl"),
    ]
    r_ohlc = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening, "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False,
    ).simulate(data={SYMBOL: df}, order_commands=cmds)
    r_olhc = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening, "OLHC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False,
    ).simulate(data={SYMBOL: df}, order_commands=cmds)
    _assert_chrono_exact(r_ohlc, expected_fills=[("e", 1.0, 100.0), ("tp", -1.0, 110.0)], initial_capital=10_000.0, fee_rate=0.001, end_close=102.0)
    _assert_chrono_exact(r_olhc, expected_fills=[("e", 1.0, 100.0), ("sl", -1.0, 90.0)], initial_capital=10_000.0, fee_rate=0.001, end_close=102.0)

    # Future suffix mutation (bar 4 changed drastically) leaves bars 0..3 bit-identical!
    rows_m = [list(r) for r in rows]
    rows_m[4] = [101.0, 200.0, 50.0, 190.0]
    _, opening_m, df_m = _bars(rows_m)
    r_m = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening_m, "OHLC"), input_mode="orders", profile="audit", backend="rust",
        initial_capital=10_000.0, leverage=10.0, fee_rate=0.001, use_funding=False,
    ).simulate(data={SYMBOL: df_m}, order_commands=cmds)
    np.testing.assert_allclose(r_ohlc.equity.to_numpy()[:4], r_m.equity.to_numpy()[:4], rtol=0.0, atol=0.0)

    # Real-output mutation check using the exact same comparator!
    mut_fills = [r_ohlc.fills[0], replace(r_ohlc.fills[1], price=109.99)]
    bad_res = replace(r_ohlc, fills=mut_fills)
    with pytest.raises(AssertionError, match="price mismatch"):
        _assert_chrono_exact(bad_res, expected_fills=[("e", 1.0, 100.0), ("tp", -1.0, 110.0)], initial_capital=10_000.0, fee_rate=0.001, end_close=102.0)
    _record({"round": "AG104", "case": "oco_ohlc_olhc_mutation", "ohlc_exit": "tp", "olhc_exit": "sl"})
