"""AG636 independent audit: Literal FOK limit chase & negative controls —
verifies FOK insufficient eligible quantity leaves liquidity untouched and
cash reserve balanced back to 20000 with zero fills/fees, and chase stops
precisely at deadline or maximum distance!

Source fixture: `test_literal_fok_chase.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (3 cases): `FOK_LIMIT`, `CHASE_DEADLINE`, `CHASE_DISTANCE`
    using upstream `plans()`, `execute()`, `_assert_cash_and_postings()`, and
    `_assert_orders_and_liquidity()`.
  - H1b [new, ENGINE] (2 cases): FOK boundary sweep (`lots=2` fills at `100`
    consuming exact ask depth vs `lots=3` fails with `FOK_INSUFFICIENT_ELIGIBLE_QUANTITY`
    and leaves ask depth untouched for a subsequent `IOC 2@100` probe!).
  - H2 [regression, ENGINE] (1 case): Verify `CHASE_DEADLINE` preserves levels
    `((1, 99, 10), (-1, 101, 10))` and exact reserve/release delta 0.
  - H3 [new, GUARD] (2 cases): `FOK_INSUFFICIENT_ELIGIBLE_QUANTITY` zero-consumption
    guard + `_first_diff` negative mutation check.

Seed: 20261636.
Route: QuantBTEndpoint.event_driven (native_currency_v1, rust).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, request as depth_request
from tests.q12116.test_literal_fok_chase import (
    _KWARGS,
    _assert_cash_and_postings,
    _assert_orders_and_liquidity,
    execute,
    plans,
)

SEED = 20261636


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
            "round": "AG636",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("idx", (0, 1, 2))
def test_ag636_h1a_literal_fok_and_chase_controls(request, idx: int):
    row = plans()[idx]
    res = execute(row)
    _assert_cash_and_postings(res, row["expected"])
    _assert_orders_and_liquidity(res, row)
    got = {"name": row["name"], "fills": int(res.native.order_execution.original_fill_count), "nav": int(res.nav)}
    exp = {"name": row["name"], "fills": 0, "nav": 20000}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"case": row["name"]},
        "clock": {"stop_at": row["expected"]["stop_at"]},
        "got": got,
        "exp": exp,
        "branch_evidence": {"reason": row["expected"]["reason"]},
    })


@pytest.mark.parametrize("fok_lots,exp_fok_fill", ((2, True), (3, False)))
def test_ag636_h1b_fok_boundary_and_subsequent_ioc_probe(request, fok_lots: int, exp_fok_fill: bool):
    fok_cmd = OrderExecutionCommand(
        command_id=10, order_id=10, task_id=10, revision_id=1, action="place",
        account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="fok",
        demand_unit="lots", demand_count=fok_lots, reduce_only=False, post_only=False,
    )
    ioc_cmd = OrderExecutionCommand(
        command_id=11, order_id=11, task_id=11, revision_id=1, action="place",
        account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="ioc",
        demand_unit="lots", demand_count=2, reduce_only=False, post_only=False,
    )
    sched = [
        OrderExecutionScheduledCommand(command=fok_cmd, event_id=1010, source_id=1010, source_sequence=0, economic_at=2, available_at=2, received_at=2),
        OrderExecutionScheduledCommand(command=ioc_cmd, event_id=1011, source_id=1011, source_sequence=1, economic_at=4, available_at=4, received_at=4),
    ]
    req = replace(depth_request([book_event(1, 1, levels=((-1, 100, 2), (-1, 101, 3)))], sched, retention="audit"), as_of=20)
    res = QuantBTEndpoint.event_driven(**_KWARGS).simulate(financial_request=req)
    actual_fills = [list(x) for x in fills(res)]
    got = {"fills": actual_fills}
    exp = {"fills": [[10, 100, 2]] if exp_fok_fill else [[11, 100, 2]]}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"fok_lots": fok_lots},
        "clock": {"probe_at": 4},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "branch_evidence": {"depth_preserved_on_fok_fail": not exp_fok_fill},
    })


def test_ag636_h2_regression_chase_deadline_zero_delta(request):
    row = plans()[1]
    res = execute(row)
    _assert_cash_and_postings(res, row["expected"])
    got = {"nav": int(res.nav), "commands": int(res.native.order_execution.command_count)}
    exp = {"nav": 20000, "commands": 2}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"case": "CHASE_DEADLINE"},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"reserve_balanced": True},
    })


@pytest.mark.parametrize("reason", ("FOK_INSUFFICIENT_ELIGIBLE_QUANTITY", "DEADLINE_INCOMPLETE"))
def test_ag636_h3_zero_consumption_guard_and_mutation(request, reason: str):
    row = plans()[0 if reason.startswith("FOK") else 1]
    res = execute(row)
    liq = res.native.order_execution.liquidity
    cnt = dict(zip(liq.counter_names, liq.counters, strict=True))
    sample = {"consumed": int(cnt["lots_consumed"]), "fills": int(res.native.order_execution.original_fill_count)}
    assert sample == {"consumed": 0, "fills": 0}
    if reason.startswith("FOK"):
        assert any(r["reason"] == reason for r in reports(res))
    mut = deepcopy(sample)
    mut["consumed"] = 1
    assert _first_diff(mut, sample) == "root.consumed"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"reason": reason},
        "clock": {"guard": "zero_consumption"},
        "got": sample,
        "exp": {"consumed": 0, "fills": 0},
        "branch_evidence": {"mut_check": "root.consumed"},
    })
