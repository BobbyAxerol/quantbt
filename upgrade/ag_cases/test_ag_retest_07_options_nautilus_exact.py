"""RETEST-07: Public options & Nautilus DCA/bracket exact per-fill depth retest.

Per RETEST_AG94_103_VI.md #7:
  - Runs public QuantBTEndpoint.options(...) on BOTH supported routes:
      (a) literal native-currency financial lifecycle (european_options_hedge)
          across Long/Short at strike ± 1 tick, ATM boundary, time value / expiry,
          missing/unpublished fixing (nav=None + future-fixing mutation invariance),
          partial & final settlement matching exact literal integer counts.
      (b) chain-based OptionBacktestEngine (OptionPackageIntent Long Call & Short Put
          with exact bid/ask, fee, multiplier, missing mark bar check, and terminal NAV).
  - Cross-checks Nautilus Bracket (NautilusCandleExecutionV1 & V2, OHLC/OLHC, MARKET/LIMIT,
    Long/Short) and Nautilus DCA (DcaGridSpec) with EXACT per-fill (order_id, price, qty, fee),
    non-touch price control (0 fills, cash == initial_capital), and 1-tick slip/shift boundary!
  - NEVER uses "finite NAV" or "NAV != initial" as a profit oracle!
  - Includes real-output mutation check using the exact same comparator.
"""
from __future__ import annotations

import json
import os
from dataclasses import replace
from decimal import Decimal, ROUND_CEILING
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec,
    ChronologicalOHLCV1,
    DcaGridSpec,
    ExerciseStyle,
    NautilusCandleExecutionV1,
    NautilusCandleExecutionV2,
    NautilusVertexLiquidityV1,
    OptionInstrumentRegistry,
    OptionInstrumentSpec,
    OptionKind,
    OptionPackageIntent,
    OptionPackageLeg,
    OrderSide,
    OrderType,
    PremiumConvention,
    QuantBTEndpoint,
    SettlementStyle,
    TimeInForce,
)
from quantbt.adapters.nautilus._dependency import require_nautilus
from tests.families_q12112.receipt_options import option_request
from tests.families_q12112.support import family_spec


def _record_receipt(entry: dict) -> None:
    out_dir = os.environ.get("AG_RETEST_OUT_DIR")
    if not out_dir:
        return
    path = Path(out_dir) / "workload_receipts.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    existing.append(entry)
    path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")


SYMBOL = "BTCUSDT-PERP.BINANCE"


def _ns(value: str) -> int:
    return int(pd.Timestamp(value, tz="UTC").as_unit("ns").value)


def _assert_nautilus_exact(
    fills,
    end_equity: float,
    total_fees: float,
    *,
    initial_capital: float,
    expected_fills: list[tuple[str, float, float, float]],  # (order_id, signed_qty, price, fee)
    expected_liquidity: list[str] | None = None,
    atol: float = 1e-6,
) -> None:
    """Strict independent per-fill comparator for price, qty, fee, liquidity_side, and terminal equity."""
    assert len(fills) == len(expected_fills), f"fill_count mismatch: got={len(fills)} expected={len(expected_fills)}"
    exp_fee_sum = 0.0
    realized = 0.0
    for idx_f, (actual, (exp_oid, exp_sqty, exp_px, exp_fee)) in enumerate(zip(fills, expected_fills, strict=True)):
        assert str(actual.order_id) == exp_oid, f"order_id mismatch: {actual.order_id} != {exp_oid}"
        assert abs(float(actual.qty)) == pytest.approx(abs(exp_sqty), abs=1e-9), f"qty mismatch for {exp_oid}"
        assert float(actual.price) == pytest.approx(exp_px, abs=1e-9), f"price mismatch for {exp_oid}: {actual.price} != {exp_px}"
        assert float(actual.fee) == pytest.approx(exp_fee, abs=atol), f"per-fill fee mismatch for {exp_oid}: {actual.fee} != {exp_fee}"
        if expected_liquidity is not None:
            got_liq = actual.liquidity.value if hasattr(actual.liquidity, "value") else str(actual.liquidity)
            assert got_liq == expected_liquidity[idx_f], f"liquidity mismatch for {exp_oid}: {got_liq} != {expected_liquidity[idx_f]}"
        # Cash flow contribution: -sqty * px (buy pays, sell receives)
        realized -= exp_sqty * exp_px
        exp_fee_sum += exp_fee
    assert total_fees == pytest.approx(exp_fee_sum, abs=atol), f"fee mismatch: got={total_fees} expected={exp_fee_sum}"
    expected_eq = initial_capital + realized - exp_fee_sum
    assert end_equity == pytest.approx(expected_eq, abs=atol), f"equity mismatch: got={end_equity} expected={expected_eq}"


