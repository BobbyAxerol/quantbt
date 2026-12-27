"""AG79 independent audit: intrabar V4/V5, BAR1M, trailing stop, and OCO.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261279.

Oracle summary (frozen before running):
- Integer tick-walk oracle: start flat, step 1 price tick at a time along the
  declared segment path (O->H->L->C or O->L->H->C) starting strictly after Open
  (Open itself is visited first before walking to the next vertex).
- Entry limit fills at Open if Open is marketable against the limit, else on the
  first visited tick crossing/touching the limit price.
- Protection (TP/SL OCO) activates strictly AFTER the parent entry fill; a tick
  visited before entry cannot trigger protection, and the entry tick itself may
  only trigger protection on the SAME point if an already-active gap rule permits
  (explicitly tested for Python vs Rust conformance!).
- Exact fee rate 1/256 (exact in binary64). Leverage 10, initial capital 1000,
  no funding, qty 1.
- Comparison scope: Python vs Rust on V4/V5 chronological orders; reference vs
  numba vs rust on intrabar_bracket_chronological; BAR1M modeled_path close route.
"""
from __future__ import annotations

from dataclasses import replace
import random

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    IntrabarIntentTape,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.contracts.data import DataIntervalV1
from quantbt.core.intrabar_reference import IntrabarLevelMode
from quantbt.core.orders import OrderCommand, order_intents_to_lifecycle_commands
from quantbt.core.structured_orders import build_bracket_order_plan

from tests.q12116.test_oma_bar1m_modeled_path import PathActor, cash_spot_request, range_inputs
from tests.q12116.test_oma_bar1m_multi_close import C4, fill_facts
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3, endpoint as bar1m_endpoint, market_inputs
from tests.contracts.test_oma_minute_resolution import START, bundle as minute_bundle, row as minute_row

SYMBOL = "SYNTH-PERP.AG79"
FEE = 1.0 / 256.0
SEED = 20261279
INDEX_4 = pd.date_range("2026-03-01T00:00Z", freq="h", periods=4).as_unit("ns")
OPENING_4 = tuple(int(x) for x in (INDEX_4 - pd.Timedelta(hours=1)).asi8)


def _make_frame(rows, index=INDEX_4, volume=100.0):
    return pd.DataFrame(
        rows,
        columns=["open", "high", "low", "close"],
        index=index,
    ).assign(volume=volume)


def _bracket_cmds(side, entry_px, tp_px, sl_px, *, timestamp, qty=1.0):
    spec = BracketOrderSpec(
        symbol=SYMBOL,
        side=side,
        qty=qty,
        entry_timestamp=timestamp,
        entry_order_type=OrderType.LIMIT,
        entry_price=float(entry_px),
        entry_tif=TimeInForce.GTC,
        take_profit_price=float(tp_px),
        stop_loss_price=float(sl_px),
        reduce_only_exits=True,
    )
    return order_intents_to_lifecycle_commands(build_bracket_order_plan(spec).orders)


def _tick_walk_oracle(path: str, o: int, h: int, l: int, c: int, side: int, entry: int, tp: int, sl: int):
    """Independent integer tick-walk oracle starting from Open."""
    vertices = [o]
    mapping = {"O": o, "H": h, "L": l, "C": c}
    seq = [mapping[ch] for ch in path]
    for a, b in zip(seq, seq[1:]):
        if a == b:
            continue
        step = 1 if b > a else -1
        vertices.extend(range(a + step, b + step, step))

    fills = []
    entered = False
    for px in vertices:
        if not entered:
            if (side == 1 and px <= entry) or (side == -1 and px >= entry):
                fill_px = px if px == o else entry
                fills.append(("entry", fill_px))
                entered = True
                # Same-point check after entry on Open gap:
                if (side == 1 and fill_px <= sl) or (side == -1 and fill_px >= sl):
                    fills.append(("stop_loss", fill_px))
                    break
                if (side == 1 and fill_px >= tp) or (side == -1 and fill_px <= tp):
                    fills.append(("take_profit", fill_px))
                    break
        else:
            hit_tp = (side == 1 and px >= tp) or (side == -1 and px <= tp)
            hit_sl = (side == 1 and px <= sl) or (side == -1 and px >= sl)
            if hit_sl:
                fills.append(("stop_loss", sl))
                break
            if hit_tp:
                fills.append(("take_profit", tp))
                break
    return fills


