"""AG311 independent audit: Cross-symbol bid reentry — partial maker bid #10 is
amended while a sibling-symbol FOK trade (order #12 on symbol=1) either fills
(crossing the fee tier threshold) or is REJECTED (`FOK_INSUFFICIENT_ELIGIBLE_QUANTITY`).
Verifies rejected cross-symbol FOK never changes cumulative fee volume, peer
priority, fee tier, or order sequence, and checks cold restore parity.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): failed in (False, True),
    action in (204, 305, "cancel"), threshold in (200, 201),
    cut in (8, 10).
    Independent `ledger(...)` oracle verifies fills, fee_volume_counts,
    per-fill fees, wallets, NAV, reservation tokens, amend ACK, and cold restore.
  - H2 [ENGINE] (regression, 4 cases): `test_only_committed_volume_can_reactivate_the_partial_bid`
    subset (failed in (False, True), threshold in (201, 202), budget=204, cut=9).
  - H3 [GUARD] (new, 2 cases): `action=505` (no cash) and `action=204` before tier
    switch (`QUANTITY_MINIMUM`) both reject cleanly with unchanged queue/volume.

Seed: 20261311.
Route: native Q121 cross-symbol spot depth + fees (WT=True helpers only).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import orders, reports
from tests.q12116.test_cross_symbol_bid_reentry import (
    CROSS,
    NO_CASH,
    OPEN,
    PEER,
    assert_edit,
    ledger,
    scenario,
)
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261311


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fee_volume", "fills", "fees", "edit_reason", "order_working"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("failed", [False, True])
@pytest.mark.parametrize("action", [204, 305, "cancel"])
@pytest.mark.parametrize("threshold", [200, 201])
@pytest.mark.parametrize("cut", [8, 10])
def test_ag311_h1_rejected_sibling_fok_never_shifts_volume_tier_or_priority(
    request, failed: bool, action, threshold: int, cut: int
):
    # First fill (order 10, t=5): 1 lot @ 100, fee=3 (vol=100).
    # Sibling FOK (order 12, t=8, sym=1): either fills 1 lot @ 101, fee=3 (vol=201),
    # or is rejected (vol stays 100).
    # Peer (order 11, t=9, sym=0): 1 lot @ 100 -> fee=1 iff vol >= threshold (201 >= 200/201),
    # else fee=3 (vol=100 < 200/201).
    # Edit (cmd=13, effective t=10) arrives while order 10 rests.
    # Print #2 at t=12 has 4 lots so order 10 can fill after t=10 if still active.
    raw = scenario(
        budget=204,
        cash=600,
        threshold=threshold,
        peer=True,
        action=action,
        effect=10,
        prints=((9, 9, 1), (12, 12, 4)),
        failed=failed,
    )
    out = replay(raw, cut)
    if failed:
        seq = [OPEN, (11, 9, 1, 3)]
        vol_after_peer = 200
    else:
        seq = [OPEN, CROSS, PEER]
        vol_after_peer = 301

    if action == "cancel":
        exp_rem = 101
        exp_working = 0
        exp_reason = None
    elif action == 204:
        # 101 left after first fill (103): if vol_after_peer >= threshold -> fee=1 (can buy 1 @ 101).
        # If failed and threshold == 201 -> vol=200 < 201 -> fee=3 -> 101 cannot buy 1 @ 103!
        low_at_10 = vol_after_peer >= threshold
        if low_at_10:
            seq.append((10, 12, 1, 1))
            exp_rem = 0
            exp_working = 0
            exp_reason = None
        else:
            exp_rem = 0
            exp_working = 101
            exp_reason = "QUANTITY_MINIMUM"
    else:
        # action == 305: 202 left after first fill (103). Single 2-lot print @ 100 costs 201
        # (fee tier active), leaving 1 working; without tier (fee=3) 1 lot costs 103, leaving 99 working.
        low_at_10 = vol_after_peer >= threshold
        if low_at_10:
            seq.append((10, 12, 2, 1))
            exp_working = 1
        else:
            seq.append((10, 12, 1, 3))
            exp_working = 99
        exp_rem = 0
        exp_reason = None

    ledger(out, seq)
    ack = assert_edit(out, 10, exp_reason)
    if action == "cancel":
        assert ack["terminal_unfilled_count"] == 101
    row = orders(out)[0]
    assert row["working"] == exp_working
    assert row["terminal_remainder"] == exp_rem
    if failed:
        assert any(
            r["order_id"] == 12 and r["reason"] == "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
            for r in reports(out)
        )
    else:
        assert not any(r["order_id"] == 12 and r["reason"] for r in reports(out))

    got = {
        "fee_volume": int(out.native.order_execution.fee_volume_counts.tolist()[0]),
        "fills": [list(x) for x in seq],
        "fees": out.native.order_execution.report_fee_counts.tolist(),
        "edit_reason": ack["reason"],
        "order_working": int(row["working"]),
    }
    exp = {
        "fee_volume": sum(n * (101 if oid == 12 else 100) for oid, _, n, _ in seq),
        "fills": [list(x) for x in seq],
        "fees": [cost for _, _, _, cost in seq],
        "edit_reason": exp_reason,
        "order_working": exp_working,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fee_volume"] += 1
    assert _first_diff(bad, exp) == "fee_volume"

    _record(
        {
            "round": "AG311",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "failed": failed,
                "action": action,
                "threshold": threshold,
                "cut": cut,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("failed", [False, True])
@pytest.mark.parametrize("threshold", [201, 202])
def test_ag311_h2_reg_committed_volume_reactivation(request, failed: bool, threshold: int):
    raw = scenario(
        budget=204,
        threshold=threshold,
        failed=failed,
        prints=((9, 9, 5), (13, 13, 5)),
    )
    out = replay(raw, 9)
    seq = [OPEN] if failed else [OPEN, CROSS]
    before_peer = 100 if failed else 201
    low = before_peer >= threshold
    seq.append((11, 9, 1, 1 if low else 3))
    tradable = before_peer + 100 >= threshold
    if tradable:
        seq.append((10, 9 if low else 13, 1, 1))
    ledger(out, seq)
    _record(
        {
            "round": "AG311",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"failed": failed, "threshold": threshold},
        }
    )


@pytest.mark.parametrize("action,effect,reason", [(505, 10, NO_CASH), (204, 7, "QUANTITY_MINIMUM")])
def test_ag311_h3_edit_guard_preserves_volume_and_peer(
    request, action: int, effect: int, reason: str
):
    raw = scenario(
        peer=(action == 505),
        effect=effect,
        action=action,
        prints=((9, 9, 1), (12, 12, 4)) if action == 505 else ((11, 11, 1), (12, 12, 2)),
    )
    out = replay(raw, effect)
    assert_edit(out, effect, reason)
    seq = [OPEN, CROSS, PEER, (10, 12, 1, 1)] if action == 505 else [OPEN, CROSS, (10, 12, 1, 1)]
    ledger(out, seq)
    _record(
        {
            "round": "AG311",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"action": action, "effect": effect, "reason": reason},
        }
    )