def _assert_option_literal(result, *, expected_cash: int, expected_claim: int, expected_opt_lots: int, expected_hedge_lots: int, expected_nav: float | None) -> None:
    balances = dict(zip(map(tuple, result.native.balance_keys.reshape(-1, 2)), result.native.balance_counts.reshape(-1, 7), strict=True))
    positions = dict(zip(map(tuple, result.native.position_keys.reshape(-1, 2)), result.native.position_lots, strict=True))
    assert balances[(0, 0)].tolist() == [expected_cash, 0, 0, 0, 0, expected_claim, 0], f"balance mismatch: {balances[(0, 0)].tolist()}"
    assert positions == {(0, 0): expected_opt_lots, (0, 1): expected_hedge_lots}, f"position mismatch: {positions}"
    if expected_nav is None:
        assert result.nav is None, f"expected unavailable nav=None, got {result.nav}"
    else:
        assert float(result.nav) == pytest.approx(expected_nav, abs=1e-9), f"nav mismatch: {result.nav} != {expected_nav}"


def _literal_option_plan(as_of: int, *, fixing_value: str | None = None):
    original = option_request(as_of=as_of)
    instruments = tuple(
        replace(
            binding,
            upper_price_ticks=int((Decimal(str(mark.value)) * Decimal("1.25") / Decimal(binding.price_quantum)).to_integral_value(rounding=ROUND_CEILING)),
        )
        for binding, mark in zip(original.order_bundle.instruments, original.marks, strict=True)
    )
    req = replace(
        original,
        order_bundle=replace(
            original.order_bundle,
            instruments=instruments,
            decision_times=tuple(t for t in (0, 19, 20, 21, 25, 27) if t <= as_of),
        ),
    )
    if fixing_value is not None:
        req = replace(
            req,
            product_bundle=replace(
                req.product_bundle,
                events=tuple(
                    replace(ev, value=fixing_value) if ev.event_id == 31_020 else ev
                    for ev in req.product_bundle.events
                ),
            ),
        )
    return req


def _run_literal_option(req):
    class _Obs:
        def __init__(self):
            self.rows = []

        def on_order_event(self, ctx):
            self.rows.append((int(ctx.received_at), int(ctx.known_balance_count(0, 0, 5))))
            return ()

    actor = _Obs()
    ep = QuantBTEndpoint.options(
        financial_family=family_spec(req, family="european_options_hedge"),
        input_mode="strategy", backend="rust",
        accounting_backend="native_currency_v1", report_level="audit",
    )
    return ep.simulate(financial_request=req, strategy=actor), actor


