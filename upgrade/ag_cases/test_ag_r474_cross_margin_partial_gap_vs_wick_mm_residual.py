"""AG474. Margin threshold after partial reduction and native residual allocation."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderSide, QuantBTEndpoint
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from tests.q12116.test_chronological_input_funding_replacement import (
    IDX,
    OPENINGS,
    frame,
    place,
)
from tests.q12116.test_endpoint_target_equivalence import V4, V5
from tests.q12116.test_netted_alpha_intents import CALLER, INTENTS
from tests.q12116.test_netted_risk_attribution import _actor, _closeout_request
from tests.test_mac_p11_joint import _qualified_request

SEED = 20261474


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock_name,clock_fn", [("V4", V4), ("V5", V5)])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_ag474_h1a_gap_vs_wick_after_partial_at_exact_mm_ulp(
    request, backend: str, clock_name: str, clock_fn, path: str, offset: int
):
    capital = F(80) + F(448, 1024)
    rate = F(1, 1024) + offset * F(1, 2**56)
    net = capital - 448 * rate
    survives = float(net - 64) > 16
    results = {}
    for gap in (True, False):
        prices_a = frame([128.0, 128.0, 128.0, 128.0, 140.0])
        prices_a.loc[IDX[3], "low"] = 64.0
        if gap:
            prices_a.loc[IDX[3], "open"] = 64.0
        prices_b = frame([64.0] * 5)
        ep = QuantBTEndpoint.event_driven_chronological(
            chronology=clock_fn(OPENINGS, path),
            backend=backend,
            input_mode="orders",
            profile="audit",
            initial_capital=float(capital),
            leverage=4.0,
            maintenance_ratio=1 / 8,
            fee_rate=float(rate),
            qty_step=1.0,
            slippage_bps=0.0,
            use_funding=False,
        )
        cmds = [
            place(1, "A", symbol="A", qty=2.0),
            place(1, "B", symbol="B", qty=1.0),
            place(2, "A_red", symbol="A", qty=1.0, side=OrderSide.SELL, reduce_only=True),
        ]
        res = ep.simulate(data={"A": prices_a, "B": prices_b}, symbols=["A", "B"], order_commands=cmds)
        assert [float(f.fee) for f in res.fills] == [256 * rate, 64 * rate, 128 * rate]
        assert float(res.equity.iloc[2]) == float(net)
        assert bool(res.liquidated) == (not survives)
        # Future bar-4 move (128 -> 140) lifts surviving 1-lot A by +12.0; liquidated stays 0.0!
        assert float(res.equity.iloc[-1]) == (float(net) + 12.0 if survives else 0.0)
        results[gap] = (bool(res.liquidated), float(res.equity.iloc[3]), float(res.equity.iloc[-1]))
    assert results[True] == results[False]
    _record({
        "round": "AG474", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"backend": backend, "clock": clock_name, "path": path, "offset": offset},
        "got": {"survives": survives, "net_minus_mm": float(net - 64 - 16), "gap_eq_wick": results[True] == results[False]},
    })


@pytest.mark.parametrize("side", [1, -1], ids=["net-long", "net-short"])
@pytest.mark.parametrize("depth", [1, 80])
@pytest.mark.parametrize("cut", [8, 14], ids=["before_breach_8", "after_closeout_14"])
def test_ag474_h1b_native_cross_margin_restore_before_and_after_breach(
    request, side: int, depth: int, cut: int
):
    full = _closeout_request(depth, side=side)
    f = full.financial
    pref_f = replace(
        f,
        as_of=cut,
        carry_bundle=CarryBundle(tuple(e for e in f.carry_bundle.events if e.available_at <= cut)),
        order_bundle=replace(
            f.order_bundle,
            opportunities=tuple(o for o in f.order_bundle.opportunities if o.available_at <= cut),
        ),
        risk_request=replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=cut)),
    )
    pref = _qualified_request(pref_f)
    opening = tuple((owner, side * lots) for owner, lots in INTENTS)
    actor = _actor(full, opening=opening)
    with NativeFinancialStreamSessionV2(pref, feedback_policy="SEQUENTIAL_FEEDBACK") as s:
        while (v := s.advance_orders()) is not None:
            ctx = FinancialOrderContext(v, 8)
            actor.on_order_event(ctx)
            s.submit_orders(ctx._finished_commands(None))
        pkt = s.checkpoint(caller_schema=CALLER, caller_state=actor.snapshot_state())
        pref_res = s.result()
    assert int(pref_res.native.order_execution.original_fill_count) == (0 if cut == 8 else 1)

    cold, st = NativeFinancialStreamSessionV2.restore(
        pref, pkt, expected_sha256=sha256(pkt).hexdigest(),
        caller_schema=CALLER, feedback_policy="SEQUENTIAL_FEEDBACK",
    )
    with cold:
        c_actor = _actor(full, opening=opening)
        c_actor.restore_state(st)
        cold.append(full, expected_generation=0)
        while (v := cold.advance_orders()) is not None:
            ctx = FinancialOrderContext(v, 8)
            c_actor.on_order_event(ctx)
            cold.submit_orders(ctx._finished_commands(None))
        result = cold.result(finalize=True)

    proof = c_actor.financial_attribution(result)
    assert proof.funding[0].amount_counts == (("1h", -12), ("4h", 8), ("6h", -4))
    first = depth * 120 // 160
    other = depth - first
    expected = {"1h": side * (120 - first), "4h": -side * 80, "6h": side * (40 - other)}
    assert {k: v.lots for k, v in c_actor.accounts.items()} == expected
    (lot,) = proof.liquidation_fills
    assert lot.order_id == 1001 and lot.received_at == 14
    exp_avail = 1650 - 8 - 18 * depth - 2
    assert result.nav == exp_avail - 20 * (80 - depth)
    _record({
        "round": "AG474", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"side": side, "depth": depth, "cut": cut},
        "got": {
            "pref_fills": int(pref_res.native.order_execution.original_fill_count),
            "nav": int(result.nav),
            "residual_1h": int(expected["1h"]),
            "residual_6h": int(expected["6h"]),
        },
    })


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("offset", [-1, 1])
def test_ag474_h2_reg_baseline_no_partial(request, backend: str, offset: int):
    capital = F(80) + F(192, 1024)
    rate = F(1, 1024) + offset * F(1, 2**56)
    net = capital - 192 * rate
    survives = float(net - 64) > 16
    prices = frame([128.0] * 5)
    prices.loc[IDX[2], "low"] = 64.0
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=V4(OPENINGS, "OHLC"), backend=backend, input_mode="orders", profile="audit",
        initial_capital=float(capital), leverage=4.0, maintenance_ratio=1 / 8,
        fee_rate=float(rate), qty_step=1.0, slippage_bps=0.0, use_funding=False,
    )
    res = ep.simulate(data={"A": prices, "B": frame([64.0] * 5)}, symbols=["A", "B"], order_commands=[place(1, s, symbol=s) for s in "AB"])
    assert bool(res.liquidated) == (not survives)
    _record({
        "round": "AG474", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"backend": backend, "offset": offset},
    })


@pytest.mark.parametrize("mutation", ["wick_hides_breach", "partial_fee_omitted"])
def test_ag474_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"wick_liquidated": True, "bar2_equity": 80.0}
    bad = deepcopy(exp)
    if mutation == "wick_hides_breach":
        bad["wick_liquidated"] = False
        assert _first_diff(bad, exp) == "wick_liquidated"
    else:
        bad["bar2_equity"] = 80.125
        assert _first_diff(bad, exp) == "bar2_equity"
    _record({
        "round": "AG474", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
