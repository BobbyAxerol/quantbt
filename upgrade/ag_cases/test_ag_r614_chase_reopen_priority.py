"""AG614 independent audit: Post-only chase reopen priority across epoch reset,
duplicate epoch-1 prints, missing-level restoration, and in-flight commands!

Source fixture: `test_chase_reopen_priority.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (24 cases): `s in (1, -1)` x `hide in (True, False)` x
    `cross in (8, 9, 10)` x `cut in (6, 10)` on
    `post_only_retests_at_effective_amend_after_epoch_change` including a
    replayed duplicate epoch-1 print. Independent oracle checks `rejected`,
    exact fill tape, `revision_id`, `POST_ONLY_WOULD_TAKE`, and warm/cold parity.
  - H1b [new, ENGINE] (4 cases): `s in (1, -1)` x `hide in (True, False)` on
    `cancel_in_flight_across_missing_level_and_duplicate_print` at `cut=8`,
    checking prefix holds/fills and warm/cold settled FIFO tape.
  - H2 [regression, ENGINE] (2 cases):
    `overtaking_fill_on_reopened_chase_does_not_resurrect_leaves` for
    `last in (1, 3)` (`s=1, mode="cumulative", ack=11, cut=10`).
  - H3 [new, GUARD] (2 cases): `reset_either_side_of_inflight_command` for
    `deadline in (7, 12)` (`s=1, reset=9, cut=7`), checking cancel vs amend
    and reference trace clock.

Seed: 20261614.
Route: NativeFinancialStreamSessionV2 + batch + restart.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.algorithms_q12110.test_q12110_public import orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills
from tests.q12116.test_algorithm_depth_age import references
from tests.q12116.test_algorithm_feedback_budget import actions, replay
from tests.q12116.test_chase_reopen_priority import (
    ledger,
    opening,
    peer,
    retry,
    session,
    settled,
    snap,
    trade,
)
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261614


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
            "round": "AG614",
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


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("hide", [True, False])
@pytest.mark.parametrize("cross", [8, 9, 10])
@pytest.mark.parametrize("cut", [6, 10])
def test_ag614_h1a_post_only_epoch_retest(
    request, s: int, hide: bool, cross: int, cut: int
):
    old = 100 - s
    events = (
        *opening(s),
        book_event(3, 5, kind="gap", previous=2, received=9),
        snap(4, 6, s, [(0, 1)] + ([] if hide else [(-1, 2)]), epoch=2, reset=True),
        snap(5, cross, s, [(-1, 2)], epoch=2, cross=True),
        trade(6, 11, s, -1, 3),
        trade(7, 15, s, -1, 2),
    )
    raw = session(s, (*events, retry(events[1])), [peer(s)])
    rejected = cross <= 9
    expected = [
        (100, old, 1),
        (100 if rejected else 20, old, 1),
        (20, old, 2 if rejected else 1),
    ]
    warm, cold, batch = replay(raw, cut)
    for out in (warm, cold, batch):
        settled(out, s, expected, 1 if rejected else 3)
    actual_fills = [list(r) for r in fills(cold)]
    actual_reasons = [str(r["reason"]) for r in reports(cold) if r["reason"]]
    child = next(row for row in orders(cold) if row["order_id"] == 100)
    got = {
        "fills": actual_fills,
        "revision": int(child["revision_id"]),
        "reasons": actual_reasons,
    }
    exp = {
        "fills": [list(r) for r in expected],
        "revision": 1 if rejected else 3,
        "reasons": ["POST_ONLY_WOULD_TAKE"] if rejected else [],
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["revision"] += 1
    assert _first_diff(mut, exp) == "root.revision"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"s": s, "hide": hide, "cross": cross, "cut": cut},
        "clock": {"cross_at": cross, "effective_amend": 9},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.revision"},
    })


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("hide", [True, False])
def test_ag614_h1b_missing_level_fifo_and_dup_print(request, s: int, hide: bool):
    old = 100 - s
    cut = 8
    events = (
        *opening(s),
        book_event(3, 5, kind="gap", previous=2, received=9),
        snap(4, 6, s, [(-2, 1)] if hide else [(-1, 2)], epoch=2, reset=True),
        trade(5, 8, s, -1, 3),
        snap(6, 9, s, [(-1, 2)], epoch=2),
        trade(7, 11, s, -1, 3),
        trade(8, 15, s, -1, 2),
    )
    raw = session(s, (*events, retry(events[1])), [peer(s)], deadline=7, cancel_latency=7)
    tape = [(3, 100, 1)]
    if not hide:
        tape.append((8, 100, 1))
    tape.extend([(11, 100, 1 if hide else 3), (15, 20, 2)])
    before = [(oid, old, n) for t, oid, n in tape if t <= cut]
    held = (5 - sum(n for oid, _, n in before if oid == 100)) + 2
    prefix = _simulate(_audited(raw, cut))
    ledger(prefix, s, before, [(old, held)])
    warm, cold, batch = replay(raw, cut)
    expected = [(oid, old, n) for _, oid, n in tape]
    for out in (warm, cold, batch):
        settled(out, s, expected, 1)
    actual_fills = [list(r) for r in fills(cold)]
    actual_prefix = [list(r) for r in fills(prefix)]
    got = {"prefix_fills": actual_prefix, "settled_fills": actual_fills}
    exp = {"prefix_fills": [list(r) for r in before], "settled_fills": [list(r) for r in expected]}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["prefix_fills"].append([99, old, 1])
    assert _first_diff(mut, exp) != None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"s": s, "hide": hide},
        "clock": {"cut": cut},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.prefix_fills"},
    })


@pytest.mark.parametrize("last", [1, 3])
def test_ag614_h2_regression_overtaking_fill(request, last: int):
    s, mode, ack, cut = 1, "cumulative", 11, 10
    old = 100 - s
    events = (
        *opening(s),
        book_event(3, 5, kind="gap", previous=2, received=10),
        snap(4, 6, s, [(0, 1), (-1, 2)], epoch=2, reset=True),
        trade(5, 8, s, -1, 3),
        trade(6, 10, s, 0, last + 1),
    )
    raw = session(s, events, ack=ack, latency=0, mode=mode)
    expected = [(100, old, 1), (100, old, 1), (100, 100, last)]
    with NativeFinancialStreamSessionV2(_audited(raw, cut)) as stream:
        _advance(stream)
        prefix = stream.result(finalize=False)
    ledger(prefix, s, expected, [(100, 3 - last)])
    warm, cold, batch = replay(raw, cut)
    for out in (warm, cold, batch):
        settled(out, s, expected, 3)
    actual_fills = [list(r) for r in fills(cold)]
    actual_actions = [list(x) for x in actions(cold)]
    assert actual_actions == [[0, 2], [2, 7]] + ([] if last == 3 else [[1, 12]])
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"last": last},
        "clock": {"regression": "overtaking_fill"},
        "got": {"fills": actual_fills, "actions": actual_actions},
        "exp": {"fills": [list(r) for r in expected], "actions": [[0, 2], [2, 7]] + ([] if last == 3 else [[1, 12]])},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("deadline", [7, 12])
def test_ag614_h3_reset_vs_inflight_command_guard(request, deadline: int):
    s, reset, cut = 1, 9, 7
    old = 100 - s
    events = (
        *opening(s),
        snap(3, 4, s, [(0, 1), (-1, 1)]),
        book_event(4, 6, kind="gap", previous=3, received=11),
        snap(5, reset, s, [(0, 2), (-1, 1)], epoch=2, reset=True),
        trade(6, 11, s, 0, 3),
        trade(7, 12, s, -1, 2),
    )
    raw = session(s, events, deadline=deadline)
    amend = deadline == 12
    expected = [(100, old, 1)] + ([(100, 100, 1)] if amend else [])
    warm, cold, batch = replay(raw, cut)
    for out in (warm, cold, batch):
        settled(out, s, expected, 3 if amend else 1)
    actual_fills = [list(r) for r in fills(cold)]
    actual_refs = [list(r) for r in references(cold)]
    exp_refs = [[2, old, 1, 1]] + ([[7, 100, 4, 3]] if amend else [])
    assert _first_diff(actual_refs, exp_refs) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"deadline": deadline},
        "clock": {"guard": "reset_at_9"},
        "got": {"refs": actual_refs, "fills": actual_fills},
        "exp": {"refs": exp_refs, "fills": [list(r) for r in expected]},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"guard": f"deadline:{deadline}"},
    })
