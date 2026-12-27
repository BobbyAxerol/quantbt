"""AG592b. split print around shrink and recv shift."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports

from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_pool_close_rights import run_hedge
from tests.q12116.test_hedge_pool_maker_transition import balances
from tests.q12116.test_hedge_pool_shared_print import shared

SEED = 2026159202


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
            "round": "AG592-B",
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


def _build_split(first: int, prints, recv1: int, *, horizon: int = 40):
    req = shared(
        first=first, sizes=(3, 3), edit="shrink", effect=25,
        prints=prints, horizon=horizon,
    )
    b = req.financial.order_bundle
    evs = list(b.liquidity_bundle.events)
    for idx, e in enumerate(evs):
        if e.kind == "trade" and e.economic_at == 24:
            evs[idx] = replace(e, received_at=recv1)
            break
    return replace(
        req,
        financial=replace(
            req.financial,
            order_bundle=replace(
                b, liquidity_bundle=replace(b.liquidity_bundle, events=tuple(evs))
            ),
        ),
    )


def _maker_fills(out) -> list[list[int]]:
    return [
        [int(r["order_id"]), int(r["economic_at"]), int(r["received_at"]), int(r["fill_delta_lots"])]
        for r in reports(out)
        if r["order_id"] >= 300 and r["fill_delta_lots"]
    ]


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize(
    "prints",
    [((24, 2), (26, 3)), ((24, 3), (26, 2))],
)
@pytest.mark.parametrize("recv1", [24, 27, 31])
def test_ag592b_h1a_split_print_around_shrink_and_recv_shift(
    request, first: int, prints, recv1: int
):
    full = _build_split(first, prints, recv1, horizon=40)
    out = run_hedge(full)
    other = 882 - first
    # Keep original chronological sequence order (do NOT sort).
    p1_fill = prints[0][1] - 1  # ahead=1 consumes 1 lot of print 1
    p2_fill = prints[1][1]
    exp_maker = [
        [first, 22, 26, 1],
        [first, 24, max(28, recv1), p1_fill],
        [other, 26, 30, p2_fill],
    ]
    got_maker = _maker_fills(out)
    sold0 = (1 + p1_fill) if first == 401 else p2_fill
    sold7 = p2_fill if first == 401 else (1 + p1_fill)
    exp_cash0 = 12300 - 3900 * sold0 - (100 if first == 401 else 0) - 25
    exp_cash7 = 12300 - 3900 * sold7 - (100 if first == 481 else 0) - 25
    got_bal = dict(sorted((str(k), list(v)) for k, v in balances(out).items()))
    exp_bal = {"0": [exp_cash0, 0], "7": [exp_cash7, 0]}
    got = {"fills": got_maker, "balances": got_bal, "nav": float(_pool(out)["nav"])}
    exp_nav = 6 + sold0 + sold7 - 1 - 2 * 25 / 100
    exp = {"fills": exp_maker, "balances": exp_bal, "nav": float(exp_nav)}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    check_restore(out, full, _build_split(first, prints, recv1, horizon=25))
    mut = deepcopy(got)
    mut["fills"][1][2] += 1
    assert _first_diff(mut, exp) == "root.fills[1][2]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"first": first, "prints": [list(p) for p in prints], "recv1": recv1},
        "clock": {"print1": 24, "recv1": recv1, "shrink_eff": 25, "print2": 26, "cut": 25},
        "got": got,
        "exp": exp,
        "fills": got_maker,
        "raw_row_count": len(got_maker),
        "raw_total_lots": sum(r[3] for r in got_maker),
        "branch_evidence": {"recv1_inverted": recv1 > 30, "mut_check": "root.fills[1][2]"},
    })


@pytest.mark.parametrize("first", [401, 481])
def test_ag592b_h1b_recv_shift_invariance_on_economics(request, first: int):
    r_a = _build_split(first, ((24, 2), (26, 3)), 24)
    r_b = _build_split(first, ((24, 2), (26, 3)), 31)
    assert r_a.financial.order_bundle.liquidity_bundle.events != r_b.financial.order_bundle.liquidity_bundle.events
    o_a, o_b = run_hedge(r_a), run_hedge(r_b)
    fa, fb = _maker_fills(o_a), _maker_fills(o_b)
    assert fa[1][2] == 28 and fb[1][2] == 31 and fa[2][2] == fb[2][2] == 30
    assert balances(o_a) == balances(o_b)
    assert _pool(o_a) == _pool(o_b)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"first": first, "recv1": [24, 31]},
        "clock": {"fill1_recvs": [28, 31]},
        "got": {"fill1_recvs": [fa[1][2], fb[1][2]], "nav": float(_pool(o_a)["nav"])},
        "exp": {"fill1_recvs": [28, 31], "nav": float(_pool(o_b)["nav"])},
        "fills": fa,
        "raw_row_count": len(fa),
        "raw_total_lots": sum(r[3] for r in fa),
        "branch_evidence": {"request_diff": True, "receipt_inverted": True},
    })


@pytest.mark.parametrize("first", [401, 481])
def test_ag592b_h2_regression_unsplit_shrink(request, first: int):
    out = run_hedge(shared(first=first, sizes=(3, 3), edit="shrink", effect=25, prints=((25, 5),)))
    other = 882 - first
    got_maker = _maker_fills(out)
    exp_maker = [[first, 22, 26, 1], [first, 25, 29, 1], [other, 25, 29, 3]]
    assert got_maker == exp_maker
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"first": first, "inherited_from": "test_hedge_pool_shared_print.py"},
        "clock": {"regression": "unsplit_shrink"},
        "got": {"fills": got_maker},
        "exp": {"fills": exp_maker},
        "fills": got_maker,
        "raw_row_count": len(got_maker),
        "raw_total_lots": sum(r[3] for r in got_maker),
        "branch_evidence": {"inherited": True},
    })


@pytest.mark.parametrize("first", [401, 481])
def test_ag592b_h3_recv_before_available_guard(request, first: int):
    with pytest.raises(ValueError, match="economic_at <= available_at <= received_at"):
        _build_split(first, ((24, 2), (26, 3)), 23)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"first": first, "recv1": 23},
        "clock": {"guard": "recv_lt_avail"},
        "got": {"error_type": "ValueError"},
        "exp": {"error_type": "ValueError"},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": True},
    })
