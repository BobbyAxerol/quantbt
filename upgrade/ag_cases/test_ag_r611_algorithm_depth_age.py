"""AG611 independent audit: Algorithm depth age, price-rank clock retention,
and partial chase cancel/amend across reference expiry!

Source fixture: `test_algorithm_depth_age.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (24 cases): `side in (1, -1)` x `rank in (1, 2)` x
    `locus in ("client", "native")` x `observed in (3, 4, 5)` with `received=6`
    on `price_rank_keeps_its_clock_when_only_the_tail_updates`. Independent
    oracle verifies renewing rank 2 only resets the tail clock, exact age,
    fill count, reference trace, and liquidity counter.
  - H1b [new, ENGINE] (4 cases): `locus in ("client", "native")` x
    `received in (6, 8)` at `side=1, rank=2, observed=3` reversing update
    receipt vs command clock at t=7. Client misses late receipt (stale, 0
    fills) while native renews immediately.
  - H2 [regression, ENGINE] (2 cases): `chasing(observed, "client", 6, False)`
    for `observed in (3, 4)` warm vs cold at `cut=8`.
  - H3 [new, GUARD] (2 cases): `observed in (3, 4)` with `resolve="decision"`
    checking `REFERENCE_STALE_OR_UNAVAILABLE` with zero commands/fills on
    stale vs 1 fill on fresh.

Seed: 20261611.
Route: native order algorithms (depth age).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_algorithms import AlgorithmBbo
from tests.algorithms_q12110.test_q12110_public import (
    book,
    commands,
    orders,
    reference,
    reports,
    request as make_request,
    run,
    task,
    template,
)
from tests.liquidity_q12109.test_public_depth import book_event, fills
from tests.q12116.test_algorithm_depth_age import cash, chasing, policy, references
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_order_funding_collisions import restart

SEED = 20261611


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
            "round": "AG611",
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


def _run_rank(side: int, rank: int, locus: str, received: int, observed: int):
    first = replace(
        book(1, 5, bids=((99, 3), (98, 3)), asks=((100, 3), (101, 3))),
        economic_at=observed,
    )
    update = book_event(
        2,
        6,
        previous=1,
        kind="absolute",
        levels=((-1, 101, 4), (1, 98, 4)),
        received=received,
    )
    spec = task(
        AlgorithmBbo(reference=reference(level=rank, maximum_age_ns=3)),
        locus=locus,
        starts_at=7,
        submit_at=7,
        place=template(side=side, demand_count=1),
    )
    return run(make_request(spec, books=(first, update), base=2))


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("rank", [1, 2])
@pytest.mark.parametrize("locus", ["client", "native"])
@pytest.mark.parametrize("observed", [3, 4, 5])
def test_ag611_h1a_rank_clock_tail_update(
    request, side: int, rank: int, locus: str, observed: int
):
    received = 6
    out = _run_rank(side, rank, locus, received, observed)
    renewed = rank == 2 and (locus == "native" or received <= 7)
    age = 7 - (6 if renewed else observed)
    best = 100 if side == 1 else 99
    fresh = age <= 3
    actual_fills = [list(r) for r in fills(out)]
    actual_refs = [list(r) for r in references(out)]
    got = {
        "fills": actual_fills,
        "refs": actual_refs,
        "counter": int(out.native.order_execution.liquidity.counters[3]),
    }
    exp = {
        "fills": [[100, best, 1]] if fresh else [],
        "refs": [[7, best + side * (rank - 1), 6 if renewed else 5, age]] if fresh else [],
        "counter": int(fresh),
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["counter"] += 1
    assert _first_diff(mut, exp) == "root.counter"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "rank": rank, "locus": locus, "observed": observed},
        "clock": {"decision_at": 7, "received": received},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.counter"},
    })


@pytest.mark.parametrize("locus", ["client", "native"])
@pytest.mark.parametrize("received", [6, 8])
def test_ag611_h1b_receipt_vs_command_order(request, locus: str, received: int):
    out = _run_rank(1, 2, locus, received, 3)
    renewed = locus == "native" or received <= 7
    age = 7 - (6 if renewed else 3)
    fresh = age <= 3
    actual_fills = [list(r) for r in fills(out)]
    actual_refs = [list(r) for r in references(out)]
    reasons = list(out.native.order_execution.algorithms.reasons)
    got = {"fills": actual_fills, "refs": actual_refs, "fresh": bool(actual_fills)}
    exp = {
        "fills": [[100, 100, 1]] if fresh else [],
        "refs": [[7, 101, 6, 1]] if fresh else [],
        "fresh": fresh,
    }
    assert _first_diff(got, exp) is None
    if not fresh:
        assert reasons == ["REFERENCE_STALE_OR_UNAVAILABLE"]
    mut = deepcopy(got)
    mut["fresh"] = not mut["fresh"]
    assert _first_diff(mut, exp) == "root.fresh"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"locus": locus, "received": received},
        "clock": {"decision_at": 7, "received": received},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.fresh", "reasons": reasons},
    })


@pytest.mark.parametrize("observed", [3, 4])
def test_ag611_h2_regression_chase_expiry_restart(request, observed: int):
    raw = chasing(observed, "client", 6, False)
    full = _audited(raw, 15)
    warm = _simulate(full)
    cold = restart(_audited(raw, 8), full)
    amend = 7 - observed <= 3
    expected = [[100, 99, 1], [100, 99, 1]] + ([[100, 100, 1]] if amend else [])
    actual_warm = [list(r) for r in fills(warm)]
    actual_cold = [list(r) for r in fills(cold)]
    assert actual_cold == actual_warm == expected
    assert commands(cold) == commands(warm)
    assert reports(cold) == reports(warm)
    (order_w,) = orders(warm)
    got_cash = [list(x) for x in cash(cold)]
    exp_cash = [[20000 - sum(px + 1 for _, px, _ in expected), 0], [len(expected), 0]]
    assert got_cash == exp_cash
    assert (order_w["price_ticks"], order_w["revision_id"]) == ((100, 3) if amend else (99, 1))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"observed": observed},
        "clock": {"cut": 8, "amend": amend},
        "got": {"fills": actual_cold, "cash": got_cash},
        "exp": {"fills": expected, "cash": exp_cash},
        "fills": actual_cold,
        "raw_row_count": len(actual_cold),
        "raw_total_lots": sum(r[2] for r in actual_cold),
        "branch_evidence": {"regression": True, "revision": int(order_w["revision_id"])},
    })


@pytest.mark.parametrize("observed", [3, 4])
def test_ag611_h3_stale_decision_guard(request, observed: int):
    ref = reference(maximum_age_ns=3, resolve="decision")
    spec = task(
        policy("bbo", ref),
        locus="client",
        starts_at=7,
        submit_at=9,
        place=template(side=1, demand_count=1),
        deadline_at=14,
    )
    delayed = replace(book(1, 6), economic_at=observed)
    out = run(charged(make_request(spec, books=(delayed,), base=2), 1))
    fresh = 7 - observed <= 3
    actual_fills = [list(r) for r in fills(out)]
    cmd_count = len(commands(out))
    reasons = list(out.native.order_execution.algorithms.reasons)
    got = {"fills": actual_fills, "cmd_count": cmd_count, "stale_reason": "REFERENCE_STALE_OR_UNAVAILABLE" in reasons}
    exp = {"fills": [[100, 100, 1]] if fresh else [], "cmd_count": int(fresh), "stale_reason": not fresh}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"observed": observed},
        "clock": {"guard": "stale_reference"},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"guard": "REFERENCE_STALE_OR_UNAVAILABLE", "reasons": reasons},
    })
