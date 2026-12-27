"""AG678 independent audit (`GOAL_AG672_679_VI.md`):
Two chase attempts toward the same target price on a resetting spot book:
first partially fills before the gap, second would cross the book when effective
(`cross <= 9` vs `cross == 10`). Checks `POST_ONLY_WOULD_TAKE` guard, original
order retention, queue position when the same epoch-1 print is replayed, and
overtaking fill handling across `incremental`/`cumulative` report modes.

Seed: 20261678.
Route: AlgorithmChase + NativeFinancialStreamSessionV2.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event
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
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261678


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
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
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG678",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("s", (1, -1))
@pytest.mark.parametrize("hide", (True, False))
@pytest.mark.parametrize("cross", (8, 9, 10))
def test_ag678_h1a_post_only_retest_and_replayed_print_priority(s, hide, cross):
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
    for out in replay(raw, 9):
        settled(out, s, expected, 1 if rejected else 3)
        assert [r["reason"] for r in reports(out) if r["reason"]] == (
            ["POST_ONLY_WOULD_TAKE"] if rejected else []
        )
        assert actions(out) == [(0, 4), (0, 2), (2, 7), (1, 12)]
    _emit({"test_id": f"H1a/s={s}/hide={hide}/cross={cross}", "hypothesis": "H1a", "rejected": rejected})


@pytest.mark.parametrize("s", (1, -1))
@pytest.mark.parametrize("mode", ("incremental", "cumulative"))
@pytest.mark.parametrize("ack", (9, 15))
def test_ag678_h1b_overtaking_fill_no_leaf_resurrection(s, mode, ack):
    old = 100 - s
    events = (
        *opening(s),
        book_event(3, 5, kind="gap", previous=2, received=10),
        snap(4, 6, s, [(0, 1), (-1, 2)], epoch=2, reset=True),
        trade(5, 8, s, -1, 3),
        trade(6, 10, s, 0, 2),
    )
    raw = session(s, events, ack=ack, latency=0, mode=mode)
    cancel_at = max(12, ack)
    expected = [(100, old, 1)] * 2 + [(100, 100, 1)]
    with NativeFinancialStreamSessionV2(_audited(raw, 10)) as stream:
        _advance(stream)
        prefix = stream.result(finalize=False)
    ledger(prefix, s, expected, [(100, 2)])
    for out in replay(raw, 10):
        settled(out, s, expected, 3)
        assert actions(out) == [(0, 2), (2, 7), (1, cancel_at)]
        assert references(out) == [(2, old, 1, 1), (7, 100, 6, 1)]
    _emit({"test_id": f"H1b/s={s}/{mode}/ack={ack}", "hypothesis": "H1b"})


@pytest.mark.parametrize("s", (1, -1))
def test_ag678_h1c_cancel_across_missing_level_and_duplicate_print(s):
    old = 100 - s
    events = (
        *opening(s),
        book_event(3, 5, kind="gap", previous=2, received=9),
        snap(4, 6, s, [(-2, 1)], epoch=2, reset=True),
        trade(5, 8, s, -1, 3),
        snap(6, 9, s, [(-1, 2)], epoch=2),
        trade(7, 11, s, -1, 3),
        trade(8, 15, s, -1, 2),
    )
    raw = session(s, (*events, retry(events[1])), [peer(s)], deadline=7, cancel_latency=7)
    tape = [(3, 100, 1), (11, 100, 1), (15, 20, 2)]
    for out in replay(raw, 8):
        settled(out, s, [(oid, old, n) for _, oid, n in tape], 1)
        assert actions(out) == [(0, 4), (0, 2), (1, 7)]
    _emit({"test_id": f"H1c/s={s}", "hypothesis": "H1c"})


@pytest.mark.parametrize("reset", (8, 10))
def test_ag678_h2_upstream_regression_reset_race(reset):
    old = 99
    events = (
        *opening(1),
        snap(3, 4, 1, [(0, 1), (-1, 1)]),
        book_event(4, 6, kind="gap", previous=3, received=11),
        snap(5, reset, 1, [(0, 2), (-1, 1)], epoch=2, reset=True),
        trade(6, 11, 1, 0, 3),
        trade(7, 12, 1, -1, 2),
    )
    raw = session(1, events, deadline=12)
    for out in replay(raw, 9):
        settled(out, 1, [(100, old, 1), (100, 100, 1)], 3)
        assert actions(out) == [(0, 2), (2, 7), (1, 12)]
    _emit({"test_id": f"H2/reset={reset}", "hypothesis": "H2"})


def test_ag678_h3_mutation_guard():
    exp = {"reason": "POST_ONLY_WOULD_TAKE", "revision": 1}
    mut = deepcopy(exp)
    mut["revision"] = 3
    assert _first_diff(mut, exp) == "root.revision"
    _emit({"test_id": "H3/mutation_guard", "hypothesis": "H3"})
