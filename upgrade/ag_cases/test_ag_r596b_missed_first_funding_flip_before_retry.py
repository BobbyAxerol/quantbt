"""AG596b. missed first funding flip before retry."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import fills

from tests.q12116.test_delayed_hedge_pool_race import check_restore, race
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_roster import cash, positions
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 2026159602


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
            "round": "AG596-B",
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


def _build_flip(first: int, rate: str, *, retry_quote: bool = True, horizon: int = 40):
    req = race(
        first=first, side="long", depth=0, improvement=1,
        retry_quote=retry_quote, dual=False, funding=True, horizon=horizon,
    )
    f = req.financial
    evs = []
    for e in f.carry_bundle.events:
        if e.kind == "funding_payment":
            if 24 <= horizon:
                evs.append(replace(e, rate=rate, economic_at=24, available_at=24, received_at=28))
        else:
            evs.append(e)
    return replace(req, financial=replace(f, carry_bundle=CarryBundle(tuple(evs))))


@pytest.mark.parametrize("first", [0, 7])
@pytest.mark.parametrize("rate", ["0.01", "-0.01"])
@pytest.mark.parametrize("cut", [23, 24, 25, 27])
def test_ag596b_h1a_missed_first_funding_flip_before_retry(
    request, first: int, rate: str, cut: int
):
    full = _build_flip(first, rate, horizon=40)
    out = run_hedge(full)
    sign = 1 if rate == "0.01" else -1
    # Funding payment 502 (acct 0 long 10 @ ref 100) = -1000*sign; 504 (acct 7 short 2 @ ref 50) = +200*sign? (Wait: ref=50, 2*50*0.01=100*sign!)
    # Pool NAV before retry = 10 - 9*sign (1.0 when debit, 19.0 when credit) vs MM=13.2.
    # Credit flips NAV >= MM -> retry 304 denied!
    denied = (sign == -1)
    retry_fills = [
        [int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in fills(out)
        if r["order_id"] >= 301
    ]
    exp_fills = [] if denied else [[304, 27, 1, 61]]
    fund_amts = sorted(int(r["amount"]) for r in _rows(out, "carry.funding_payments"))
    exp_fund = [-1000, 100] if sign == 1 else [-100, 1000]
    exp_nav = 10.0 - 9.0 * sign  # retry improves by +1, fee -1 -> net 0 on NAV
    got = {
        "fills": retry_fills,
        "all_unreserved": all(r["reserved"] == 0 for r in _rows(out, "account.terminal_balances")),
        "funding": fund_amts,
        "nav": round(float(_pool(out)["nav"]), 6),
        "denied_reason": "MAINTENANCE_MANDATE_CHANGED" in out.native.order_execution.report_reasons,
    }
    exp = {
        "fills": exp_fills,
        "all_unreserved": True,
        "funding": exp_fund,
        "nav": round(exp_nav, 6),
        "denied_reason": denied,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    check_restore(out, full, _build_flip(first, rate, horizon=cut))
    mut = deepcopy(got)
    mut["nav"] += 1.0
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"first": first, "rate": rate, "cut": cut},
        "clock": {"first_miss": 24, "funding_at": 24, "retry_mandate": 25, "retry_quote": 27, "cut": cut},
        "got": got,
        "exp": exp,
        "fills": retry_fills,
        "raw_row_count": len(retry_fills),
        "raw_total_lots": sum(r[2] for r in retry_fills),
        "branch_evidence": {"denied": denied, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("first", [0, 7])
def test_ag596b_h1b_funding_sign_flip_changes_retry(request, first: int):
    r_deb = _build_flip(first, "0.01")
    r_crd = _build_flip(first, "-0.01")
    assert r_deb.financial.carry_bundle.events != r_crd.financial.carry_bundle.events
    o_deb, o_crd = run_hedge(r_deb), run_hedge(r_crd)
    f_deb = [r["order_id"] for r in fills(o_deb) if r["order_id"] >= 301]
    f_crd = [r["order_id"] for r in fills(o_crd) if r["order_id"] >= 301]
    assert f_deb == [304] and f_crd == []
    got = {"debit_fills": f_deb, "credit_fills": f_crd}
    exp = {"debit_fills": [304], "credit_fills": []}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"first": first},
        "clock": {"funding_flip": ["0.01", "-0.01"]},
        "got": got,
        "exp": exp,
        "fills": [[304, 1]],
        "raw_row_count": 1,
        "raw_total_lots": 1,
        "branch_evidence": {"retry_flipped": True},
    })


@pytest.mark.parametrize("first", [0, 7])
def test_ag596b_h2_regression_depth0_no_funding_retries(request, first: int):
    out = run_hedge(race(first=first, depth=0, improvement=1, retry_quote=True, funding=False))
    got_fills = [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in fills(out) if r["order_id"] >= 301]
    assert got_fills == [[304, 1]] and round(float(_pool(out)["nav"]), 6) == 10.0
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"first": first, "inherited_from": "test_delayed_hedge_pool_race.py"},
        "clock": {"regression": "depth0_retry"},
        "got": {"fills": got_fills, "nav": float(_pool(out)["nav"])},
        "exp": {"fills": [[304, 1]], "nav": 10.0},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": 1,
        "branch_evidence": {"inherited": True},
    })


@pytest.mark.parametrize("rate", ["0.01", "-0.01"])
def test_ag596b_h3_no_retry_quote_guard(request, rate: str):
    out = run_hedge(_build_flip(0, rate, retry_quote=False))
    got_fills = [r["order_id"] for r in fills(out) if r["order_id"] >= 301]
    assert got_fills == [] and all(r["reserved"] == 0 for r in _rows(out, "account.terminal_balances"))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"rate": rate, "retry_quote": False},
        "clock": {"guard": "no_retry_quote"},
        "got": {"fills": got_fills, "all_unreserved": True},
        "exp": {"fills": [], "all_unreserved": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": True},
    })
