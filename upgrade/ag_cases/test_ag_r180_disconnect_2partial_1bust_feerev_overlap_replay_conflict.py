"""AG180 independent audit: Spot sell rights after purchase bust/correction + fee revision
using tests/q12116/test_spot_sell_rights_after_bust.py!
  - q=6: purchase correction below already-executed reduce_only sale fails closed with exact
         ValueError('fill correction would invalidate an owned spot reduce-only execution').
  - q=8, q=10: verifies exact working & terminal_remainder counts for buy 10 and reduce_only
               sales 11 & 12 (never creating phantom sell rights beyond revised holding!).
  - Real-output mutation check through SAME comparator helper.

Goal: quantbt-ag-a535935-r176-r180 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261180.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import orders
from tests.q12116.test_spot_sell_rights_after_bust import case
from tests.q12116.test_recorded_working_quantity_native import simulate

SEED = 20261180


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_bust_orders(actual: dict, expected: dict) -> None:
    assert actual == expected, f"order state mismatch: {actual} != {expected}"


@pytest.mark.parametrize("q", (8, 10))
def test_ag180_purchase_bust_preserves_exact_working_and_terminal_remainder(q: int):
    """Revised purchase holding q (8 or 10) keeps exact (working, terminal_remainder) on 10/11/12."""
    res = simulate(case(q))
    got = {
        int(r["order_id"]): (int(r["working"]), int(r["terminal_remainder"]))
        for r in orders(res)
    }
    exp = {10: (0, 10 - q), 11: (2, 0), 12: (3, 0)}
    _assert_bust_orders(got, exp)

    with pytest.raises(AssertionError, match="order state mismatch"):
        _assert_bust_orders({**got, 10: (0, 10 - q + 1)}, exp)

    _record({"round": "AG180", "q": q, "orders": {str(k): v for k, v in got.items()}, "seed": SEED})


def test_ag180_bust_below_owned_reduce_only_guard():
    """q=6 fails closed explicitly when correction would invalidate an owned spot reduce-only fill."""
    with pytest.raises(ValueError, match="fill correction would invalidate an owned spot reduce-only execution"):
        simulate(case(6))
    _record({"round": "AG180", "q": 6, "guard": "fill correction would invalidate an owned spot reduce-only execution", "seed": SEED})
