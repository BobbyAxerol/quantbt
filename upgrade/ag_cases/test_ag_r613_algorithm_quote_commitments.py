"""AG613 independent audit: Algorithm quote commitments, split minimum fees,
exact 1-unit quote boundary vs peer cash eligibility, and chase reprice cap!

Source fixture: `test_algorithm_quote_commitments.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (24 cases): `unit in ("quote_notional", "quote_fee_inclusive")`
    x `fee in (1, 3)` x `offset in (-1, 0, 1)` x `split in (True, False)`.
    Independent oracle checks exact fee boundary vs lot exhaustion, working
    remainder, fills, fees, balances, and NAV across batch and restart.
  - H1b [new, ENGINE] (8 cases): `unit in UNITS` x `fee in (1, 3)` x
    `short in (0, 1)` at `at=5, cut=3` verifying peer order 17 uses only
    genuinely free cash and rejects with `INSUFFICIENT_NATIVE_CURRENCY` when
    short by 1 quote unit.
  - H2 [regression, ENGINE] (2 cases): `chase_reprice_preserves_consumed_lots`
    for `px in (98, 101)` (`unit="quote_fee_inclusive", fee=3, cap=3, cut=6`).
  - H3 [new, GUARD] (2 cases): `twap_new_child_gets_only_released_quote`
    for `delay in (0, 10)` (`unit="quote_fee_inclusive", fee=1, cut=4`),
    verifying child command timing and exact `demand_count`.

Seed: 20261613.
Route: native order algorithms (quote commitments).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import (
    balances,
    commands,
    opportunity,
    orders,
    reports,
)
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_algorithm_quote_commitments import (
    UNITS,
    bid,
    both,
    buy,
    reconcile,
    trade,
)

SEED = 20261613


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
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG613",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": rec.get("exits", []),
            "raw_row_count": rec.get("raw_row_count", 0),
            "raw_total_lots": rec.get("raw_total_lots", 0),
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("fee", [1, 3])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("split", [True, False])
def test_ag613_h1a_exact_fee_boundary_vs_split(
    request, unit: str, fee: int, offset: int, split: bool
):
    target = (
        200
        + ((2 if split else 1) * fee if unit == "quote_fee_inclusive" else 0)
        + offset
    )
    pulses = (
        (opportunity(1, 3, 1), opportunity(2, 4, 1))
        if split
        else (opportunity(1, 3, 2),)
    )
    raw = buy(unit, target, 8, fee, pulses=pulses)
    n = 1 if offset < 0 else 2
    expected = [(100, 100, 1)] * n if split else [(100, 100, n)]
    spent = 100 * n + (len(expected) * fee if unit == "quote_fee_inclusive" else 0)
    batch, restored = both(raw, 3, 9)
    for out in (batch, restored):
        row = reconcile(out, unit, target, fee, expected, 0)
        assert row["actual_filled_count"] == spent
    (order,) = orders(restored)
    actual_fills = [list(r) for r in fills(restored)]
    got = {
        "fills": actual_fills,
        "working": int(order["working"]),
        "nav": int(restored.nav),
        "cash_avail": int(balances(restored)[0, 0][0]),
    }
    paid = sum(px * q + fee for _, px, q in expected)
    exp = {
        "fills": [list(r) for r in expected],
        "working": target - spent,
        "nav": 20000 - paid + n * 100,
        "cash_avail": 20000 - paid,
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["working"] += 1
    assert _first_diff(mut, exp) == "root.working"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"unit": unit, "fee": fee, "offset": offset, "split": split},
        "clock": {"target": target, "cut": 3},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.working"},
    })


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("fee", [1, 3])
@pytest.mark.parametrize("short", [0, 1])
def test_ag613_h1b_peer_quote_dust_boundary(
    request, unit: str, fee: int, short: int
):
    each = 100 + fee
    opening = 3 * each - short
    raw = buy(
        unit,
        505,
        2,
        fee,
        books=(bid(), trade(2, 3, 2), trade(3, 5, 4)),
        chase=True,
        rival=True,
        opening=opening,
    )
    batch, restored = both(raw, 3, 5)
    expected = [(100, 100, 1), (100, 100, 1)] + ([(17, 100, 1)] if not short else [])
    for out in (batch, restored):
        reconcile(out, unit, 505, fee, expected, 0, opening)
    rejected = [
        int(r["order_id"])
        for r in reports(restored)
        if r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
    ]
    actual_fills = [list(r) for r in fills(restored)]
    got = {"fills": actual_fills, "rejected_peers": rejected}
    exp = {"fills": [list(r) for r in expected], "rejected_peers": [17] if short else []}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["rejected_peers"].append(99)
    assert _first_diff(mut, exp) != None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"unit": unit, "fee": fee, "short": short},
        "clock": {"opening": opening, "cut": 3},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.rejected_peers"},
    })


@pytest.mark.parametrize("px", [98, 101])
def test_ag613_h2_regression_chase_reprice_cap(request, px: int):
    events = (bid(), trade(2, 3, 2), bid(3, 6, px), trade(4, 9, 5, px))
    raw = buy("quote_fee_inclusive", 505, 3, 3, books=events, chase=True)
    batch, restored = both(raw, 6, 11)
    expected = [(100, 100, 1), (100, px, 2)]
    for out in (batch, restored):
        reconcile(out, "quote_fee_inclusive", 505, 3, expected, 0)
    (order,) = orders(restored)
    actual_fills = [list(r) for r in fills(restored)]
    assert (order["revision_id"], order["working"]) == (3, 0)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"px": px},
        "clock": {"regression": "chase_reprice_cap"},
        "got": {"fills": actual_fills, "revision_id": int(order["revision_id"])},
        "exp": {"fills": [list(r) for r in expected], "revision_id": 3},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("delay", [0, 10])
def test_ag613_h3_twap_released_quote_delay_guard(request, delay: int):
    target = 403
    raw = buy(
        "quote_fee_inclusive",
        target,
        2,
        1,
        delay=delay,
        books=(bid(), trade(2, 3, 2), trade(3, 4, 1), trade(4, 16, 4)),
    )
    batch, restored = both(raw, 4, 29)
    for out in (batch, restored):
        row = reconcile(
            out, "quote_fee_inclusive", target, 1, [(100, 100, 1), (100, 100, 1), (101, 100, 2)], 0
        )
        assert row["known_filled_count"] == target
    actual_cmds = [
        [int(c["order_id"]), int(c["requested_at"]), None if c["demand_count"] is None else int(c["demand_count"])]
        for c in commands(restored)
    ]
    exp_cmds = [[100, 2, target]]
    if delay == 10:
        exp_cmds.append([100, 12, None])
    exp_cmds.append([101, max(12, 4 + delay), 201])
    if delay == 10:
        exp_cmds.append([101, 24, None])
    actual_fills = [list(r) for r in fills(restored)]
    assert _first_diff(actual_cmds, exp_cmds) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"delay": delay},
        "clock": {"guard": "twap_released_quote"},
        "got": {"commands": actual_cmds},
        "exp": {"commands": exp_cmds},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"guard": f"delay:{delay}"},
    })