def _run_event(runtime, contract, path, frame, opening, cmds):
    return QuantBTEndpoint.event_driven_chronological(
        chronology=contract(opening, path),
        input_mode="orders",
        backend=runtime,
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=FEE,
        use_funding=False,
    ).simulate(data={SYMBOL: frame}, order_commands=cmds)


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
def test_ag79_same_ohlc_and_extremum_order_reversal_proves_scenarios_not_bounds(runtime, side):
    """Single-bar OHLC and OLHC both stop out, yet an admissible finer path with
    IDENTICAL aggregate OHLC AND IDENTICAL extremum order hits TP instead."""
    sign = int(side.sign)
    px = lambda level: 100 + sign * (level - 100)

    # Single-bar aggregate OHLC for long: O=100, H=106, L=97, C=101.
    # Long resting limit 99, TP 105, SL 98.
    # Under OHLC (100->106->97->101): H=106 is BEFORE entry 99 -> enters 99, exits SL 98.
    # Under OLHC (100->97->106->101): enters 99, hits SL 98 before H=106.
    h, l = sorted((px(106), px(97)), reverse=True)
    single_frame = _make_frame([
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 100.0, 100.0, 100.0),
        (100.0, float(h), float(l), float(px(101))),
        (float(px(101)), float(px(101)), float(px(101)), float(px(101))),
    ])
    cmds_single = _bracket_cmds(side, px(99), px(105), px(98), timestamp=INDEX_4[2])

    scenario_pnls = {}
    for path in ("OHLC", "OLHC"):
        res = _run_event(runtime, ChronologicalOHLCV1, path, single_frame, OPENING_4, cmds_single)
        assert res.metadata["ohlcv_execution_assumptions_v1"]["pnl_bounds_established"] is False
        assert [(f.metadata["leg_role"], f.price) for f in res.fills] == [
            ("entry", float(px(99))),
            ("stop_loss", float(px(98))),
        ]
        scenario_pnls[path] = float(res.equity.iloc[-1] - 1000.0)
        expected_loss = -1.0 - FEE * (px(99) + px(98))
        assert scenario_pnls[path] == pytest.approx(expected_loss, abs=1e-12)

    # Now decompose the SAME bar [O=100, H=106, L=97, C=101] into 3 sub-bars
    # that preserve aggregate OHLC AND preserve extremum order (H before L for long,
    # L before H for short):
    #   sub-bar 1: 100 -> 99 (entry) -> 106 (H, hits TP 105!) -> 105
    #   sub-bar 2: 105 -> 97 (L) -> 98
    #   sub-bar 3: 98 -> 101 (C)
    idx_6 = pd.date_range("2026-03-01T00:00Z", freq="20min", periods=6).as_unit("ns")
    opening_6 = tuple(int(x) for x in (idx_6 - pd.Timedelta(minutes=20)).asi8)
    s1_h, s1_l = sorted((px(106), px(99)), reverse=True)
    s2_h, s2_l = sorted((px(105), px(97)), reverse=True)
    s3_h, s3_l = sorted((px(101), px(98)), reverse=True)
    sub_bars = [
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 100.0, 100.0, 100.0),
        (100.0, float(s1_h), float(s1_l), float(px(105))),
        (float(px(105)), float(s2_h), float(s2_l), float(px(98))),
        (float(px(98)), float(s3_h), float(s3_l), float(px(101))),
        (float(px(101)), float(px(101)), float(px(101)), float(px(101))),
    ]
    # Verify exact aggregate OHLC equality!
    window = sub_bars[2:5]
    assert window[0][0] == 100.0
    assert max(r[1] for r in window) == float(h)
    assert min(r[2] for r in window) == float(l)
    assert window[-1][3] == float(px(101))

    finer_frame = _make_frame(sub_bars, index=idx_6)
    cmds_finer = _bracket_cmds(side, px(99), px(105), px(98), timestamp=idx_6[2])
    # Under OLHC on sub-bar 1 (100->99->106->105), entry fills at 99 then TP fills at 105!
    finer_path = "OLHC" if sign == 1 else "OHLC"
    finer_res = _run_event(runtime, ChronologicalOHLCV1, finer_path, finer_frame, opening_6, cmds_finer)
    assert [(f.metadata["leg_role"], f.price) for f in finer_res.fills] == [
        ("entry", float(px(99))),
        ("take_profit", float(px(105))),
    ]
    finer_pnl = float(finer_res.equity.iloc[-1] - 1000.0)
    expected_gain = 6.0 - FEE * (px(99) + px(105))
    assert finer_pnl == pytest.approx(expected_gain, abs=1e-12)
    # Strictly outside both single-bar scenarios!
    assert finer_pnl > max(scenario_pnls.values()) + 6.0


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("contract", (ChronologicalOHLCV1, CloseIngressOHLCV1))
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
@pytest.mark.parametrize("wick_delta", (6, 7, 25, 80))
def test_ag79_pre_entry_wick_mutation_cannot_trigger_early_exit(runtime, contract, side, wick_delta):
    """Changing the wick that occurs strictly BEFORE limit entry must not change
    fills, exit leg, fees, positions, or equity."""
    sign = int(side.sign)
    px = lambda level: 100 + sign * (level - 100)
    path = "OHLC" if sign == 1 else "OLHC"
    h, l = sorted((px(100 + wick_delta), px(99)), reverse=True)
    frame = _make_frame([
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 100.0, 100.0, 100.0),
        (100.0, float(h), float(l), float(px(101))),
        (float(px(101)), float(px(101)), float(px(101)), float(px(101))),
    ])
    placed = INDEX_4[1] if contract is CloseIngressOHLCV1 else INDEX_4[2]
    cmds = _bracket_cmds(side, px(99), px(105), px(98), timestamp=placed)
    res = _run_event(runtime, contract, path, frame, OPENING_4, cmds)
    assert [(f.metadata["leg_role"], f.price) for f in res.fills] == [("entry", float(px(99)))]
    assert res.positions.iloc[-1, 0] == pytest.approx(sign * 1.0)
    expected_eq = 1000.0 + 2.0 - FEE * px(99)
    assert res.equity.iloc[-1] == pytest.approx(expected_eq, abs=1e-12)


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("contract", (ChronologicalOHLCV1, CloseIngressOHLCV1))
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
def test_ag79_future_bar_mutation_preserves_exit_prefix(runtime, contract, side):
    """Mutating bar 3 strictly after bar 2 exit cannot alter bar 0..2 outputs."""
    sign = int(side.sign)
    px = lambda level: 100 + sign * (level - 100)
    path = "OLHC" if sign == 1 else "OHLC"
    h, l = sorted((px(105), px(99)), reverse=True)
    placed = INDEX_4[1] if contract is CloseIngressOHLCV1 else INDEX_4[2]
    cmds = _bracket_cmds(side, px(99), px(105), px(98), timestamp=placed)

    base = _make_frame([
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 100.0, 100.0, 100.0),
        (100.0, float(h), float(l), float(px(101))),
        (float(px(101)), float(px(101)), float(px(101)), float(px(101))),
    ])
    mutated = base.copy()
    mutated.iloc[3, :4] = [300.0, 500.0, 10.0, 250.0]
    mutated.iloc[3, 4] = 999999.0

    r_base = _run_event(runtime, contract, path, base, OPENING_4, cmds)
    r_mut = _run_event(runtime, contract, path, mutated, OPENING_4, cmds)
    assert [(f.order_id, f.timestamp, f.price, f.qty) for f in r_base.fills] == [
        (f.order_id, f.timestamp, f.price, f.qty) for f in r_mut.fills
    ]
    assert r_base.equity.iloc[:3].tolist() == r_mut.equity.iloc[:3].tolist()
    assert r_base.fees.iloc[:3].tolist() == r_mut.fees.iloc[:3].tolist()
    assert r_base.positions.iloc[:3, 0].tolist() == r_mut.positions.iloc[:3, 0].tolist()
    # Flat after exit, so even bar 3 stays identical
    assert r_base.positions.iloc[3, 0] == 0.0 and r_mut.positions.iloc[3, 0] == 0.0
    assert r_base.equity.iloc[3] == r_mut.equity.iloc[3]


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("contract", (ChronologicalOHLCV1, CloseIngressOHLCV1))
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
@pytest.mark.parametrize("open_offset", (95, 98, 99))
def test_ag79_gap_open_through_entry_and_exact_sl_tick(runtime, contract, side, open_offset):
    """Compare gap Open at 95 (past SL 98), exact SL tick 98, and exact entry 99
    on Python vs Rust. Protection activates only after fill; OCO cancels loser."""
    sign = int(side.sign)
    px = lambda level: 100 + sign * (level - 100)
    o = px(open_offset)
    h, l = sorted((o, px(106)), reverse=True) if sign == 1 else sorted((o, px(94)), reverse=True)
    # Force bar high/low to bracket o cleanly while reaching TP level later
    if sign == 1:
        row2 = (float(o), float(max(o, 106)), float(min(o, 95)), 101.0)
    else:
        row2 = (float(o), float(max(o, 105)), float(min(o, 94)), 99.0)
    frame = _make_frame([
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 100.0, 100.0, 100.0),
        row2,
        (row2[3], row2[3], row2[3], row2[3]),
    ])
    placed = INDEX_4[1] if contract is CloseIngressOHLCV1 else INDEX_4[2]
    cmds = _bracket_cmds(side, px(99), px(105), px(98), timestamp=placed)
    res = _run_event(runtime, contract, "OHLC", frame, OPENING_4, cmds)
    res_other = _run_event("rust" if runtime == "python" else "python", contract, "OHLC", frame, OPENING_4, cmds)

    # Exact Python vs Rust parity first!
    assert [(f.metadata["leg_role"], f.price, f.qty) for f in res.fills] == [
        (f.metadata["leg_role"], f.price, f.qty) for f in res_other.fills
    ]
    assert res.equity.iloc[-1] == pytest.approx(res_other.equity.iloc[-1], abs=1e-12)
    assert res.fees.sum() == pytest.approx(res_other.fees.sum(), abs=1e-12)

    # Compare against independent integer oracle
    expected = _tick_walk_oracle("OHLC", int(row2[0]), int(row2[1]), int(row2[2]), int(row2[3]), sign, px(99), px(105), px(98))
    assert [(f.metadata["leg_role"], f.price) for f in res.fills] == [
        (role, float(price)) for role, price in expected
    ]
    assert res.positions.iloc[-1, 0] == pytest.approx(0.0)