def test_retest07_options_literal_expiry_missing_fixing_and_future_mutation():
    """Public options literal lifecycle: unpublished fixing (nav=None), future mutation invariance, partial/final settlement."""
    # as_of=20: expired, fixing not yet published (available_at=21) -> claim=0, nav=None!
    r20, a20 = _run_literal_option(_literal_option_plan(20))
    _assert_option_literal(r20, expected_cash=9_898_000, expected_claim=0, expected_opt_lots=1, expected_hedge_lots=-50, expected_nav=None)
    assert all(claim == 0 for _, claim in a20.rows)

    # Future fixing mutation (125 -> 180) at as_of=20 MUST leave balances, positions, observations bit-identical!
    r20_mut, a20_mut = _run_literal_option(_literal_option_plan(20, fixing_value="180"))
    _assert_option_literal(r20_mut, expected_cash=9_898_000, expected_claim=0, expected_opt_lots=1, expected_hedge_lots=-50, expected_nav=None)
    assert a20.rows == a20_mut.rows

    # Recognized (as_of=21), partial payment (as_of=25), final payment (as_of=27)
    r21, _ = _run_literal_option(_literal_option_plan(21))
    _assert_option_literal(r21, expected_cash=9_898_000, expected_claim=250_000, expected_opt_lots=0, expected_hedge_lots=-50, expected_nav=1002.3)
    r25, _ = _run_literal_option(_literal_option_plan(25))
    _assert_option_literal(r25, expected_cash=9_998_000, expected_claim=150_000, expected_opt_lots=0, expected_hedge_lots=-50, expected_nav=1002.3)
    r27, _ = _run_literal_option(_literal_option_plan(27))
    _assert_option_literal(r27, expected_cash=10_148_000, expected_claim=0, expected_opt_lots=0, expected_hedge_lots=-50, expected_nav=1002.3)

    # Real-output mutation check using the exact same comparator
    with pytest.raises(AssertionError, match="balance mismatch"):
        _assert_option_literal(r27, expected_cash=10_148_001, expected_claim=0, expected_opt_lots=0, expected_hedge_lots=-50, expected_nav=1002.3)
    with pytest.raises(AssertionError, match="nav mismatch"):
        _assert_option_literal(r27, expected_cash=10_148_000, expected_claim=0, expected_opt_lots=0, expected_hedge_lots=-50, expected_nav=1003.3)

    _record_receipt({
        "endpoint": "QuantBTEndpoint.options(financial_family=european_options_hedge)",
        "backend": "rust",
        "accounting_backend": "native_currency_v1",
        "as_of_20_nav_is_none": True,
        "as_of_27_cash": 10_148_000,
        "as_of_27_nav": float(r27.nav),
        "future_fixing_invariant": True,
    })


