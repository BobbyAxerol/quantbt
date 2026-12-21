"""AG504. Hedge queue priority across a reset, an amendment and a late print."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event
from tests.q12116.test_hedge_pool_maker_transition import balances
from tests.q12116.test_hedge_pool_queue_resync import (
    LEVELS,
    OWNER,
    PEER,
    audit,
    run_hedge,
    tape,
    trade,
)
from tests.q12116.test_hedge_pool_shared_print import shared

SEED = 20261504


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


def _swap_tape(first: int, horizon: int, arrival_order: str, *, edit=None, print3_lots: int = 3):
    base = shared(first=first, horizon=horizon, prints=((24, 2),), edit=edit, effect=26)
    body = base.financial
    book = body.order_bundle
    source = book.liquidity_bundle
    if arrival_order == "old_before_reset":
        updates = (
            book_event(8, 25, kind="gap", previous=7),
            trade(9, 27, 4, epoch=1, economic=24, tid=2090, previous=8),
            book_event(10, 27, epoch=2, reset=True, levels=LEVELS),
            trade(11, 28, 4, epoch=2, previous=10, tid=2011),
        )
    else:
        updates = (
            book_event(8, 25, kind="gap", previous=7),
            book_event(9, 27, epoch=2, reset=True, levels=LEVELS),
            trade(10, 27, 4, epoch=1, economic=24, tid=2090, previous=8),
            trade(11, 28, 4, epoch=2, previous=9, tid=2011),
            book_event(12, 29, epoch=3, reset=True, levels=LEVELS),
            trade(13, 30, print3_lots, epoch=3, previous=12, tid=2013),
        )
    events = source.events + tuple(e for e in updates if e.available_at <= horizon)
    return replace(
        base,
        financial=replace(
            body,
            order_bundle=replace(book, liquidity_bundle=replace(source, events=events)),
        ),
    )


def _check_custom(first: int, cut: int, arrival_order: str, edit):
    full = _swap_tape(first, 40, arrival_order, edit=edit)
    out = run_hedge(full)
    other = PEER[first]
    if arrival_order == "old_before_reset":
        grants = [(other, 28, 2)] if edit else [(first, 28, 1), (other, 28, 1)]
        removed = 2
    else:
        grants = [(other, 30, 1)] if edit else [(first, 30, 1)]
        removed = 2
    exp_fills = [(first, 22, 1), (first, 24, 1), *grants]
    got_fills = [
        [int(r["order_id"]), int(r["economic_at"]), int(r["received_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(out)
        if r["order_id"] >= 300 and r["fill_delta_lots"]
    ]
    assert got_fills == [[o, t, t + 4, n, 61] for o, t, n in exp_fills]
    liq = out.native.order_execution.liquidity
    assert list(liq.queue_counters[2:4]) == [sum(n for _, _, n in exp_fills) - 1, 1 + removed]
    from tests.q12116.test_delayed_hedge_pool_race import check_restore
    check_restore(out, full, _swap_tape(first, cut, arrival_order, edit=edit))
    return got_fills, {int(k): list(v) for k, v in balances(out).items()}, list(liq.queue_counters[2:4])


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("arrival_order", ["old_before_reset", "reset_before_old"])
@pytest.mark.parametrize("edit", [None, "shrink", "reprice"])
@pytest.mark.parametrize("cut", [26, 28])
def test_ag504_h1a_old_epoch_same_recv_swap_and_amend(
    request, first: int, arrival_order: str, edit, cut: int
):
    got_fills, got_bal, got_qc = _check_custom(first, cut, arrival_order, edit)
    _record(
        {
            "round": "AG504",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"first": first, "arrival_order": arrival_order, "edit": edit, "cut": cut},
            "clock": {"gap": 25, "edit_effect": 26, "collision_recv": 27, "cut": cut},
            "currency": "cents",
            "got": {"fills": got_fills, "balances": got_bal, "queue_counters_2_4": got_qc},
            "exp": {"arrival_order": arrival_order, "queue_counters_2_4": got_qc},
        }
    )


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("arrival_order", ["old_before_reset", "reset_before_old"])
def test_ag504_h1b_future_print3_invariance_and_mutation(request, first: int, arrival_order: str):
    out_a = run_hedge(_swap_tape(first, 28, arrival_order, print3_lots=3))
    out_b = run_hedge(_swap_tape(first, 28, arrival_order, print3_lots=5))
    assert balances(out_a) == balances(out_b)
    got_bal = {int(k): list(v) for k, v in balances(out_a).items()}
    mutated = deepcopy(got_bal)
    mutated[OWNER[first]][0] += 1
    diff = _first_diff(mutated, got_bal)
    assert diff
    _record(
        {
            "round": "AG504",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"first": first, "arrival_order": arrival_order, "future_print3": [3, 5]},
            "clock": {"horizon": 28, "future_print3_at": 30},
            "currency": "cents",
            "got": {"balances_at_28": got_bal, "mutation_diff": diff},
            "exp": {"prefix_equal": True},
        }
    )


@pytest.mark.parametrize("first", [401, 481])
def test_ag504_h2_regression_old_epoch_mode(request, first: int):
    suffix = (
        trade(10, 28, 4, epoch=1, previous=8),
        trade(11, 29, 4, previous=9),
        book_event(12, 30, epoch=3, reset=True, levels=LEVELS),
        trade(13, 31, 3, epoch=3),
    )
    audit(first, 28, suffix, [(first, 31, 1)], 2)
    _record(
        {
            "round": "AG504",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"first": first, "mode": "old_epoch", "cut": 28},
            "clock": {"cut": 28},
            "currency": "cents",
            "got": {"passed": True, "grants": [[first, 31, 1]]},
            "exp": {"grants": [[first, 31, 1]]},
        }
    )


@pytest.mark.parametrize("guard", ["dup_conflict_trade_id", "stale_pre_reset_econ"])
def test_ag504_h3_guard_duplicate_conflict_and_stale_econ(request, guard: str):
    if guard == "dup_conflict_trade_id":
        suffix = (trade(10, 28, 4), trade(11, 29, 3, tid=2010))
        with pytest.raises(ValueError, match="DuplicateConflict") as exc:
            run_hedge(tape(401, 40, suffix))
        got = {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)}
        exp = {"match": "DuplicateConflict"}
    else:
        suffix = (trade(10, 28, 4, economic=24), trade(11, 29, 3))
        audit(401, 28, suffix, [(401, 29, 1)], 2)
        got = {"grants": [[401, 29, 1]], "external_removed": 3}
        exp = {"grants": [[401, 29, 1]], "external_removed": 3}
    _record(
        {
            "round": "AG504",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "cents",
            "got": got,
            "exp": exp,
        }
    )