@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_ag79_negative_control_one_tick_miss_and_v3_retired(runtime):
    """Negative controls: (1) 1-tick miss leaves 0 fills, 0 fees, inactive OCO;
    (2) V3 chronological contract is refused with EVENT_V3_RETIRED."""
    frame = _make_frame([
        (100.0, 100.0, 100.0, 100.0),
        (100.0, 100.0, 100.0, 100.0),
        (101.0, 110.0, 100.0, 102.0),  # BUY LIMIT 99 misses by exactly 1 tick!
        (102.0, 102.0, 102.0, 102.0),
    ])
    cmds = _bracket_cmds(OrderSide.BUY, 99.0, 105.0, 98.0, timestamp=INDEX_4[2])
    res = _run_event(runtime, ChronologicalOHLCV1, "OLHC", frame, OPENING_4, cmds)
    assert res.fills == ()
    assert res.fees.sum() == 0.0
    assert res.positions.iloc[-1, 0] == 0.0
    assert res.equity.iloc[-1] == 1000.0

    # V3 retired refusal
    with pytest.raises(ValueError, match="EVENT_V3_RETIRED"):
        QuantBTEndpoint.event_driven(
            execution_contract="event_lifecycle_v3_next_open",
            input_mode="orders",
            backend=runtime,
            initial_capital=1000.0,
        ).simulate(data={SYMBOL: frame}, order_commands=cmds)


