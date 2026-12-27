"""AG555. hedge pool maker queue shift edit."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event

from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_pool_maker_transition import balances, reconcile, run_hedge, transition
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261555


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
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG555",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "cents",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("maker", [25, 75])
@pytest.mark.parametrize("printed", [1, 2, 3])
@pytest.mark.parametrize("edit", [None, "shrink", "increase"])
def test_ag555_h1a_taker_to_maker_queue_shift_and_edit(
    request, maker: int, printed: int, edit: str | None
):
    held = 3 if edit == "shrink" else 2
    # Independent oracle:
    # - edit == "increase" @ effect=24: crosses 62 bid -> taker 2 lots @ 62 (role=1), cancels mandate 302!
    # - edit == "shrink" (held 3 -> 2): 1 lot already filled -> 1 residual maker lot at 61 ahead after 1 external lot
    # - edit is None (held=2): 1 residual maker lot at 61
    if edit == "increase":
        expected = [(481, 24, 2, 62, 1)]
    else:
        passive = min(1, max(0, printed - 1))
        expected = [(302, 24, 4 - held, 62, 1)]
        if passive:
            expected.insert(0, (481, 24, passive, 61, 0))
    full = transition(horizon=40, maker=maker, held=held, edit=edit, effect=24, at=24, printed=printed, depth=2)
    out = run_hedge(full)
    rows = reports(out)
    actual_fills = [
        [
            int(r["order_id"]),
            int(r["economic_at"]),
            int(r["fill_delta_lots"]),
            int(r["fill_price_ticks"]),
            int(r["liquidity_role"]),
        ]
        for r in rows
        if r["order_id"] >= 300 and r["fill_delta_lots"]
    ]
    exp_fills = [[481, 22, 1, 61, 1], *[list(x) for x in expected]]
    actual_fees = [int(x) for x in list(out.native.order_execution.report_fee_counts)[4:]]
    acct_fees = [int(r["count"]) for r in _rows(out, "account.fees")[4:]]
    assert actual_fees == acct_fees
    exp_fees = [100 if role else maker for _, _, _, _, role in exp_fills]
    bal_got = {str(k): list(v) for k, v in balances(out).items()}
    realized = sum(n * (px - 100) * 100 for _, _, n, px, _ in exp_fills)
    bal_exp = {
        "0": [24600 - 17000, 0],
        "7": [17000 + realized - sum(exp_fees), 0],
    }
    got = {"fills": actual_fills, "fees": actual_fees, "balances": bal_got}
    exp = {"fills": exp_fills, "fees": exp_fees, "balances": bal_exp}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    check_restore(out, full, transition(horizon=23, maker=maker, held=held, edit=edit, effect=24, at=24, printed=printed, depth=2))
    mut = deepcopy(got)
    mut["fees"][0] += 1
    assert _first_diff(mut, exp) == "root.fees[0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"maker": maker, "printed": printed, "edit": edit},
        "clock": {"taker_at": 22, "effect": 24, "print_at": 24},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(x[2] for x in actual_fills),
        "branch_evidence": {"reconciled": True, "mut_check": "root.fees[0]"},
    })


@pytest.mark.parametrize("maker", [25, 75])
@pytest.mark.parametrize("printed", [1, 2])
def test_ag555_h1b_future_depth_divergence_invariance(request, maker: int, printed: int):
    def build(px: int):
        req = transition(maker=maker, held=2, at=24, printed=printed, depth=2, horizon=40)
        b = req.financial.order_bundle
        ev = (*b.liquidity_bundle.events, book_event(9, 32, levels=((1, px, 5),), previous=8))
        return replace(req, financial=replace(req.financial, order_bundle=replace(b, liquidity_bundle=replace(b.liquidity_bundle, events=ev))))

    r_lo, r_hi = build(63), build(65)
    assert r_lo.financial.order_bundle.liquidity_bundle.events[-1].levels != r_hi.financial.order_bundle.liquidity_bundle.events[-1].levels
    o_lo, o_hi = run_hedge(r_lo), run_hedge(r_hi)
    b_lo = {str(k): list(v) for k, v in balances(o_lo).items()}
    b_hi = {str(k): list(v) for k, v in balances(o_hi).items()}
    assert _first_diff(b_lo, b_hi) is None
    mut = deepcopy(b_lo)
    mut["7"][0] += 1
    assert _first_diff(mut, b_hi) == "root.7[0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"maker": maker, "printed": printed},
        "clock": {"future_snap_at": 32},
        "got": b_lo,
        "exp": b_hi,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.7[0]"},
    })


@pytest.mark.parametrize("delta", [-1, 0])
def test_ag555_h2_regression_last_cent_while_maker_waits(request, delta: int):
    maker = 25
    wallet = 4000 + 3900 + maker + 7700 + delta
    expected = [(481, 25, 1, 61, 0)]
    if delta >= 0:
        expected.insert(0, (302, 24, 2, 62, 1))
    rows = reconcile(24, expected, at=25, maker=maker, wallet=wallet)
    actual_fills = [
        [int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"]), int(r["liquidity_role"])]
        for r in rows
        if r["order_id"] >= 300 and r["fill_delta_lots"]
    ]
    if delta < 0:
        assert any(r["order_id"] == 302 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY" for r in rows)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"delta": delta},
        "clock": {"regression": "test_last_cent_while_maker_waits"},
        "got": {"delta": delta, "fill_count": len(actual_fills)},
        "exp": {"delta": delta, "fill_count": 1 + len(expected)},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(x[2] for x in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("effect,edit,exp_reason", [(23, "shrink", "ORDER_ACTION_ALREADY_PENDING"), (24, "increase", "MAINTENANCE_MANDATE_CHANGED")])
def test_ag555_h3_revision_boundary_reasons_guard(request, effect: int, edit: str, exp_reason: str):
    held = 3 if edit == "shrink" else 2
    expected = [(481, 24, 2, 62, 1)] if (effect == 24 and edit == "increase") else [(481, 24, 1, 61, 0), (302, 24, 4 - held, 62, 1)]
    rows = reconcile(23, expected, edit=edit, effect=effect, held=held)
    reasons = sorted({r["reason"] for r in rows if r["reason"] == exp_reason})
    assert reasons == [exp_reason]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"effect": effect, "edit": edit},
        "clock": {"guard": exp_reason},
        "got": {"found": bool(reasons), "reasons": reasons},
        "exp": {"found": True, "reasons": [exp_reason]},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": exp_reason},
    })
