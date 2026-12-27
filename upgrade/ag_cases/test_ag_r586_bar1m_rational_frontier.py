"""AG586. bar1m rational frontier."""
from __future__ import annotations

from copy import deepcopy
import json
from math import ceil
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand

from tests.q12116.test_bar1m_rational_frontier import prices, visit
from tests.q12116.test_oma_bar1m_lifecycle import (
    AMENDED,
    C3,
    ORDER,
    PRE_RECEIPT,
    RECEIPT,
    UPDATE,
    ZERO,
    amend,
    balances,
    execute,
    fill_rows,
    lifecycle_request,
    observed_update,
    schedule,
)
from tests.q12116.test_oma_bar1m_modeled_suffix import sell_actor, suffix_request
from tests.q12116.test_oma_bar1m_multi_close import fill_facts
from tests.q12116.test_oma_bar1m_public_close import endpoint

SEED = 20261586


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
            "round": "AG586",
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


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("high,limit", [(110, 108), (113, 108)])
@pytest.mark.parametrize("shift", (-1, 1))
def test_ag586_h1a_cancel_rational_touch_frontier(
    request, feedback, path: str, high: int, limit: int, shift: int
):
    touch = visit(path, high, limit)
    effect = ceil(touch) + shift
    cancel = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER)
    submitted = schedule(cancel, effect, limit=limit)
    result, actor = execute(lifecycle_request(submitted), prices(path, high), submitted, feedback)
    hit = int(touch <= effect)
    actual_fills = [list(x) for x in fill_rows(result)]
    pre_quotes = sorted({int(q) for at, _, q in actor.trace if at == PRE_RECEIPT})
    got = {
        "fills": actual_fills,
        "cash": int(balances(result)[0, 0][0]),
        "base": int(balances(result)[0, 1][0]),
        "pre_quotes": pre_quotes,
    }
    exp = {
        "fills": [[1, limit, 1, int(C3), int(C3), int(RECEIPT)]] if hit else [],
        "cash": 20_000 + limit * hit,
        "base": 1 - hit,
        "pre_quotes": [20_000],
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    assert balances(result)[0, 0] == (20_000 + limit * hit, *ZERO[1:])
    mut = deepcopy(got)
    mut["cash"] += 1
    assert _first_diff(mut, exp) == "root.cash"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": str(feedback), "path": path, "high": high, "limit": limit, "shift": shift},
        "clock": {"touch_num": int(touch.numerator), "touch_den": int(touch.denominator), "effect": int(effect)},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"hit": bool(hit), "mut_check": "root.cash"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_ag586_h1b_peak_shift_invariance_past_effect(request, feedback, path: str):
    effect = int(C3) - 1
    cancel = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER)
    submitted = schedule(cancel, effect, limit=108)
    m_lo, m_hi = prices(path, 113), prices(path, 115)
    assert m_lo.execution_minutes.rows[0].to_dict()["payload"]["high"] != m_hi.execution_minutes.rows[0].to_dict()["payload"]["high"]
    r_lo, _ = execute(lifecycle_request(submitted), m_lo, submitted, feedback)
    r_hi, _ = execute(lifecycle_request(submitted), m_hi, submitted, feedback)
    g_lo = {"fills": [list(x) for x in fill_rows(r_lo)], "cash": int(balances(r_lo)[0, 0][0])}
    g_hi = {"fills": [list(x) for x in fill_rows(r_hi)], "cash": int(balances(r_hi)[0, 0][0])}
    assert _first_diff(g_lo, g_hi) is None
    mut = deepcopy(g_lo)
    mut["cash"] += 1
    assert _first_diff(mut, g_hi) == "root.cash"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"feedback": str(feedback), "path": path},
        "clock": {"highs": [113, 115], "effect": effect},
        "got": g_lo,
        "exp": g_hi,
        "fills": g_lo["fills"],
        "raw_row_count": len(g_lo["fills"]),
        "raw_total_lots": sum(r[2] for r in g_lo["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.cash"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag586_h2_regression_turning_point_arrival(request, feedback):
    arrival = int(visit("OHLC", 113, 113))
    result = endpoint().simulate(
        financial_request=suffix_request(arrival),
        market_inputs=prices("OHLC", 113),
        strategy=sell_actor(arrival, price=113),
        feedback_policy=feedback,
    )
    facts = fill_facts(result)
    assert facts == []
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"feedback": str(feedback)},
        "clock": {"arrival": arrival},
        "got": {"fill_count": len(facts)},
        "exp": {"fill_count": 0},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("shift", (-1, 0))
def test_ag586_h3_amend_turning_point_guard(request, shift: int):
    arrival = int(visit("OHLC", 113, 113)) + shift
    submitted = schedule(amend(price=113), arrival, limit=114)
    result, actor = execute(lifecycle_request(submitted), prices("OHLC", 113), submitted, FEEDBACK_POLICIES[0])
    observed_update(result, actor, submitted, AMENDED, revision=2, filled=0, working=1)
    actual_fills = [list(x) for x in fill_rows(result)]
    exp_hit = int(shift < 0)
    assert len(actual_fills) == exp_hit
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"shift": shift},
        "clock": {"guard": "turning_point_no_inherit"},
        "got": {"fill_count": len(actual_fills)},
        "exp": {"fill_count": exp_hit},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"guard": "inherit_blocked" if shift == 0 else "strictly_before_hit"},
    })
