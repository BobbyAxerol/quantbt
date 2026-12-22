"""AG582. reserve release priority."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request as make_request

from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_fee_inventory_rights import charged, sale, trade
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart
from tests.q12116.test_reserve_release_priority import ACTIONS, LEVELS, scenario, settled, wallet

SEED = 20261582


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
            "round": "AG582",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("other", [False, True])
@pytest.mark.parametrize("fee", [0, 1])
def test_ag582_h1a_reserve_release_spendable_before_receipt(
    request, action: str, other: bool, fee: int
):
    raw = scenario(action, other=other, partial=True, pulse=False, fee=fee)
    full = _audited(raw, 20)
    warm = _simulate(full)
    cold = restart(_audited(raw, 6), full)
    assert reports(warm) == reports(cold)
    assert balances(warm) == balances(cold)
    settled(cold, action, fee, True)

    opening = 4 * (1 + fee) + 4
    retained = {"cancel": 0, "expire": 0, "shrink": 2, "reject": 4}[action] * (1 + fee)
    avail = opening - retained - (1 + fee)
    exp_fills = [[12, 101, 1], [12, 101, avail - fee]]
    cash = 20000 + 101 * sum(x[2] for x in exp_fills)
    got = {
        "fills": [list(x) for x in fills(cold)],
        "fees": [int(x) for x in cold.native.order_execution.report_fee_counts.tolist()],
        "base": list(wallet(cold, 0, 1)),
        "cash": list(wallet(cold, 0, 0)),
        "nav": int(cold.nav),
    }
    exp = {
        "fills": exp_fills,
        "fees": [fee, fee],
        "base": [0, retained],
        "cash": [cash, 0],
        "nav": cash + retained * 100,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"action": action, "other": other, "fee": fee},
        "clock": {"cut": 6, "effect": 7, "receipt": 12},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(x[2] for x in got["fills"]),
        "branch_evidence": {"warm_eq_cold": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("action", ["cancel", "shrink"])
@pytest.mark.parametrize("other", [False, True])
def test_ag582_h1b_pulse_invariance(request, action: str, other: bool):
    r0 = _audited(scenario(action, other=other, partial=True, pulse=False, fee=1), 20)
    r1 = _audited(scenario(action, other=other, partial=True, pulse=True, fee=1), 20)
    assert len(r0.financial.order_bundle.liquidity_bundle.events) != len(r1.financial.order_bundle.liquidity_bundle.events)
    o0, o1 = _simulate(r0), _simulate(r1)
    g0 = {"fills": [list(x) for x in fills(o0)], "nav": int(o0.nav)}
    g1 = {"fills": [list(x) for x in fills(o1)], "nav": int(o1.nav)}
    assert _first_diff(g0, g1) is None
    mut = deepcopy(g0)
    mut["nav"] += 1
    assert _first_diff(mut, g1) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"action": action, "other": other},
        "clock": {"pulse": [False, True]},
        "got": g0,
        "exp": g1,
        "fills": g0["fills"],
        "raw_row_count": len(g0["fills"]),
        "raw_total_lots": sum(x[2] for x in g0["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("temporary", ["fok", "gtc"])
def test_ag582_h2_regression_temporary_hold_queue_effect(request, temporary: str):
    peer = sale(14, 7, 2)
    cmds = [
        place(10, 2, lots=4, side=-1, price=102, post_only=True),
        sale(12, 3, 8),
        place(11, 5, action="cancel", order_id=10),
        replace(peer, command=replace(peer.command, account=1)),
        place(15, 8, lots=4, side=-1, price={"fok": 99, "gtc": 102}[temporary], tif=temporary),
    ]
    if temporary == "gtc":
        cmds.append(place(16, 9, action="cancel", order_id=15))
    raw = charged(make_request([book_event(1, 1, levels=LEVELS), book_event(2, 6, levels=LEVELS, previous=1), trade(3, 10, 1, 3)], cmds), 0, 0, opening=8)
    raw = replace(raw, accounts=(0, 1), opening_balances=(*raw.opening_balances, (1, 1, (2, 0, 0, 0, 0, 0, 0))))
    full = _audited(raw, 20)
    out = restart(_audited(raw, 7), full)
    winner = 14 if temporary == "gtc" else 12
    assert fills(out) == [(winner, 101, 2)]
    assert int(out.nav) == 21002
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"temporary": temporary},
        "clock": {"regression": "persistent_vs_instant_hold"},
        "got": {"winner": winner, "nav": int(out.nav)},
        "exp": {"winner": winner, "nav": 21002},
        "fills": [[winner, 101, 2]],
        "raw_row_count": 1,
        "raw_total_lots": 2,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("economic", [6, 8])
def test_ag582_h3_late_trade_cutoff_guard(request, economic: int):
    raw = scenario("shrink", other=False, late=economic)
    full = _audited(raw, 20)
    out = restart(_audited(raw, 7), full)
    if economic < 7:
        assert fills(out) == []
        assert sum(wallet(out, 0, 1)) == 8
    else:
        settled(out, "shrink", 0, False)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"economic": economic},
        "clock": {"guard": "late_trade_queue_revision"},
        "got": {"fill_count": len(fills(out))},
        "exp": {"fill_count": 0 if economic < 7 else 1},
        "fills": [list(x) for x in fills(out)],
        "raw_row_count": len(fills(out)),
        "raw_total_lots": sum(x[2] for x in fills(out)),
        "branch_evidence": {"guard": "late_trade_dropped" if economic < 7 else "accepted_control"},
    })