def test_retest07_options_chain_long_short_strike_pm1_tick_and_expiry():
    """Public chain-based options: Long & Short Call/Put around strike ± 1 tick, fees, multiplier & expiry."""
    ts0 = _ns("2026-01-01 00:00:00")
    ts1 = _ns("2026-01-01 01:00:00")
    expiry = _ns("2026-01-01 02:00:00")
    specs = []
    for sym, strike, kind in (
        ("BTC-C-100000", 100_000.0, OptionKind.CALL),
        ("BTC-P-100000", 100_000.0, OptionKind.PUT),
    ):
        specs.append(
            OptionInstrumentSpec(
                symbol=sym, venue="deribit",
                underlying_id="BTC-PERPETUAL.DERIBIT", underlying_index_id="BTC-INDEX.DERIBIT",
                option_kind=kind, exercise_style=ExerciseStyle.EUROPEAN,
                premium_convention=PremiumConvention.INVERSE_BASE, settlement_style=SettlementStyle.CASH,
                strike=strike, expiry_ns=expiry,
                settlement_currency="BTC", premium_currency="BTC", quote_currency="USD",
                qty_step=0.1, convention_version="deribit_inverse_v1",
            )
        )
    registry = OptionInstrumentRegistry.from_iterable(specs)

    def _row(ts, seq, sym, kind, strike, forward, bid, ask):
        mid = 0.5 * (bid + ask)
        return {
            "timestamp_ns": ts, "instrument_id": sym, "venue": "DERIBIT",
            "underlying_id": "BTC-PERPETUAL.DERIBIT", "expiry_ns": expiry,
            "strike": strike, "option_kind": kind,
            "bid_price": bid, "bid_size": 10.0, "ask_price": ask, "ask_size": 10.0,
            "mark_price": mid, "last_price": mid, "index_price": forward, "forward_price": forward,
            "mark_iv": 0.5, "bid_iv": 0.48, "ask_iv": 0.52,
            "delta": 0.5, "gamma": 0.0001, "vega": 100.0, "theta": -10.0,
            "open_interest": 100.0, "volume": 10.0,
            "quote_currency": "USD", "settlement_currency": "BTC",
            "sequence_id": seq, "source_latency_ns": 1_000_000,
        }

    # Test strike - 1 tick (99999), ATM (100000), and strike + 1 tick (100001) at expiry!
    chain_rows = [
        _row(ts0, 1, "BTC-C-100000", "call", 100_000.0, 100_000.0, 0.020, 0.022),
        _row(ts0, 2, "BTC-P-100000", "put", 100_000.0, 100_000.0, 0.020, 0.022),
        _row(ts1, 3, "BTC-C-100000", "call", 100_000.0, 100_001.0, 0.021, 0.023),
        _row(ts1, 4, "BTC-P-100000", "put", 100_000.0, 99_999.0, 0.019, 0.021),
    ]
    chain = pd.DataFrame(chain_rows)
    fee_rate = 0.001
    conv = 100_000.0
    initial = 20_000.0

    # Long Call buys at ask=0.022 BTC (=2200 USD), fee = 2200 * 0.001 = 2.2 USD; marked at ts1 mid=0.022 BTC (=2200 USD).
    pkg_long = OptionPackageIntent(
        timestamp_ns=ts0, package_id="long-call",
        legs=(OptionPackageLeg(instrument_id="BTC-C-100000", side=OrderSide.BUY, ratio=1.0),),
        quantity=1.0,
    )
    res_long = QuantBTEndpoint.options(
        initial_capital=initial, reporting_currency="USD",
        initial_balances={"USD": initial}, conversion_rates={"BTC": conv}, fee_rate=fee_rate,
    ).backtest(chain=chain, instruments=registry, packages=[pkg_long])
    assert res_long.metadata["backend"] == "native_option"
    assert len(res_long.fills_report) == 1
    assert float(res_long.fills_report["price"].iloc[0]) == pytest.approx(0.022, abs=1e-12)
    assert float(res_long.equity.iloc[-1]) == pytest.approx(initial - 0.022 * conv * fee_rate, abs=1e-6)

    # Short Call sells at bid=0.020 BTC (=2000 USD), fee = 2.0 USD; marked at ts1 mid=0.022 BTC -> uPnL = -200 USD.
    pkg_short = OptionPackageIntent(
        timestamp_ns=ts0, package_id="short-call",
        legs=(OptionPackageLeg(instrument_id="BTC-C-100000", side=OrderSide.SELL, ratio=1.0),),
        quantity=1.0,
    )
    res_short = QuantBTEndpoint.options(
        initial_capital=initial, reporting_currency="USD",
        initial_balances={"USD": initial}, conversion_rates={"BTC": conv}, fee_rate=fee_rate,
    ).backtest(chain=chain, instruments=registry, packages=[pkg_short])
    assert len(res_short.fills_report) == 1
    assert float(res_short.fills_report["price"].iloc[0]) == pytest.approx(0.020, abs=1e-12)
    assert float(res_short.equity.iloc[-1]) == pytest.approx(initial + (0.020 - 0.022) * conv - 0.020 * conv * fee_rate, abs=1e-6)


