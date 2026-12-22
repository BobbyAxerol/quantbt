"""AG551. depth quote fok 1lot shift and ioc."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.liquidity_q12109.test_public_depth import book_event, fills, place

from tests.q12116.test_depth_quote_fok_residual import _audited, _request, _run

SEED = 20261551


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
            "round": "AG551",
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


def _measure(res):
    fls = [[int(o), int(p), int(l)] for o, p, l in fills(res)]
    rows = res.financial_audit_page("account.terminal_balances", 0)["rows"]
    liq = res.native.order_execution.liquidity
    cnt = int(dict(zip(liq.counter_names, liq.counters, strict=True))["lots_consumed"])
    fees = [int(r["count"]) for r in res.financial_audit_page("account.fees", 0)["rows"]]
    return {
        "fills": fls,
        "cash_avail": int(rows[0]["available"]),
        "cash_res": int(rows[0]["reserved"]),
        "base_avail": int(rows[1]["available"]),
        "fees": fees,
        "lots_consumed": cnt,
    }


def _oracle(unit: str, levels, fee: int, budget_extra: int):
    # Base budget is 200 + 2*fee; trailing IOC (order 11) asks for 1 lot @ limit 101.
    # For quote_notional, fees are paid ON TOP of the quote budget.
    # For quote_fee_inclusive, per-fill minimum_count fees are deducted FROM the budget.
    budget = 200 + 2 * fee + budget_extra
    q1 = levels[0][1]
    if q1 == 2:
        # Both lots sit at 100 in a single fill row.
        req = 200 + (fee if unit == "quote_fee_inclusive" else 0)
        assert budget >= req
        fls = [[10, 100, 2], [11, 101, 1]]
        cost = 200 + 101 + 2 * fee
        fees = [fee, fee] if fee else []
    else:
        # ((100, 1), (101, 4)): 2 lots span TWO fill rows (1@100 + 1@101).
        req = 201 + (2 * fee if unit == "quote_fee_inclusive" else 0)
        if budget < req:
            # Insufficient budget for 2nd lot (or its fee) -> FOK cancels, IOC buys 1@100.
            fls = [[11, 100, 1]]
            cost = 100 + fee
            fees = [fee] if fee else []
        else:
            fls = [[10, 100, 1], [10, 101, 1], [11, 101, 1]]
            cost = 100 + 101 + 101 + 3 * fee
            fees = [fee, fee, fee] if fee else []
    total_lots = sum(x[2] for x in fls)
    return {
        "fills": fls,
        "cash_avail": 20000 - cost,
        "cash_res": 0,
        "base_avail": total_lots,
        "fees": fees,
        "lots_consumed": total_lots,
    }


@pytest.mark.parametrize("unit", ["quote_notional", "quote_fee_inclusive"])
@pytest.mark.parametrize("fee", [0, 1])
@pytest.mark.parametrize("levels", [((100, 2), (101, 3)), ((100, 1), (101, 4))])
@pytest.mark.parametrize("budget_extra", [0, 1, 2])
def test_ag551_h1a_quote_fok_lot_shift_and_trailing_ioc(
    request, unit: str, fee: int, levels, budget_extra: int
):
    budget = 200 + 2 * fee + budget_extra
    raw = _request(unit, budget, levels, fee=fee, tif="fok")
    b = raw.order_bundle
    # Allow trailing IOC (order 11) to hit up to 101 so it fills remaining level 2 when level 1 is consumed!
    ioc = replace(b.scheduled_commands[1], command=replace(b.scheduled_commands[1].command, price_ticks=101))
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(b.scheduled_commands[0], ioc)))
    got = _measure(_run(raw))
    exp = _oracle(unit, levels, fee, budget_extra)
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    mut = deepcopy(got)
    mut["cash_avail"] += 1
    assert _first_diff(mut, exp) == "root.cash_avail"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"unit": unit, "fee": fee, "levels": [list(x) for x in levels], "budget_extra": budget_extra},
        "clock": {"fok_at": 2, "ioc_at": 3},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(r[2] for r in got["fills"]),
        "branch_evidence": {"total_depth_fixed": 5, "mut_check": "root.cash_avail"},
    })


@pytest.mark.parametrize("unit", ["quote_notional", "quote_fee_inclusive"])
@pytest.mark.parametrize("budget_extra", [0, 1])
def test_ag551_h1b_future_book_divergence_invariance(request, unit: str, budget_extra: int):
    def build(future_px: int):
        raw = _request(unit, 200 + 2 + budget_extra, ((100, 1), (101, 4)), fee=1, tif="fok")
        b = raw.order_bundle
        ev = (*b.liquidity_bundle.events, book_event(2, 10, epoch=1, previous=1, kind="absolute", levels=((-1, future_px, 5),)))
        return replace(raw, order_bundle=replace(b, liquidity_bundle=replace(b.liquidity_bundle, events=ev)))

    r_lo = build(105)
    r_hi = build(120)
    assert r_lo.order_bundle.liquidity_bundle.events[-1].levels != r_hi.order_bundle.liquidity_bundle.events[-1].levels
    got_lo = _measure(_run(r_lo))
    got_hi = _measure(_run(r_hi))
    assert _first_diff(got_lo, got_hi) is None
    mut = deepcopy(got_lo)
    mut["lots_consumed"] += 1
    assert _first_diff(mut, got_hi) == "root.lots_consumed"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"unit": unit, "budget_extra": budget_extra},
        "clock": {"future_book_at": 10},
        "got": got_lo,
        "exp": got_hi,
        "fills": got_lo["fills"],
        "raw_row_count": len(got_lo["fills"]),
        "raw_total_lots": sum(r[2] for r in got_lo["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.lots_consumed"},
    })


@pytest.mark.parametrize("unit", ["quote_notional", "quote_fee_inclusive"])
def test_ag551_h2_regression_fok_dust(request, unit: str):
    fee = 1
    raw = _request(unit, 202, ((100, 1), (101, 4)), fee=fee, tif="ioc")
    got = _measure(_run(raw))
    # IOC control at budget=202, fee=1, depth 1@100 + 4@101:
    # - quote_notional: 201 <= 202 -> IOC buys 1@100 + 1@101, trailing IOC buys 1@100? Wait: trailing IOC limit=100, no 100 left!
    # - quote_fee_inclusive: 1@100+1=101, 1@101+1=102 > 101 left -> IOC buys 1@100, trailing IOC buys 1@100? Wait: no 100 left!
    exp_fills = [[10, 100, 1], [10, 101, 1]] if unit == "quote_notional" else [[10, 100, 1]]
    assert got["fills"] == exp_fills
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"unit": unit, "fee": fee, "tif": "ioc"},
        "clock": {"regression": "ioc_control_quote_unit_fee_split"},
        "got": got,
        "exp": {"fills": exp_fills},
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(r[2] for r in got["fills"]),
        "branch_evidence": {"regression": True, "ioc_control": True},
    })


@pytest.mark.parametrize("cap,exp_fok", [(2, False), (1000, True)])
def test_ag551_h3_order_lot_cap_guard(request, cap: int, exp_fok: bool):
    raw = _request("quote_notional", 350, ((100, 4),), cap=cap, fee=0, tif="fok")
    got = _measure(_run(raw))
    has_fok = any(o == 10 for o, _, _ in got["fills"])
    assert has_fok == exp_fok
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"cap": cap},
        "clock": {"guard": "order_lot_cap"},
        "got": {"has_fok": has_fok},
        "exp": {"has_fok": exp_fok},
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(r[2] for r in got["fills"]),
        "branch_evidence": {"guard": True},
    })
