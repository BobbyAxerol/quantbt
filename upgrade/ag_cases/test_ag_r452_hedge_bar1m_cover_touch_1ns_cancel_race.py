"""AG452. The helper checks actual cover fills, fee rows, cash and both sides.
The captured expected_covers field is a prediction, not a separate fill observation."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_hedge import hedge_order_sides
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from tests.q12116.test_hedge_bar1m import (
    COVER,
    COVER_FIRST,
    COVER_TOUCH,
    COVER_UPDATE,
    SECOND,
    SECOND_COVER,
    assert_cover_ledger,
    cover_case,
    cover_command,
    cover_one_shot_and_restore,
)
from tests.q12116.test_oma_bar1m_active_maintenance import ENTRY, REDUCTION, reports

SEED = 20261452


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


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("delta", [-1, 0, 1], ids=["m1ns", "eq0ns", "p1ns"])
@pytest.mark.parametrize("swap_ids", [False, True], ids=["id_32_33", "id_33_32"])
def test_ag452_h1_two_covers_vol3_cancel_touch_1ns_race(
    request, feedback: str, delta: int, swap_ids: bool
):
    data, market = cover_case(volume="3", second_cover=True)
    first_id, second_id = (SECOND_COVER, COVER) if swap_ids else (COVER, SECOND_COVER)
    cancel_at = COVER_TOUCH + delta - data.order_bundle.profile.cancel_latency_ns
    cancel_cmd = OrderExecutionCommand(command_id=COVER_UPDATE, order_id=first_id, action="cancel")
    schedule = (
        (COVER_FIRST, cover_command(first_id)),
        (COVER_FIRST + SECOND, cover_command(second_id)),
        (cancel_at, cancel_cmd),
    )
    _, result = cover_one_shot_and_restore(data, market, feedback, schedule)

    if delta < 0:
        expected = [(second_id, 2, 1)]
    else:
        expected = [(first_id, 2, 1), (second_id, 1, 1)]
    assert_cover_ledger(result, expected)

    canceled, = [r for r in reports(result) if r["command_id"] == COVER_UPDATE and r["report_kind"] == 7]
    filled_first = 0 if delta < 0 else 2
    got = {
        "expected_covers": [list(x) for x in expected],
        "canceled_filled": int(canceled["filled_count"]),
        "canceled_unfilled": int(canceled["terminal_unfilled_count"]),
    }
    exp = {
        "expected_covers": [list(x) for x in expected],
        "canceled_filled": filled_first,
        "canceled_unfilled": 2 - filled_first,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG452", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"feedback": feedback, "delta": delta, "swap_ids": swap_ids},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag452_h2_reg_priority_order_baseline(request, feedback: str):
    data, market = cover_case(volume="3", second_cover=True)
    _, result = cover_one_shot_and_restore(
        data, market, feedback,
        ((COVER_FIRST, cover_command(COVER)), (COVER_FIRST + SECOND, cover_command(SECOND_COVER))),
    )
    assert_cover_ledger(result, [(COVER, 2, 1), (SECOND_COVER, 1, 1)])
    _record({
        "round": "AG452", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"feedback": feedback},
    })


@pytest.mark.parametrize("mutation", ["first_fills_before_touch", "wrong_cash_fee"])
def test_ag452_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"expected_covers": [[33, 2, 1]], "cash": 996 + 70 - 2}
    bad = deepcopy(exp)
    if mutation == "first_fills_before_touch":
        bad["expected_covers"] = [[32, 2, 1], [33, 1, 1]]
        assert _first_diff(bad, exp) == "expected_covers"
    else:
        bad["cash"] += 2
        assert _first_diff(bad, exp) == "cash"
    _record({
        "round": "AG452", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