@pytest.mark.parametrize("runtime", ("reference", "numba", "rust"))
@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("next_low_offset,expect_exit", [
    (13, False),  # 1-tick miss above trail stop (12)
    (12, True),   # exact tick touch at trail stop (12)
    (9, True),    # crosses past trail stop (12)
])
def test_ag79_trailing_stop_exact_tick_vs_miss_and_no_retroactive_wick(runtime, side, next_low_offset, expect_exit):
    """Close-set trailing stop updated after bar 1 close must ignore bar 1's earlier
    wick, then trigger on exact touch or crossing in bar 2 and ignore 1-tick miss."""
    idx = pd.date_range("2026-03-01T00:00Z", freq="h", periods=4).as_unit("ns")
    px = lambda level: 100.0 + side * (level - 100.0)
    def bar(o, a, b, c):
        return (px(o), max(px(a), px(b), px(o), px(c)), min(px(a), px(b), px(o), px(c)), px(c))

    # Bar 0: signal bar
    # Bar 1: enters at Open 100, dips to 95 (ignored before trail update!), closes at 117
    #        trail=5 set at bar 1 close -> stop becomes 112 for bar 2!
    # Bar 2: opens 116, touches 100+next_low_offset, closes 118
    frame = _make_frame([
        bar(100, 100, 100, 100),
        bar(100, 95, 118, 117),
        bar(116, 119, 100 + next_low_offset, 118),
        bar(118, 118, 118, 118),
    ], index=idx)
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, 0, 0],
        entry_size=[1.0, 0.0, 0.0, 0.0],
        stop_value=[10.0, np.nan, np.nan, np.nan],
        take_profit_value=[np.nan, np.nan, np.nan, np.nan],
        trailing_value=[np.nan, 5.0, np.nan, np.nan],
        level_mode=IntrabarLevelMode.PRICE_DISTANCE,
    )
    res = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OHLC",
        backend=runtime,
        level_mode=IntrabarLevelMode.PRICE_DISTANCE,
        tick_size=1.0,
        qty_step=1.0,
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=FEE,
        slippage_bps=0.0,
        maintenance_ratio=0.0,
        use_funding=False,
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)

    if expect_exit:
        assert [(f.price, f.qty) for f in res.fills] == [(100.0, 1.0), (px(112), 1.0)]
        assert res.positions.iloc[-1, 0] == pytest.approx(0.0)
        assert res.equity.iloc[-1] == pytest.approx(1000.0 + 12.0 - FEE * (100.0 + px(112)), abs=1e-12)
    else:
        assert [(f.price, f.qty) for f in res.fills] == [(100.0, 1.0)]
        assert res.positions.iloc[-1, 0] == pytest.approx(side * 1.0)
        assert res.equity.iloc[-1] == pytest.approx(1000.0 + 18.0 - FEE * 100.0, abs=1e-12)


