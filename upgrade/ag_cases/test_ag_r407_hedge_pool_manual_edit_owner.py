"""AG407 independent audit: Hedge pool manual frontier (GOAL_AG406_410_VI.md) —
compares resting manual reduction (`1` lot vs `2` lots with `edit in ("cancel",
"amend")`) sharing one executable quote with arriving liquidation across
`improvement in (1, 4)`, `side in ("long", "short")`, `depth in (1, 3)`,
checking auction fills via `reports(out)`, owner postings via
`account.position_postings`, fees, normalized `Decimal` NAV, and cold restore!

Hypotheses:
  - H1 [new, ENGINE] (16 cases): side in ("long", "short"),
    improvement in (1, 4), depth in (1, 3), edit in ("amend", "cancel") at
    `effect=24, lots=2`.
  - H2 [regression, ENGINE] (4 cases): reference `test_resting_reduction_precedes_liquidation_and_can_restore_pool`
    subset (first=0, manual=401, side in ("long", "short"), depth=2, improvement in (1, 5), cut=24).
  - H3 [new, GUARD] (2 cases): when `edit="cancel", effect=24` cancels `manual`,
    `manual` fills `0` and liquidation takes `min(2, depth)` (`side in ("long", "short")`).

Seed: 20261407.
Route: NativeFinancialStreamSessionV2 / hedge pool manual frontier.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_delayed_hedge_pool_race import assert_book, check_restore
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_manual_frontier import contest, expected_auction
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_partial_cancel import _order_state

SEED = 20261407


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


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("improvement", [1, 4])
@pytest.mark.parametrize("depth", [1, 3])
@pytest.mark.parametrize("edit", ["amend", "cancel"])
def test_ag407_h1_manual_edit_vs_liquidation_owner_postings(
    request, side: str, improvement: int, depth: int, edit: str
):
    args = dict(first=0, side=side, lots=2, depth=depth, edit=edit, effect=24, improvement=improvement)
    full = contest(**args)
    out = run_hedge(full)
    demand = int(edit == "amend")
    exp_rows = expected_auction(0, side, 401, depth, improvement, demand)
    assert_book(out, exp_rows)
    check_restore(out, full, contest(**args, horizon=24))

    auction_actual = [
        [int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(out)
        if r.get("fill_delta_lots") and r.get("economic_at") == 24
    ]
    fee_counts = [int(r["count"]) for r in _rows(out, "account.fees")]
    ops = {
        int(op["operation_id"]): int(op["account"])
        for op in _rows(out, "account.operations")
        if op.get("kind") == "PositionFillBySide"
    }
    post_owners = sorted({ops[int(p["operation_id"])] for p in _rows(out, "account.position_postings") if int(p["operation_id"]) in ops})
    exp_nav = Decimal(10) + sum(Decimal(int(r[4]) * improvement - 1) for r in exp_rows)

    got = {
        "order_401_state": [int(_order_state(out, 401)[0]), int(_order_state(out, 401)[1]), str(_order_state(out, 401)[2])],
        "auction_rows": auction_actual,
        "posting_owners_nonempty": bool(post_owners),
        "fee_count_len": len(fee_counts),
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
    }
    exp = {
        "order_401_state": [min(depth, demand), 0, "Terminal"],
        "auction_rows": [[int(r[0]), int(r[4]), int(r[5])] for r in exp_rows],
        "posting_owners_nonempty": True,
        "fee_count_len": 4 + len(exp_rows),
        "nav_exact": format(exp_nav.normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["order_401_state"][0] += 1
    assert _first_diff(bad, exp) == "order_401_state"

    _record(
        {
            "round": "AG407",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "improvement": improvement, "depth": depth, "edit": edit},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("improvement", [1, 5])
def test_ag407_h2_reg_resting_reduction_baseline(request, side: str, improvement: int):
    args = dict(first=0, side=side, manual=401, depth=2, improvement=improvement)
    full = contest(**args)
    out = run_hedge(full)
    expected = expected_auction(0, side, 401, 2, improvement, 1)
    assert_book(out, expected)
    check_restore(out, full, contest(**args, horizon=24))
    _record(
        {
            "round": "AG407",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "improvement": improvement},
        }
    )


@pytest.mark.parametrize("side", ["long", "short"])
def test_ag407_h3_canceled_manual_leaves_depth_for_liquidation(request, side: str):
    out = run_hedge(contest(first=0, side=side, lots=2, depth=2, edit="cancel", effect=24))
    assert _order_state(out, 401)[:3] == (0, 0, "Terminal")
    exp = expected_auction(0, side, 401, 2, 1, 0)
    assert_book(out, exp)
    _record(
        {
            "round": "AG407",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side},
            "expected": "manual_0_liq_takes_2",
        }
    )
