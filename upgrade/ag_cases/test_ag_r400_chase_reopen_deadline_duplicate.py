"""AG400. Chase deadlines, duplicate events and reopen controls."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills
from tests.q12116.test_algorithm_depth_age import references
from tests.q12116.test_algorithm_feedback_budget import actions, replay
from tests.q12116.test_chase_reopen_priority import opening, peer, retry, session, settled, snap, trade

SEED = 20261400


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("cross", [8, 9, 10])
@pytest.mark.parametrize("cut", [6, 11])
def test_ag400_h1_post_only_retest_with_duplicate_epoch1_print(
    request, s: int, cross: int, cut: int
):
    old = 100 - s
    events = (
        *opening(s),
        book_event(3, 5, kind="gap", previous=2, received=9),
        snap(4, 6, s, [(0, 1)], epoch=2, reset=True),
        snap(5, cross, s, [(-1, 2)], epoch=2, cross=True),
        trade(6, 11, s, -1, 3),
        trade(7, 15, s, -1, 2),
    )
    raw = session(s, (*events, retry(events[1])), [peer(s)])
    rejected = cross <= 9
    exp_fills = [
        [100, old, 1],
        [100 if rejected else 20, old, 1],
        [20, old, 2 if rejected else 1],
    ]
    exp_quote = 20000 - s * sum(px * n for _, px, n in exp_fills) - len(exp_fills)
    exp_base = 10 + s * sum(n for _, _, n in exp_fills)
    exp_nav = format(Decimal(exp_quote + 100 * exp_base).normalize(), "f")

    for out in replay(raw, cut):
        settled(out, s, [tuple(x) for x in exp_fills], 1 if rejected else 3)
        child = next(r for r in orders(out) if r["order_id"] == 100)
        got = {
            "fills": [list(x) for x in fills(out)],
            "revision_id": int(child["revision_id"]),
            "reasons": [r["reason"] for r in reports(out) if r["reason"]],
            "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
        }
        exp = {
            "fills": exp_fills,
            "revision_id": 1 if rejected else 3,
            "reasons": ["POST_ONLY_WOULD_TAKE"] if rejected else [],
            "nav_exact": exp_nav,
        }
        assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["revision_id"] += 1
    assert _first_diff(bad, exp) == "revision_id"

    _record(
        {
            "round": "AG400",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"s": s, "cross": cross, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("reset", [8, 9, 10])
def test_ag400_h2_reset_either_side_of_inflight_amend(request, s: int, reset: int):
    old = 100 - s
    events = (
        *opening(s),
        snap(3, 4, s, [(0, 1), (-1, 1)]),
        book_event(4, 6, kind="gap", previous=3, received=11),
        snap(5, reset, s, [(0, 2), (-1, 1)], epoch=2, reset=True),
        trade(6, 11, s, 0, 3),
        trade(7, 12, s, -1, 2),
    )
    raw = session(s, events, deadline=12)
    exp_fills = [[100, old, 1], [100, 100, 1]]
    exp_quote = 20000 - s * (old + 100) - 2
    exp_base = 10 + 2 * s
    exp_nav = format(Decimal(exp_quote + 100 * exp_base).normalize(), "f")
    for out in replay(raw, 9):
        settled(out, s, [tuple(x) for x in exp_fills], 3)
        assert references(out) == [(2, old, 1, 1), (7, 100, 4, 3)]
        assert actions(out) == [(0, 2), (2, 7), (1, 12)]
        assert Decimal(str(out.nav)) == Decimal(exp_nav)
    _record(
        {
            "round": "AG400",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"s": s, "reset": reset},
            "got": {"fills": [list(x) for x in fills(out)], "nav_exact": format(Decimal(str(out.nav)).normalize(), "f")},
            "exp": {"fills": exp_fills, "nav_exact": exp_nav},
        }
    )


@pytest.mark.parametrize("s", [1, -1])
def test_ag400_h3_deadline_blocks_post_reset_amend(request, s: int):
    old = 100 - s
    events = (
        *opening(s),
        snap(3, 4, s, [(0, 1), (-1, 1)]),
        book_event(4, 6, kind="gap", previous=3, received=11),
        snap(5, 9, s, [(0, 2), (-1, 1)], epoch=2, reset=True),
        trade(6, 11, s, 0, 3),
        trade(7, 12, s, -1, 2),
    )
    raw = session(s, events, deadline=7)
    for out in replay(raw, 9):
        settled(out, s, [(100, old, 1)], 1)
        assert actions(out) == [(0, 2), (1, 7)]
    _record(
        {
            "round": "AG400",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"s": s},
            "expected": "deadline_7_keeps_revision_1",
        }
    )