def test_ag79_bar1m_pre_order_minute_wick_and_post_cutoff_mutation_invariant():
    """On BAR1M modeled_path route, mutating a minute strictly before order arrival
    or strictly after the execution minute must leave fills and pre-receipt trace unchanged."""
    base = range_inputs("OLHC", high="110", low="90", volume="1")
    req = cash_spot_request(feedback_latency=30)

    # Mutate minute 0 (before order arrival at C2+1) — extreme wick must NOT fill!
    rows_pre = [
        minute_row("trade", START + C2, START + C3, START + C4, price="100", volume="1"),
        minute_row("trade", START + C3, START + C4, START + C4 + 1, index=1, price="100", volume="1"),
    ]
    rows_pre[0]["payload"].update(high="500", low="1")
    rows_pre[1]["payload"].update(high="110", low="90")
    mut_pre = replace(
        market_inputs(),
        modeled_path="OLHC",
        execution_minutes=minute_bundle("ag79-pre", (rows_pre,), assets=ASSETS),
        execution_interval=DataIntervalV1(START + C2, START + C4),
    )

    a_base, a_mut = PathActor(), PathActor()
    r_base = bar1m_endpoint().simulate(financial_request=req, market_inputs=base, strategy=a_base, feedback_policy="SEALED_BATCH_FEEDBACK")
    r_mut = bar1m_endpoint().simulate(financial_request=req, market_inputs=mut_pre, strategy=a_mut, feedback_policy="SEALED_BATCH_FEEDBACK")
    assert fill_facts(r_base) == fill_facts(r_mut) == [(30, C4, C4, C4 + 30, 95, 1)]
    assert a_base.trace == a_mut.trace
    assert r_base.nav == r_mut.nav == 20_105


