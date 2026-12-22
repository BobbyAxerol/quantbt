"""AG563. amended reversal journal fee refund."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from tests.algorithms_q12110.test_q12110_public import balances

from tests.q12116.test_amended_reversal_journal import check, expected, make, run, static

SEED = 20261563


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
            "round": "AG563",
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
@pytest.mark.parametrize("target", [0, 1, 2, 3])
@pytest.mark.parametrize("again", [False, True])
def test_ag563_h1a_reversal_fee_refund_chargeback_episodes(
    request, side: int, target: int, again: bool
):
    params = dict(target=target, side=side, mode="cumulative", again=again, delta=-3)
    out = run(**params)
    check(out, target, side, again, delta=-3)
    other = static(**params)
    assert other.nav == out.nav - 10000
    gross, fees, total_g, total_fee, _, _ = expected(target, side, again, delta=-3)
    source = build_financial_outcome_source(other)
    ledger = produce_financial_outcomes(other, source).ledger
    assert len(ledger.records) == 2
    got = {
        "gross": [int(r.gross_pnl) for r in ledger.records],
        "fees": [round(float(r.allocated_fee), 10) for r in ledger.records],
        "cash": int(balances(out)[0, 0][0]),
    }
    exp = {
        "gross": [int(g) for g in gross],
        "fees": [round(float(f), 10) for f in fees],
        "cash": int(10000 + total_g - total_fee),
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["cash"] += 1
    assert _first_diff(mut, exp) == "root.cash"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": params,
        "clock": {"reversal_through_zero": True},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"episodes": 2, "mut_check": "root.cash"},
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("target", [1, 2])
def test_ag563_h1b_receipt_shift_terminal_invariance(request, side: int, target: int):
    r_a = make(side=side, target=target, mode="cumulative", again=True, receipt=36)
    r_b = make(side=side, target=target, mode="cumulative", again=True, receipt=48)
    assert r_a.financial.order_bundle.recorded_reports[-2].received_at != r_b.financial.order_bundle.recorded_reports[-2].received_at
    o_a = run(side=side, target=target, mode="cumulative", again=True, receipt=36)
    o_b = run(side=side, target=target, mode="cumulative", again=True, receipt=48)
    g_a = {"nav": int(o_a.nav), "cash": int(balances(o_a)[0, 0][0])}
    g_b = {"nav": int(o_b.nav), "cash": int(balances(o_b)[0, 0][0])}
    assert _first_diff(g_a, g_b) is None
    mut = deepcopy(g_a)
    mut["cash"] += 1
    assert _first_diff(mut, g_b) == "root.cash"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "target": target},
        "clock": {"receipt": [36, 48]},
        "got": g_a,
        "exp": g_b,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.cash"},
    })


@pytest.mark.parametrize("qty,exp_closed", [(0, 0), (5, 2)])
def test_ag563_h2_regression_size_change_reassigns_episodes(request, qty: int, exp_closed: int):
    replay = static(side=1, target=2, revised_size=-qty)
    metrics = replay.closed_outcomes()
    values = {r["metric_id"].split(".")[-1]: r["value"] for r in metrics["metrics"]}
    assert values["closed_count"] == exp_closed
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"qty": qty},
        "clock": {"regression": "historical_size_change"},
        "got": {"closed_count": int(values["closed_count"])},
        "exp": {"closed_count": exp_closed},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("side", [-1, 1])
def test_ag563_h3_wrong_limit_correction_guard(request, side: int):
    prior = run(target=2, side=side, delta=None)
    with pytest.raises(ValueError, match="price violates accepted order limit") as err:
        run(target=2, side=side, delta=1)
    partial = err.value.quantbt_financial_partial
    got_rb = partial.balance_counts.tolist() == prior.native.balance_counts.tolist()
    got_corr = int(partial.order_execution.correction_count)
    assert got_rb
    assert got_corr == 0
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"side": side},
        "clock": {"guard": "price_violates_accepted_order_limit"},
        "got": {"correction_count": got_corr, "rollback_eq_prior": got_rb},
        "exp": {"correction_count": 0, "rollback_eq_prior": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": True},
    })
