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


@pytest.mark.parametrize("mode", ["single_2at62", "split_1at61_1at63"])
def test_ag407_h1b_equal_notional_fee_boundary_2at62_vs_1at61_1at63(request, mode: str):
    """Equal notional (124 ticks: 2@62 vs 1@61 + 1@63) at the per-fill fee boundary:
    `single_2at62` executes in 1 fill (fee=100 cents), whereas `split_1at61_1at63`
    executes in 2 fills (fee=200 cents), lowering pool NAV by exactly 1.00!"""
    from dataclasses import replace

    from quantbt.core.carry import CarryBundle
    from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote

    if mode == "single_2at62":
        full = contest(first=0, side="long", lots=2, depth=2, improvement=2, effect=24)
        out = run_hedge(full)
        exp_fills = [[401, 2, 62]]
        exp_fee_sum = 500  # 4 opening fills * 100 + 1 manual fill * 100
        exp_nav = Decimal("13")  # 10 + 2*2 - 1
    else:
        # Start from improvement=1 (px=61) with 1 lot, then add a 2nd manual order 402 (1 lot @ 63)
        # and replace quotes with 1 lot @ 61 + 1 lot @ 63 at t=24!
        base = contest(first=0, side="long", lots=1, depth=1, improvement=1, effect=24)
        body = base.financial
        book = body.order_bundle
        rows = list(body.carry_bundle.events)
        setup = rows[1]
        rows[1] = replace(setup, payload=(*setup.payload, 402, 1))
        cmd_402 = _command(402, 18, 7, -1, 1, 63, tif="gtc", reduce_only=True)
        # Put the two 1-lot quotes on DISTINCT timestamps (t=23 @ 61, t=24 @ 63) so quote 91
        # does not supersede quote 90 on the same tick: 401 fills 1@61 at t=23, 402 fills 1@63 at t=24!
        quotes = (
            *[q for q in book.opportunities if q.available_at < 23],
            _quote(90, 23, -1, 1, 61),
            _quote(91, 24, -1, 1, 63),
        )
        full = replace(
            base,
            financial=replace(
                body,
                carry_bundle=CarryBundle(tuple(rows)),
                order_bundle=replace(book, scheduled_commands=(*book.scheduled_commands, cmd_402), opportunities=quotes),
            ),
        )
        out = run_hedge(full)
        exp_fills = [[401, 1, 61], [402, 1, 63]]
        exp_fee_sum = 600  # 4 opening fills * 100 + 2 manual fills * 100
        exp_nav = Decimal("12")  # 10 + (1*1 - 1) + (1*3 - 1) = 12 (exactly 1.00 lower from extra fill fee!)

    actual = [
        [int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(out)
        if r.get("fill_delta_lots") and r.get("economic_at") in (23, 24)
    ]
    fee_sum = sum(int(r["count"]) for r in _rows(out, "account.fees"))
    got = {"fills": actual, "fee_sum": fee_sum, "nav_exact": format(Decimal(str(out.nav)).normalize(), "f")}
    exp = {"fills": exp_fills, "fee_sum": exp_fee_sum, "nav_exact": format(exp_nav.normalize(), "f")}
    assert _first_diff(got, exp) is None
    _record(
        {
            "round": "AG407",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"mode": mode, "notional": 124},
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
