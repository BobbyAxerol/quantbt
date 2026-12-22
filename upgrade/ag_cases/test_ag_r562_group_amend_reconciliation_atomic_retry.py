"""AG562. group amend reconciliation atomic retry."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.orders_q12108.test_public_recorded_reports import endpoint
from tests.q12116.test_retry_recorded_lineage import resume

from tests.q12116.test_group_amend_reconciliation import check, expected, tape

SEED = 20261562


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
            "round": "AG562",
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


@pytest.mark.parametrize("first,last", [(0, 2), (2, 3), (3, 4)])
@pytest.mark.parametrize("third", [False, True])
@pytest.mark.parametrize("older,received", [(12, 33), (45, 26), (36, 47)])
def test_ag562_h1a_two_member_restatement_idempotent_retry(
    request, first: int, last: int, third: bool, older: int, received: int
):
    cfg = dict(first=first, last=last, third=third, terminal=False, extra=False, older=older, received=received)
    out = endpoint().simulate(financial_request=tape(**cfg))
    single = endpoint().simulate(financial_request=tape(**cfg, retry=False))
    check(out, first, last, third, False, False, received)
    assert reports(single) == reports(out)
    assert balances(single) == balances(out)
    exp_av, exp_held, exp_lots = expected(first, last, third, False, False)
    got = {"avail": int(balances(out)[0, 0][0]), "held": int(balances(out)[0, 0][1]), "lots": int(balances(out)[0, 1][0])}
    exp = {"avail": int(exp_av), "held": int(exp_held), "lots": int(exp_lots)}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["held"] += 1
    assert _first_diff(mut, exp) == "root.held"
    actual_fills = [
        [int(r["order_id"]), int(r["fill_delta_lots"]), None if r["fill_price_ticks"] is None else int(r["fill_price_ticks"])]
        for r in reports(out)
        if r["fill_delta_lots"]
    ]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": cfg,
        "clock": {"older_recv": older, "group_recv": received},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"retry_eq_single": True, "mut_check": "root.held"},
    })


@pytest.mark.parametrize("first,last", [(0, 2), (3, 4)])
@pytest.mark.parametrize("third", [False, True])
def test_ag562_h1b_receipt_shift_economic_invariance(request, first: int, last: int, third: bool):
    t_a = tape(first=first, last=last, third=third, received=33)
    t_b = tape(first=first, last=last, third=third, received=47)
    assert t_a.financial.order_bundle.recorded_reports[2].received_at != t_b.financial.order_bundle.recorded_reports[2].received_at
    o_a = endpoint().simulate(financial_request=t_a)
    o_b = endpoint().simulate(financial_request=t_b)
    g_a = {"nav": int(o_a.nav), "bal": [int(x) for x in balances(o_a)[0, 0][:2]]}
    g_b = {"nav": int(o_b.nav), "bal": [int(x) for x in balances(o_b)[0, 0][:2]]}
    assert _first_diff(g_a, g_b) is None
    mut = deepcopy(g_a)
    mut["nav"] += 1
    assert _first_diff(mut, g_b) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"first": first, "last": last, "third": third},
        "clock": {"received": [33, 47]},
        "got": g_a,
        "exp": g_b,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("cut", [14, 25])
def test_ag562_h2_regression_restore_between_revisions(request, cut: int):
    def scen(at=60):
        return tape(cut=at, third=True, terminal=False, first=2, last=3, older=45, extra=True)
    out = resume(scen(cut), scen())
    check(out, 2, 3, True, False, True, 33)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cut": cut},
        "clock": {"regression": "restore_between_revisions"},
        "got": {"nav": int(out.nav), "correction_count": int(out.native.order_execution.correction_count)},
        "exp": {"nav_positive": True, "checked_by_helper": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("invalid", [{"front": 110}, {"wrong": True}, {"last": 6}])
def test_ag562_h3_group_atomic_rollback_guard(request, invalid: dict):
    before = endpoint().simulate(financial_request=tape(24, **invalid, third=True, terminal=False))
    with pytest.raises(ValueError, match="invalid order lifecycle transition") as err:
        endpoint().simulate(financial_request=tape(**invalid, third=True, terminal=False))
    partial = err.value.quantbt_financial_partial
    got_corr = int(partial.order_execution.correction_count)
    got_fees = [int(x) for x in partial.order_execution.report_fee_counts.tolist()]
    got_rb = partial.balance_counts.tolist() == before.native.balance_counts.tolist()
    assert got_corr == 0
    assert got_fees == [2, 1]
    assert got_rb
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": invalid,
        "clock": {"guard": "atomic_group_rollback"},
        "got": {"correction_count": got_corr, "fees": got_fees, "rollback_eq_prefix": got_rb},
        "exp": {"correction_count": 0, "fees": [2, 1], "rollback_eq_prefix": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": list(invalid.keys())[0]},
    })
