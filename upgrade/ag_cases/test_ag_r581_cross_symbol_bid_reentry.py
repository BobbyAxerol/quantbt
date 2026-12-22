"""AG581. cross symbol bid reentry."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place

from tests.q12116.test_cross_symbol_bid_reentry import (
    CROSS,
    EDIT_PRINTS,
    NO_CASH,
    OPEN,
    PEER,
    assert_edit,
    ledger,
    scenario,
    transfer,
)
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261581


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
            "round": "AG581",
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


@pytest.mark.parametrize("at", [9, 10, 11, 12, 13])
@pytest.mark.parametrize("credit", [1, 101, 102])
def test_ag581_h1a_credit_amend_and_execution_cutoffs(request, at: int, credit: int):
    events = (
        transfer(71, 1, "request", (1, 0, 0, 102)),
        transfer(72, at, "credit", (71, credit)),
    )
    raw = scenario(cash=408, action=305, events=events, prints=EDIT_PRINTS)
    out = replay(raw, 8)
    accepted = credit == 102 and at <= 10
    seq = [OPEN, CROSS, PEER]
    if at <= 12:
        seq.append((10, 12, 2 if accepted else 1, 1))
    ledger(out, seq, cash=408, incoming=102, credited=credit)
    ack = assert_edit(out, 10, None if accepted else NO_CASH)
    got = {
        "accepted": ack["reason"] is None,
        "fills": [list(x) for x in fills(out)],
        "terminal_remainder": int(orders(out)[0]["terminal_remainder"]),
        "nav": int(out.nav),
    }
    paid = 100 + 101 + 100 + (100 * (2 if accepted else 1) if at <= 12 else 0)
    fees = 3 + 3 + 1 + (1 if at <= 12 else 0)
    total_lots = 1 + 1 + 1 + ((2 if accepted else 1) if at <= 12 else 0)
    exp = {
        "accepted": accepted,
        "fills": [[i, 101 if i == 12 else 100, n] for i, _, n, _ in seq],
        "terminal_remainder": 101 * int(at > 12),
        "nav": 408 + 1000 - paid - fees + 100 * total_lots,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"at": at, "credit": credit},
        "clock": {"cut": 8, "amend_at": 10, "exec_at": 12},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(x[2] for x in got["fills"]),
        "branch_evidence": {"mut_check": "root.nav"},
    })


@pytest.mark.parametrize("mode", ["credit_9", "credit_10", "late_13_14_a", "late_13_14_b"])
def test_ag581_h1b_invariance_across_nonbinding_credit(request, mode: str):
    if mode.startswith("credit_"):
        at = int(mode.split("_")[1])
        c1, c2 = 1, 101
        r1 = scenario(cash=408, action=305, events=(transfer(71, 1, "request", (1, 0, 0, 102)), transfer(72, at, "credit", (71, c1))), prints=EDIT_PRINTS)
        r2 = scenario(cash=408, action=305, events=(transfer(71, 1, "request", (1, 0, 0, 102)), transfer(72, at, "credit", (71, c2))), prints=EDIT_PRINTS)
    else:
        cred = 1 if mode.endswith("_a") else 101
        r1 = scenario(cash=408, action=305, events=(transfer(71, 1, "request", (1, 0, 0, 102)), transfer(72, 13, "credit", (71, cred))), prints=EDIT_PRINTS)
        r2 = scenario(cash=408, action=305, events=(transfer(71, 1, "request", (1, 0, 0, 102)), transfer(72, 14, "credit", (71, cred))), prints=EDIT_PRINTS)
    assert r1.carry_bundle != r2.carry_bundle
    o1, o2 = replay(r1, 8), replay(r2, 8)
    g1 = {"fills": [list(x) for x in fills(o1)], "rem": int(orders(o1)[0]["terminal_remainder"]), "reason": assert_edit(o1, 10, NO_CASH)["reason"]}
    g2 = {"fills": [list(x) for x in fills(o2)], "rem": int(orders(o2)[0]["terminal_remainder"]), "reason": assert_edit(o2, 10, NO_CASH)["reason"]}
    assert _first_diff(g1, g2) is None
    mut = deepcopy(g1)
    mut["rem"] += 1
    assert _first_diff(mut, g2) == "root.rem"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"mode": mode},
        "clock": {"cut": 8},
        "got": g1,
        "exp": g2,
        "fills": g1["fills"],
        "raw_row_count": len(g1["fills"]),
        "raw_total_lots": sum(x[2] for x in g1["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.rem"},
    })


@pytest.mark.parametrize("cash", [509, 510])
def test_ag581_h2_regression_rejected_grant_next_bid(request, cash: int):
    raw = scenario(cash=cash, prints=((11, 11, 3),))
    b = raw.order_bundle
    late = place(14, 9, price=100, lots=1, post_only=True)
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, late)))
    out = replay(raw, 9)
    funded = cash >= 510
    ledger(out, [OPEN, CROSS, (11, 11, 1, 1), (10 if funded else 14, 11, 1, 1)], cash=cash, held={14: 101} if funded else {})
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cash": cash},
        "clock": {"regression": "rejected_grant_next_bid"},
        "got": {"funded": funded, "fills": [list(x) for x in fills(out)]},
        "exp": {"funded": funded, "fills": [[10, 100, 1], [12, 101, 1], [11, 100, 1], [10 if funded else 14, 100, 1]]},
        "fills": [list(x) for x in fills(out)],
        "raw_row_count": 4,
        "raw_total_lots": 4,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("effect,exp_reason", [(8, "QUANTITY_MINIMUM"), (9, None)])
def test_ag581_h3_amend_quantity_minimum_guard(request, effect: int, exp_reason: str | None):
    raw = scenario(peer=False, effect=effect, action=204, prints=((11, 11, 1), (12, 12, 2)))
    out = replay(raw, 7)
    ack = assert_edit(out, effect, exp_reason)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"effect": effect},
        "clock": {"guard": exp_reason},
        "got": {"reason": ack["reason"]},
        "exp": {"reason": exp_reason},
        "fills": [list(x) for x in fills(out)],
        "raw_row_count": len(fills(out)),
        "raw_total_lots": sum(x[2] for x in fills(out)),
        "branch_evidence": {"guard": exp_reason or "accepted_control"},
    })
