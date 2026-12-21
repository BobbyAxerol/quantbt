"""AG373 independent audit: Fee tier working cash — composes the **two-level
depth walk (`2 @ 99`, `1 @ 100`, committed `198` then `298`) WITH a following
GTC `ord 11` (`1` lot @ `100` at `t=5`)** right at the tight spendable cash
boundary (`gap in (-1, 0, 1)`) for `threshold in (198, 199, 298, 299)` and
`before, after in ((3, 1), (1, 3))` (per Codex `06:09:42Z` REVIEW!). Moves
standalone `crossing()` and standalone two-level walk to `H2` regression.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): composed two-level walk (`2@99 + 1@100`) +
    following GTC `ord 11` (`1@100` @ `t=5`) with `before,after in ((3,1),(1,3))`,
    `threshold in (198, 199, 298, 299)`, `gap in (-1, 0, 1)`.
  - H2 [regression, ENGINE] (4 cases): `test_tier_then_signed_maker_schedule_with_cold_restore`
    subset (available in (5, 7), delay in (0, 4), cut=4).
  - H3 [new, GUARD] (2 cases): unfunded tier transition rolls back fill & volume
    and leaves full 2-lot depth for next FOK (`path in ("depth", "quote")`).

Seed: 20261373.
Route: native Q121 fee tier schedule (depth & quote) + cold restore.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution_rules import OrderExecutionFeeSchedule, OrderExecutionFeeTier
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, run
from tests.q12116.test_fee_tier_working_cash import crossing, restore
from tests.q12116.test_modeled_opportunity_eligibility import _audited, _quote
from tests.q12116.test_order_depth_cash_path import fee

SEED = 20261373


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


@pytest.mark.parametrize("before,after", [(3, 1), (1, 3)])
@pytest.mark.parametrize("threshold", [198, 199, 298, 299])
@pytest.mark.parametrize("gap", [-1, 0, 1])
def test_ag373_h1_composed_two_level_walk_and_next_gtc_cash(
    request, before: int, after: int, threshold: int, gap: int
):
    # Level 1 fills 2 @ 99 (committed=198, fee=before).
    # Level 2 fills 1 @ 100 (committed=298, fee=after if 198>=threshold else before).
    # Remaining 2 working lots of ord 10 + 1 new GTC lot of ord 11 use tier at committed=298.
    fee2 = after if 198 >= threshold else before
    unit_after_298 = 100 + (after if 298 >= threshold else before)
    cash = 298 + before + fee2 + 3 * unit_after_298 + gap

    raw = crossing("depth", before, after, cash=cash, threshold=threshold, second=True)
    b = raw.order_bundle
    event = book_event(1, 1, levels=((-1, 99, 2), (-1, 100, 1)))
    book = replace(b, liquidity_bundle=replace(b.liquidity_bundle, events=(event,)))
    out = run(replace(raw, order_bundle=book))

    exp_held = (2 + int(gap >= 0)) * unit_after_298
    exp_avail = cash - 298 - before - fee2 - exp_held

    got = {
        "fills": [list(f) for f in fills(out)],
        "fee_counts": out.native.order_execution.report_fee_counts.tolist(),
        "fee_volume": out.native.order_execution.fee_volume_counts.tolist(),
        "quote_bal": [int(balances(out)[0, 0][0]), int(balances(out)[0, 0][1])],
        "working_total": int(sum(r["working"] for r in orders(out))),
        "second_rejected_cash": any(
            r["command_id"] == 11 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
            for r in reports(out)
        ),
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
    }
    exp = {
        "fills": [[10, 99, 2], [10, 100, 1]],
        "fee_counts": [before, fee2],
        "fee_volume": [298],
        "quote_bal": [exp_avail, exp_held],
        "working_total": 2 + int(gap >= 0),
        "second_rejected_cash": gap < 0,
        # Base marked at 100: buying 2 @ 99 contributes +2 MTM gain relative to cash paid.
        "nav_exact": format(Decimal(cash + 2 - before - fee2).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fee_counts"][1] = 99
    assert _first_diff(bad, exp) == "fee_counts"

    _record(
        {
            "round": "AG373",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"before": before, "after": after, "threshold": threshold, "gap": gap},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("available", [5, 7])
@pytest.mark.parametrize("delay", [0, 4])
def test_ag373_h2_reg_signed_maker_schedule_restore(request, available: int, delay: int):
    raw = crossing("quote", 3, 1, delay=delay)
    b = raw.order_bundle
    (old,) = b.fee_profiles
    newer = OrderExecutionFeeSchedule(
        revision=2,
        effective_at=5,
        available_at=available,
        tiers=(
            OrderExecutionFeeTier(
                minimum_committed_count=0,
                maker_fees=(replace(fee(0, 0), rate="-0.01"),),
                taker_fees=(fee(0, 4),),
            ),
        ),
    )
    quotes = (*b.opportunities, _quote(52, 6, age=1, lots=1, role="maker"), _quote(53, 8, age=1, lots=2))
    raw = replace(raw, order_bundle=replace(b, fee_profiles=(replace(old, schedules=(*old.schedules, newer)),), opportunities=quotes))
    bridge = -1 if available <= 6 else 1
    full = _audited(raw, 20)
    prefix = _audited(raw, 4)
    res = restore(prefix, full)
    assert fills(res) == [(10, 100, 2), (10, 100, 1), (10, 100, 2)]
    assert res.native.order_execution.report_fee_counts.tolist() == [3, bridge, 4]
    assert res.nav == 993 - bridge
    _record(
        {
            "round": "AG373",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"available": available, "delay": delay},
        }
    )


@pytest.mark.parametrize("path", ["depth", "quote"])
def test_ag373_h3_unfunded_partial_leaves_depth_for_fok(request, path: str):
    raw = crossing(path, 1, 3, cash=509)
    b = raw.order_bundle
    second = place(11, 5, price=100, lots=2, tif="fok")
    out = run(replace(raw, order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, second))))
    assert fills(out) == [(11, 100, 2)]
    assert out.native.order_execution.report_fee_counts.tolist() == [1]
    assert out.native.order_execution.fee_volume_counts.tolist() == [200]
    assert balances(out)[0, 0][:2] == (308, 0)
    _record(
        {
            "round": "AG373",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"path": path},
            "expected": "ord_10_rolled_back_ord_11_fok_fills_2",
        }
    )
