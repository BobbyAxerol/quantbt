"""AG259 independent audit: Post-only chase order with an in-flight AMEND while
the depth book switches epoch, receiving BOTH a late old epoch-1 retry print
and a new epoch-2 print at the same price! Shift BBO crossing time across the
effective amend boundary (cross in (8, 9, 10)), with control omitting the
late epoch-1 retry print (with_retry in (True, False)), across cut in (6, 9, 11)
and both sides s in (1, -1). Verify child ID 100, peer 20, POST_ONLY_WOULD_TAKE
iff cross<=9, exact fees (0, 1)/fill, turnover, balances, holds, counts
actual==known, restore invariance, and negative comparator check.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261259.
Route: tests.q12116.test_chase_reopen_priority (NativeFinancialStreamSessionV2, native_currency_v1).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event, fills
from tests.q12116.test_algorithm_feedback_budget import actions, replay
from tests.q12116.test_chase_reopen_priority import (
    opening, peer, retry, session, settled, snap, trade,
)

SEED = 20261259


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("cross", [8, 9, 10])
@pytest.mark.parametrize("with_retry", [True, False], ids=["with_late_old_print", "control_no_retry"])
@pytest.mark.parametrize("cut", [6, 9, 11])
def test_ag259_h1_h2_h3_chase_inflight_amend_epoch_change_late_print_bbo_cross_restore(
    s: int, cross: int, with_retry: bool, cut: int
):
    old = 100 - s
    events = (
        *opening(s),
        book_event(3, 5, kind="gap", previous=2, received=9),
        snap(4, 6, s, [(0, 1), (-1, 2)], epoch=2, reset=True),
        snap(5, cross, s, [(-1, 2)], epoch=2, cross=True),
        trade(6, 11, s, -1, 3),
        trade(7, 15, s, -1, 2),
    )
    tape = (*events, retry(events[1])) if with_retry else events
    raw = session(s, tape, [peer(s)])

    rejected = cross <= 9
    expected = [
        (100, old, 1),
        (100 if rejected else 20, old, 1),
        (20, old, 2 if rejected else 1),
    ]
    exp_turnover = sum(px * n for _, px, n in expected)
    for out in replay(raw, cut):
        settled(out, s, expected, 1 if rejected else 3)
        assert [r["reason"] for r in reports(out) if r["reason"]] == (
            ["POST_ONLY_WOULD_TAKE"] if rejected else []
        )
        assert actions(out) == [(0, 4), (0, 2), (2, 7), (1, 12)]
        assert sum(px * n for _, px, n in fills(out)) == exp_turnover
        # Negative comparator: shifting expected fee/fill fails!
        with pytest.raises(AssertionError):
            settled(out, s, [(100, old, 2), *expected[1:]], 1 if rejected else 3)

    _record({
        "round": "AG259",
        "tag": "ENGINE",
        "side": s,
        "cross": cross,
        "with_retry": with_retry,
        "cut": cut,
        "rejected": rejected,
        "turnover": exp_turnover,
    })
