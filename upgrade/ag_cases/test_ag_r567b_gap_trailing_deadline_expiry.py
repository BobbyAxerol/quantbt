"""AG567b. gap trailing deadline expiry."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import observation, reports

from tests.q12116.test_gap_risk_and_trailing_restart import trailing
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart

SEED = 2026156702
DEADLINE = 13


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
            "round": "AG567-B",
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


def _build_deadline(
    side: int,
    q2_at: int,
    cut: int,
    *,
    deadline_at: int = DEADLINE,
    q2_received_at: int | None = None,
    post_dip: bool = True,
):
    req = trailing(side, 1, True, cut)
    f = req.financial
    b = f.order_bundle
    alg = b.algorithm_bundle
    (spec,) = alg.tasks
    spec = replace(spec, deadline_at=deadline_at)
    obs = list(alg.observations)
    if post_dip and 15 <= cut:
        obs.append(observation(len(obs) + 1, 15, 100 - side * 12))
    opps = []
    recv = q2_at if q2_received_at is None else q2_received_at
    for q in b.opportunities:
        if q.liquidity_id == 14:
            if q2_at <= cut:
                opps.append(replace(q, economic_at=q2_at, available_at=q2_at, received_at=recv))
        else:
            opps.append(q)
    return replace(
        req,
        financial=replace(
            f,
            order_bundle=replace(
                b,
                algorithm_bundle=replace(alg, tasks=(spec,), observations=tuple(obs)),
                opportunities=tuple(opps),
            ),
        ),
    )


def _fill_rows(out) -> list[list[int]]:
    return [
        [int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(out)
        if r["fill_delta_lots"]
    ]


def _reasons(out) -> list[str]:
    return [str(r["reason"]) for r in reports(out) if r.get("reason")]


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("q2_at", [12, 14])
@pytest.mark.parametrize("cut", [7, 9, 11, 13])
def test_ag567b_h1a_deadline_receipt_restore(
    request, side: int, q2_at: int, cut: int
):
    full = _build_deadline(side, q2_at, 100, deadline_at=DEADLINE, post_dip=True)
    direct = _simulate(full)
    cold = restart(
        _build_deadline(side, q2_at, cut, deadline_at=DEADLINE, post_dip=True),
        full,
    )
    assert reports(cold) == reports(direct)
    got_fills = _fill_rows(cold)
    # Protective market stop activated at t=7 (clip=1 at t=9); task deadline is half-open [starts_at, deadline_at):
    # q2_at < 13 fills the residual 4 lots; q2_at >= 13 expires the remainder with GTD_EXPIRED and zero dup activation.
    if q2_at < DEADLINE:
        exp_fills = [[4, 5, 100], [9, 1, 100 + side * 15], [q2_at, 4, 100 + side * 14]]
        exp = {"fills": exp_fills, "nav": 20071, "reasons": []}
    else:
        exp_fills = [[4, 5, 100], [9, 1, 100 + side * 15]]
        exp = {"fills": exp_fills, "nav": 20015, "reasons": ["GTD_EXPIRED"]}
    got = {"fills": got_fills, "nav": int(cold.nav), "reasons": _reasons(cold)}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "q2_at": q2_at, "cut": cut, "deadline_at": DEADLINE},
        "clock": {"trigger_at": 7, "clip1_at": 9, "q2_at": q2_at, "deadline_at": DEADLINE, "cut": cut, "post_dip": 15},
        "got": got,
        "exp": exp,
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[1] for r in got_fills),
        "branch_evidence": {"no_dup_activation": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("q2_recv", [12, 14])
def test_ag567b_h1b_q2_received_at_crosses_deadline(
    request, side: int, q2_recv: int
):
    full = _build_deadline(
        side, 12, 100, deadline_at=DEADLINE, q2_received_at=q2_recv, post_dip=True
    )
    out = _simulate(full)
    got_fills = _fill_rows(out)
    exp_fills = [[4, 5, 100], [9, 1, 100 + side * 15], [12, 4, 100 + side * 14]]
    got = {"fills": got_fills, "nav": int(out.nav), "reasons": _reasons(out)}
    exp = {"fills": exp_fills, "nav": 20071, "reasons": []}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["nav"] -= 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "q2_recv": q2_recv, "deadline_at": DEADLINE},
        "clock": {"q2_econ": 12, "q2_avail": 12, "q2_recv": q2_recv, "deadline_at": DEADLINE},
        "got": got,
        "exp": exp,
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[1] for r in got_fills),
        "branch_evidence": {"recv_crosses_deadline": q2_recv > DEADLINE, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("side", [-1, 1])
def test_ag567b_h2_regression_deadline90_fills_all(request, side: int):
    full = _build_deadline(side, 12, 100, deadline_at=90, post_dip=False)
    out = _simulate(full)
    got_fills = _fill_rows(out)
    exp_fills = [[4, 5, 100], [9, 1, 100 + side * 15], [12, 4, 100 + side * 14]]
    assert got_fills == exp_fills and int(out.nav) == 20071
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"side": side, "deadline_at": 90},
        "clock": {"regression": "deadline90_q2_12"},
        "got": {"fills": got_fills, "nav": int(out.nav)},
        "exp": {"fills": exp_fills, "nav": 20071},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[1] for r in got_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("q2_at", [12, 13, 14])
def test_ag567b_h3_deadline_boundary_guard(request, side: int, q2_at: int):
    full = _build_deadline(side, q2_at, 100, deadline_at=DEADLINE, post_dip=True)
    out = _simulate(full)
    got_fills = _fill_rows(out)
    if q2_at < DEADLINE:
        exp_fills = [[4, 5, 100], [9, 1, 100 + side * 15], [q2_at, 4, 100 + side * 14]]
        exp = {"fills": exp_fills, "nav": 20071, "reasons": []}
    else:
        exp_fills = [[4, 5, 100], [9, 1, 100 + side * 15]]
        exp = {"fills": exp_fills, "nav": 20015, "reasons": ["GTD_EXPIRED"]}
    got = {"fills": got_fills, "nav": int(out.nav), "reasons": _reasons(out)}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["fills"][1][1] += 1
    assert _first_diff(mut, exp) == "root.fills[1][1]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"side": side, "q2_at": q2_at, "deadline_at": DEADLINE},
        "clock": {"boundary": "before_deadline" if q2_at < DEADLINE else ("at_deadline" if q2_at == DEADLINE else "after_deadline")},
        "got": got,
        "exp": exp,
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[1] for r in got_fills),
        "branch_evidence": {"expired": q2_at >= DEADLINE, "mut_check": "root.fills[1][1]"},
    })
