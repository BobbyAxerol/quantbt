"""AG598. order funding collisions."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports

from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import compound, dynamic, restart, trial
from tests.q12116.test_shared_owned_orders import fills, wallets

SEED = 20261598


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
            "round": "AG598",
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


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("fee", [-1, 1])
@pytest.mark.parametrize(
    "fix,visible,eligible,cut",
    [(14, 14, (2, 0), 14), (15, 17, (5, 3), 18), (16, 16, (4, 3), 23), (16, 18, (4, 3), 26)],
)
def test_ag598_h1a_funding_vintage_survives_amend(
    request, side: int, fee: int, fix: int, visible: int, eligible: tuple[int, int], cut: int
):
    def tape(at=60):
        return compound(side=side, fix=fix, at=visible, cut=at, rate="0.01" if fee == 1 else "-0.01")

    value = replace(dynamic(side, 10, 4, 2), financial_request=tape())
    expected = value.simulate()
    restored = restart(tape(cut), value.financial_request)
    split = value.reconcile(restored, expected_plan_identity=value.identity)
    assert split.receipts == expected.receipts and split.funding == expected.funding
    (bill,) = split.funding
    actual_fills = [[int(r.report.economic_at), int(r.signed_lots)] for r in fills(split)]
    got = {
        "fills": actual_fills,
        "entitled": [[k, int(v)] for k, v in bill.payment.entitled_lots],
        "rev": int(bill.payment.revision),
        "cash": int(wallets(split)[0, 1][0]),
    }
    exp = {
        "fills": [[6, 2 * side], [14, 3 * side], [14, 3 * side], [15, -side], [22, -2 * side]],
        "entitled": [["a", side * eligible[0]], ["b", side * eligible[1]]],
        "rev": 1,
        "cash": 20000 - 11 * fee + side * sum(eligible),
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["cash"] += 1
    assert _first_diff(mut, exp) == "root.cash"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "fee": fee, "fix": fix, "visible": visible, "cut": cut},
        "clock": {"fix": fix, "visible": visible, "cut": cut},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"mut_check": "root.cash"},
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("fee", [-1, 1])
def test_ag598_h1b_cut_14_vs_26_invariance(request, side: int, fee: int):
    def tape(at=60):
        return compound(side=side, fix=16, at=18, cut=at, rate="0.01" if fee == 1 else "-0.01")

    full = tape(60)
    value = replace(dynamic(side, 10, 4, 2), financial_request=full)
    s14 = value.reconcile(restart(tape(14), full), expected_plan_identity=value.identity)
    s26 = value.reconcile(restart(tape(26), full), expected_plan_identity=value.identity)
    assert s14.receipts == s26.receipts and s14.funding == s26.funding
    g14 = {"cash": int(wallets(s14)[0, 1][0]), "rev": int(s14.funding[0].payment.revision)}
    g26 = {"cash": int(wallets(s26)[0, 1][0]), "rev": int(s26.funding[0].payment.revision)}
    assert _first_diff(g14, g26) is None
    mut = deepcopy(g14)
    mut["cash"] += 1
    assert _first_diff(mut, g26) == "root.cash"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "fee": fee},
        "clock": {"cuts": [14, 26]},
        "got": g14,
        "exp": g26,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.cash"},
    })


@pytest.mark.parametrize("partial", [1, 4])
def test_ag598_h2_regression_trailing_exit_fixing(request, partial: int):
    full = trial(partial=partial, fix=9)
    after = restart(trial(10, partial=partial, fix=9), full)
    actual_fills = [[int(r["economic_at"]), int(r["fill_delta_lots"])] for r in reports(after) if r["fill_delta_lots"]]
    eligible = 5 - partial
    exp_nav = 20000 + 4 * partial + (5 - partial) - eligible
    assert int(after.nav) == exp_nav
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"partial": partial},
        "clock": {"regression": "trailing_exit_fixing"},
        "got": {"nav": int(after.nav), "funding_amt": int(after.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"])},
        "exp": {"nav": exp_nav, "funding_amt": -eligible},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("fix", [8, 9])
def test_ag598_h3_entitlement_boundary_guard(request, fix: int):
    full = trial(partial=2, fix=fix)
    orig = _simulate(full)
    amt = int(orig.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"])
    exp_amt = -5 if fix == 8 else -3
    assert amt == exp_amt
    actual_fills = [[int(r["economic_at"]), int(r["fill_delta_lots"])] for r in reports(orig) if r["fill_delta_lots"]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"fix": fix},
        "clock": {"guard": "fix_8_vs_9_boundary"},
        "got": {"funding_amt": amt},
        "exp": {"funding_amt": exp_amt},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"guard": f"fix:{fix}"},
    })
