"""AG542. Reassess a second mandate across FX and depth boundaries."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_pool_fx_reassessment import pool, setup

SEED = 20261542

FRONTIER_POINTS = (
    # (d1, d2, fx)
    (4, 3, "2.96"), (4, 3, "2.97"), (4, 3, "3.01"), (4, 3, "3.02"),
    (3, 4, "2.83"), (3, 4, "2.84"), (3, 4, "2.87"), (3, 4, "2.88"),
    (2, 5, "2.69"), (2, 5, "2.70"), (2, 5, "2.74"), (2, 5, "2.75"),
)


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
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
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows_out = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows_out.append({
            "round": "AG542",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": rec["currency_unit"],
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows_out, indent=2) + "\n", encoding="utf-8")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


def _build_split(d1: int, d2: int, fx: str, *, delay: int = -10):
    req, inputs = setup(219, fx, "0.01", delay=delay)
    active = inputs.active_maintenance
    first, second = active.executable_quotes
    first = replace(first, event=replace(first.event, lots=d1))
    second = replace(second, event=replace(second.event, lots=d2))
    det, arr1, arr2 = active.additional_checks
    det = replace(det, payload=(*det.payload[:5], d2, *det.payload[6:]))
    arr2 = replace(arr2, payload=(*arr2.payload[:5], d2, *arr2.payload[6:]))
    return req, replace(
        inputs,
        active_maintenance=replace(
            active,
            executable_quotes=(first, second),
            additional_checks=(det, arr1, arr2),
        ),
    )


def _oracle(d1: int, d2: int, fx_str: str):
    fx = Fraction(Decimal(fx_str))
    cash, lots = 208, 10
    sells = []
    fee_flipped = False
    for idx, (oid, avail) in enumerate(((pool.ARRIVAL_ORDER, d1), (302, d2))):
        nav = 2 * (cash + 10 - 10 * lots) - 77 * fx
        mm = Fraction(180 * lots + 1100 * fx, 100)
        if idx == 1:
            nav_nofee = 2 * ((cash + 2) + 10 - 10 * lots) - 77 * fx
            fee_flipped = (nav < mm) and (nav_nofee >= mm)
        if nav < mm:
            sells.append({"order_id": int(oid), "lots": int(avail), "price_ticks": 95})
            cash -= avail * 5 + 2
            lots -= avail
    final_nav = 2 * (cash + 10 - 10 * lots) - 77 * fx
    final_mm = Fraction(180 * lots + 1100 * fx, 100)
    return {
        "raw_exit_count": len(sells),
        "raw_exit_lots": sum(r["lots"] for r in sells),
        "sells": sells,
        "cash_0_1": int(cash),
        "cash_0_2": 23,
        "cash_1_1": 10,
        "funding_amount": -9,
        "nav_1e6": int(round(float(final_nav) * 1e6)),
        "mm_1e6": int(round(float(final_mm) * 1e6)),
    }, fee_flipped


def _measure(cold):
    sells = [
        {"order_id": int(r["order_id"]), "lots": int(r["fill_delta_lots"]), "price_ticks": int(r["fill_price_ticks"])}
        for r in pool.fills(cold)
        if r["order_id"] in (302, pool.ARRIVAL_ORDER)
    ]
    bals = {
        (int(r["account"]), int(r["currency"])): int(r["available"])
        for r in pool._rows(cold, "account.terminal_balances")
    }
    (risk,) = cold.native.risk_summary()["actual"]["margin_pools"]
    return {
        "raw_exit_count": len(sells),
        "raw_exit_lots": sum(r["lots"] for r in sells),
        "sells": sells,
        "cash_0_1": bals[(0, 1)],
        "cash_0_2": bals[(0, 2)],
        "cash_1_1": bals[(1, 1)],
        "funding_amount": int(pool._rows(cold, "carry.funding_payments")[0]["amount"]),
        "nav_1e6": int(round(float(risk["nav"]) * 1e6)),
        "mm_1e6": int(round(float(risk["maintenance_margin"]) * 1e6)),
    }


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("d1,d2,fx", FRONTIER_POINTS)
def test_ag542_h1a_depth_shift_fx_fee_frontier(
    request, feedback: str, d1: int, d2: int, fx: str
):
    assert d1 + d2 == 7
    req, inputs = _build_split(d1, d2, fx)
    prepared = pool.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    cold = pool.cold_result(prepared, pool.CrossActor, pool.C4 + 20, pool.CROSS_END)
    got = _measure(cold)
    exp, fee_flipped = _oracle(d1, d2, fx)
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    mut = deepcopy(got)
    mut["cash_0_1"] += 1
    assert _first_diff(mut, exp) == "root.cash_0_1"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"feedback": feedback, "d1": d1, "d2": d2, "fx": fx},
        "clock": {"prefix": pool.C4 + 20, "end": pool.CROSS_END},
        "currency_unit": "pooled_fx_scaled_1e6",
        "got": got,
        "exp": exp,
        "fills": got["sells"],
        "exits": [dict(r) for r in got["sells"]],
        "raw_row_count": got["raw_exit_count"],
        "raw_total_lots": got["raw_exit_lots"],
        "branch_evidence": {
            "fx_crit_fee2": str(Fraction(2140 + 118 * d1, 880)),
            "fx_crit_fee0": str(Fraction(2180 + 118 * d1, 880)),
            "fee_flipped_second_reduction": fee_flipped,
            "mut_check": "root.cash_0_1",
        },
    })


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("d1,d2", [(4, 3), (2, 5)])
def test_ag542_h1b_fx_divergence_and_fee_flip_proof(request, feedback: str, d1: int, d2: int):
    fx_low = "2.70" if d1 == 2 else "2.96"
    fx_high = "2.71" if d1 == 2 else "2.97"
    req_lo, in_lo = _build_split(d1, d2, fx_low)
    req_hi, in_hi = _build_split(d1, d2, fx_high)
    assert in_lo.cross_market.mark_points.source.rows_bytes != in_hi.cross_market.mark_points.source.rows_bytes

    cold_lo = pool.cold_result(pool.prepare_bar1m_close(req_lo, in_lo, feedback_policy=feedback), pool.CrossActor, pool.C4 + 20, pool.CROSS_END)
    cold_hi = pool.cold_result(pool.prepare_bar1m_close(req_hi, in_hi, feedback_policy=feedback), pool.CrossActor, pool.C4 + 20, pool.CROSS_END)
    got_lo, exp_lo = _measure(cold_lo), _oracle(d1, d2, fx_low)[0]
    got_hi, exp_hi = _measure(cold_hi), _oracle(d1, d2, fx_high)[0]
    assert _first_diff(got_lo, exp_lo) is None
    assert _first_diff(got_hi, exp_hi) is None
    assert got_lo["raw_exit_count"] == 1
    assert got_hi["raw_exit_count"] == 2

    mut = deepcopy(got_hi)
    mut["sells"][1]["lots"] += 1
    assert _first_diff(mut, exp_hi) == "root.sells[1].lots"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"feedback": feedback, "d1": d1, "d2": d2, "fx_pair": [fx_low, fx_high]},
        "clock": {"prefix": pool.C4 + 20, "end": pool.CROSS_END},
        "currency_unit": "pooled_fx_scaled_1e6",
        "got": got_hi,
        "exp": exp_hi,
        "fills": got_hi["sells"],
        "exits": [dict(r) for r in got_hi["sells"]],
        "raw_row_count": got_hi["raw_exit_count"],
        "raw_total_lots": got_hi["raw_exit_lots"],
        "branch_evidence": {"fx_low_exits": 1, "fx_high_exits": 2, "mut_check": "root.sells[1].lots"},
    })


@pytest.mark.parametrize("depth", [1, 4])
def test_ag542_h2_regression_repeated_mandate(request, depth: int):
    req, inputs = setup(219, "2.75", "0.01")
    active = inputs.active_maintenance
    first, second = active.executable_quotes
    inputs = replace(inputs, active_maintenance=replace(
        active, executable_quotes=(replace(first, event=replace(first.event, lots=depth)), second)
    ))
    cold = pool.cold_result(pool.prepare_bar1m_close(req, inputs, feedback_policy=pool.FEEDBACK_POLICIES[0]),
                            pool.CrossActor, pool.C4 + 20, pool.CROSS_END)
    got = _measure(cold)
    exp, _ = _oracle(depth, 3, "2.75")
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"depth": depth, "fx": "2.75"},
        "clock": {"prefix": pool.C4 + 20},
        "currency_unit": "pooled_fx_scaled_1e6",
        "got": got,
        "exp": exp,
        "fills": got["sells"],
        "exits": [dict(r) for r in got["sells"]],
        "raw_row_count": got["raw_exit_count"],
        "raw_total_lots": got["raw_exit_lots"],
        "branch_evidence": {"regression": "test_repeated_reduction_uses_remaining_lots_per_wallet"},
    })


@pytest.mark.parametrize("delay", [1, 4])
def test_ag542_h3_future_fx_causal_order_guard(request, delay: int):
    req, inputs = _build_split(4, 3, "3.00", delay=delay)
    with pytest.raises(ValueError, match="BAR1M_RISK_CAUSAL_ORDER") as exc:
        pool.prepare_bar1m_close(req, inputs, feedback_policy=pool.FEEDBACK_POLICIES[0])
    v_req, v_in = _build_split(4, 3, "3.00", delay=-10)
    v_cold = pool.cold_result(pool.prepare_bar1m_close(v_req, v_in, feedback_policy=pool.FEEDBACK_POLICIES[0]),
                              pool.CrossActor, pool.C4 + 20, pool.CROSS_END)
    v_lots = _measure(v_cold)["raw_exit_lots"]
    assert v_lots == 7
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"delay": delay},
        "clock": {"guard": "BAR1M_RISK_CAUSAL_ORDER"},
        "currency_unit": "n/a",
        "got": {"error": f"{type(exc.value).__name__}:{exc.value}", "nearest_valid_lots": v_lots},
        "exp": {"rejected": True, "nearest_valid_lots": 7},
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": "BAR1M_RISK_CAUSAL_ORDER"},
    })
