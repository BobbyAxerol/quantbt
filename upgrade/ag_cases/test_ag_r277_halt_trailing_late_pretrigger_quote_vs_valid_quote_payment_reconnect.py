"""AG277 independent audit: After a gap triggers trailing (t=9, peak 22, move 17),
inject BOTH a late quote whose economic_at=8 precedes the trigger (arriving at 13)
AND a valid post-trigger quote at the same price (t=14), plus a 'newer_then_older'
same-side contrast (econ=10@12 followed by econ=8@13), swapping funding payment
receipt clock (12 vs 18) across execution. Compare against Route B (L2 depth).

Contracts verified:
  - Route A (`OrderExecutionOpportunity`): `src/quantbt/core/order_execution.py:296`,
    `docs/upgrades/q121-08/compatibility_notes.md`,
    `rust/crates/quantbt-engine/src/orders/execution_v1/state.rs:36-41` —
    modeled synthetic opportunity age and eligibility are measured from
    `available_at` (separate from trigger at t=9 vs fill at t=12/13/14).
  - Route B (`LiquidityExecutionBundle`):
    `rust/crates/quantbt-engine/src/orders/liquidity_v1/book.rs:574` —
    observed L2 depth age is measured from `economic_at` (`observed_at`).

Hypotheses:
  - H1 [ENGINE] (Route A, side in (-1,1), clip in (1,4),
    mode in ('both','omit_stale','omit_valid','newer_then_older'),
    pay_received in (12, 18)):
    Opportunity age/eligibility uses `available_at >= trigger_at (9)`, distinct
    from trigger at t=9. Late quote (econ=8, avail=13) fills at t=13 (received=16);
    in 'newer_then_older', (econ=10, avail=12) fills at t=12 (received=15) and
    subsequent older (econ=8, avail=13) still fills at t=13 (received=16) while
    remaining lots fill at t=14/t=20; funding == -side*5 regardless of receipt
    clock (12 vs 18).
  - H1b [ENGINE] (Route B, `LiquidityExecutionBundle`, maximum_age_ns=4, IOC sell
    2 @ 112 effective t=13):
    * 'stale_by_econ_8_at_13': econ=8, avail=13 -> age 13-8=5 > 4 -> 0 fills,
      reason NO_ELIGIBLE_IMMEDIATE_LIQUIDITY.
    * 'fresh_by_econ_10_at_12': econ=10, avail=12 -> age 13-10=3 <= 4 -> fills 2 @ 112.
    * 'older_econ8_after_newer_econ10_same_side': snapshot 1 (econ=10, avail=12)
      then snapshot 2 (econ=8, avail=13, previous=1) overwrites observed_at=8
      (age 5 > 4) -> 0 fills, reason NO_ELIGIBLE_IMMEDIATE_LIQUIDITY.
  - H2 [ENGINE] (cut in (8, 9, 13, 14, 17, 20)): Cold restart matches direct across
    reports, cash_postings, position_postings, funding_payments, and entitlements;
    negative single-field mutation pinpoints (idx, 'fill_price_ticks').
  - H3 [GUARD]: Quote with economic_at > available_at raises ValueError.

Seed: 20261277.
Routes: Route A native trailing (`OrderExecutionOpportunity`), Route B native Q121
L2 depth (`LiquidityExecutionBundle`). `WT=True` helpers only.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import observation, reports
from tests.liquidity_q12109.test_public_depth import book_event, request as depth_request
from tests.q12116.test_modeled_immediate_match_frontier import _command, _fills
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_funding_collisions import _quote, restart, trial

SEED = 20261277


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _tape(side: int, clip: int, mode: str, pay_received: int, cut: int = 100):
    req = trial(cut)
    f = req.financial
    b = f.order_bundle
    alg = b.algorithm_bundle
    (task,) = alg.tasks
    task = replace(task, template=replace(task.template, side=side))
    ticks = ((5, 0), (6, 10), (7, 22), (8, 18), (9, 17), (11, 23), (13, 19), (17, 20))
    seen = tuple(
        observation(i, t, 100 + side * d) for i, (t, d) in enumerate(ticks, 1) if t <= cut
    )
    quotes = [
        _quote(11, 4, side, 5, 100),
        _quote(12, 7, -side, 5, 100 + side * 21),
    ]
    if mode == "newer_then_older":
        # Newer quote (econ=10, avail=12) followed by older same-side quote (econ=8, avail=13)
        quotes.append(replace(_quote(129, 12, -side, clip, 100 + side * 12), economic_at=10, available_at=12, received_at=12))
    if mode in ("both", "omit_valid", "newer_then_older"):
        # Stale quote: economic_at=8 (BEFORE trigger t=9!), arrives late at 13
        stale = replace(_quote(130, 13, -side, clip, 100 + side * 12), economic_at=8, available_at=13, received_at=13)
        quotes.append(stale)
    if mode in ("both", "omit_stale", "newer_then_older"):
        # Valid post-trigger quote at t=14, same price px(12)
        quotes.append(_quote(13, 14, -side, clip, 100 + side * 12))
    quotes.append(_quote(14, 20, -side, 5, 100 - side * 7))

    events = tuple(
        replace(e, received_at=pay_received) if e.kind == "funding_payment" else e
        for e in f.carry_bundle.events
    )
    book = replace(
        b,
        algorithm_bundle=replace(alg, tasks=(task,), observations=seen),
        opportunities=tuple(q for q in quotes if q.available_at <= cut),
    )
    return replace(
        req,
        financial=replace(
            f,
            order_bundle=book,
            carry_bundle=replace(f.carry_bundle, events=tuple(e for e in events if e.available_at <= cut)),
        ),
    )


def _extract(res) -> dict:
    return {
        "fills": [
            {
                "economic_at": int(r["economic_at"]),
                "received_at": int(r["received_at"]),
                "fill_delta_lots": int(r["fill_delta_lots"]),
                "fill_price_ticks": int(r["fill_price_ticks"]),
            }
            for r in reports(res)
            if r["fill_delta_lots"]
        ],
        "funding": int(res.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"]),
        "nav": int(res.nav),
    }


def _first_diff(got: dict, exp: dict):
    if len(got["fills"]) != len(exp["fills"]):
        return ("fills_len", len(got["fills"]), len(exp["fills"]))
    for i, (gf, ef) in enumerate(zip(got["fills"], exp["fills"], strict=True)):
        for k in ("economic_at", "received_at", "fill_delta_lots", "fill_price_ticks"):
            if gf[k] != ef[k]:
                return (i, k)
    for k in ("funding", "nav"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 4])
@pytest.mark.parametrize("mode", ["both", "omit_stale", "omit_valid", "newer_then_older"])
@pytest.mark.parametrize("pay_received", [12, 18])
def test_ag277_h1_late_pretrigger_quote_vs_valid_quote_payment_shift(
    request, side: int, clip: int, mode: str, pay_received: int
):
    full = _tape(side, clip, mode, pay_received)
    res = _simulate(full)
    got = _extract(res)

    # Confirm trigger observation clock (t=9) is distinct from post-trigger fill clocks (>=12)
    trigger_obs = [
        o for o in full.financial.order_bundle.algorithm_bundle.observations
        if o.available_at == 9
    ]
    assert len(trigger_obs) == 1 and trigger_obs[0].price_ticks == 100 + side * 17
    assert all(f["economic_at"] >= 12 for f in got["fills"][1:])

    # Route A contract (order_execution.py:296, compatibility_notes.md, state.rs:36-41):
    # synthetic opportunity eligibility uses available_at >= trigger_at (9); received_at = economic_at + 3.
    exp_funding = -side * 5
    rem = 5
    exp_fills = [{"economic_at": 4, "received_at": 7, "fill_delta_lots": 5, "fill_price_ticks": 100}]
    pnl = 0
    if mode == "newer_then_older" and rem > 0:
        take = min(clip, rem)
        exp_fills.append({"economic_at": 12, "received_at": 15, "fill_delta_lots": take, "fill_price_ticks": 100 + side * 12})
        pnl += 12 * take
        rem -= take
    if mode in ("both", "omit_valid", "newer_then_older") and rem > 0:
        take = min(clip, rem)
        exp_fills.append({"economic_at": 13, "received_at": 16, "fill_delta_lots": take, "fill_price_ticks": 100 + side * 12})
        pnl += 12 * take
        rem -= take
    if mode in ("both", "omit_stale", "newer_then_older") and rem > 0:
        take = min(clip, rem)
        exp_fills.append({"economic_at": 14, "received_at": 17, "fill_delta_lots": take, "fill_price_ticks": 100 + side * 12})
        pnl += 12 * take
        rem -= take
    if rem > 0:
        exp_fills.append({"economic_at": 20, "received_at": 23, "fill_delta_lots": rem, "fill_price_ticks": 100 - side * 7})
        pnl -= 7 * rem

    exp = {
        "fills": exp_fills,
        "funding": exp_funding,
        "nav": 20000 + pnl - side * 5,
    }
    assert _first_diff(got, exp) is None, (mode, clip, side, got, exp)

    mut_pin = None
    if side == 1 and clip == 1 and mode == "omit_stale" and pay_received == 12:
        mut = deepcopy(got)
        mut["fills"][1]["fill_price_ticks"] += 1
        mut_pin = list(_first_diff(mut, exp))
        assert mut_pin == [1, "fill_price_ticks"]

    _record({
        "test_id": request.node.nodeid,
        "round": "AG277",
        "tag": "ENGINE",
        "route": "order_execution_opportunity_v1",
        "side": side,
        "clip": clip,
        "mode": mode,
        "pay_received": pay_received,
        "trigger_at": 9,
        "fills": got["fills"],
        "nav": got["nav"],
        "mut_pinpoint": mut_pin,
    })


@pytest.mark.parametrize(
    "case_name",
    [
        "stale_by_econ_8_at_13",
        "fresh_by_econ_10_at_12",
        "older_econ8_after_newer_econ10_same_side",
    ],
)
def test_ag277_h1b_depth_route_economic_at_age_and_older_after_newer_contrast(
    request, case_name: str
):
    # Route B contract (liquidity_v1/book.rs:574): depth age measured from economic_at (observed_at).
    if case_name == "stale_by_econ_8_at_13":
        evs = [replace(book_event(1, 13, levels=((1, 112, 2), (-1, 120, 2))), economic_at=8)]
        exp_fills = []
        exp_reason = "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY"
    elif case_name == "fresh_by_econ_10_at_12":
        evs = [replace(book_event(1, 12, levels=((1, 112, 2), (-1, 120, 2))), economic_at=10)]
        exp_fills = [(10, 0, 13, -2, "112")]
        exp_reason = None
    else:
        evs = [
            replace(book_event(1, 12, levels=((1, 112, 2), (-1, 120, 2))), economic_at=10),
            replace(book_event(2, 13, previous=1, levels=((1, 112, 4), (-1, 120, 2))), economic_at=8),
        ]
        exp_fills = []
        exp_reason = "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY"

    lb = depth_request(evs, []).order_bundle.liquidity_bundle
    lb = replace(lb, profile=replace(lb.profile, maximum_age_ns=4))
    cmds = (_command(10, 11, 0, -1, 2, 112, tif="ioc"),)
    rf = gross(cmds, opening_lots=5, horizon=60).financial
    req = FinancialExecutionRequestV1(
        financial=replace(rf, order_bundle=replace(rf.order_bundle, liquidity_bundle=lb))
    )
    out = _simulate(req)
    got_fills = list(_fills(out))
    assert got_fills == exp_fills, (case_name, got_fills, exp_fills)
    reasons = [r["reason"] for r in reports(out) if r["order_id"] == 10 and r["reason"]]
    if exp_reason is not None:
        assert exp_reason in reasons, (case_name, reasons)
    else:
        assert "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY" not in reasons, (case_name, reasons)

    _record({
        "test_id": request.node.nodeid,
        "round": "AG277",
        "tag": "ENGINE",
        "route": "depth_liquidity_v1",
        "case_name": case_name,
        "maximum_age_ns": 4,
        "effective_at": 13,
        "fills": [list(x) for x in got_fills],
        "reasons": reasons,
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("cut", [8, 9, 13, 14, 17, 20])
def test_ag277_h2_reconnect_no_rearm_across_quote_and_payment(request, side: int, cut: int):
    full = _tape(side, 1, "both", 18)
    direct = _simulate(full)
    cold = restart(_tape(side, 1, "both", 18, cut), full)
    assert reports(direct) == reports(cold)
    for page in ("account.cash_postings", "account.position_postings", "carry.funding_payments", "carry.entitlements"):
        assert direct.financial_audit_page(page, 0)["rows"] == cold.financial_audit_page(page, 0)["rows"]
    _record({
        "test_id": request.node.nodeid,
        "round": "AG277",
        "tag": "ENGINE",
        "route": "order_execution_opportunity_v1",
        "side": side,
        "cut": cut,
        "nav": int(cold.nav),
    })


def test_ag277_h3_invalid_quote_clock_guard(request):
    with pytest.raises(ValueError, match="economic_at <= available_at <= received_at"):
        replace(_quote(13, 14, -1, 1, 100), economic_at=15, available_at=14, received_at=15)
    _record({"test_id": request.node.nodeid, "round": "AG277", "tag": "GUARD", "guard": "invalid_quote_clock"})
