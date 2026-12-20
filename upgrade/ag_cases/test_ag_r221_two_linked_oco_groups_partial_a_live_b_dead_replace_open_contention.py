"""AG221 independent audit: Two REAL linked OCO groups ('grpA' and 'grpB') at the
SAME limit price (96). Group A gets a partial fill on bar 2 (retiring sibling a2!);
at bar 3, amend live Group B ('b1') AND attempt REPLACE/AMEND on retired 'a2'
(REJECT_UNKNOWN_ORDER), while competing for scarce Open capacity=1 at bar 4!
Flip group creation order ('A-first' vs 'B-first') across V4/V5 and python/rust!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261221.
Route: QuantBTEndpoint.event_driven_chronological (V4/V5, python & rust).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderCommand, OrderSide, OrderType
from quantbt.core.event import REJECT_UNKNOWN_ORDER
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run

RATE = 0.001

SEED = 20261221


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare(got_rej: int, got_a2_w: float, got_winner: str, exp_rej: int, exp_a2_w: float, exp_winner: str):
    assert got_rej == exp_rej, (got_rej, exp_rej)
    assert got_a2_w == exp_a2_w, (got_a2_w, exp_a2_w)
    assert got_winner == exp_winner, (got_winner, exp_winner)


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("b_first", [False, True])
@pytest.mark.parametrize("dead_action", ["amend", "replace"])
def test_ag221_h1_h2_h3_two_linked_oco_groups_open_contention(version, backend, b_first, dead_action):
    frame = _market(FLAT, FLAT, (96,) * 4, FLAT, (96,) * 4, FLAT)
    a1 = _command(frame, 1, "a1", side=OrderSide.BUY, kind=OrderType.LIMIT, qty=3, price=96, oco_group_id="grpA")
    a2 = _command(frame, 1, "a2", side=OrderSide.BUY, kind=OrderType.LIMIT, qty=3, price=92, oco_group_id="grpA")
    b1 = _command(frame, 1, "b1", side=OrderSide.BUY, kind=OrderType.LIMIT, qty=2, price=96, oco_group_id="grpB")
    b2 = _command(frame, 1, "b2", side=OrderSide.BUY, kind=OrderType.LIMIT, qty=2, price=92, oco_group_id="grpB")

    dead_target = "b2" if b_first else "a2"
    if dead_action == "amend":
        bad_edit = OrderCommand(timestamp=frame.index[3], order_id="dead_ed", action=OrderAction.AMEND, target_order_id=dead_target, qty=1)
    else:
        bad_edit = _command(frame, 3, "dead_ed", action=OrderAction.REPLACE, target_order_id=dead_target, side=OrderSide.BUY, kind=OrderType.LIMIT, qty=1, price=96, oco_group_id="grpB" if b_first else "grpA")

    # Bar 2 capacity=1 fills FIRST group's leg1 partially (retiring its leg2 sibling!).
    # Bar 4 capacity=1 gives the final single lot to the SAME first-in-tape live leader!
    tape = ([b1, b2, a1, a2] if b_first else [a1, a2, b1, b2]) + [bad_edit]
    out = _run(frame, tape, version, backend, capacity=(0, 4, 1, 0, 1, 0), fee=RATE)
    audit = _commands(out)

    bar2_fills = [(f.order_id, f.qty, f.price) for f in out.fills if f.timestamp == frame.index[2]]
    bar4_fills = [(f.order_id, f.qty, f.price) for f in out.fills if f.timestamp == frame.index[4]]
    exp_leader = "b1" if b_first else "a1"
    assert bar2_fills == [(exp_leader, 1.0, 96.0)]
    assert bar4_fills == [(exp_leader, 1.0, 96.0)]
    _compare(int(audit.loc["dead_ed", "reject_code"]), float(audit.loc[dead_target, "working_qty"]), bar4_fills[0][0], REJECT_UNKNOWN_ORDER, 0.0, exp_leader)

    with pytest.raises(AssertionError):
        _compare(int(audit.loc["dead_ed", "reject_code"]), float(audit.loc[dead_target, "working_qty"]), "other", REJECT_UNKNOWN_ORDER, 0.0, exp_leader)

    _record({"round": "AG221", "tag": "ENGINE", "v": version, "backend": backend, "b_first": b_first, "dead_action": dead_action, "leader": exp_leader})
