"""AG361 independent audit: Hedge pool manual frontier — after a resting manual
reduce-only order (`401`, lots=2) partially fills (`1` lot @ `60 - sign*1`) at
`t=23` before forced liquidation arrival at `t=24`, varies ONLY the price of
the second executable quote (`event_id=30091`, `lots=3`, `px2 = 60 - sign*imp2`,
`imp2 in (1, 4)`):
  - `imp2=1`: breach persists -> `401` fills `1` lot AND mandate (`301`/`302`) fills `2` lots!
  - `imp2=4`: breach clears -> `401` fills `1` lot AND mandate (`301`/`302`) terminates with `"MAINTENANCE_MANDATE_CHANGED"` (0 fills, 2 unused depth lots)!
Independently extracts actual `fills` (with `order_id`s, `account`s, clocks,
prices, lots), mandate reject reasons, terminal balances, and cold restore parity.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): (first, mandate_id) in ((0, 301), (7, 302)),
    side in ("long", "short"), imp2 in (1, 4), cut in (22, 23, 28).
  - H2 [regression, ENGINE] (4 cases): `test_one_improving_fill_removes_authority_even_with_unused_depth`
    subset (side in ("long", "short"), at=24, step in (0, 7), depth=3, improvement=4).
  - H3 [new, GUARD] (2 cases): `test_deficit_cannot_be_increased_by_fees_on_pending_sales`
    (side in ("long", "short"), improvement=0, depth=3 -> rejected reason `"order risk worsens pooled maintenance deficit"`).

Seed: 20261361.
Route: native Q121 hedge pool manual frontier + cold restore.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_delayed_hedge_pool_race import assert_book, check_restore
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_manual_frontier import contest, expected_auction
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_partial_cancel import _order_state

SEED = 20261361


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


def _build(first: int, side: str, imp2: int, horizon: int):
    sign = -1 if side == "long" else 1
    px2 = 60 - sign * imp2
    req = contest(first=first, side=side, lots=2, depth=3, improvement=1, touch=True, horizon=horizon)
    b = req.financial.order_bundle
    opps = tuple(replace(q, price_ticks=px2) if q.event_id == 30091 else q for q in b.opportunities)
    return replace(req, financial=replace(req.financial, order_bundle=replace(b, opportunities=opps))), px2


@pytest.mark.parametrize("first,mandate_id", [(0, 301), (7, 302)])
@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("imp2", [1, 4])
@pytest.mark.parametrize("cut", [22, 23, 28])
def test_ag361_h1_manual_partial_second_level_breach_flip(
    request, first: int, mandate_id: int, side: str, imp2: int, cut: int
):
    sign = -1 if side == "long" else 1
    px1 = 60 - sign * 1
    full, px2 = _build(first, side, imp2, 40)
    prefix, _ = _build(first, side, imp2, cut)
    q90 = next(q for q in full.financial.order_bundle.opportunities if q.event_id == 30090)
    q91 = next(q for q in full.financial.order_bundle.opportunities if q.event_id == 30091)
    assert q90.price_ticks == px1 and q90.lots == 1
    assert q91.price_ticks == px2 and q91.lots == 3

    manual_acct = 7 - first
    opp_acct = first
    exp_exec = [(401, 23, manual_acct, sign, 1, px1), (401, 24, manual_acct, sign, 1, px2)]
    if imp2 == 1:
        exp_exec.append((mandate_id, 24, opp_acct, sign, 2, px2))
        exp_reasons = []
    else:
        exp_reasons = ["MAINTENANCE_MANDATE_CHANGED"]

    out = run_hedge(full)
    assert_book(out, exp_exec)
    check_restore(out, full, prefix)

    # Join fills 1:1 with account.operations (kind=="PositionFillBySide") to read actual account
    # and verify matching position_postings row (never infer account from exp).
    unused_ops = [
        op for op in _rows(out, "account.operations")
        if op["kind"] == "PositionFillBySide" and int(op["economic_at"]) >= 23
    ]
    postings_by_op = {}
    for p in _rows(out, "account.position_postings"):
        postings_by_op.setdefault(p["operation_id"], []).append(p)
    post_22_fills = []
    for f in fills(out):
        if int(f["economic_at"]) < 23:
            continue
        signed_lots = int(f["side"]) * int(f["fill_delta_lots"])
        matches = [
            idx for idx, op in enumerate(unused_ops)
            if int(op["correlation_id"]) == int(f["order_id"])
            and int(op["economic_at"]) == int(f["economic_at"])
            and int(op["lots"]) == signed_lots
            and int(Decimal(str(op["price"]))) == int(f["fill_price_ticks"])
        ]
        assert len(matches) == 1, f"expected unique PositionFillBySide match for {f}, got {matches}"
        matched_op = unused_ops.pop(matches[0])
        actual_acct = int(matched_op["account"])
        op_posts = postings_by_op.get(matched_op["operation_id"], [])
        assert any(int(p["account"]) == actual_acct for p in op_posts)
        post_22_fills.append([
            int(f["order_id"]),
            actual_acct,
            int(f["economic_at"]),
            int(f["received_at"]),
            int(f["side"]),
            int(f["fill_delta_lots"]),
            int(f["fill_price_ticks"]),
        ])
    assert not unused_ops, f"unmatched PositionFillBySide ops: {unused_ops}"
    mandate_reasons = [
        r["reason"] for r in reports(out)
        if r["order_id"] == mandate_id and r["reason"]
    ]
    exp_fills = [[oid, acct, at, at + 4, s, qty, px] for oid, at, acct, s, qty, px in exp_exec]

    term_bal = {
        int(r["account"]): [int(r["available"]), int(r["reserved"])]
        for r in _rows(out, "account.terminal_balances")
    }
    term_pos = sorted(
        [int(r["account"]), str(r["position_side"]), int(r["lots"]), int(r["realized_native_count"])]
        for r in _rows(out, "account.terminal_positions")
    )
    pool_view = _pool(out)
    got = {
        "post_22_fills": post_22_fills,
        "mandate_reasons": mandate_reasons,
        "manual_terminal": list(_order_state(out, 401)[:3]),
        "total_fill_count": len(fills(out)),
        "terminal_positions": term_pos,
        "terminal_balances": {str(k): v for k, v in sorted(term_bal.items())},
        "pool_metrics": [
            round(float(pool_view[k]), 6)
            for k in ("nav", "gross_exposure", "maintenance_margin", "maintenance_shortfall")
        ],
    }
    # Independent entry-based cash and realized PnL accounting (test_delayed_hedge_pool_race.py:194):
    # opening cash {0: 8800, 7: 8200}; entry 100 (long) / 110 (short); fee 100 per nonempty fill.
    exp_funds = {0: 8800, 7: 8200}
    exp_lots = {0: [10, -6], 7: [4, -2]}
    exp_realized = {0: [0, 0], 7: [0, 0]}
    for _, _, acct, s, qty, px in exp_exec:
        leg = int(s == 1)
        entry = 100 + 10 * leg
        delta = (entry - px) * s * qty * 100
        exp_realized[acct][leg] += delta
        exp_funds[acct] += delta - 100
        exp_lots[acct][leg] += s * qty
    exp_bal = {k: [v, 0] for k, v in exp_funds.items()}
    exp_pos = sorted(
        [acct, name, exp_lots[acct][leg], exp_realized[acct][leg]]
        for acct in (0, 7)
        for leg, name in enumerate(("long", "short"))
    )
    exp_nav = sum(
        exp_funds[a] / 100.0 + exp_lots[a][0] * (60 - 100) + exp_lots[a][1] * (60 - 110)
        for a in (0, 7)
    )
    exp_gross = sum((exp_lots[a][0] - exp_lots[a][1]) * 60 for a in (0, 7))
    exp_mm = exp_gross / 100.0
    exp_shortfall = max(0.0, exp_mm - exp_nav)
    exp = {
        "post_22_fills": exp_fills,
        "mandate_reasons": exp_reasons,
        "manual_terminal": [2, 0, "Terminal"],
        "total_fill_count": 4 + len(exp_fills),
        "terminal_positions": exp_pos,
        "terminal_balances": {str(k): v for k, v in sorted(exp_bal.items())},
        "pool_metrics": [round(x, 6) for x in (exp_nav, exp_gross, exp_mm, exp_shortfall)],
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["post_22_fills"][0][0] = mandate_id
    assert _first_diff(bad, exp) == "post_22_fills"

    _record(
        {
            "round": "AG361",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"first": first, "mandate_id": mandate_id, "side": side, "imp2": imp2, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("step", [0, 7])
def test_ag361_h2_reg_one_improving_fill_removes_authority(request, side: str, step: int):
    full = contest(side=side, depth=3, improvement=4, quote_at=24, step=step)
    out = run_hedge(full)
    assert_book(out, expected_auction(0, side, 401, 3, 4, 1, at=24))
    terminal = [r for r in reports(out) if r["order_id"] == 301][-1]
    assert (terminal["economic_at"], terminal["received_at"]) == (24, 28)
    if step == 0:
        assert terminal["reason"] == "MAINTENANCE_MANDATE_CHANGED"
    else:
        assert terminal["reason"] == (
            "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY" if side == "long" else "NO_IMMEDIATE_LIQUIDITY"
        )
    _record(
        {
            "round": "AG361",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "step": step},
        }
    )


@pytest.mark.parametrize("side", ["long", "short"])
def test_ag361_h3_deficit_cannot_increase_by_pending_fees(request, side: str):
    out = run_hedge(contest(side=side, improvement=0, depth=3))
    assert "order risk worsens pooled maintenance deficit" in out.native.order_execution.report_reasons
    if side == "long":
        # Pending SELL triggers nonworsening_close guard: neither manual 401 nor mandate 301 executes.
        assert_book(out, [])
    else:
        # Pending BUY has no SELL repricing: 1-lot manual 401 is rejected while 2-lot mandate 301 improves deficit.
        assert_book(out, [(301, 24, 0, 1, 2, 60)])
    _record(
        {
            "round": "AG361",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side},
            "expected": "order risk worsens pooled maintenance deficit",
        }
    )