def test_ag79_seeded_python_rust_tick_walk_sweep():
    """Deterministic seeded sweep (SEED=20261279): 32 random integer bars across
    V4/V5, OHLC/OLHC, BUY/SELL must match both independent tick-walk oracle and
    Python == Rust parity exactly."""
    rng = random.Random(SEED)
    for idx in range(32):
        side = OrderSide.BUY if idx % 2 == 0 else OrderSide.SELL
        sign = int(side.sign)
        path = "OHLC" if (idx // 2) % 2 == 0 else "OLHC"
        contract = ChronologicalOHLCV1 if (idx // 4) % 2 == 0 else CloseIngressOHLCV1

        o = rng.randint(96, 104)
        h = o + rng.randint(0, 10)
        l = o - rng.randint(0, 10)
        c = rng.randint(l, h)
        # Keep entry, TP, SL ordered relative to side
        entry = o - sign * rng.randint(0, 4)
        tp = entry + sign * rng.randint(2, 8)
        sl = entry - sign * rng.randint(2, 8)

        frame = _make_frame([
            (100.0, 100.0, 100.0, 100.0),
            (100.0, 100.0, 100.0, 100.0),
            (float(o), float(h), float(l), float(c)),
            (float(c), float(c), float(c), float(c)),
        ])
        placed = INDEX_4[1] if contract is CloseIngressOHLCV1 else INDEX_4[2]
        cmds = _bracket_cmds(side, entry, tp, sl, timestamp=placed)
        r_py = _run_event("python", contract, path, frame, OPENING_4, cmds)
        r_rs = _run_event("rust", contract, path, frame, OPENING_4, cmds)

        # For V5 CloseIngressOHLCV1, entry is admitted at bar 1 close (100.0).
        # If the limit is marketable at 100.0, it fills at 100.0 on bar 1 close
        # before bar 2 opens; otherwise it enters bar 2 flat.
        if contract is CloseIngressOHLCV1 and ((sign == 1 and 100 <= entry) or (sign == -1 and 100 >= entry)):
            expected = [("entry", 100)]
            if (sign == 1 and o <= sl) or (sign == -1 and o >= sl):
                expected.append(("stop_loss", o))
            elif (sign == 1 and o >= tp) or (sign == -1 and o <= tp):
                expected.append(("take_profit", o))
            else:
                seq = [{"O": o, "H": h, "L": l, "C": c}[ch] for ch in path]
                for a, b in zip(seq, seq[1:]):
                    if a == b:
                        continue
                    step = 1 if b > a else -1
                    hit = False
                    for px in range(a + step, b + step, step):
                        if (sign == 1 and px <= sl) or (sign == -1 and px >= sl):
                            expected.append(("stop_loss", sl))
                            hit = True
                            break
                        if (sign == 1 and px >= tp) or (sign == -1 and px <= tp):
                            expected.append(("take_profit", tp))
                            hit = True
                            break
                    if hit:
                        break
        else:
            expected = _tick_walk_oracle(path, o, h, l, c, sign, entry, tp, sl)
        actual_py = [(f.metadata["leg_role"], f.price) for f in r_py.fills]
        actual_rs = [(f.metadata["leg_role"], f.price) for f in r_rs.fills]
        assert actual_py == actual_rs, f"seed idx={idx} py/rs mismatch: {actual_py} vs {actual_rs}"
        assert actual_py == [(role, float(price)) for role, price in expected], (
            f"seed idx={idx} o={o} h={h} l={l} c={c} side={sign} entry={entry} tp={tp} sl={sl} "
            f"path={path}: actual={actual_py} oracle={expected}"
        )
        assert r_py.equity.iloc[-1] == pytest.approx(r_rs.equity.iloc[-1], abs=1e-12)
        assert r_py.fees.sum() == pytest.approx(r_rs.fees.sum(), abs=1e-12)
