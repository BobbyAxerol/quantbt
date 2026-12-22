"""AG582b. shrink then regrow before receipt fifo."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills, place, run

from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart
from tests.q12116.test_reserve_release_priority import scenario, wallet

SEED = 2026158202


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
            "round": "AG582-B",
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


def _build(mode: str, *, demand: int, other: bool, fee: int, regrow_to: int = 4):
    if mode == "none":
        raw = scenario("shrink", other=other, fee=fee, peer=True, demand=demand, volume=3, delay=5)
        b = raw.order_bundle
        cmds = tuple(c for c in b.scheduled_commands if c.command.command_id != 13)
        evs = list(b.liquidity_bundle.events)
        evs[-1] = replace(evs[-1], economic_at=11, available_at=11, received_at=11)
        return replace(raw, order_bundle=replace(b, scheduled_commands=cmds, liquidity_bundle=replace(b.liquidity_bundle, events=tuple(evs))))

    raw = scenario("shrink", other=other, fee=fee, peer=True, demand=demand, volume=3, delay=5)
    b = raw.order_bundle
    cmds = list(b.scheduled_commands)
    if mode == "shrink_then_regrow":
        cmds.append(
            place(15, 8, action="amend", order_id=10, revision_id=3,
                  demand_unit="lots", demand_count=regrow_to, price_ticks=102)
        )
    evs = list(b.liquidity_bundle.events)
    evs[-1] = replace(evs[-1], economic_at=11, available_at=11, received_at=11)
    return replace(
        raw,
        order_bundle=replace(
            b,
            scheduled_commands=tuple(cmds),
            liquidity_bundle=replace(b.liquidity_bundle, events=tuple(evs)),
        ),
    )


def _replay_pair(raw, cut: int):
    full = _audited(raw, 20)
    warm = _simulate(full)
    cold = restart(_audited(raw, cut), full)
    assert reports(cold) == reports(warm)
    assert balances(cold) == balances(warm)
    assert cold.nav == warm.nav
    return cold


@pytest.mark.parametrize("mode", ["none", "shrink_only", "shrink_then_regrow"])
@pytest.mark.parametrize("demand", [4, 8])
@pytest.mark.parametrize("other", [False, True])
@pytest.mark.parametrize("fee", [0, 1])
def test_ag582b_h1a_shrink_then_regrow_before_receipt_fifo(
    request, mode: str, demand: int, other: bool, fee: int
):
    out = _replay_pair(_build(mode, demand=demand, other=other, fee=fee), cut=10)
    reps10 = [
        (int(r["report_kind"]), int(r["economic_at"]), int(r["received_at"]))
        for r in reports(out)
        if r["order_id"] == 10 and r["report_kind"] != 1
    ]
    exp_reps10 = {
        "none": [],
        "shrink_only": [(9, 7, 12)],
        "shrink_then_regrow": [(9, 7, 12), (9, 10, 15)],
    }[mode]
    # At t=7 (shrink_only / shrink_then_regrow), #10 releases 2*(1+fee) base units.
    # For fee=0, #12 (demand=4) already fits in 4 free base; demand=8 grows & moves behind #14.
    # For fee=1 (1 BASE unit fee per fill), #12 (demand>=4) requires >=8 base units to fully hold at t=3,
    # so shrink at t=7 grows #12 & moves it behind #14; peer #14 only owns 2 base so it sells 1 lot (+1 base fee).
    grows = (mode != "none") and (demand > 4 or fee == 1)
    winner = 14 if grows else 12
    if winner == 14 and fee == 1:
        exp_fills = [[14, 101, 1], [12, 101, 1]]
    else:
        exp_fills = [[winner, 101, 2]]
    exp_fees = [fee] * len(exp_fills)
    actual_fills = [[int(o), int(px), int(n)] for o, px, n in fills(out)]
    unit = 1 + fee
    exp_total_base = 4 * unit + 4 + 2  # owner 0 opening (4*unit + 4) + owner 1 opening (2)
    exp_total_cash = 20000 + 2 * 101
    exp_nav = exp_total_cash + 100 * (exp_total_base - 2 - sum(exp_fees))
    got = {
        "fills": actual_fills,
        "reps10": [list(x) for x in reps10],
        "fees": out.native.order_execution.report_fee_counts.tolist(),
        "nav": int(out.nav),
    }
    exp = {
        "fills": exp_fills,
        "reps10": [list(x) for x in exp_reps10],
        "fees": exp_fees,
        "nav": exp_nav,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"mode": mode, "demand": demand, "other": other, "fee": fee},
        "clock": {"shrink_cmd": 5, "shrink_eff": 7, "regrow_cmd": 8, "regrow_eff": 10, "trade": 11, "shrink_recv": 12, "regrow_recv": 15, "cut": 10},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"winner": winner, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("cut", [6, 7, 10, 11])
def test_ag582b_h1b_regrow_restore_cut_invariance(request, cut: int):
    raw = _build("shrink_then_regrow", demand=8, other=False, fee=0)
    out = _replay_pair(raw, cut=cut)
    actual_fills = [[int(o), int(px), int(n)] for o, px, n in fills(out)]
    got = {"fills": actual_fills, "nav": int(out.nav)}
    exp = {"fills": [[14, 101, 2]], "nav": 21002}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["fills"][0][0] = 12
    assert _first_diff(mut, exp) == "root.fills[0][0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cut": cut},
        "clock": {"cut": cut, "trade": 11},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"warm_eq_cold": True, "mut_check": "root.fills[0][0]"},
    })


@pytest.mark.parametrize("action", ["shrink", "reject"])
def test_ag582b_h2_regression_growth_moves_sale_behind_peer(request, action: str):
    out = run(scenario(action, other=False, peer=True, demand=8, volume=3))
    winner = 14 if action != "reject" else 12
    actual_fills = [[int(o), int(px), int(n)] for o, px, n in fills(out)]
    assert actual_fills == [[winner, 101, 2]] and int(out.nav) == 21002
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"action": action, "demand": 8},
        "clock": {"regression": "inherited_test_growth_alone_moves_a_sale_behind_an_independent_account"},
        "got": {"fills": actual_fills, "nav": int(out.nav)},
        "exp": {"fills": [[winner, 101, 2]], "nav": 21002},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"inherited": True},
    })


@pytest.mark.parametrize("other", [False, True])
def test_ag582b_h3_over_regrow_rejected_keeps_shrunk_hold(request, other: bool):
    raw = _build("shrink_then_regrow", demand=8, other=other, fee=0, regrow_to=25)
    out = _replay_pair(raw, cut=10)
    rej = [
        r for r in reports(out)
        if r["order_id"] == 10 and r["report_kind"] == 2
    ]
    assert len(rej) == 1 and rej[0]["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
    assert (int(rej[0]["economic_at"]), int(rej[0]["received_at"])) == (10, 15)
    actual_fills = [[int(o), int(px), int(n)] for o, px, n in fills(out)]
    assert actual_fills == [[14, 101, 2]]
    assert int(out.nav) == 21002
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"other": other, "regrow_to": 25},
        "clock": {"guard": "over_regrow_rejected"},
        "got": {"reason": rej[0]["reason"], "fills": actual_fills},
        "exp": {"reason": "INSUFFICIENT_NATIVE_CURRENCY", "fills": [[14, 101, 2]]},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"guard": True},
    })
