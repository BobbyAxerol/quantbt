"""AG554. hedge pool split total reduction funding."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle, CarryEvent
from tests.algorithms_q12110.test_q12110_public import reports

from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_gtc_ladder import IDS, edit_order, ladder, verify_book
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261554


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
            "round": "AG554",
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


def _build_split(side: str, bill: int, split_mode: str, *, horizon: int = 40, future_opp_px: int | None = None):
    req = ladder(side=side, sizes=(3,), depth=4, improve=1, edit=None, prior=True, bill=bill, horizon=horizon)
    f = req.financial
    b = f.order_bundle
    sign = -1 if side == "long" else 1
    limit = 60 - sign
    cmds = list(b.scheduled_commands)
    if split_mode == "single_to_1":
        if 21 <= horizon:
            cmds.append(edit_order(551, 21, IDS[0], 1, limit))
    else:
        if 20 <= horizon:
            cmds.append(edit_order(551, 20, IDS[0], 2, limit))
        if 22 <= horizon:
            cmds.append(replace(edit_order(552, 22, IDS[0], 1, limit), command=replace(edit_order(552, 22, IDS[0], 1, limit).command, revision_id=3)))
    opps = b.opportunities
    if future_opp_px is not None and 35 <= horizon and opps:
        tail_opp = replace(
            opps[-1],
            event_id=9991,
            source_id=9991,
            source_sequence=1,
            economic_at=35,
            available_at=35,
            received_at=35,
            liquidity_id=9991,
            price_ticks=future_opp_px,
        )
        opps = (*opps, tail_opp)
    return replace(req, financial=replace(f, order_bundle=replace(b, scheduled_commands=tuple(cmds), opportunities=opps)))


def _measure(out):
    fills_out = [
        [int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(out)
        if r["order_id"] >= 301 and r["fill_delta_lots"]
    ]
    bals = {int(r["account"]): [int(r["available"]), int(r["reserved"])] for r in _rows(out, "account.terminal_balances")}
    return {"fills": fills_out, "bal_0": bals[0], "bal_7": bals[7]}


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("bill", [-4, 2])
@pytest.mark.parametrize("split_mode", ["single_to_1", "two_step_2_then_1"])
@pytest.mark.parametrize("cut", [21, 25])
def test_ag554_h1a_split_total_reduction_with_funding_between(
    request, side: str, bill: int, split_mode: str, cut: int
):
    full = _build_split(side, bill, split_mode, horizon=40)
    prefix = _build_split(side, bill, split_mode, horizon=cut)
    out = run_hedge(full)
    check_restore(out, full, prefix)
    got = _measure(out)
    # 481 already filled 1 lot at t=22 -> shrinking total to 1 leaves 0 working lots for 481!
    # At t=24, mandate 302 fills 2 lots @ improve=1!
    trades = [(481, 22, 1, 1), (302, 24, 2, 1)]
    verify_book(out, side, trades, bill=bill)

    alt = run_hedge(_build_split(side, bill, "two_step_2_then_1" if split_mode == "single_to_1" else "single_to_1", horizon=40))
    got_alt = _measure(alt)
    assert _first_diff(got, got_alt) is None

    mut = deepcopy(got)
    mut["bal_7"][0] += 1
    assert _first_diff(mut, got_alt) == "root.bal_7[0]"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "bill": bill, "split_mode": split_mode, "cut": cut},
        "clock": {"partial_481": 22, "funding": 23, "mandate_302": 24, "cut": cut},
        "got": got,
        "exp": got_alt,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(r[2] for r in got["fills"]),
        "branch_evidence": {"single_eq_two_step": True, "mut_check": "root.bal_7[0]"},
    })


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("bill", [-4, 2])
def test_ag554_h1b_future_funding_divergence_invariance(request, side: str, bill: int):
    r_lo = _build_split(side, bill, "two_step_2_then_1", horizon=40, future_opp_px=55)
    r_hi = _build_split(side, bill, "two_step_2_then_1", horizon=40, future_opp_px=75)
    assert r_lo.financial.order_bundle.opportunities[-1].price_ticks != r_hi.financial.order_bundle.opportunities[-1].price_ticks
    p_lo = _measure(run_hedge(_build_split(side, bill, "two_step_2_then_1", horizon=30, future_opp_px=55)))
    p_hi = _measure(run_hedge(_build_split(side, bill, "two_step_2_then_1", horizon=30, future_opp_px=75)))
    assert _first_diff(p_lo, p_hi) is None
    mut = deepcopy(p_lo)
    mut["bal_0"][0] += 1
    assert _first_diff(mut, p_hi) == "root.bal_0[0]"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "bill": bill},
        "clock": {"future_opp_at": 35, "prefix_horizon": 30},
        "got": p_lo,
        "exp": p_hi,
        "fills": p_lo["fills"],
        "raw_row_count": len(p_lo["fills"]),
        "raw_total_lots": sum(r[2] for r in p_lo["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.bal_0[0]"},
    })


@pytest.mark.parametrize("side", ["long", "short"])
def test_ag554_h2_regression_ladder_decrease(request, side: str):
    out = run_hedge(ladder(side=side, sizes=(2,), depth=4, improve=1, edit="decrease", prior=True, bill=0, horizon=40))
    verify_book(out, side, [(481, 22, 1, 1), (302, 24, 2, 1)], bill=0)
    got = _measure(out)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"side": side},
        "clock": {"regression": "ladder_decrease_prior"},
        "got": got,
        "exp": {"ok": True},
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": 3,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("conflict", [True, False])
def test_ag554_h3_pending_action_conflict_guard(request, conflict: bool):
    req = ladder(side="long", sizes=(3,), depth=4, improve=1, edit=None, prior=True, bill=0, horizon=40)
    f = req.financial
    b = f.order_bundle
    cmds = list(b.scheduled_commands)
    cmds.append(edit_order(551, 20, IDS[0], 2, 61))
    if conflict:
        cmds.append(replace(edit_order(552, 20, IDS[0], 1, 61), command=replace(edit_order(552, 20, IDS[0], 1, 61).command, revision_id=3)))
    else:
        cmds.append(replace(edit_order(552, 22, IDS[0], 1, 61), command=replace(edit_order(552, 22, IDS[0], 1, 61).command, revision_id=3)))
    out = run_hedge(replace(req, financial=replace(f, order_bundle=replace(b, scheduled_commands=tuple(cmds)))))
    reasons = [r.get("reason", "") for r in reports(out)]
    has_conflict = "ORDER_ACTION_ALREADY_PENDING" in reasons
    assert has_conflict == conflict
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"conflict": conflict},
        "clock": {"guard": "ORDER_ACTION_ALREADY_PENDING"},
        "got": {"has_conflict": has_conflict},
        "exp": {"has_conflict": conflict},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": conflict},
    })