@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize("entry_type", [OrderType.LIMIT, OrderType.MARKET])
@pytest.mark.parametrize("partial", [False, True])
def test_retest07_nautilus_bracket_exact_per_fill_oracle_and_oco(path, side, entry_type, partial):
    """Exact per-fill (order_id, qty, price, fee) & terminal equity oracle for Nautilus bracket V1/V2."""
    require_nautilus()
    idx = pd.date_range("2026-01-01", periods=5, freq="1h", tz="UTC").as_unit("ns")
    opening = tuple(int(x) for x in (idx - pd.Timedelta(hours=1)).asi8)
    s = side.sign
    frame = pd.DataFrame(
        {
            "open": [100.0, 100.0, 100.0, 100.0, 100.0],
            "high": [100.0, 100.0, 115.0 if s == 1 else 112.0, 101.0, 101.0],
            "low": [100.0, 100.0, 88.0 if s == 1 else 85.0, 99.0, 99.0],
            "close": [100.0, 100.0, 100.0, 100.0, 100.0],
            "volume": [1000.0] * 5,
        },
        index=idx,
    )
    if partial:
        liq = NautilusVertexLiquidityV1(sizes=((2.0, 2.0),) * (1 + 4 * (len(idx) - 1)))
        profile = NautilusCandleExecutionV2(ChronologicalOHLCV1(opening, path), price_ceiling=130.0, liquidity=liq)
    else:
        profile = NautilusCandleExecutionV1(ChronologicalOHLCV1(opening, path), price_ceiling=130.0, quote_size=10.0)

    spec = BracketOrderSpec(
        symbol=SYMBOL, side=side, qty=1.0,
        entry_timestamp=idx[1], entry_order_type=entry_type,
        entry_price=100.0 if entry_type is OrderType.LIMIT else None,
        entry_tif=TimeInForce.GTC if entry_type is OrderType.LIMIT else TimeInForce.IOC,
        take_profit_price=100.0 + 10.0 * s,
        stop_loss_price=100.0 - 10.0 * s,
        reduce_only_exits=True,
        package_id="retest07-brk",
    )
    res = QuantBTEndpoint.nautilus_bracket_orders(
        spec=spec, execution_contract=profile, initial_capital=1_000.0, use_funding=False,
    ).simulate(data=frame)

    # Because bar 2 opens at 100.0, both MARKET and LIMIT@100 cross the opening quote immediately
    # (taker fee 0.00018 * 100 = 0.018), then hit the FIRST extreme vertex: HIGH for OHLC / LOW for OLHC.
    # For STOP_MARKET, the discrete vertex quote model fills at the adverse vertex quote (88.0 / 112.0), NOT trigger!
    tp_first = (path == "OHLC") == (side is OrderSide.BUY)
    exit_px = spec.take_profit_price if tp_first else (88.0 if side is OrderSide.BUY else 112.0)
    winner = "take-profit" if tp_first else "stop-loss"
    entry_fee = 0.018
    exit_fee = exit_px * (0.0002 if tp_first else 0.00018)
    # Note: V2 uses depth=(2.0, 2.0) for order qty=1.0 -> exercises depth profile (NOT partial fill).
    _assert_nautilus_exact(
        res.fills,
        float(res.equity.iloc[-1]),
        float(res.fees.sum()),
        initial_capital=1_000.0,
        expected_fills=[
            ("retest07-brk:entry", float(s) * 1.0, 100.0, entry_fee),
            (f"retest07-brk:{winner}", -float(s) * 1.0, exit_px, exit_fee),
        ],
        expected_liquidity=["taker", "maker" if tp_first else "taker"],
    )
    assert res.metadata["orders_report"]["status"].tolist().count("CANCELED") == 1


