"""AG461. Post-reset print ordering and duplicate trade IDs under the two account priorities."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_hedge_pool_queue_resync import PEER, audit, trade

SEED = 20261461


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


@pytest.mark.parametrize("first", PEER)
@pytest.mark.parametrize("order", ["pre_first", "post_first"])
@pytest.mark.parametrize("edit", [None, "cancel", "shrink", "reprice"])
def test_ag461_h1_same_recv_straddling_reset_epoch(
    request, first: int, order: str, edit
):
    other = PEER[first]
    if order == "pre_first":
        suffix = (
            trade(10, 28, 4, economic=26),
            trade(11, 28, 4, economic=28),
            trade(12, 29, 3),
        )
    else:
        suffix = (
            trade(10, 28, 4, economic=28),
            trade(11, 28, 4, economic=26),
            trade(12, 29, 3),
        )
    if edit:
        # With edit active, `first` yields at reset; `other` fills 2 lots on the valid t=28 print
        # and its 3rd remaining lot on the t=29 print (pre-reset t=26 print is ignored in both orders!).
        grants = [(other, 28, 2), (other, 29, 1)]
    else:
        grants = [(first, 28, 1), (other, 28, 1), (other, 29, 2)]
    audit(first, 26, suffix, grants, 2, edit=edit)
    _record({
        "round": "AG461", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"first": first, "order": order, "edit": edit},
        "grants": [list(g) for g in grants],
    })


@pytest.mark.parametrize("first", PEER)
@pytest.mark.parametrize("cut", [27, 29])
def test_ag461_h2_duplicate_trade_id_replay_no_double_spend(
    request, first: int, cut: int
):
    other = PEER[first]
    orig = trade(10, 28, 4)
    suffix = (orig, trade(11, 29, 4, tid=2010), trade(12, 30, 1))
    grants = [(first, 28, 1), (other, 28, 1), (other, 30, 1)]
    audit(first, cut, suffix, grants, 2)
    _record({
        "round": "AG461", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"first": first, "cut": cut, "mode": "dup_trade_id"},
        "grants": [list(g) for g in grants],
    })


@pytest.mark.parametrize("first", PEER)
def test_ag461_h3_reg_delayed_trade_baseline(request, first: int):
    suffix = (trade(10, 28, 4, economic=24), trade(11, 29, 3))
    grants = [(first, 29, 1)]
    audit(first, 25, suffix, grants, 2)
    _record({
        "round": "AG461", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"first": first},
    })
