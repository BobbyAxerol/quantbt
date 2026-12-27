"""AG501. Chase age and reserve while a price amendment is in flight."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import (
    book,
    commands,
    orders,
    reference,
    reports,
    request as alg_request,
    run as alg_run,
    task,
    template,
)
from tests.liquidity_q12109.test_public_depth import book_event, fills
from tests.q12116.test_algorithm_depth_age import cash, chasing, policy, references
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_order_funding_collisions import restart

SEED = 20261501


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def _chasing_with_tail(observed: int, cross: bool, *, tail_qty: int = 5):
    chase = policy("chase", reference(same_side=True, maximum_age_ns=3))
    spec = task(chase, locus="client", place=template(post_only=True), deadline_at=11)

    def trade(i, at, px, qty, *, previous=None):
        return book_event(
            i, at, kind="trade", trade_id=i, previous=i - 1 if previous is None else previous,
            aggressor_side=-1, price_ticks=px, lots=qty,
        )

    events = (
        book(1, 1, bids=((99, 1), (97, 3)), asks=((102, 5), (104, 3))),
        trade(2, 3, 99, 2),
        replace(
            book(3, 6, bids=((100, 1), (97, 3)), asks=((102, 5), (104, 3)), received_at=6),
            economic_at=observed,
        ),
        book_event(4, 8, previous=3, kind="absolute", levels=((1, 97, tail_qty), (-1, 104, tail_qty)), received=8),
        trade(5, 8, 99, 1, previous=4),
        book(6, 9, bids=((98 if cross else 100, 1), (97, tail_qty)), asks=((100 if cross else 102, 5), (104, tail_qty))),
        trade(7, 10, 99 if cross else 100, 1 if cross else 2, previous=6),
    )
    return charged(alg_request(spec, books=events, amend_latency=2, cancel_latency=2), 1)


@pytest.mark.parametrize("observed", [3, 4])
@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("at", [7, 8, 9])
def test_ag501_h1a_tail_update_while_amend_in_flight(
    request, observed: int, cross: bool, at: int
):
    raw = _chasing_with_tail(observed, cross, tail_qty=5)
    out = _simulate(_audited(raw, at))
    amend = observed == 4
    prices = [99]
    if at >= 8:
        prices.append(99)
    working = at < 9 if not amend else True
    limit = 100 if amend and not cross and at >= 9 else 99
    reserve = (5 - len(prices)) * (limit + 1) if working else 0
    exp_cash = [[20000 - sum(px + 1 for px in prices) - reserve, reserve], [len(prices), 0]]
    got_cash = [list(x) for x in cash(out)]
    assert got_cash == exp_cash

    full = _audited(raw, 15)
    warm = _simulate(full)
    cold = restart(_audited(raw, 8), full)
    assert fills(warm) == fills(cold)
    assert references(warm) == references(cold)
    exp_refs = [(2, 99, 1, 1)] + ([(7, 100, 6, 7 - observed)] if amend else [])
    assert references(warm) == exp_refs
    got_reasons = [r["reason"] for r in reports(warm) if r["reason"]]
    assert got_reasons == (["POST_ONLY_WOULD_TAKE"] if amend and cross else [])
    _record(
        {
            "round": "AG501",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"observed": observed, "cross": cross, "at": at, "tail_qty": 5},
            "clock": {"observed": observed, "amend_submit": 7, "tail_update": 8, "amend_effect": 9, "cut": 8},
            "currency": "quote_ticks_int",
            "got": {"cash_at": got_cash, "refs": [list(x) for x in references(warm)], "reasons": got_reasons},
            "exp": {"cash_at": exp_cash, "refs": [list(x) for x in exp_refs]},
        }
    )


@pytest.mark.parametrize("resolve", ["refresh", "arrival"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("observed", [3, 4])
def test_ag501_h1b_1ns_expiry_at_submit_and_arrival(
    request, resolve: str, side: int, observed: int
):
    start, submit, latency = (2, 7, 0) if resolve == "refresh" else (2, 2, 5)
    ref = reference(maximum_age_ns=3, resolve=resolve)
    spec = task(
        policy("bbo", ref), locus="native", starts_at=start, submit_at=submit,
        place=template(side=side, demand_count=1), deadline_at=14,
    )
    delayed = replace(book(1, 6), economic_at=observed)
    out = alg_run(charged(alg_request(spec, books=(delayed,), base=2, submit_latency=latency), 1))
    fresh = (7 - observed) <= 3
    px = 100 if side == 1 else 99
    exp_fills = [(100, px, 1)] if fresh else []
    got_fills = list(fills(out))
    assert got_fills == exp_fills
    exp_refs = [(7, px, 6, 7 - observed)] if fresh else []
    got_refs = list(references(out))
    assert got_refs == exp_refs
    got_alg_reasons = list(out.native.order_execution.algorithms.reasons)
    if not fresh:
        assert got_alg_reasons == ["REFERENCE_STALE_OR_UNAVAILABLE"]
    mutated = deepcopy([list(x) for x in got_refs])
    if mutated:
        mutated[0][3] += 1
        diff = _first_diff(mutated, [list(x) for x in exp_refs])
    else:
        diff = _first_diff(["OTHER"], got_alg_reasons)
    assert diff
    _record(
        {
            "round": "AG501",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"resolve": resolve, "side": side, "observed": observed, "max_age": 3},
            "clock": {"submit": submit, "latency": latency, "resolve_at": 7, "observed": observed},
            "currency": "quote_ticks_int",
            "got": {"fills": [list(x) for x in got_fills], "refs": [list(x) for x in got_refs], "alg_reasons": got_alg_reasons, "mutation_diff": diff},
            "exp": {"fresh": fresh, "fills": [list(x) for x in exp_fills]},
        }
    )


@pytest.mark.parametrize("observed", [3, 4])
def test_ag501_h2_regression_chase_expiry_cut8(request, observed: int):
    raw = chasing(observed, "client", 6, False)
    full = _audited(raw, 15)
    warm = _simulate(full)
    cold = restart(_audited(raw, 8), full)
    assert fills(cold) == fills(warm)
    exp_fills = [(100, 99, 1), (100, 99, 1)] + ([(100, 100, 1)] if observed == 4 else [])
    assert fills(warm) == exp_fills
    _record(
        {
            "round": "AG501",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"observed": observed, "cut": 8},
            "clock": {"cut": 8},
            "currency": "quote_ticks_int",
            "got": {"fills": [list(x) for x in fills(warm)]},
            "exp": {"fills": [list(x) for x in exp_fills]},
        }
    )


@pytest.mark.parametrize("guard", ["stale_arrival", "post_only_cross"])
def test_ag501_h3_guard_explicit_reasons(request, guard: str):
    if guard == "stale_arrival":
        ref = reference(maximum_age_ns=3, resolve="arrival")
        spec = task(policy("bbo", ref), locus="native", starts_at=2, submit_at=2, place=template(side=1, demand_count=1), deadline_at=14)
        out = alg_run(charged(alg_request(spec, books=(replace(book(1, 6), economic_at=3),), base=2, submit_latency=5), 1))
        reasons = list(out.native.order_execution.algorithms.reasons)
        assert reasons == ["REFERENCE_STALE_OR_UNAVAILABLE"]
        got = {"alg_reasons": reasons}
        exp = {"reason": "REFERENCE_STALE_OR_UNAVAILABLE"}
    else:
        raw = _chasing_with_tail(4, True)
        out = _simulate(_audited(raw, 15))
        reasons = [r["reason"] for r in reports(out) if r["reason"] == "POST_ONLY_WOULD_TAKE"]
        assert reasons == ["POST_ONLY_WOULD_TAKE"]
        got = {"report_reasons": reasons}
        exp = {"reason": "POST_ONLY_WOULD_TAKE"}
    _record(
        {
            "round": "AG501",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "quote_ticks_int",
            "got": got,
            "exp": exp,
        }
    )