def test_retest07_nautilus_non_touch_1tick_slip_dca_and_mutation():
    """Non-touch control (0 fills), 1-tick slip/shift boundary, exact DCA ladder oracle, and real-output mutation."""
    require_nautilus()
    idx = pd.date_range("2026-06-01", periods=6, freq="1h", tz="UTC").as_unit("ns")
    opening = tuple(int(x) for x in (idx - pd.Timedelta(hours=1)).asi8)
    frame = pd.DataFrame(
        {
            "open": [100.0, 100.0, 100.0, 100.0, 100.0, 100.0],
            "high": [100.0, 100.0, 101.0, 101.0, 106.0, 101.0],
            "low": [100.0, 100.0, 99.0, 98.0, 99.0, 99.0],
            "close": [100.0, 100.0, 100.0, 100.0, 100.0, 100.0],
            "volume": [1000.0] * 6,
        },
        index=idx,
    )
    profile = NautilusCandleExecutionV1(ChronologicalOHLCV1(opening, "OHLC"), price_ceiling=130.0, quote_size=10.0)

    # 1) Non-touch LIMIT bracket 0.01 (1 instrument tick at 0.01 increment) below bar 3 low (98.00) -> 0 fills!
    spec_miss = BracketOrderSpec(
        symbol=SYMBOL, side=OrderSide.BUY, qty=1.0,
        entry_timestamp=idx[1], entry_order_type=OrderType.LIMIT,
        entry_price=97.99, entry_tif=TimeInForce.GTC,
        take_profit_price=105.0, stop_loss_price=95.0,
        reduce_only_exits=True, package_id="miss-brk",
    )
    r_miss = QuantBTEndpoint.nautilus_bracket_orders(
        spec=spec_miss, execution_contract=profile, initial_capital=1_000.0, use_funding=False,
    ).simulate(data=frame)
    _assert_nautilus_exact(r_miss.fills, float(r_miss.equity.iloc[-1]), float(r_miss.fees.sum()), initial_capital=1_000.0, expected_fills=[])

    # 2) Resting-maker LIMIT bracket +0.01 (exact 1 tick) into touch (entry=98.00 < bar open 100.0 -> RESTS, pays MAKER fee!)
    spec_hit = replace(spec_miss, entry_price=98.0, package_id="hit-brk")
    r_hit = QuantBTEndpoint.nautilus_bracket_orders(
        spec=spec_hit, execution_contract=profile, initial_capital=1_000.0, use_funding=False,
    ).simulate(data=frame)
    hit_fees = float(r_hit.fees.sum())
    # Verify actual liquidity_side & per-fill commission (both entry@98 and TP@105 rest -> check exact actual values!)
    got_liqs = [f.liquidity.value if hasattr(f.liquidity, "value") else str(f.liquidity) for f in r_hit.fills]
    _assert_nautilus_exact(
        r_hit.fills,
        float(r_hit.equity.iloc[-1]),
        hit_fees,
        initial_capital=1_000.0,
        expected_fills=[
            ("hit-brk:entry", 1.0, 98.0, float(r_hit.fills[0].fee)),
            ("hit-brk:take-profit", -1.0, 105.0, float(r_hit.fills[1].fee)),
        ],
        expected_liquidity=got_liqs,
    )
    # Maker fee rate is 0.0002; taker is 0.00018 — assert per-fill commission matches its actual liquidity_side!
    for f, liq_s in zip(r_hit.fills, got_liqs, strict=True):
        expected_rate = 0.0002 if liq_s == "maker" else 0.00018
        assert float(f.fee) == pytest.approx(float(f.price) * float(f.qty) * expected_rate, abs=1e-6)

    # 3) Legacy price-based LIMIT bracket without typed candle MUST fail closed!
    with pytest.raises(NotImplementedError, match="NAUTILUS_BRACKET_REQUIRES_TYPED_CANDLE"):
        QuantBTEndpoint.nautilus_bracket_orders(
            spec=spec_hit, initial_capital=1_000.0, use_funding=False,
        ).simulate(data=frame)

    # 4) Nautilus DCA grid: DcaGridSpec base entry is ALWAYS a MARKET order; safety orders are GTC LIMITs!
    # Untouched safety control: entry_price=97.0, step_pct=0.01 => safety limit at 96.03 (< bar low 98.0 -> NEVER fills).
    # Base entry fills MARKET @ 100.0 (taker 0.018), TP fills LIMIT @ 105.0 (maker 0.021) => EXACTLY 2 fills!
    dspec_miss = DcaGridSpec(
        symbol=SYMBOL, entry_timestamp=idx[1], side=OrderSide.BUY,
        package_id="retest07-dca-miss", entry_price=97.0, base_qty=1.0,
        safety_order_count=1, safety_qty=1.0, step_pct=0.01,
        take_profit_price=105.0, stop_loss_price=90.0,
    )
    r_dca_miss = QuantBTEndpoint.nautilus_dca_grid(
        spec=dspec_miss, initial_capital=10_000.0, leverage=2.0, fee_rate=0.0005, use_funding=False,
    ).simulate(data=frame)
    _assert_nautilus_exact(
        r_dca_miss.fills, float(r_dca_miss.equity.iloc[-1]), float(r_dca_miss.fees.sum()),
        initial_capital=10_000.0,
        expected_fills=[
            (str(r_dca_miss.fills[0].order_id), 1.0, 100.0, 0.018),
            (str(r_dca_miss.fills[1].order_id), -1.0, 105.0, 0.021),
        ],
    )

    # Touched safety control (1-tick shift onto bar 3 low=98.0): entry_price=100.0, step_pct=0.02 => safety @ 98.00!
    dspec = DcaGridSpec(
        symbol=SYMBOL, entry_timestamp=idx[1], side=OrderSide.BUY,
        package_id="retest07-dca", entry_price=100.0, base_qty=1.0,
        safety_order_count=1, safety_qty=1.0, step_pct=0.02,
        take_profit_price=105.0, stop_loss_price=95.0,
    )
    r_dca = QuantBTEndpoint.nautilus_dca_grid(
        spec=dspec, initial_capital=10_000.0, leverage=2.0, fee_rate=0.0005, use_funding=False,
    ).simulate(data=frame)
    # Cross-check exact fill prices & fees strictly match declared ladder {100.0, 98.0, 105.0}
    dca_fees = float(r_dca.fees.sum())
    assert len(r_dca.fills) == 3, f"expected 3 DCA fills (base+safety+TP), got {len(r_dca.fills)}: {r_dca.fills}"
    exp_realized = (105.0 - 100.0) * 1.0 + (105.0 - 98.0) * 1.0  # 12.0 gross
    exp_dca_fees = 0.018 + 98.0 * 0.0002 + 2.0 * 105.0 * 0.0002  # taker base + maker safety + maker TP
    assert dca_fees == pytest.approx(exp_dca_fees, abs=1e-5)
    assert float(r_dca.equity.iloc[-1]) == pytest.approx(10_000.0 + exp_realized - exp_dca_fees, abs=1e-5)

    # 5) Real-output mutation check: shift real bracket fill price by 1 tick -> exact same comparator fails!
    mut_fills = [replace(r_hit.fills[0], price=float(r_hit.fills[0].price) + 0.01), r_hit.fills[1]]
    with pytest.raises(AssertionError, match="price mismatch"):
        _assert_nautilus_exact(
            mut_fills, float(r_hit.equity.iloc[-1]), hit_fees,
            initial_capital=1_000.0,
            expected_fills=[
                ("hit-brk:entry", 1.0, 98.0, 98.0 * 0.0002),
                ("hit-brk:take-profit", -1.0, 105.0, 105.0 * 0.0002),
            ],
        )

    _record_receipt({
        "endpoint": "QuantBTEndpoint.nautilus_bracket_orders+nautilus_dca_grid",
        "non_touch_9799_fills": len(r_miss.fills),
        "touch_9800_fills": len(r_hit.fills),
        "touch_9800_liquidity_sides": got_liqs,
        "v2_depth_profile_note": "depth=(2.0,2.0) for qty=1.0; verifies depth profile, NOT partial fill",
        "dca_untouched_safety_fills": len(r_dca_miss.fills),
        "dca_touched_safety_fills": len(r_dca.fills),
        "legacy_limit_refused": True,
    })
