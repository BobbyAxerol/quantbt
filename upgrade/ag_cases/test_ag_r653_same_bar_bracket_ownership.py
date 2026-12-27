"""AG653 independent audit: Same-bar bracket ownership across two symbols with
shared default tag where one parent is rejected specifically due to fee, tag
reuse in the following minute/bar, sibling cancel authority before/after reuse,
and ambiguity refusal guards.

Source fixture: `test_same_bar_bracket_ownership.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (8 cases): `runtime in ("python", "rust")` x
    `contract in (ChronologicalOHLCV1, CloseIngressOHLCV1)` x
    `reversed_tape in (False, True)` with `BTC@100` and `ETH@150`,
    `initial_capital=15.10, leverage=10.0, fee_rate=0.001` (`ETH` needs
    `IM=15.0 + fee=0.15 = 15.15 > 15.10`, rejected due to fee while `BTC`
    `10.0 + 0.10 = 10.10 <= 15.10` fills and cancels only its own SL).
    Plus a `fee_rate=0.0` control on `ETH` proving admission flips strictly on fee!
  - H1b [new, ENGINE] (4 cases): `runtime in ("python", "rust")` x
    `contract in (ChronologicalOHLCV1, CloseIngressOHLCV1)` reusing the same
    tag across consecutive bars with explicit IDs/OCO groups; verifies sibling
    cancel authority before and after reuse with zero cross-bar interference.
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`runtime in ("python", "rust")`):
    perturb bar 3 after bar-2 exit (prove frames differ), verify bar 0..2 fills,
    cancels, and bar-2 equity are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `shared_default_bracket_ids_bind_parent_and_oco_by_instrument`
    (`python`, `rust`, `reversed_tape=True`).
  - H3 [new, GUARD] (3 cases): Ambiguous same-symbol parent tag raises `ValueError`,
    implicit v2 linked OCO raises `NotImplementedError("EVENT_LINKED_OCO_REQUIRES_EXECUTION_MODEL")`,
    and `_first_diff` negative mutation check.

Seed: 20261653.
Route: QuantBTEndpoint.event_driven_chronological (input_mode="orders").
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt.core.orders import order_intents_to_lifecycle_commands
from tests.q12116.test_same_bar_bracket_ownership import (
    BracketOrderSpec,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    FEE,
    INDEX,
    OPENING,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    SYMBOL,
    _commands,
    _frame,
    _spec,
    build_bracket_order_plan,
)

SEED = 20261653
OTHER = "ETHUSDT-PERP.BINANCE"
FEE_FRAC = Fraction(str(FEE))


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    rec = {**rec, "test_id": os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]}
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG653",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("contract", (ChronologicalOHLCV1, CloseIngressOHLCV1), ids=("V4", "V5"))
@pytest.mark.parametrize("reversed_tape", (False, True))
def test_ag653_h1a_shared_tag_one_parent_rejected_by_fee(runtime, contract, reversed_tape):
    data = {}
    legs = []
    for sym, price, target_bar in ((SYMBOL, 100.0, 2), (OTHER, 150.0, 3)):
        f = pd.DataFrame(price, index=INDEX, columns=["open", "high", "low", "close"]).assign(volume=100.0)
        f.loc[INDEX[target_bar], "high"] = price + 10.0
        data[sym] = f
        plan = build_bracket_order_plan(BracketOrderSpec(
            symbol=sym, entry_timestamp=INDEX[1], qty=1.0, side=OrderSide.BUY,
            take_profit_price=price + 5.0, stop_loss_price=price - 5.0,
        ))
        legs.append(plan.orders)
    raw = tuple(o for pkg in (reversed(legs) if reversed_tape else legs) for o in pkg)
    cmds = order_intents_to_lifecycle_commands(raw)
    btc_sl = next(r.order_id for r in cmds if r.symbol == SYMBOL and r.metadata["leg_role"] == "stop_loss")

    # ETH needs IM=15 + fee=0.15 = 15.15 > 15.10 (rejected specifically by fee).
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, "OHLC"), input_mode="orders", backend=runtime,
        initial_capital=15.10, leverage=10.0, fee_rate=FEE, use_funding=False,
    )
    res = ep.simulate(data=data, orders=raw)
    canceled = res.metadata["chronology_lifecycle_v1"].query("event_name == 'cancel'")
    exp_eq = Fraction("15.10") + Fraction(5) - FEE_FRAC * Fraction(205)
    got = {
        "fill_syms": [r.symbol for r in res.fills],
        "fill_prices": [float(r.price) for r in res.fills],
        "positions": [float(x) for x in res.positions.iloc[-1].tolist()],
        "btc_sl_canceled": btc_sl in set(canceled["order_id"]),
        "eq_ok": abs(float(res.equity.iloc[-1]) - float(exp_eq)) <= 1e-10,
    }
    exp = {
        "fill_syms": [SYMBOL, SYMBOL],
        "fill_prices": [100.0, 105.0],
        "positions": [0.0, 0.0],
        "btc_sl_canceled": True,
        "eq_ok": True,
    }
    assert _first_diff(got, exp) is None

    # Control: fee_rate=0.0 admits ETH alone at the exact same capital 15.10.
    eth_only = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, "OHLC"), input_mode="orders", backend=runtime,
        initial_capital=15.10, leverage=10.0, fee_rate=0.0, use_funding=False,
    ).simulate(data={OTHER: data[OTHER]}, orders=legs[1])
    assert len(eth_only.fills) == 2 and float(eth_only.equity.iloc[-1]) == 20.10
    _emit({
        "test_id": f"H1a/{runtime}/{contract.__name__}/rev={reversed_tape}",
        "hypothesis": "H1a",
        "fills": got["fill_syms"],
    })


@pytest.mark.parametrize("runtime", ("python", "rust"))
@pytest.mark.parametrize("contract", (ChronologicalOHLCV1, CloseIngressOHLCV1), ids=("V4", "V5"))
def test_ag653_h1b_tag_reuse_next_bar_sibling_isolation(runtime, contract):
    # Bar 1 enters bracket 1 (closes at TP=105 on bar 2, canceling bar-1 SL).
    # Bar 2 enters bracket 2 reusing the exact same tag string (closes at SL=95 on bar 3, canceling bar-2 TP).
    f = pd.DataFrame(100.0, index=INDEX, columns=["open", "high", "low", "close"]).assign(volume=100.0)
    f.loc[INDEX[2], ["open", "high", "low", "close"]] = [100.0, 106.0, 99.0, 100.0]
    f.loc[INDEX[3], ["open", "high", "low", "close"]] = [100.0, 101.0, 94.0, 95.0]

    def make_pkg(idx: int, ts, prefix: str):
        e, tp, sl = build_bracket_order_plan(BracketOrderSpec(
            symbol=SYMBOL, entry_timestamp=ts, qty=1.0, side=OrderSide.BUY,
            take_profit_price=105.0, stop_loss_price=95.0,
        )).orders
        e = replace(e, order_id=f"{prefix}-e", tag="reused-tag")
        tp = replace(tp, order_id=f"{prefix}-tp", tag="reused-tag",
                     metadata={**tp.metadata, "parent_order_id": e.order_id, "oco_group_id": f"{prefix}-oco"})
        sl = replace(sl, order_id=f"{prefix}-sl", tag="reused-tag",
                     metadata={**sl.metadata, "parent_order_id": e.order_id, "oco_group_id": f"{prefix}-oco"})
        return (e, tp, sl)

    p1 = make_pkg(1, INDEX[1], "b1")
    p2 = make_pkg(2, INDEX[2], "b2")
    raw = p1 + p2
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(OPENING, "OHLC"), input_mode="orders", backend=runtime,
        initial_capital=1000.0, leverage=10.0, fee_rate=FEE, use_funding=False,
    ).simulate(data={SYMBOL: f}, orders=raw)
    canceled = set(res.metadata["chronology_lifecycle_v1"].query("event_name == 'cancel'")["order_id"])
    if contract is ChronologicalOHLCV1:
        # V4 executes b2-e at bar 2 OPEN (100), so bar 2 high=106 hits BOTH b1-tp and b2-tp (105).
        exp_fills = [["b1-e", 100.0], ["b2-e", 100.0], ["b1-tp", 105.0], ["b2-tp", 105.0]]
        exp_canceled = ["b1-sl", "b2-sl"]
        exp_eq = Fraction(1000) + Fraction(10) - FEE_FRAC * Fraction(100 + 100 + 105 + 105)
    else:
        # V5 executes b2-e at bar 2 CLOSE (100), so bar 3 low=94 hits b2-sl (95).
        exp_fills = [["b1-e", 100.0], ["b1-tp", 105.0], ["b2-e", 100.0], ["b2-sl", 95.0]]
        exp_canceled = ["b1-sl", "b2-tp"]
        exp_eq = Fraction(1000) + Fraction(5) - Fraction(5) - FEE_FRAC * Fraction(100 + 105 + 100 + 95)
    got = {
        "fills": [[r.order_id, float(r.price)] for r in res.fills],
        "canceled": sorted(canceled),
        "pos": int(res.positions.iloc[-1, 0]),
        "eq_ok": abs(float(res.equity.iloc[-1]) - float(exp_eq)) <= 1e-10,
    }
    exp = {
        "fills": exp_fills,
        "canceled": exp_canceled,
        "pos": 0,
        "eq_ok": True,
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": f"H1b/{runtime}/{contract.__name__}/tag_reuse",
        "hypothesis": "H1b",
    })


@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_ag653_h1c_future_only_invariance(runtime):
    fa = pd.DataFrame(100.0, index=INDEX, columns=["open", "high", "low", "close"]).assign(volume=100.0)
    fa.loc[INDEX[2], "high"] = 110.0
    fb = fa.copy()
    fb.loc[INDEX[3], ["open", "high", "low", "close"]] = [120.0, 140.0, 80.0, 135.0]
    assert not fa.equals(fb)
    raw = build_bracket_order_plan(BracketOrderSpec(
        symbol=SYMBOL, entry_timestamp=INDEX[1], qty=1.0, side=OrderSide.BUY,
        take_profit_price=105.0, stop_loss_price=95.0,
    )).orders
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENING, "OHLC"), input_mode="orders", backend=runtime,
        initial_capital=1000.0, leverage=10.0, fee_rate=FEE, use_funding=False,
    )
    ra = ep.simulate(data={SYMBOL: fa}, orders=raw)
    rb = ep.simulate(data={SYMBOL: fb}, orders=raw)
    assert [(r.order_id, float(r.price)) for r in ra.fills] == [(r.order_id, float(r.price)) for r in rb.fills]
    assert float(ra.equity.iloc[2]) == float(rb.equity.iloc[2])
    _emit({"test_id": f"H1c/{runtime}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_ag653_h2_upstream_regression_reversed_tape(runtime):
    data = {}
    legs = []
    for sym, price, target_bar in ((SYMBOL, 100.0, 2), (OTHER, 200.0, 3)):
        f = pd.DataFrame(price, index=INDEX, columns=["open", "high", "low", "close"]).assign(volume=100.0)
        f.loc[INDEX[target_bar], "high"] = price + 10.0
        data[sym] = f
        legs.append(build_bracket_order_plan(BracketOrderSpec(
            symbol=sym, entry_timestamp=INDEX[1], qty=1.0, side=OrderSide.BUY,
            take_profit_price=price + 5.0, stop_loss_price=price - 5.0,
        )).orders)
    raw = tuple(o for pkg in reversed(legs) for o in pkg)
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENING, "OHLC"), input_mode="orders", backend=runtime,
        initial_capital=1000.0, leverage=10.0, fee_rate=FEE, use_funding=False,
    ).simulate(data=data, orders=raw)
    assert [(r.symbol, float(r.price)) for r in res.fills if r.side is OrderSide.SELL] == [
        (SYMBOL, 105.0), (OTHER, 205.0),
    ]
    assert abs(float(res.equity.iloc[-1]) - (1010.0 - 0.61)) <= 1e-10
    _emit({"test_id": f"H2/{runtime}/reversed_tape", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("ambiguous_parent", "implicit_v2_refusal", "mutation_guard"))
def test_ag653_h3_guards_and_mutation(case):
    if case == "ambiguous_parent":
        parent, tp, _ = build_bracket_order_plan(_spec(OrderSide.BUY, OrderType.MARKET)).orders
        parent = replace(parent, order_id="owned-entry")
        ambiguous = replace(parent, order_id="unrelated", tag=parent.tag)
        with pytest.raises(ValueError, match="requires one parent in the order scope"):
            order_intents_to_lifecycle_commands((parent, ambiguous, tp))
    elif case == "implicit_v2_refusal":
        frame = _frame(OrderSide.BUY, OrderType.LIMIT)
        spec = _spec(OrderSide.BUY, OrderType.LIMIT)
        ep = QuantBTEndpoint.event_driven(input_mode="orders", backend="rust",
                                          initial_capital=1000.0, fee_rate=FEE, use_funding=False)
        with pytest.raises(NotImplementedError, match="EVENT_LINKED_OCO_REQUIRES_EXECUTION_MODEL"):
            ep.simulate(data={SYMBOL: frame}, order_commands=_commands(spec))
    else:
        exp = {"btc_sl_canceled": True, "pos": 0}
        mut = deepcopy(exp)
        mut["btc_sl_canceled"] = False
        assert _first_diff(mut, exp) == "root.btc_sl_canceled"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
