"""AG502. Quote spending and fees of two TWAP children with a competing order."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_algorithms import AlgorithmSlicing
from tests.algorithms_q12110.test_q12110_public import (
    balances,
    commands,
    orders,
    reports,
    request as alg_request,
    scheduled,
    task,
    template,
)
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_algorithm_quote_commitments import (
    UNITS,
    bid,
    both,
    buy,
    depth,
    reconcile,
    trade,
)
from tests.q12116.test_literal_fok_chase import _records
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_depth_cash_path import charged

SEED = 20261502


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


def _twap_with_peer(unit: str, fee: int, delay: int, *, opening: int = 505):
    per_fee = fee if unit == "quote_fee_inclusive" else 0
    target = 400 + 3 * per_fee
    policy = AlgorithmSlicing(child_count=target, minimum_child_count=1, cadence_ns=10, twap=True)
    child = template(demand_unit=unit, demand_count=target, post_only=True)
    spec = task(policy, place=child, deadline_at=25)
    peer = template(command_id=17, order_id=17, task_id=17, demand_count=1, post_only=True)
    books = (bid(), trade(2, 3, 2), trade(3, 4, 1), trade(4, 16, 4))
    raw = charged(
        alg_request(spec, books=books, feedback_latency=delay, commands=(scheduled(peer, 5),)),
        fee,
    )
    (binding,) = raw.order_bundle.instruments
    bundle = replace(raw.order_bundle, instruments=(replace(binding, maximum_lots=2),))
    return replace(
        raw,
        opening_balances=((0, 0, (opening, 0, 0, 0, 0, 0, 0)), raw.opening_balances[1]),
        order_bundle=bundle,
    ), target, per_fee


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("fee", [1, 2])
@pytest.mark.parametrize("delay", [0, 10])
@pytest.mark.parametrize("cut", [4, 14])
def test_ag502_h1a_two_twap_children_and_peer_fee_boundary(
    request, unit: str, fee: int, delay: int, cut: int
):
    raw, target, per_fee = _twap_with_peer(unit, fee, delay, opening=505)
    for out in both(raw, cut, 29):
        # At t=3: child 100 fills 1@100. At t=4: child 100 fills 1@100 (total 2*(100+fee)).
        # At t=5: peer 17 posts 1@100 (reserves 100+fee).
        # Remaining free cash = 505 - 3*(100+fee) = 202 (fee=1) or 199 (fee=2).
        # At t=12/14: resting post-only children 101 & 102 require worst-case reserve 200+2*fee (202/204).
        # With fee=1: 202 >= 202 -> child 101 fills 2 lots + peer 17 fills 1 lot.
        # With fee=2: 199 < 204 -> children 101 & 102 are explicitly rejected with
        # INSUFFICIENT_NATIVE_CURRENCY (DEADLINE_INCOMPLETE); peer 17 fills 1 lot!
        got_fills = list(fills(out))
        got_rej = [r["order_id"] for r in reports(out) if r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"]
        got_alg_reasons = list(out.native.order_execution.algorithms.reasons)
        if fee == 1:
            exp_fills = [(100, 100, 1), (100, 100, 1), (17, 100, 1), (101, 100, 2)]
            exp_rej = []
            # When delay=0 feedback arrives before deadline=25 -> KNOWN_TARGET_FILLED.
            # When delay=10 feedback for print 4 (t=16) arrives at t=26 > deadline=25 -> DEADLINE_INCOMPLETE.
            exp_alg_reasons = ["KNOWN_TARGET_FILLED"] if delay == 0 else ["DEADLINE_INCOMPLETE"]
        else:
            exp_fills = [(100, 100, 1), (100, 100, 1), (17, 100, 1)]
            exp_rej = [101, 102]
            exp_alg_reasons = ["DEADLINE_INCOMPLETE"]
        # Verify order-independent peer vs child 101 fill count, explicit rejects, and exact cash ledger
        assert sorted(got_fills) == sorted(exp_fills)
        assert got_rej == exp_rej
        assert got_alg_reasons == exp_alg_reasons
        paid = sum(px * n + fee for _, px, n in got_fills)
        inv = sum(n for _, _, n in got_fills)
        cash = balances(out)
        assert cash[0, 0] == (505 - paid, 0, 0, 0, 0, 0, 0)
        assert cash[0, 1] == (inv, 0, 0, 0, 0, 0, 0)
        row, = _records(out.native.order_execution.algorithms, "task_values")
        spent = sum(px * n + per_fee for oid, px, n in got_fills if oid != 17)
        assert row["actual_filled_count"] == spent <= target
        assert sum(
            row[f"actual_{k}_count"]
            for k in ("filled", "working", "pending", "unreleased", "terminal_unfilled")
        ) == target
        got_cash = list(cash[0, 0][:2])
        got_spent = int(row["actual_filled_count"])
        got_lots = int(row["actual_entry_fill_lots"])
    _record(
        {
            "round": "AG502",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"unit": unit, "fee": fee, "delay": delay, "cut": cut, "opening": 505},
            "clock": {"child1_fills": [3, 4], "peer_submit": 5, "child2_submit": max(12, 4 + delay), "print4": 16},
            "currency": "quote_ticks_int",
            "got": {
                "fills": [list(x) for x in got_fills],
                "cash": got_cash,
                "spent": got_spent,
                "child_lots": got_lots,
                "insufficient_currency_orders": got_rej,
                "alg_reasons": got_alg_reasons,
            },
            "exp": {
                "exp_fills_sorted": [list(x) for x in sorted(exp_fills)],
                "paid": 505 - (505 - paid),
                "insufficient_currency_orders": exp_rej,
                "alg_reasons": exp_alg_reasons,
            },
        }
    )


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("at", [4, 12])
def test_ag502_h1b_holds_before_vs_after_receipt_and_mutation(request, unit: str, at: int):
    raw, target, _ = _twap_with_peer(unit, 1, 10, opening=505)
    out = _simulate(depth(raw, at))
    cash = balances(out)
    got_cash = list(cash[0, 0][:2])
    # At t=4 (before peer submit at 5): child 100 filled both lots -> 0 held, 303 free.
    # At t=12 (after peer submit at 5, before print 4 at 16): peer holds 101, 202 free.
    exp_cash = [303, 0] if at == 4 else [202, 101]
    assert got_cash == exp_cash
    mutated = deepcopy(got_cash)
    mutated[1] += 1
    diff = _first_diff(mutated, exp_cash)
    assert diff and "[1]" in diff
    _record(
        {
            "round": "AG502",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"unit": unit, "at": at, "delay": 10},
            "clock": {"at": at, "peer_submit": 5, "print4": 16},
            "currency": "quote_ticks_int",
            "got": {"cash": got_cash, "mutation_diff": diff},
            "exp": {"cash": exp_cash},
        }
    )


@pytest.mark.parametrize("unit", UNITS)
def test_ag502_h2_regression_twap_released_quote(request, unit: str):
    per_fee = 1 if unit == "quote_fee_inclusive" else 0
    target = 400 + 3 * per_fee
    raw = buy(unit, target, 2, 1, delay=10, books=(bid(), trade(2, 3, 2), trade(3, 4, 1), trade(4, 16, 4)))
    out, _ = both(raw, 14, 29)
    row = reconcile(out, unit, target, 1, [(100, 100, 1), (100, 100, 1), (101, 100, 2)], 0)
    assert int(row["known_filled_count"]) == target
    _record(
        {
            "round": "AG502",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"unit": unit, "fee": 1, "delay": 10, "cut": 14},
            "clock": {"cut": 14},
            "currency": "quote_ticks_int",
            "got": {"filled_count": int(row["actual_filled_count"])},
            "exp": {"filled_count": target},
        }
    )


@pytest.mark.parametrize("fee", [1, 2])
def test_ag502_h3_guard_peer_short_1_rejected(request, fee: int):
    each = 100 + fee
    opening = 3 * each - 1
    raw = buy("quote_fee_inclusive", 505, 2, fee, books=(bid(), trade(2, 3, 2), trade(3, 5, 4)), chase=True, rival=True, opening=opening)
    out, _ = both(raw, 3, 5)
    rej = [r["order_id"] for r in reports(out) if r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"]
    assert rej == [17]
    reconcile(out, "quote_fee_inclusive", 505, fee, [(100, 100, 1), (100, 100, 1)], 0, opening)
    _record(
        {
            "round": "AG502",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"fee": fee, "opening": opening, "short": 1},
            "clock": {"peer_submit": 4},
            "currency": "quote_ticks_int",
            "got": {"rejected_orders": rej},
            "exp": {"rejected_orders": [17], "reason": "INSUFFICIENT_NATIVE_CURRENCY"},
        }
    )
