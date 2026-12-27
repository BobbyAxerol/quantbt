"""AG596. delayed hedge pool race."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal as D
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from tests.algorithms_q12110.test_q12110_public import fills, reports

from tests.q12116.test_delayed_hedge_pool_race import assert_book, check_restore, race, run_hedge
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_pool_roster import cash
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261596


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
            "round": "AG596",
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


@pytest.mark.parametrize("first", [0, 7])
@pytest.mark.parametrize("fx", [1, 2, 3, 6])
@pytest.mark.parametrize("funding", [False, True])
def test_ag596_h1a_dual_wallet_fx_funding_race(request, first: int, fx: int, funding: bool):
    args = dict(first=first, fx=fx, dual=True, funding=funding, improvement=1)
    full = race(**args)
    out = run_hedge(full)
    nav = -12 - 10 * funding + (7 + funding) * fx
    mm = D("9.6") + D("1.2") * fx
    denied = nav >= mm
    expected = (
        []
        if denied
        else [
            (301 if first == 0 else 302, 24, first, -1, 1, 61 if first == 0 else 21),
            (304, 27, 7 - first, -1, 1, 21 if first == 0 else 61),
        ]
    )
    assert_book(out, expected, dual=True, funding=funding, fx=fx)
    if funding:
        assert sorted(r["amount"] for r in _rows(out, "carry.funding_payments")) == [-1000, 100]
    check_restore(out, full, race(**args, horizon=24))
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in fills(out) if r["order_id"] >= 301]
    got = {"denied": "MAINTENANCE_MANDATE_CHANGED" in out.native.order_execution.report_reasons, "fills": actual_fills}
    exp = {"denied": denied, "fills": [[o, n, px] for o, _, _, _, n, px in expected]}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["denied"] = not mut["denied"]
    assert _first_diff(mut, exp) == "root.denied"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"first": first, "fx": fx, "funding": funding},
        "clock": {"fx_at": 23, "cut": 24},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"denied": denied, "mut_check": "root.denied"},
    })


@pytest.mark.parametrize("first", [0, 7])
@pytest.mark.parametrize("funding", [False, True])
def test_ag596_h1b_reverse_mandate_order_invariance(request, first: int, funding: bool):
    rf = race(first=first, funding=funding, depth=1, improvement=1, side="long", reverse=False)
    rt = race(first=first, funding=funding, depth=1, improvement=1, side="long", reverse=True)
    assert rf.financial.carry_bundle.events != rt.financial.carry_bundle.events
    of, ot = run_hedge(rf), run_hedge(rt)
    gf = {"fills": [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in fills(of) if r["order_id"] >= 301], "nav": round(float(_pool(of)["nav"]), 6)}
    gt = {"fills": [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in fills(ot) if r["order_id"] >= 301], "nav": round(float(_pool(ot)["nav"]), 6)}
    assert _first_diff(gf, gt) is None
    mut = deepcopy(gf)
    mut["nav"] += 1.0
    assert _first_diff(mut, gt) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"first": first, "funding": funding},
        "clock": {"reverse": [False, True]},
        "got": gf,
        "exp": gt,
        "fills": gf["fills"],
        "raw_row_count": len(gf["fills"]),
        "raw_total_lots": sum(r[1] for r in gf["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("cut", [22, 24])
def test_ag596_h2_regression_rival_wallet_isolated(request, cut: int):
    def req(at):
        r = race(improvement=1, retry_quote=False, horizon=at)
        bals = ((0, 0, (3200, 0, 0, 0, 0, 0, 0)), (7, 0, (14200, 0, 0, 0, 0, 0, 0)))
        return replace(r, financial=replace(r.financial, opening_balances=bals))

    full = req(40)
    out = run_hedge(full)
    check_restore(out, full, req(cut))
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in fills(out) if r["order_id"] >= 301]
    assert "INSUFFICIENT_NATIVE_CURRENCY" in out.native.order_execution.report_reasons
    assert actual_fills == [[304, 1, 61]]
    assert cash(out) == {(0, 0): 3000, (7, 0): 10000}
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cut": cut},
        "clock": {"regression": "rival_wallet_isolated"},
        "got": {"fills": actual_fills, "cash_0": int(cash(out)[(0, 0)])},
        "exp": {"fills": [[304, 1, 61]], "cash_0": 3000},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("tie", [(0, 0), (1, 1)])
def test_ag596_h3_ambiguous_priority_guard(request, tie):
    with pytest.raises((ValueError, ContractError), match="frontier|priority") as exc:
        run_hedge(race(tie=tie))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"tie": list(tie)},
        "clock": {"guard": "ambiguous_priority"},
        "got": {"error_type": type(exc.value).__name__},
        "exp": {"rejected": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": "ambiguous_priority"},
    })
